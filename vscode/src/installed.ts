import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";

// No vscode API here: uninstall.ts runs outside the editor.

/** What Siren leaves outside its own folder, so that uninstalling can take it back. */
export interface Installed {
  /** Folder of the editor's extensions: each editor cleans only what is its own. */
  extensions: string;
  storage: string;
  pth: string[];
}

export const INSTALLED_FILE = path.join(os.homedir(), ".siren", "installed.json");
export const PTH_NAME = "siren-vscode.pth";

export function readInstalled(file = INSTALLED_FILE): Installed[] {
  try {
    const entries = JSON.parse(fs.readFileSync(file, "utf8"));
    return Array.isArray(entries) ? entries : [];
  } catch {
    return [];
  }
}

function writeJson(file: string, value: unknown): void {
  fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
  const temporary = `${file}.${process.pid}`;
  fs.writeFileSync(temporary, JSON.stringify(value, null, 2), { mode: 0o600 });
  fs.renameSync(temporary, file); // whole or not at all: other windows read it
}

function update(extensionPath: string, change: (entry: Installed) => void, file: string): void {
  try {
    const extensions = path.dirname(extensionPath);
    const entries = readInstalled(file);
    let entry = entries.find((e) => e.extensions === extensions);
    if (!entry) {
      entry = { extensions, storage: "", pth: [] };
      entries.push(entry);
    }
    const before = JSON.stringify(entry);
    change(entry);
    if (JSON.stringify(entry) !== before) {
      writeJson(file, entries);
    }
  } catch {
    // a home folder that can't be written: only the clean-up is lost
  }
}

export function rememberFolder(extensionPath: string, storage: string, file = INSTALLED_FILE): void {
  update(extensionPath, (entry) => (entry.storage = storage), file);
}

export function rememberPth(extensionPath: string, pth: string[], file = INSTALLED_FILE): void {
  update(extensionPath, (entry) => (entry.pth = pth), file);
}

/** Undo what `extensionPath` installed: the .pth files and the captured values. */
export function removeInstalled(extensionPath: string, file = INSTALLED_FILE): void {
  const extensions = path.dirname(extensionPath);
  const entries = readInstalled(file);
  for (const entry of entries.filter((e) => e.extensions === extensions)) {
    for (const pth of entry.pth.filter((p) => path.basename(p) === PTH_NAME)) {
      fs.rmSync(pth, { force: true });
    }
    if (path.basename(entry.storage) !== "alebona.siren") {
      continue; // not what Siren wrote there
    }
    for (const events of Object.values(readProjects(path.join(entry.storage, "projects.json")))) {
      if (path.basename(events) === "events.jsonl") {
        fs.rmSync(events, { force: true });
        if (path.basename(path.dirname(events)) === "alebona.siren") {
          fs.rmSync(path.dirname(events), { recursive: true, force: true }); // Siren's own folder in that project
        }
      }
    }
    fs.rmSync(entry.storage, { recursive: true, force: true });
  }
  const others = entries.filter((e) => e.extensions !== extensions);
  if (others.length) {
    writeJson(file, others);
  } else {
    fs.rmSync(file, { force: true });
  }
}

function readProjects(file: string): Record<string, string> {
  try {
    return JSON.parse(fs.readFileSync(file, "utf8"));
  } catch {
    return {};
  }
}

/** Record that the values of programs run in `folders` go to `events`. */
export function setProjects(file: string, folders: string[], events: string): void {
  const projects = Object.entries(readProjects(file)).filter(([, e]) => e !== events && fs.existsSync(e));
  try {
    writeJson(file, Object.fromEntries([...projects, ...folders.map((f) => [f, events])]));
  } catch {
    // another window is writing it: this window's terminals work anyway
  }
}
