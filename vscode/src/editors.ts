import * as vscode from "vscode";

let lastPython: vscode.TextEditor | undefined;

/** Remember the last Python editor that had focus. */
export function trackPythonEditors(): vscode.Disposable {
  const note = (e: vscode.TextEditor | undefined) => {
    if (e?.document.languageId === "python") {
      lastPython = e;
    }
  };
  note(vscode.window.activeTextEditor);
  return vscode.window.onDidChangeActiveTextEditor(note);
}

/**
 * The Python editor a command should act on. Usually the active one; when
 * focus is in a panel that isn't a text editor (a chat, the terminal, a
 * webview), VS Code reports no active editor, so it falls back to the last
 * Python editor used, if it's still on screen, or the only one on screen.
 */
export function pythonEditor(): vscode.TextEditor | undefined {
  const active = vscode.window.activeTextEditor;
  if (active) {
    return active.document.languageId === "python" ? active : undefined;
  }
  const visible = vscode.window.visibleTextEditors.filter((e) => e.document.languageId === "python");
  const last = lastPython && visible.find((e) => e.document === lastPython?.document);
  if (last) {
    return last;
  }
  if (visible.length === 1) {
    return visible[0];
  }
  // A webview or chat can cover the code in the same column; the file is still open.
  return lastPython && !lastPython.document.isClosed ? lastPython : undefined;
}
