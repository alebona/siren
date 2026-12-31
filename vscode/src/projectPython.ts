import * as fs from "node:fs";
import * as path from "node:path";

/** The interpreter of the virtual environment in the project's folder, if it has one. */
export function projectPython(root: string): string | undefined {
  return [".venv", "venv"]
    .flatMap((name) => [path.join(root, name, "bin", "python"), path.join(root, name, "Scripts", "python.exe")])
    .find((file) => fs.existsSync(file));
}
