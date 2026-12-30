// Pure .env helpers (no vscode API). A value can take several lines, as
// private keys do: none of those lines may be taken for a key.

/** 0-based line of each definition, in order; a repeated key appears again. */
function definitions(text: string): EnvKey[] {
  const found: EnvKey[] = [];
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const match = /^\s*(?:export\s+)?([A-Za-z_][\w.-]*)\s*=\s*(.*)$/.exec(lines[i]);
    if (!match || isBase64End(lines[i].trim())) {
      continue;
    }
    const [, key, value] = match;
    found.push({ key, line: i });
    const quote = /^["'`]/.exec(value)?.[0];
    const end = quote && !closes(value.slice(1), quote)
      ? (line: string) => closes(line, quote)
      : value.includes("-----BEGIN") && !value.includes("-----END")
        ? (line: string) => line.includes("-----END")
        : undefined;
    if (end) {
      const last = lines.findIndex((line, n) => n > i && end(line));
      if (last < 0) {
        break; // never closed: nothing below can be trusted to be a name
      }
      i = last;
    }
  }
  return found;
}

function closes(text: string, quote: string): boolean {
  return text.replace(/\\./g, "").includes(quote);
}

/** "MIIEvQIBADANBg...==": the last line of an encoded key, not `NAME=`. */
function isBase64End(line: string): boolean {
  return /^[A-Za-z0-9+/]{16,}={1,2}$/.test(line) && /[a-z]/.test(line) && /[A-Z]/.test(line);
}

/** Key -> 0-based line of its first definition. */
export function parseEnvKeys(text: string): Map<string, number> {
  const keys = new Map<string, number>();
  for (const { key, line } of definitions(text)) {
    if (!keys.has(key)) {
      keys.set(key, line);
    }
  }
  return keys;
}

export interface EnvKey {
  key: string;
  line: number;
}

export interface EnvDrift {
  /** Declared in .env.example but missing from .env (line in .env.example). */
  missingInEnv: EnvKey[];
  /** Set in .env but not documented in .env.example (line in .env). */
  missingInExample: EnvKey[];
}

export function envDrift(exampleText: string, envText: string): EnvDrift {
  const example = parseEnvKeys(exampleText);
  const env = parseEnvKeys(envText);
  const missing = (from: Map<string, number>, other: Map<string, number>) =>
    [...from].filter(([key]) => !other.has(key)).map(([key, line]) => ({ key, line }));
  return { missingInEnv: missing(example, env), missingInExample: missing(env, example) };
}

/**
 * A .env.example built from a .env: the names of its keys and nothing else.
 * Comments stay out too, because an old password is often left in one.
 */
export function exampleFromEnv(envText: string): string {
  return [...parseEnvKeys(envText).keys()].map((key) => `${key}=\n`).join("");
}

/** Text to append to a file so it ends with `KEY=` on its own line. */
export function appendKeyText(currentText: string, key: string): string {
  const prefix = currentText === "" || currentText.endsWith("\n") ? "" : "\n";
  return `${prefix}${key}=\n`;
}
