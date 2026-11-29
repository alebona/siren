import * as os from "node:os";
import * as path from "node:path";
import * as vscode from "vscode";
import { callBridge } from "./python";
import { Runtime } from "./runtime";
import { SnippetData, SnippetForm, SnippetFormHandlers } from "./snippetForm";
import { toSnippetSyntax } from "./snippetText";

interface Snippet {
  name: string;
  tags: string[];
  content: string;
  path: string;
  updated_at?: string;
}

export const SNIPPETS_DIR = path.join(os.homedir(), ".siren", "snippets");

/** Sidebar tree of saved snippets: click inserts at the cursor. */
export class SnippetsView implements vscode.TreeDataProvider<Snippet>, vscode.Disposable {
  private readonly changed = new vscode.EventEmitter<void>();
  readonly onDidChangeTreeData = this.changed.event;
  private filter = "";
  private readonly disposables: vscode.Disposable[] = [];
  private readonly view: vscode.TreeView<Snippet>;
  /** The last code editor that had focus: where Insert goes when the sidebar has it. */
  private lastEditor: vscode.TextEditor | undefined = vscode.window.activeTextEditor;

  constructor(private readonly runtime: Runtime) {
    this.view = vscode.window.createTreeView("siren.snippets", { treeDataProvider: this });
    this.disposables.push(
      this.view,
      this.changed,
      vscode.window.onDidChangeActiveTextEditor((editor) => {
        if (editor && editor.document.uri.scheme !== "output") {
          this.lastEditor = editor;
        }
      }),
      // Edited in the editor (snippets are plain files): refresh the tree.
      vscode.workspace.onDidSaveTextDocument((doc) => {
        if (isInside(doc.uri.fsPath, SNIPPETS_DIR)) {
          this.refresh();
        }
      }),
      vscode.commands.registerCommand("siren.snippets.refresh", () => this.refresh()),
      vscode.commands.registerCommand("siren.snippets.search", () => this.search()),
      vscode.commands.registerCommand("siren.snippets.add", () => this.add()),
      vscode.commands.registerCommand("siren.snippets.insert", (s: Snippet) => this.insert(s)),
      vscode.commands.registerCommand("siren.snippets.copy", (s: Snippet) => this.copy(s)),
      vscode.commands.registerCommand("siren.snippets.edit", (s: Snippet) => SnippetForm.show(this.formHandlers(), s)),
      vscode.commands.registerCommand("siren.snippets.delete", (s: Snippet) => this.remove(s)),
      vscode.commands.registerCommand("siren.snippets.export", () => this.exportAll()),
      vscode.commands.registerCommand("siren.snippets.import", () => this.importAll()),
    );
  }

  refresh(): void {
    this.changed.fire();
  }

  async getChildren(): Promise<Snippet[]> {
    try {
      const all = await callBridge<Snippet[]>(this.runtime, "snippets_list");
      const term = this.filter.toLowerCase();
      this.view.message = this.filter ? vscode.l10n.t("Filtered by \"{0}\"", this.filter) : undefined;
      return term
        ? all.filter(
            (s) =>
              s.name.toLowerCase().includes(term) ||
              s.tags.some((t) => t.toLowerCase().includes(term)) ||
              s.content.toLowerCase().includes(term),
          )
        : all;
    } catch (error) {
      this.view.message = vscode.l10n.t("Couldn't load snippets: {0}", (error as Error).message);
      return [];
    }
  }

  getTreeItem(s: Snippet): vscode.TreeItem {
    const item = new vscode.TreeItem(s.name);
    item.description = s.tags.map((t) => `#${t}`).join(" ");
    item.iconPath = new vscode.ThemeIcon("symbol-snippet");
    item.contextValue = "sirenSnippet";
    const tooltip = new vscode.MarkdownString();
    tooltip.appendCodeblock(s.content.split(/\r?\n/).slice(0, 20).join("\n"));
    tooltip.appendMarkdown("\n" + vscode.l10n.t("Click to insert at the cursor."));
    item.tooltip = tooltip;
    item.command = { command: "siren.snippets.insert", title: vscode.l10n.t("Insert"), arguments: [s] };
    return item;
  }

  private async search(): Promise<void> {
    const term = await vscode.window.showInputBox({
      title: vscode.l10n.t("Filter snippets"),
      prompt: vscode.l10n.t("Matches name, tag or content. Leave empty to show all."),
      value: this.filter,
    });
    if (term !== undefined) {
      this.filter = term.trim();
      this.refresh();
    }
  }

  /**
   * The code editor to insert into. A click in the sidebar can leave no
   * active text editor (the last focused tab was the snippet form or another
   * non-code tab), so fall back to the last code editor used, then any
   * visible one.
   */
  private targetEditor(): vscode.TextEditor | undefined {
    const visible = vscode.window.visibleTextEditors.filter((e) => e.document.uri.scheme !== "output");
    const last = this.lastEditor && !this.lastEditor.document.isClosed ? this.lastEditor : undefined;
    return vscode.window.activeTextEditor ?? (last && visible.find((e) => e.document === last.document)) ?? last ?? visible[0];
  }

  private async insert(s: Snippet): Promise<void> {
    const target = this.targetEditor();
    if (!target) {
      await vscode.env.clipboard.writeText(s.content);
      vscode.window.showInformationMessage(vscode.l10n.t("Siren: open a file to insert \"{0}\" into; it was copied to the clipboard meanwhile.", s.name));
      return;
    }
    // Bring it back to the front with its cursor where it was, then insert there.
    const editor = await vscode.window.showTextDocument(target.document, {
      viewColumn: target.viewColumn,
      selection: target.selection,
      preserveFocus: false,
    });
    await editor.insertSnippet(new vscode.SnippetString(toSnippetSyntax(s.content)), editor.selections);
  }

  private async copy(s: Snippet): Promise<void> {
    await vscode.env.clipboard.writeText(s.content);
    vscode.window.setStatusBarMessage(vscode.l10n.t("Siren: copied \"{0}\"", s.name), 3000);
  }

  /** New snippet in the form, pre-filled with the editor's selection if any. */
  /** New snippet in the form, pre-filled with the selection, or else the cursor's line. */
  private add(): void {
    const editor = this.targetEditor();
    let code = "";
    if (editor && !editor.selection.isEmpty) {
      code = editor.document.getText(editor.selection);
    } else if (editor) {
      code = editor.document.lineAt(editor.selection.active.line).text.trim();
    }
    SnippetForm.show(this.formHandlers(), undefined, code);
  }

  private formHandlers(): SnippetFormHandlers {
    return {
      save: (data, original) => this.saveFromForm(data, original),
      remove: async (name) => {
        const del = vscode.l10n.t("Delete");
        const choice = await vscode.window.showWarningMessage(vscode.l10n.t("Delete snippet \"{0}\"?", name), { modal: true }, del);
        if (choice !== del) {
          return false;
        }
        return (await this.run("snippets_remove", { name })) !== undefined;
      },
    };
  }

  /** Returns a message for the form when the save can't go ahead, undefined when saved. */
  private async saveFromForm(data: SnippetData, original: string | undefined): Promise<string | undefined> {
    const exists = /already exists/;
    try {
      if (original === undefined) {
        try {
          await callBridge(this.runtime, "snippets_save", { ...data });
        } catch (error) {
          if (!exists.test((error as Error).message)) {
            throw error;
          }
          const replace = vscode.l10n.t("Replace");
          const choice = await vscode.window.showWarningMessage(
            vscode.l10n.t("A snippet named \"{0}\" already exists. Replace it?", data.name),
            { modal: true },
            replace,
          );
          if (choice !== replace) {
            return vscode.l10n.t("A snippet named \"{0}\" already exists. Pick another name.", data.name);
          }
          await callBridge(this.runtime, "snippets_save", { ...data, force: true });
        }
      } else {
        if (data.name !== original) {
          try {
            await callBridge(this.runtime, "snippets_rename", { old: original, new: data.name });
          } catch (error) {
            if (exists.test((error as Error).message)) {
              return vscode.l10n.t("A snippet named \"{0}\" already exists. Pick another name.", data.name);
            }
            throw error;
          }
        }
        await callBridge(this.runtime, "snippets_save", { ...data, force: true });
      }
    } catch (error) {
      return (error as Error).message;
    } finally {
      this.refresh();
    }
    return undefined;
  }

  private async remove(s: Snippet): Promise<void> {
    const del = vscode.l10n.t("Delete");
    const choice = await vscode.window.showWarningMessage(vscode.l10n.t("Delete snippet \"{0}\"?", s.name), { modal: true }, del);
    if (choice === del) {
      await this.run("snippets_remove", { name: s.name });
    }
  }

  private async exportAll(): Promise<void> {
    const target = await vscode.window.showSaveDialog({
      defaultUri: vscode.Uri.file(path.join(os.homedir(), "siren-snippets.json")),
      filters: { JSON: ["json"] },
    });
    if (target) {
      const count = await this.run<number>("snippets_export", { path: target.fsPath });
      if (count !== undefined) {
        vscode.window.showInformationMessage(vscode.l10n.t("Siren: exported {0} snippet(s).", count));
      }
    }
  }

  private async importAll(): Promise<void> {
    const [source] = (await vscode.window.showOpenDialog({ filters: { JSON: ["json"] }, canSelectMany: false })) ?? [];
    if (!source) {
      return;
    }
    const result = await this.run<{ imported: number; skipped: string[] }>("snippets_import", { path: source.fsPath });
    if (result) {
      const skipped = result.skipped.length
        ? " " + vscode.l10n.t("Skipped {0} that already exist: {1}.", result.skipped.length, result.skipped.join(", "))
        : "";
      vscode.window.showInformationMessage(vscode.l10n.t("Siren: imported {0} snippet(s).", result.imported) + skipped);
    }
  }

  private async run<T>(op: string, args: Record<string, unknown>): Promise<T | undefined> {
    try {
      const result = await callBridge<T>(this.runtime, op, args);
      this.refresh();
      return result;
    } catch (error) {
      vscode.window.showErrorMessage(`Siren: ${(error as Error).message}`);
      return undefined;
    }
  }

  dispose(): void {
    this.disposables.forEach((d) => d.dispose());
  }
}

export function isInside(file: string, dir: string): boolean {
  const rel = path.relative(dir, file);
  return !!rel && !rel.startsWith("..") && !path.isAbsolute(rel);
}
