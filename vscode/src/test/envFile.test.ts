import * as assert from "node:assert/strict";
import { test } from "node:test";
import { appendKeyText, envDrift, exampleFromEnv, parseEnvKeys } from "../envFile";

test("exampleFromEnv writes the names and nothing else", () => {
  assert.equal(
    exampleFromEnv("# database\nDB_URL=postgres://user:secret@host/db\n\nexport API_KEY = abc123\nDEBUG=\r\n"),
    "DB_URL=\nAPI_KEY=\nDEBUG=\n",
  );
  const pem = "-----BEGIN PRIVATE KEY-----\nMIIFicticioLinhaUmX\nMIIFicticioLinhaDois==\nab=cd\n-----END PRIVATE KEY-----";
  for (const quote of ['"', "'", ""]) {
    const text = `# OLD_PASSWORD=hunter2\nA=1\nKEY=${quote}${pem}${quote}\nB="it\\"s"\nC='x\ny=1'\nD=\n`;
    assert.equal(exampleFromEnv(text), "A=\nKEY=\nB=\nC=\nD=\n");
    assert.deepEqual([...parseEnvKeys(text).keys()], ["A", "KEY", "B", "C", "D"]);
  }
  assert.equal(exampleFromEnv('A=1\nKEY="never closed\nsecret=1\n'), "A=\nKEY=\n");
  assert.equal(exampleFromEnv("MIIFicticioLinhaDois==\nDATABASECONNECTION=\n"), "DATABASECONNECTION=\n");
});

test("parseEnvKeys skips comments and blanks, keeps first line, strips export", () => {
  const keys = parseEnvKeys("# db\n\nDB_URL=postgres://x\nexport API_KEY = abc\nnot a pair\nDB_URL=again\r\n");
  assert.deepEqual([...keys], [
    ["DB_URL", 2],
    ["API_KEY", 3],
  ]);
});

test("envDrift reports both directions with lines in the right file", () => {
  const drift = envDrift("A=\nB=\nC=\n", "A=1\nD=2\n");
  assert.deepEqual(drift.missingInEnv, [
    { key: "B", line: 1 },
    { key: "C", line: 2 },
  ]);
  assert.deepEqual(drift.missingInExample, [{ key: "D", line: 1 }]);
});

test("appendKeyText adds a newline only when needed", () => {
  assert.equal(appendKeyText("", "X"), "X=\n");
  assert.equal(appendKeyText("A=1\n", "X"), "X=\n");
  assert.equal(appendKeyText("A=1", "X"), "\nX=\n");
});
