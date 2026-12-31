import * as assert from "node:assert/strict";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { test } from "node:test";
import type { ExtensionContext } from "vscode";
import { startPro } from "../pro";

/** Starts a package whose pro/ folder has this code; returns what was logged. */
async function start(code?: string): Promise<{ context: ExtensionContext & { started?: boolean }; lines: string[] }> {
  const extensionPath = fs.mkdtempSync(path.join(os.tmpdir(), "siren-pro-"));
  const context = { extensionPath } as ExtensionContext;
  const lines: string[] = [];
  try {
    if (code !== undefined) {
      fs.mkdirSync(path.join(extensionPath, "pro", "out"), { recursive: true });
      fs.writeFileSync(path.join(extensionPath, "pro", "out", "extension.js"), code);
    }
    await startPro(context, (line) => lines.push(line));
  } finally {
    fs.rmSync(extensionPath, { recursive: true, force: true });
  }
  return { context, lines };
}

test("a package without Pro starts nothing and says nothing", async () => {
  assert.deepEqual((await start()).lines, []);
});

test("a package with Pro starts it with the extension's context", async () => {
  const { context, lines } = await start("exports.activate = (context) => { context.started = true; };");
  assert.equal(context.started, true);
  assert.deepEqual(lines, []);
});

test("a defect in Pro is logged and goes no further", async () => {
  const defects = [
    "this is not JavaScript",
    "throw new Error('on load');",
    "exports.activate = () => { throw new Error('on start'); };",
    "exports.activate = async () => { throw new Error('later'); };",
    "exports.activate = () => { throw null; };",
    "",
  ];
  for (const code of defects) {
    const { lines } = await start(code);
    assert.equal(lines.length, 1, code);
    assert.match(lines[0], /^Siren Pro couldn't start: /);
  }
});
