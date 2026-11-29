import * as assert from "node:assert/strict";
import { test } from "node:test";

// aiSetup imports vscode; test the pure part through a tiny shim.
// eslint-disable-next-line @typescript-eslint/no-var-requires
const Module = require("node:module");
const realLoad = Module._load;
Module._load = function (request: string, ...rest: unknown[]) {
  return request === "vscode" ? {} : realLoad.call(this, request, ...rest);
};
// eslint-disable-next-line @typescript-eslint/no-var-requires
const { withInstructions, INSTRUCTIONS } = require("../aiSetup");
Module._load = realLoad;

test("adds the section to an empty file", () => {
  assert.equal(withInstructions(""), INSTRUCTIONS + "\n");
});

test("appends after existing content with one blank line", () => {
  assert.equal(withInstructions("# Project\n"), "# Project\n\n" + INSTRUCTIONS + "\n");
  assert.equal(withInstructions("# Project"), "# Project\n\n" + INSTRUCTIONS + "\n");
});

test("replaces its own section instead of adding a second one", () => {
  const once = withInstructions("# Project\n\nMy rules.\n");
  const old = once.replace("Debugging with Siren", "Old Siren text");
  const twice = withInstructions(old);
  assert.equal(twice, once);
  assert.equal(twice.split("siren:start").length - 1, 1);
});

test("the instructions tell the agent how to read values and clean up", () => {
  assert.match(INSTRUCTIONS, /python -m siren\.values/);
  assert.match(INSTRUCTIONS, /python -m siren\.clean/);
});
