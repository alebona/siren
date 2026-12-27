import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import type { EnvironmentInstaller } from "./environment";

/** Instruction files AI coding assistants read, and who reads each. */
export const INSTRUCTION_FILES: { file: string; who: string }[] = [
  { file: "CLAUDE.md", who: "Claude Code" },
  { file: "AGENTS.md", who: "Codex, Copilot agent, Jules and other agents" },
  { file: ".cursorrules", who: "Cursor" },
  { file: ".github/copilot-instructions.md", who: "GitHub Copilot" },
];

/**
 * Where each assistant reads the servers it may start, by the instruction
 * file that was picked for it. Copilot reads .mcp.json in new VS Code
 * versions and .vscode/mcp.json in older ones.
 */
const MCP_FILES: Record<string, string[]> = {
  "CLAUDE.md": [".mcp.json"],
  "AGENTS.md": [".mcp.json"],
  ".cursorrules": [".cursor/mcp.json"],
  ".github/copilot-instructions.md": [".mcp.json", ".vscode/mcp.json"],
};

const START = "<!-- siren:start -->";
const END = "<!-- siren:end -->";

/** What the assistant is told. Kept short: it's read on every task. */
export const INSTRUCTIONS = `${START}
## Debugging with Siren

This project has Siren (a VS Code extension). Use it to check what code actually does instead of guessing or adding print():

- \`siren(x)\` prints \`x\` with its file and line and returns \`x\` unchanged, so it also works inside expressions (\`total = siren(compute())\`). No import is needed. Also: \`siren(x, label="before save")\`, \`@siren.trace\` on a function (logs arguments, return value and time), \`siren.diff(before, after)\`.
- After running the code, read what was captured with the \`siren_values\` tool if you have it, or with \`python -m siren.values\` (\`--json\` for structured output, \`--file path.py\` to filter, \`--clear\` before a run to start fresh).
- Before you finish a task, remove every Siren call: \`python -m siren.clean path/to/file.py\` (several files or a folder work too). Never leave \`siren(...)\` calls, \`@siren.*\` decorators or \`from siren import siren\` in code you hand back.
${END}`;

/** Add the Siren section to `text`, or replace the one already there. */
export function withInstructions(text: string): string {
  const start = text.indexOf(START);
  const end = text.indexOf(END);
  if (start >= 0 && end > start) {
    return text.slice(0, start) + INSTRUCTIONS + text.slice(end + END.length);
  }
  const sep = text === "" ? "" : text.endsWith("\n\n") ? "" : text.endsWith("\n") ? "\n" : "\n\n";
  return text + sep + INSTRUCTIONS + "\n";
}

/** Remove the Siren section, leaving the rest of the file as it was. */
export function withoutInstructions(text: string): string {
  const start = text.indexOf(START);
  const end = text.indexOf(END);
  if (start < 0 || end < start) {
    return text;
  }
  const before = text.slice(0, start).trimEnd();
  const after = text.slice(end + END.length).trimStart();
  return [before, after].filter(Boolean).join("\n\n") + (before && !after ? "\n" : "");
}

/**
 * The text of an MCP configuration file with the Siren server added, or
 * removed when `server` is undefined. Other servers and settings are kept.
 * Returns "" when nothing is left, and undefined when the file isn't plain
 * JSON (comments, for instance), which is never rewritten.
 */
export function withServer(text: string, file: string, server?: { command: string; args: string[] }): string | undefined {
  const key = file === ".vscode/mcp.json" ? "servers" : "mcpServers";
  let config: Record<string, unknown>;
  try {
    config = text.trim() ? JSON.parse(text) : {};
  } catch {
    return undefined;
  }
  if (!isObject(config) || !isObject(config[key] ?? {})) {
    return undefined;
  }
  const { siren, ...others } = (config[key] ?? {}) as Record<string, unknown>;
  if (server) {
    config[key] = { ...others, siren: { type: "stdio", ...server } };
  } else if (siren === undefined) {
    return text;
  } else if (Object.keys(others).length) {
    config[key] = others;
  } else {
    delete config[key];
  }
  return Object.keys(config).length ? JSON.stringify(config, null, 2) + "\n" : "";
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function read(file: string): string {
  return fs.existsSync(file) ? fs.readFileSync(file, "utf8") : "";
}

function write(file: string, text: string): void {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
}

function projectRoot(): string | undefined {
  const active = vscode.window.activeTextEditor;
  const folder = (active && vscode.workspace.getWorkspaceFolder(active.document.uri)) || vscode.workspace.workspaceFolders?.[0];
  if (!folder) {
    vscode.window.showInformationMessage(vscode.l10n.t("Siren: open your project folder first."));
  }
  return folder?.uri.fsPath;
}

/** Ask before any assistant can read through Siren. Undefined: cancelled. */
async function askToConnect(): Promise<boolean | undefined> {
  const allow = vscode.l10n.t("Allow Reading");
  const only = vscode.l10n.t("Only the Instructions");
  const choice = await vscode.window.showWarningMessage(
    vscode.l10n.t("Let your AI assistant read from Siren in this project?"),
    {
      modal: true,
      detail: vscode.l10n.t(
        "It can read the values siren() captures, code quality problems, your saved snippets and the names of keys missing from .env. What it reads goes to the company that runs your assistant.\n\nSiren hides what looks like a password, token or key, but a secret in a variable with an ordinary name can still get through, and what your code prints in a terminal the assistant uses isn't hidden. Values in .env are never read.\n\nTo turn it off, run \"Siren: Turn Off for AI Assistants\".",
      ),
    },
    allow,
    only,
  );
  return choice === undefined ? undefined : choice === allow;
}

/** Remove the Siren server from the project's configuration files. Returns the files it couldn't change. */
export function disconnect(root: string): string[] {
  const failed: string[] = [];
  for (const name of new Set(Object.values(MCP_FILES).flat())) {
    const file = path.join(root, name);
    const current = read(file);
    if (!current) {
      continue;
    }
    const next = withServer(current, name);
    if (next === undefined) {
      if (current.includes("siren.mcp")) {
        failed.push(name);
      }
    } else if (next === "") {
      fs.rmSync(file);
    } else if (next !== current) {
      write(file, next);
    }
  }
  return failed;
}

/** Undo setUpForAiAssistants in this project: the connection and the instructions. */
export function turnOffForAiAssistants(): void {
  const root = projectRoot();
  if (!root) {
    return;
  }
  const failed = disconnect(root);
  for (const { file: name } of INSTRUCTION_FILES) {
    const file = path.join(root, name);
    const current = read(file);
    const next = withoutInstructions(current);
    if (next === current) {
      continue;
    }
    if (next) {
      write(file, next);
    } else {
      fs.rmSync(file);
    }
  }
  if (failed.length) {
    vscode.window.showWarningMessage(vscode.l10n.t("Siren: remove the \"siren\" server from {0} by hand. The file has comments or isn't valid JSON, so Siren didn't change it.", failed.join(", ")));
  } else {
    vscode.window.showInformationMessage(vscode.l10n.t("Siren: turned off for AI assistants in this project. An assistant that is already open stops reading when you restart it."));
  }
}

/**
 * Set a project up so AI assistants use Siren: make siren() available to
 * every program the project's Python runs (assistants run code outside VS
 * Code terminals), and tell them how in the instruction files they read.
 */
export async function setUpForAiAssistants(installer: EnvironmentInstaller, files?: string[], connect?: boolean): Promise<void> {
  const root = projectRoot();
  if (!root) {
    return;
  }
  let chosen = files;
  if (!chosen) {
    const existing = INSTRUCTION_FILES.filter((f) => fs.existsSync(path.join(root, f.file)));
    const picks = await vscode.window.showQuickPick(
      INSTRUCTION_FILES.map((f) => ({
        label: f.file,
        description: f.who,
        // Preselect what the project already has, or the two most common.
        picked: existing.length ? existing.includes(f) : f.file === "CLAUDE.md" || f.file === "AGENTS.md",
      })),
      { canPickMany: true, title: vscode.l10n.t("Siren: tell which AI assistants how to use it?"), placeHolder: vscode.l10n.t("Files to add the Siren instructions to") },
    );
    if (!picks || !picks.length) {
      return;
    }
    chosen = picks.map((p) => p.label);
    connect = await askToConnect();
    if (connect === undefined) {
      return;
    }
  }

  const python = await installer.enable(true);
  if (!python) {
    return; // the reason was shown
  }
  for (const name of chosen) {
    const file = path.join(root, name);
    write(file, withInstructions(read(file)));
  }
  if (connect) {
    const failed: string[] = [];
    for (const name of new Set(chosen.flatMap((c) => MCP_FILES[c] ?? []))) {
      const file = path.join(root, name);
      const next = withServer(read(file), name, { command: python.exe, args: ["-m", "siren.mcp", "--root", root] });
      if (next === undefined) {
        failed.push(name);
      } else {
        write(file, next);
      }
    }
    if (failed.length) {
      vscode.window.showWarningMessage(vscode.l10n.t("Siren: couldn't add the connection to {0}. The file has comments or isn't valid JSON, so Siren didn't change it.", failed.join(", ")));
    } else {
      vscode.window.showInformationMessage(vscode.l10n.t("Siren: connection added. Restart your assistant and accept \"siren\" when it asks. The connection files hold paths from this computer, so don't commit them."));
    }
  } else if (!files) {
    disconnect(root); // "Only the Instructions" also takes back an earlier yes
  }
  // Not awaited: the command is done once the files are written, whether or
  // not anyone clicks the button.
  const open = vscode.l10n.t("Open {0}", chosen[0]);
  const first = chosen[0];
  void vscode.window
    .showInformationMessage(
      vscode.l10n.t("Siren: AI assistants are set up. {0} now explain how to use Siren, and every program run by Python {1} gets siren() without an import, so values from code the assistant runs show up in your editor too.", chosen.join(", "), python.version),
      open,
    )
    .then((choice) => {
      if (choice === open) {
        void vscode.window.showTextDocument(vscode.Uri.file(path.join(root, first)));
      }
    });
}
