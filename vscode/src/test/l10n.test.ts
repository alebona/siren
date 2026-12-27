import * as assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";
import { test } from "node:test";

// actions imports vscode; GROUPS itself doesn't need it.
// eslint-disable-next-line @typescript-eslint/no-var-requires
const Module = require("node:module");
const realLoad = Module._load;
Module._load = function (request: string, ...rest: unknown[]) {
  return request === "vscode" ? {} : realLoad.call(this, request, ...rest);
};
// eslint-disable-next-line @typescript-eslint/no-var-requires
const { GROUPS, PRO, proUrl } = require("../actions");
Module._load = realLoad;

// out/test -> the extension folder
const ROOT = path.join(__dirname, "..", "..");
const LANGS = ["pt-br", "es"];

function readJson(file: string): Record<string, string> {
  return JSON.parse(fs.readFileSync(path.join(ROOT, file), "utf8"));
}

/** Every English message the code translates: l10n.t literals plus the Actions view. */
function sourceKeys(): Set<string> {
  const keys = new Set<string>();
  const src = path.join(ROOT, "src");
  const literal = /(?:vscode\.l10n\.t|\bt)\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')/g;
  for (const name of fs.readdirSync(src).filter((n) => n.endsWith(".ts"))) {
    const text = fs.readFileSync(path.join(src, name), "utf8");
    for (const m of text.matchAll(literal)) {
      if (!m[0].startsWith("vscode.") && name !== "snippetForm.ts") {
        continue; // the bare t() helper only exists in the snippet form
      }
      const raw = m[1];
      keys.add(raw.startsWith('"') ? JSON.parse(raw) : raw.slice(1, -1).replace(/\\'/g, "'"));
    }
  }
  for (const text of [PRO.label, PRO.description, PRO.tooltip]) {
    keys.add(text);
  }
  for (const group of GROUPS) {
    keys.add(group.label);
    for (const action of group.actions) {
      keys.add(action.label);
      keys.add(action.tooltip);
      if (action.description && action.description !== "Ctrl+Alt+S") {
        keys.add(action.description);
      }
    }
  }
  return keys;
}

const placeholders = (s: string) => [...new Set(s.match(/\{\d+\}/g) ?? [])].sort();

test("Siren Pro opens in the editor's language, or in English", () => {
  const lang = (l: string) => new URL(proUrl(l)).pathname;
  assert.deepEqual(["pt-br", "es", "en", "fr"].map(lang), ["/pt", "/es", "/en", "/en"]);
});

for (const lang of LANGS) {
  test(`every message has a ${lang} translation with the same placeholders`, () => {
    const bundle = readJson(`l10n/bundle.l10n.${lang}.json`);
    const keys = sourceKeys();
    const missing = [...keys].filter((k) => !(k in bundle));
    assert.deepEqual(missing, []);
    const unused = Object.keys(bundle).filter((k) => !keys.has(k));
    assert.deepEqual(unused, []);
    for (const [key, value] of Object.entries(bundle)) {
      assert.ok(value.trim(), `empty translation for ${key}`);
      assert.deepEqual(placeholders(value), placeholders(key), key);
    }
  });

  test(`package.nls.${lang}.json covers every package.json string`, () => {
    const english = readJson("package.nls.json");
    const translated = readJson(`package.nls.${lang}.json`);
    assert.deepEqual(Object.keys(translated).sort(), Object.keys(english).sort());
    const pkg = fs.readFileSync(path.join(ROOT, "package.json"), "utf8");
    for (const [, key] of pkg.matchAll(/"%([\w.]+)%"/g)) {
      assert.ok(key in english, `package.json uses %${key}% but package.nls.json lacks it`);
    }
  });
}
