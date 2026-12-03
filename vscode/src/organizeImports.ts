import * as path from "node:path";
import * as vscode from "vscode";
import { pythonEditor } from "./editors";
import { callBridge } from "./python";
import { Runtime } from "./runtime";

interface Organized {
  text: string;
  changed: boolean;
  reason: string | null;
}

/** Code action kind, for "editor.codeActionsOnSave": { "source.organizeImports.siren": "explicit" }. */
export const ORGANIZE_KIND = vscode.CodeActionKind.SourceOrganizeImports.append("siren");

/**
 * Sort and group a Python file's imports the PEP 8 way (see siren/imports.py),
 * with the project's own interpreter, so Python 2.7 code works too.
 */
/** Group headings in every language Siren speaks, so switching language replaces them. */
const ALL_HEADINGS = [
  "Standard library", "Third party", "This project", "Relative imports",
  "Biblioteca padrão", "Terceiros", "Projeto", "Imports relativos",
  "Biblioteca estándar", "Terceros", "Proyecto",
];

/** The headings for `siren.imports.sectionComments`, in the display language. */
function sectionHeadings(): Record<string, string> {
  return {
    stdlib: vscode.l10n.t("Standard library"),
    third_party: vscode.l10n.t("Third party"),
    first_party: vscode.l10n.t("This project"),
    relative: vscode.l10n.t("Relative imports"),
  };
}

export class ImportOrganizer implements vscode.CodeActionProvider, vscode.Disposable {
  private readonly disposables: vscode.Disposable[] = [];

  constructor(private readonly runtime: Runtime) {
    this.disposables.push(
      vscode.commands.registerCommand("siren.organizeImports", () => this.organizeActive()),
      vscode.languages.registerCodeActionsProvider({ language: "python", scheme: "file" }, this, {
        providedCodeActionKinds: [ORGANIZE_KIND],
      }),
      vscode.workspace.onWillSaveTextDocument((e) => {
        const on = vscode.workspace.getConfiguration("siren", e.document.uri).get<boolean>("imports.organizeOnSave", false);
        if (on && e.document.languageId === "python" && e.reason === vscode.TextDocumentSaveReason.Manual) {
          e.waitUntil(this.edits(e.document).catch(() => []));
        }
      }),
    );
  }

  /** The whole-document replacement, or nothing when already organized or left alone. */
  async edits(doc: vscode.TextDocument): Promise<vscode.TextEdit[]> {
    const result = await this.organize(doc);
    if (!result.changed) {
      return [];
    }
    const all = new vscode.Range(doc.positionAt(0), doc.positionAt(doc.getText().length));
    return [vscode.TextEdit.replace(all, result.text)];
  }

  private organize(doc: vscode.TextDocument): Promise<Organized> {
    const config = vscode.workspace.getConfiguration("siren", doc.uri);
    const lineLength = config.get<number>("imports.lineLength", 79);
    const headings = config.get<boolean>("imports.sectionComments", false) ? sectionHeadings() : undefined;
    return callBridge<Organized>(
      this.runtime,
      "organize_imports",
      {
        text: doc.getText(),
        path: doc.uri.scheme === "file" ? doc.uri.fsPath : null,
        workspace: vscode.workspace.getWorkspaceFolder(doc.uri)?.uri.fsPath ?? null,
        line_length: lineLength,
        headings,
        strip_headings: headings ? ALL_HEADINGS : [],
      },
      doc.uri,
    );
  }

  private async organizeActive(): Promise<void> {
    const editor = pythonEditor();
    if (!editor) {
      vscode.window.showInformationMessage(vscode.l10n.t("Siren: open a Python file to organize its imports."));
      return;
    }
    try {
      const doc = editor.document;
      const result = await this.organize(doc);
      if (result.reason) {
        vscode.window.showWarningMessage(vscode.l10n.t("Siren: imports left as they are: {0}.", result.reason));
      } else if (!result.changed) {
        // A message, not just the status bar: "nothing happened" must not look like a failure.
        vscode.window.showInformationMessage(
          vscode.l10n.t("Siren: the imports in {0} are already in PEP 8 order.", path.basename(doc.uri.fsPath)),
        );
      } else {
        const all = new vscode.Range(doc.positionAt(0), doc.positionAt(doc.getText().length));
        await editor.edit((b) => b.replace(all, result.text));
        vscode.window.setStatusBarMessage(vscode.l10n.t("Siren: imports organized"), 3000);
      }
    } catch (error) {
      vscode.window.showErrorMessage(vscode.l10n.t("Siren: couldn't organize imports: {0}", (error as Error).message));
    }
  }

  async provideCodeActions(
    doc: vscode.TextDocument,
    _range: vscode.Range,
    context: vscode.CodeActionContext,
  ): Promise<vscode.CodeAction[]> {
    // Only when asked for this kind (Source Action menu, or on save), so a
    // Python run never happens on every cursor move.
    if (!context.only || !ORGANIZE_KIND.intersects(context.only)) {
      return [];
    }
    const edits = await this.edits(doc).catch(() => []);
    if (!edits.length) {
      return [];
    }
    const action = new vscode.CodeAction("Organize imports (Siren)", ORGANIZE_KIND);
    action.edit = new vscode.WorkspaceEdit();
    action.edit.set(doc.uri, edits);
    return [action];
  }

  dispose(): void {
    this.disposables.forEach((d) => d.dispose());
  }
}
