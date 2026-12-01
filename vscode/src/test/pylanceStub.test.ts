import * as assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";
import { test } from "node:test";

// pylanceStub imports vscode; the pure part doesn't need it.
// eslint-disable-next-line @typescript-eslint/no-var-requires
const Module = require("node:module");
const realLoad = Module._load;
Module._load = function (request: string, ...rest: unknown[]) {
  return request === "vscode" ? {} : realLoad.call(this, request, ...rest);
};
// eslint-disable-next-line @typescript-eslint/no-var-requires
const { withSirenBuiltin, STUB } = require("../pylanceStub");
Module._load = realLoad;

test("withSirenBuiltin creates the stub, appends to an existing one, and only once", () => {
  assert.equal(withSirenBuiltin(""), STUB);
  const existing = "def my_helper() -> None: ...\n";
  const added = withSirenBuiltin(existing);
  assert.equal(added, existing + "\n" + STUB);
  assert.equal(withSirenBuiltin(added), added);
});

test("withSirenBuiltin leaves a file that already declares siren alone", () => {
  assert.equal(withSirenBuiltin("siren: object\n"), "siren: object\n");
  assert.equal(withSirenBuiltin("def siren(x): ...\n"), "def siren(x): ...\n");
});

test("the demo folder's stub is the one the extension writes", () => {
  const demo = path.join(__dirname, "..", "..", "..", "demo", "__builtins__.pyi");
  assert.equal(fs.readFileSync(demo, "utf8").replace(/\r\n/g, "\n"), STUB);
});
