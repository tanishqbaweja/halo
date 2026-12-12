// Pretty-prints JSON from its own characters, so that numbers stay as written (123.0 is
// not turned into 123) and each token can be coloured.

export type JsonTokenKind = "key" | "string" | "number" | "literal" | "punct";
export interface JsonToken {
  kind: JsonTokenKind;
  text: string;
}
export interface JsonLine {
  indent: number;
  tokens: JsonToken[];
}

const TOKEN = /"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null|[{}[\],:]/g;
const CLOSER: Record<string, string> = { "{": "}", "[": "]" };

/** One entry per output line; null when the text is not JSON. */
export function prettyJsonLines(raw: string): JsonLine[] | null {
  try {
    JSON.parse(raw);
  } catch {
    return null;
  }
  const tokens = raw.match(TOKEN) ?? [];
  const lines: JsonLine[] = [];
  let depth = 0;
  let current: JsonLine = { indent: 0, tokens: [] };
  const flush = () => {
    if (current.tokens.length > 0) lines.push(current);
    current = { indent: depth, tokens: [] };
  };
  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i] ?? "";
    const next = tokens[i + 1];
    if (t === "{" || t === "[") {
      if (next === CLOSER[t]) {
        current.tokens.push({ kind: "punct", text: t + next });
        i += 1;
        continue;
      }
      current.tokens.push({ kind: "punct", text: t });
      depth += 1;
      flush();
    } else if (t === "}" || t === "]") {
      depth -= 1;
      flush();
      current.tokens.push({ kind: "punct", text: t });
    } else if (t === ",") {
      current.tokens.push({ kind: "punct", text: t });
      flush();
    } else if (t === ":") {
      current.tokens.push({ kind: "punct", text: ": " });
    } else if (t.startsWith('"')) {
      current.tokens.push({ kind: next === ":" ? "key" : "string", text: t });
    } else if (t === "true" || t === "false" || t === "null") {
      current.tokens.push({ kind: "literal", text: t });
    } else {
      current.tokens.push({ kind: "number", text: t });
    }
  }
  flush();
  return lines;
}
