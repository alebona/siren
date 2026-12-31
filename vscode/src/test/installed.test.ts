import * as assert from "node:assert/strict";
import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";
import { test } from "node:test";
import { readInstalled, rememberFolder, rememberPth, removeInstalled, setProjects } from "../installed";

function files(): { at: (...parts: string[]) => string; put: (...parts: string[]) => string } {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "siren-"));
  const at = (...parts: string[]) => path.join(root, ...parts);
  const put = (...parts: string[]) => {
    fs.mkdirSync(path.dirname(at(...parts)), { recursive: true });
    fs.writeFileSync(at(...parts), "x");
    return at(...parts);
  };
  return { at, put };
}

test("uninstalling takes back what this editor installed, and nothing else", () => {
  const { at, put } = files();
  const list = at("installed.json");
  const mine = put("venv", "siren-vscode.pth");
  const theirs = put("other", "siren-vscode.pth");
  const stranger = put("venv", "important.pth");
  const events = put("ws", "events.jsonl");
  const own = put("project", "alebona.siren", "events.jsonl");
  const others = [put("project", "alebona.siren", "last-run.json"), put("project", "another.extension", "x")];
  fs.mkdirSync(at("code", "alebona.siren"), { recursive: true });
  setProjects(at("code", "alebona.siren", "projects.json"), [at("loja")], events);
  setProjects(at("code", "alebona.siren", "projects.json"), [at("site")], own);
  rememberFolder(at("ext-a", "siren-1"), at("code", "alebona.siren"), list);
  rememberPth(at("ext-a", "siren-1"), [mine, stranger], list);
  rememberPth(at("ext-b", "siren-1"), [theirs], list);

  removeInstalled(at("ext-a", "siren-2"), list);

  assert.deepEqual([mine, events, at("code", "alebona.siren"), theirs, stranger].map((f) => fs.existsSync(f)), [false, false, false, true, true]);
  assert.deepEqual([own, ...others].map((f) => fs.existsSync(f)), [false, false, true]);
  assert.deepEqual(readInstalled(list).map((e) => e.pth), [[theirs]]);
});

test("each project keeps its own events file", () => {
  const { at, put } = files();
  const [a, b] = [put("a", "events.jsonl"), put("b", "events.jsonl")];
  const list = at("projects.json");
  setProjects(list, ["/loja"], a);
  setProjects(list, ["/site", "/api"], b);
  assert.deepEqual(JSON.parse(fs.readFileSync(list, "utf8")), { "/loja": a, "/site": b, "/api": b });
  fs.rmSync(a);
  setProjects(list, ["/site"], b);
  assert.deepEqual(JSON.parse(fs.readFileSync(list, "utf8")), { "/site": b });
});
