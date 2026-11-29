import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import { EnvironmentInstaller } from "./environment";

/** Instruction files AI coding assistants read, and who reads each. */
export const INSTRUCTION_FILES: { file: string; who: string }[] = [
  { file: "CLAUDE.md", who: "Claude Code" },
  { file: "AGENTS.md", who: "Codex, Copilot agent, Jules and other agents" },
  { file: ".cursorrules", who: "Cursor" },
  { file: ".github/copilot-instructions.md", who: "GitHub Copilot" },
];

const START = "<!-- siren:start -->";
const END = "<!-- siren:end -->";

/** What the assistant is told. Kept short: it's read on every task. */
export const INSTRUCTIONS = `${START}
## Debugging with Siren

This project has Siren (a VS Code extension). Use it to check what code actually does instead of guessing or adding print():

- \`siren(x)\` prints \`x\` with its file and line and returns \`x\` unchanged, so it also works inside expressions (\`total = siren(compute())\`). No import is needed. Also: \`siren(x, label="before save")\`, \`@siren.trace\` on a function (logs arguments, return value and time), \`siren.diff(before, after)\`.
- After running the code, read what was captured with \`python -m siren.values\` (\`--json\` for structured output, \`--file path.py\` to filter, \`--clear\` before a run to start fresh).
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

/**
 * Set a project up so AI assistants use Siren: make siren() available to
 * every program the project's Python runs (assistants run code outside VS
 * Code terminals), and tell them how in the instruction files they read.
 */
export async function setUpForAiAssistants(installer: EnvironmentInstaller, files?: string[]): Promise<void> {
  const folder =
    (vscode.window.activeTextEditor && vscode.workspace.getWorkspaceFolder(vscode.window.activeTextEditor.document.uri)) ||
    vscode.workspace.workspaceFolders?.[0];
  if (!folder) {
    vscode.window.showInformationMessage(vscode.l10n.t("Siren: open your project folder first."));
    return;
  }
  const root = folder.uri.fsPath;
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
  }

  const python = await installer.enable(true);
  if (!python) {
    return; // the reason was shown
  }
  for (const name of chosen) {
    const file = path.join(root, name);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const current = fs.existsSync(file) ? fs.readFileSync(file, "utf8") : "";
    fs.writeFileSync(file, withInstructions(current));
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
