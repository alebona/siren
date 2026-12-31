import * as fs from "node:fs";
import * as path from "node:path";
import type { ExtensionContext } from "vscode";

// No vscode API at run time here, so that plain Node can test it.

/**
 * Start Siren Pro when this package has it, in the pro/ folder. It isn't in
 * this repository, and nothing it does wrong may stop the rest of Siren.
 */
export async function startPro(context: ExtensionContext, log: (line: string) => void): Promise<void> {
  const entry = path.join(context.extensionPath, "pro", "out", "extension.js");
  if (!fs.existsSync(entry)) {
    return;
  }
  try {
    await require(entry).activate(context);
  } catch (error) {
    log(`Siren Pro couldn't start: ${(error as Error)?.stack ?? error}`);
  }
}
