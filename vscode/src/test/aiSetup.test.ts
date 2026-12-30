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
const { withInstructions, withoutInstructions, withServer, ignoring, POINTER } = require("../aiSetup");
Module._load = realLoad;

test("adds the section to an empty file", () => {
  assert.equal(withInstructions(""), POINTER + "\n");
});

test("appends after existing content with one blank line", () => {
  assert.equal(withInstructions("# Project\n"), "# Project\n\n" + POINTER + "\n");
  assert.equal(withInstructions("# Project"), "# Project\n\n" + POINTER + "\n");
});

test("replaces its own section instead of adding a second one", () => {
  const once = withInstructions("# Project\n\nMy rules.\n");
  const old = once.replace("Debugging with Siren", "Old Siren text");
  const twice = withInstructions(old);
  assert.equal(twice, once);
  assert.equal(twice.split("siren:start").length - 1, 1);
});

test("the instructions tell the agent how to read values and clean up", () => {
  assert.match(POINTER, /python -m siren\.values/);
  assert.match(POINTER, /SIREN\.md/);
});

test("turning off gives the instruction file back as it was", () => {
  assert.equal(withoutInstructions(withInstructions("# Project\n")), "# Project\n");
  assert.equal(withoutInstructions(withInstructions("")), "");
  assert.equal(withoutInstructions(withInstructions("# A\n") + "\n# B\n"), "# A\n\n# B\n");
  assert.equal(withoutInstructions("no section \n\n"), "no section \n\n");
});

test("the connection is added and removed without touching other servers", () => {
  const server = { command: "/venv/bin/python", args: ["-m", "siren.mcp"] };
  const mine = '{"mcpServers":{"other":{"command":"x"}},"more":1}';
  const added = withServer(mine, ".mcp.json", server);
  assert.deepEqual(JSON.parse(added), {
    mcpServers: { other: { command: "x" }, siren: { type: "stdio", ...server } },
    more: 1,
  });
  assert.equal(withServer(added, ".mcp.json", server), added);
  assert.deepEqual(JSON.parse(withServer(added, ".mcp.json")), JSON.parse(mine));
  assert.ok(JSON.parse(withServer("", ".vscode/mcp.json", server)).servers.siren);
  assert.equal(withServer(withServer("", ".mcp.json", server), ".mcp.json"), "");
  assert.equal(withServer(mine, ".mcp.json"), mine);
});

test("a configuration file Siren can't parse is left alone", () => {
  for (const text of ["// mine\n{}", "[]", '{"mcpServers": []}']) {
    assert.equal(withServer(text, ".mcp.json", { command: "p", args: [] }), undefined, text);
  }
});

test("adds a file to .gitignore once", () => {
  assert.equal(ignoring("", ".mcp.json"), "/.mcp.json\n");
  assert.equal(ignoring("venv/", ".mcp.json"), "venv/\n/.mcp.json\n");
  assert.equal(ignoring("/.mcp.json\n", ".mcp.json"), "/.mcp.json\n");
  assert.equal(ignoring(".mcp.json", ".mcp.json"), ".mcp.json");
});
