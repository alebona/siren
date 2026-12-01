import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import { pythonEditor } from "./editors";

/**
 * Pylance (and Pyright) underline siren() without an import: "siren" is not
 * defined. Siren's runtime adds it as a builtin when the program runs, which
 * a type checker can't see. A __builtins__.pyi at the project root is
 * Pyright's documented way to declare extra builtins.
 */
export const STUB_FILE = "__builtins__.pyi";
const MARKER = "# Added by Siren";

export const STUB = `${MARKER}: tells Pylance and Pyright that siren() is a builtin
# (Siren's runtime makes it one at run time), so calls without an import
# aren't flagged as undefined.
from typing import Any, TypeVar

_SirenT = TypeVar("_SirenT")

class _Siren:
    def __call__(self, value: _SirenT = ..., *args: Any, **kwargs: Any) -> _SirenT: ...
    def __getattr__(self, name: str) -> Any: ...

siren: _Siren
`;

const UNDEFINED = /"siren" is not defined/;
const DONT_ASK_KEY = "siren.pylanceStub.dontAsk";

/** `text` (an existing __builtins__.pyi, or "") with the Siren declaration added once. */
export function withSirenBuiltin(text: string): string {
  if (text.includes(MARKER) || /^siren\s*[:=]|^def\s+siren\b/m.test(text)) {
    return text;
  }
  const sep = text === "" ? "" : text.endsWith("\n\n") ? "" : text.endsWith("\n") ? "\n" : "\n\n";
  return text + sep + STUB;
}

export class PylanceStub implements vscode.Disposable, vscode.CodeActionProvider {
  private readonly disposables: vscode.Disposable[] = [];
  private askedThisSession = false;

  constructor(private readonly context: vscode.ExtensionContext) {
    this.disposables.push(
      vscode.commands.registerCommand("siren.declareBuiltin", (uri?: vscode.Uri) => this.declare(uri)),
      vscode.languages.registerCodeActionsProvider({ language: "python" }, this, {
        providedCodeActionKinds: [vscode.CodeActionKind.QuickFix],
      }),
      vscode.languages.onDidChangeDiagnostics((e) => this.offer(e.uris)),
    );
  }

  provideCodeActions(
    document: vscode.TextDocument,
    _range: vscode.Range,
    context: vscode.CodeActionContext,
  ): vscode.CodeAction[] {
    const diagnostics = context.diagnostics.filter((d) => UNDEFINED.test(d.message));
    if (!diagnostics.length) {
      return [];
    }
    const action = new vscode.CodeAction(
      vscode.l10n.t("Siren: declare siren() for Pylance (adds {0})", STUB_FILE),
      vscode.CodeActionKind.QuickFix,
    );
    action.diagnostics = diagnostics;
    action.isPreferred = true;
    action.command = { command: "siren.declareBuiltin", title: action.title, arguments: [document.uri] };
    return [action];
  }

  /** Once per session (unless turned off), offer the fix when Pylance flags siren. */
  private offer(uris: readonly vscode.Uri[]): void {
    if (this.askedThisSession || this.context.workspaceState.get<boolean>(DONT_ASK_KEY)) {
      return;
    }
    const flagged = uris.find((uri) => vscode.languages.getDiagnostics(uri).some((d) => UNDEFINED.test(d.message)));
    const folder = flagged && vscode.workspace.getWorkspaceFolder(flagged);
    if (!flagged || !folder || fs.existsSync(path.join(folder.uri.fsPath, STUB_FILE))) {
      return;
    }
    this.askedThisSession = true;
    const add = vscode.l10n.t("Add {0}", STUB_FILE);
    const never = vscode.l10n.t("Don't ask again");
    void vscode.window
      .showInformationMessage(
        vscode.l10n.t(
          "Siren: Pylance underlines siren() because it can't see that Siren adds it when the code runs. Add a {0} to {1} so it knows?",
          STUB_FILE,
          folder.name,
        ),
        add,
        never,
      )
      .then((choice) => {
        if (choice === add) {
          void this.declare(flagged);
        } else if (choice === never) {
          void this.context.workspaceState.update(DONT_ASK_KEY, true);
        }
      });
  }

  async declare(uri?: vscode.Uri): Promise<void> {
    const target = uri ?? pythonEditor()?.document.uri;
    const folder = (target && vscode.workspace.getWorkspaceFolder(target)) ?? vscode.workspace.workspaceFolders?.[0];
    if (!folder) {
      vscode.window.showInformationMessage(vscode.l10n.t("Siren: open your project folder first."));
      return;
    }
    const file = path.join(folder.uri.fsPath, STUB_FILE);
    const current = fs.existsSync(file) ? fs.readFileSync(file, "utf8") : "";
    const updated = withSirenBuiltin(current);
    if (updated !== current) {
      fs.writeFileSync(file, updated);
    }
    vscode.window.showInformationMessage(
      vscode.l10n.t(
        "Siren: {0} declares siren() in {1}; Pylance stops underlining it in a moment. Commit the file or add it to .gitignore, as you prefer.",
        STUB_FILE,
        folder.name,
      ),
    );
  }

  dispose(): void {
    this.disposables.forEach((d) => d.dispose());
  }
}
