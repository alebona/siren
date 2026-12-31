import { execFile } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import * as vscode from "vscode";
import { disconnect } from "./aiSetup";
import { PTH_NAME, rememberPth } from "./installed";
import { projectPython } from "./projectPython";
import { resolvePython } from "./python";
import { Runtime } from "./runtime";

const STATE_KEY = "siren.enabledEnvironments";

// Finds where this interpreter loads .pth files from: the virtualenv's
// site-packages, or the user's site-packages for a global Python (writable
// without admin rights). Runs on Python 2.7 and 3.
const LOCATE = [
  "import json, site, sys",
  "venv = hasattr(sys, 'real_prefix') or getattr(sys, 'base_prefix', sys.prefix) != sys.prefix",
  "try:",
  "    from distutils.sysconfig import get_python_lib",
  "    purelib = get_python_lib()",
  "except Exception:",
  "    import sysconfig",
  "    purelib = sysconfig.get_paths()['purelib']",
  "user = getattr(site, 'ENABLE_USER_SITE', False) and not venv",
  "target = site.getusersitepackages() if user else purelib",
  "print(json.dumps({'dir': target, 'venv': bool(venv), 'version': sys.version.split()[0], 'exe': sys.executable}))",
].join("\n");

interface Location {
  dir: string;
  venv: boolean;
  version: string;
  exe: string;
}

function locate(python: string): Promise<Location> {
  return new Promise((resolve, reject) => {
    execFile(python, ["-c", LOCATE], { windowsHide: true }, (error, stdout, stderr) => {
      if (error) {
        reject(new Error((stderr || error.message).trim()));
        return;
      }
      try {
        resolve(JSON.parse(stdout.trim().split(/\r?\n/).pop() ?? ""));
      } catch {
        reject(new Error(`unexpected output from ${python}: ${stdout}`));
      }
    });
  });
}

/**
 * The .pth line. Python runs a .pth line that starts with "import" when it
 * starts up, so every process using this environment gets siren as a
 * builtin and reports values to the editor of the project it runs in:
 * terminals outside VS Code, servers, task runners, scripts run by other tools.
 */
function pthLine(runtimeDir: string, projectsFile: string): string {
  const code = [
    "import os, sys",
    `_siren_dir = ${JSON.stringify(runtimeDir)}`,
    // First on the path, so an old siren-debug left in site-packages can't
    // shadow the extension's runtime.
    "if os.path.isdir(_siren_dir) and _siren_dir not in sys.path:",
    "    sys.path.insert(0, _siren_dir)",
    `os.environ.setdefault('SIREN_VSCODE_PROJECTS', ${JSON.stringify(projectsFile)})`,
    "try:",
    "    import siren",
    "except Exception:",
    "    pass",
  ].join("\n");
  return `import sys; exec(${JSON.stringify(code)})\n`;
}

/** Install or remove the .pth that loads Siren in every process of a Python environment. */
export class EnvironmentInstaller implements vscode.Disposable {
  private readonly disposables: vscode.Disposable[] = [];

  constructor(
    private readonly context: vscode.ExtensionContext,
    private readonly runtime: Runtime,
  ) {
    this.disposables.push(
      vscode.commands.registerCommand("siren.enableEnvironment", () => this.enable()),
      vscode.commands.registerCommand("siren.disableEnvironment", () => this.disable()),
    );
    this.refreshInstalled();
  }

  private installed(): string[] {
    return this.context.globalState.get<string[]>(STATE_KEY, []);
  }

  /** Point every .pth this extension installed at the current runtime. */
  private refreshInstalled(): void {
    const still = this.installed().filter((file) => {
      if (!fs.existsSync(file)) {
        return false; // removed by hand, or the environment is gone
      }
      try {
        fs.writeFileSync(file, pthLine(this.runtime.stableRuntimeDir, this.runtime.projectsFile));
      } catch {
        // read-only now: leave it as it is
      }
      return true;
    });
    void this.save(still);
  }

  private async save(files: string[]): Promise<void> {
    rememberPth(this.context.extensionPath, files);
    await this.context.globalState.update(STATE_KEY, files);
  }

  /**
   * The Python an assistant runs in this project: its virtual environment,
   * even when the editor has a global Python selected.
   */
  async pythonFor(root: string): Promise<string> {
    const selected = await resolvePython(vscode.window.activeTextEditor?.document.uri);
    const own = projectPython(root);
    if (!own || vscode.workspace.getConfiguration("siren").get<string>("pythonPath")) {
      return selected;
    }
    return (await locate(selected).catch(() => undefined))?.venv ? selected : own;
  }

  /** Returns the Python it was enabled for, or undefined if it failed (the error is shown). */
  async enable(quiet = false, chosen?: string): Promise<{ version: string; exe: string } | undefined> {
    const python = chosen ?? (await resolvePython(vscode.window.activeTextEditor?.document.uri));
    try {
      const where = await locate(python);
      fs.mkdirSync(where.dir, { recursive: true });
      const file = path.join(where.dir, PTH_NAME);
      fs.writeFileSync(file, pthLine(this.runtime.stableRuntimeDir, this.runtime.projectsFile));
      await this.save([...new Set([...this.installed(), file])]);
      if (!quiet) {
        const scope = where.venv ? vscode.l10n.t("this virtual environment") : vscode.l10n.t("this Python (for your user)");
        vscode.window.showInformationMessage(
          vscode.l10n.t("Siren: enabled for {0}, Python {1} at {2}. Every program it runs now has siren() without an import (terminals outside VS Code, servers, scripts run by other tools), and its values show in this editor. Programs already running need a restart.", scope, where.version, where.exe),
        );
      }
      return { version: where.version, exe: where.exe };
    } catch (error) {
      vscode.window.showErrorMessage(
        vscode.l10n.t("Siren: couldn't enable it for {0}: {1}. Pick the project's interpreter with \"Python: Select Interpreter\" or set siren.pythonPath.", python, (error as Error).message),
      );
      return undefined;
    }
  }

  /** Whether this project's virtual environment was left without Siren. */
  async misses(root: string): Promise<boolean> {
    const python = projectPython(root);
    return python !== undefined && !fs.existsSync(path.join((await locate(python)).dir, PTH_NAME));
  }

  async disable(): Promise<void> {
    const python = await resolvePython(vscode.window.activeTextEditor?.document.uri);
    try {
      const where = await locate(python);
      const file = path.join(where.dir, PTH_NAME);
      const existed = fs.existsSync(file);
      fs.rmSync(file, { force: true });
      await this.save(this.installed().filter((f) => f !== file));
      // An assistant's connection runs on this Python, so it wouldn't start anymore.
      vscode.workspace.workspaceFolders?.forEach((f) => disconnect(f.uri.fsPath));
      vscode.window.showInformationMessage(
        existed
          ? vscode.l10n.t("Siren: disabled for Python {0} at {1}. It's still available in VS Code terminals and the debugger.", where.version, where.exe)
          : vscode.l10n.t("Siren: it wasn't enabled for Python {0} at {1}.", where.version, where.exe),
      );
    } catch (error) {
      vscode.window.showErrorMessage(vscode.l10n.t("Siren: couldn't disable it for {0}: {1}", python, (error as Error).message));
    }
  }

  dispose(): void {
    this.disposables.forEach((d) => d.dispose());
  }
}
