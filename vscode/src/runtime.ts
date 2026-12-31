import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";

import { rememberFolder, setProjects } from "./installed";

export const EVENTS_ENV = "SIREN_VSCODE_EVENTS";

/**
 * Owns the bundled Python runtime and makes it visible to Python processes
 * started from VS Code: integrated terminals (via the environment variable
 * collection) and Python debug sessions (via a debug configuration provider).
 */
export class Runtime implements vscode.Disposable {
  readonly runtimeDir: string;
  /**
   * A copy of the runtime at a path that doesn't change between extension
   * versions (the extension's own folder is renamed on every update), for
   * Python environments that load Siren through a .pth file.
   */
  readonly stableRuntimeDir: string;
  readonly eventsFile: string;
  /** Project folder -> its events file, for programs started outside VS Code. */
  readonly projectsFile: string;
  private readonly disposables: vscode.Disposable[] = [];

  constructor(private readonly context: vscode.ExtensionContext) {
    this.runtimeDir = context.asAbsolutePath("python");
    this.stableRuntimeDir = path.join(context.globalStorageUri.fsPath, "runtime");
    // Only re-copy when the version changes, so several VS Code windows
    // starting together don't delete it under a running program.
    const version = String(context.extension.packageJSON.version);
    const marker = path.join(this.stableRuntimeDir, ".version");
    let current = "";
    try {
      current = fs.readFileSync(marker, "utf8");
    } catch {
      // not copied yet
    }
    if (current !== version) {
      syncDir(this.runtimeDir, this.stableRuntimeDir);
      fs.writeFileSync(marker, version);
    }
    const storage = (context.storageUri ?? context.globalStorageUri).fsPath;
    fs.mkdirSync(storage, { recursive: true });
    this.eventsFile = path.join(storage, "events.jsonl");
    this.clearEvents();
    this.projectsFile = path.join(context.globalStorageUri.fsPath, "projects.json");
    const folders = () => (vscode.workspace.workspaceFolders ?? []).filter((f) => f.uri.scheme === "file").map((f) => f.uri.fsPath);
    setProjects(this.projectsFile, folders(), this.eventsFile);
    this.disposables.push(
      vscode.workspace.onDidChangeWorkspaceFolders(() => setProjects(this.projectsFile, folders(), this.eventsFile)),
    );
    rememberFolder(context.extensionPath, context.globalStorageUri.fsPath);

    context.environmentVariableCollection.clear(); // what an earlier version left
    this.applyTerminalEnv();
    this.disposables.push(
      vscode.workspace.onDidChangeConfiguration((e) => {
        if (e.affectsConfiguration("siren.injectRuntime")) {
          this.applyTerminalEnv();
        }
      }),
    );

    const provider: vscode.DebugConfigurationProvider = {
      resolveDebugConfiguration: (_folder, config) => {
        if (enabled()) {
          config.env = { ...(config.env ?? {}), ...this.env(config.env?.PYTHONPATH) };
        }
        return config;
      },
    };
    for (const type of ["debugpy", "python"]) {
      this.disposables.push(vscode.debug.registerDebugConfigurationProvider(type, provider));
    }
  }

  /** Forget the captured values. The file belongs to this user alone. */
  clearEvents(): void {
    fs.writeFileSync(this.eventsFile, "", { mode: 0o600 });
    fs.chmodSync(this.eventsFile, 0o600);
  }

  /** Environment that makes the runtime importable, merged with an existing PYTHONPATH. */
  env(existingPythonPath = process.env.PYTHONPATH): Record<string, string> {
    return {
      PYTHONPATH: [this.runtimeDir, existingPythonPath].filter(Boolean).join(path.delimiter),
      [EVENTS_ENV]: this.eventsFile,
      PYTHONIOENCODING: "utf-8",
    };
  }

  private applyTerminalEnv(): void {
    const collection = this.context.environmentVariableCollection;
    // Only these two: Siren Pro keeps its own variables in the same collection.
    collection.delete("PYTHONPATH");
    collection.delete(EVENTS_ENV);
    if (!enabled()) {
      return;
    }
    collection.description = "Makes `siren` available to Python programs run in this terminal.";
    // A trailing separator would add the current directory to sys.path, so
    // only prepend when there is something to prepend to.
    if (process.env.PYTHONPATH) {
      collection.prepend("PYTHONPATH", this.runtimeDir + path.delimiter);
    } else {
      collection.replace("PYTHONPATH", this.runtimeDir);
    }
    collection.replace(EVENTS_ENV, this.eventsFile);
  }

  dispose(): void {
    try {
      this.clearEvents(); // nothing stays behind when the editor closes
    } catch {
      // the folder is gone
    }
    this.disposables.forEach((d) => d.dispose());
  }
}

/** Replace `dest` with a copy of `src` (Python files only), so it always matches this extension version. */
function syncDir(src: string, dest: string): void {
  fs.rmSync(dest, { recursive: true, force: true });
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const from = path.join(src, entry.name);
    const to = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      if (entry.name !== "__pycache__") {
        syncDir(from, to);
      }
    } else if (entry.name.endsWith(".py")) {
      fs.copyFileSync(from, to);
    }
  }
}

function enabled(): boolean {
  return vscode.workspace.getConfiguration("siren").get<boolean>("injectRuntime", true);
}
