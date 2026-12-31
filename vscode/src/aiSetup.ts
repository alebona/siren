import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import type { EnvironmentInstaller } from "./environment";
import { projectPython } from "./projectPython";

/** Where everything an assistant needs to know is written, once. */
const GUIDE_FILE = "SIREN.md";

export interface Assistant {
  /** File through which the assistant finds SIREN.md on its own. */
  file: string;
  who: string;
  /** Where it reads the servers it may start. */
  mcp: string[];
  /** Files that show the project already uses it. */
  signs: string[];
  /** The file is Siren's alone, starting with what the assistant expects. */
  header?: string;
}

/**
 * Each assistant reads a folder of rules besides the project's main
 * instruction file, so Siren adds a file of its own there and leaves
 * CLAUDE.md and the like to the project. AGENTS.md is the exception: agents
 * that read only that file have no such folder.
 * Copilot reads .mcp.json in new VS Code versions and .vscode/mcp.json in
 * older ones.
 */
export const ASSISTANTS: Assistant[] = [
  { file: ".claude/rules/siren.md", who: "Claude Code", mcp: [".mcp.json"], signs: ["CLAUDE.md", ".claude"], header: "" },
  {
    file: ".cursor/rules/siren.mdc",
    who: "Cursor",
    mcp: [".cursor/mcp.json"],
    signs: [".cursorrules", ".cursor"],
    header: "---\ndescription: Debugging Python with Siren\nalwaysApply: true\n---\n\n",
  },
  {
    file: ".github/instructions/siren.instructions.md",
    who: "GitHub Copilot",
    mcp: [".mcp.json", ".vscode/mcp.json"],
    signs: [".github/copilot-instructions.md", ".github/instructions"],
    header: '---\napplyTo: "**"\n---\n\n',
  },
  { file: "AGENTS.md", who: "Codex, Jules and other agents", mcp: [".mcp.json"], signs: [] },
];

/** Up to 1.6.0 the instructions went into these files, next to the project's own. */
const OLD_FILES = ["CLAUDE.md", ".cursorrules", ".github/copilot-instructions.md"];

const START = "<!-- siren:start -->";
const END = "<!-- siren:end -->";

/** What the assistant always sees. Kept short: it's read on every task. */
export const POINTER = `${START}
## Debugging with Siren

This project has Siren: \`siren(x)\` captures the value of \`x\` when the Python code runs, with no import. **Before you write, run or debug Python code here, read \`SIREN.md\` at the root of the project** and follow it.

Even if you don't read it: check values with \`siren(x)\` instead of guessing or adding \`print()\`, read them with \`python -m siren.values\`, and remove every call you added before you finish.
${END}`;

/** Add the Siren section to `text`, or replace the one already there. */
export function withInstructions(text: string, section = POINTER): string {
  const start = text.indexOf(START);
  const end = text.indexOf(END);
  if (start >= 0 && end > start) {
    return text.slice(0, start) + section + text.slice(end + END.length);
  }
  const sep = text === "" ? "" : text.endsWith("\n\n") ? "" : text.endsWith("\n") ? "\n" : "\n\n";
  return text + sep + section + "\n";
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

/** `text` (a .gitignore) with `name` ignored, once. */
export function ignoring(text: string, name: string): string {
  if (text.split(/\r?\n/).some((line) => line.trim().replace(/^\//, "") === name)) {
    return text;
  }
  return `${text}${text && !text.endsWith("\n") ? "\n" : ""}/${name}\n`;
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

/** Take the Siren section out of a file, and the file too when nothing else is in it. */
function removeInstructions(root: string, name: string, header = ""): void {
  const file = path.join(root, name);
  const current = read(file);
  const next = withoutInstructions(current);
  if (next === current) {
    return;
  }
  if (next.trim() === header.trim()) {
    fs.rmSync(file);
  } else {
    write(file, next);
  }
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
  for (const name of new Set(ASSISTANTS.flatMap((a) => a.mcp))) {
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
  for (const { file, header } of ASSISTANTS) {
    removeInstructions(root, file, header);
  }
  for (const file of [...OLD_FILES, GUIDE_FILE]) {
    removeInstructions(root, file);
  }
  if (failed.length) {
    vscode.window.showWarningMessage(vscode.l10n.t("Siren: remove the \"siren\" server from {0} by hand. The file has comments or isn't valid JSON, so Siren didn't change it.", failed.join(", ")));
  } else {
    vscode.window.showInformationMessage(vscode.l10n.t("Siren: turned off for AI assistants in this project. An assistant that is already open stops reading when you restart it."));
  }
}

/**
 * A virtual environment created after the set up doesn't have Siren, and the
 * instructions tell the assistant to use it: offer to enable it there.
 */
export function watchNewEnvironments(installer: EnvironmentInstaller): vscode.Disposable {
  const asked = new Set<string>();
  const offer = async (root: string) => {
    if (asked.has(root) || !read(path.join(root, GUIDE_FILE)).includes(START) || !(await installer.misses(root).catch(() => false))) {
      return;
    }
    asked.add(root);
    const enable = vscode.l10n.t("Enable");
    const choice = await vscode.window.showInformationMessage(
      vscode.l10n.t("This project's virtual environment doesn't have Siren yet, so siren() fails in the programs your AI assistant runs. Enable it there?"),
      enable,
    );
    if (choice === enable) {
      await installer.enable(false, projectPython(root));
    }
  };
  const folders = (vscode.workspace.workspaceFolders ?? []).filter((f) => f.uri.scheme === "file");
  const watchers = folders.map((folder) => {
    void offer(folder.uri.fsPath);
    const watcher = vscode.workspace.createFileSystemWatcher(new vscode.RelativePattern(folder, "{.venv,venv}/pyvenv.cfg"), false, true, true);
    // The file comes first and the interpreter a moment later.
    watcher.onDidCreate(() => setTimeout(() => void offer(folder.uri.fsPath), 5000));
    return watcher;
  });
  return vscode.Disposable.from(...watchers);
}

/**
 * Set a project up so AI assistants use Siren: make siren() available to
 * every program the project's Python runs (assistants run code outside VS
 * Code terminals), write SIREN.md, and point each chosen assistant to it.
 */
export async function setUpForAiAssistants(installer: EnvironmentInstaller, files?: string[], connect?: boolean): Promise<void> {
  const root = projectRoot();
  if (!root) {
    return;
  }
  let chosen = files;
  if (!chosen) {
    const has = (name: string) => fs.existsSync(path.join(root, name));
    const ready = ASSISTANTS.filter((a) => read(path.join(root, a.file)).includes(START));
    const inUse = ready.length ? ready : ASSISTANTS.filter((a) => a.signs.some(has));
    const picks = await vscode.window.showQuickPick(
      ASSISTANTS.map((a) => ({
        label: a.who,
        description: a.file === "AGENTS.md" ? vscode.l10n.t("adds a few lines to AGENTS.md") : a.file,
        file: a.file,
        // Preselect what the project already uses, or the most common one.
        picked: inUse.length ? inUse.includes(a) : a === ASSISTANTS[0],
      })),
      { canPickMany: true, title: vscode.l10n.t("Siren: tell which AI assistants how to use it?"), placeHolder: vscode.l10n.t("The instructions go in SIREN.md. Each assistant gets a small file that points to it.") },
    );
    if (!picks || !picks.length) {
      return;
    }
    chosen = picks.map((p) => p.file);
    connect = await askToConnect();
    if (connect === undefined) {
      return;
    }
  }

  const python = await installer.enable(true, await installer.pythonFor(root));
  if (!python) {
    return; // the reason was shown
  }
  const guide = path.join(root, GUIDE_FILE);
  write(guide, withInstructions(read(guide), fs.readFileSync(path.join(__dirname, "..", "media", GUIDE_FILE), "utf8").trim()));
  for (const file of OLD_FILES) {
    removeInstructions(root, file);
  }
  const assistants = ASSISTANTS.filter((a) => chosen.includes(a.file));
  for (const { file: name, header } of assistants) {
    const file = path.join(root, name);
    write(file, withInstructions(read(file) || (header ?? "")));
  }
  if (connect) {
    const failed: string[] = [];
    const created: string[] = [];
    for (const name of new Set(assistants.flatMap((a) => a.mcp))) {
      const file = path.join(root, name);
      const next = withServer(read(file), name, { command: python.exe, args: ["-m", "siren.mcp", "--root", root] });
      if (next === undefined) {
        failed.push(name);
      } else {
        if (!fs.existsSync(file)) {
          created.push(name);
        }
        write(file, next);
      }
    }
    if (failed.length) {
      vscode.window.showWarningMessage(vscode.l10n.t("Siren: couldn't add the connection to {0}. The file has comments or isn't valid JSON, so Siren didn't change it.", failed.join(", ")));
    } else {
      const ignorePath = path.join(root, ".gitignore");
      const missing = created.filter((name) => ignoring(read(ignorePath), name) !== read(ignorePath));
      const ignore = vscode.l10n.t("Add to .gitignore");
      const buttons = missing.length && fs.existsSync(path.join(root, ".git")) ? [ignore] : [];
      void vscode.window.showInformationMessage(vscode.l10n.t("Siren: connection added. Restart your assistant and accept \"siren\" when it asks. The connection files hold paths from this computer, so don't commit them."), ...buttons).then((choice) => {
        if (choice === ignore) {
          write(ignorePath, missing.reduce(ignoring, read(ignorePath)));
        }
      });
    }
  } else if (!files) {
    disconnect(root); // "Only the Instructions" also takes back an earlier yes
  }
  // Not awaited: the command is done once the files are written, whether or
  // not anyone clicks the button.
  const open = vscode.l10n.t("Open {0}", GUIDE_FILE);
  void vscode.window
    .showInformationMessage(
      vscode.l10n.t("Siren: {0} can now use Siren, following the instructions in SIREN.md. Every program run by Python {1} gets siren() without an import, so values from code the assistant runs show up in your editor too.", assistants.map((a) => a.who).join(", "), python.version),
      open,
    )
    .then((choice) => {
      if (choice === open) {
        void vscode.window.showTextDocument(vscode.Uri.file(guide));
      }
    });
}
