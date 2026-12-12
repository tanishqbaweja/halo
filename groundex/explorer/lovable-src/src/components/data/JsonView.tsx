import { prettyJsonLines, type JsonTokenKind } from "@/lib/json-pretty";

const TOKEN_CLASS: Record<JsonTokenKind, string> = {
  key: "text-foreground font-medium",
  string: "text-groundex",
  number: "text-warn",
  literal: "text-basemodel italic",
  punct: "text-muted-foreground",
};

/** JSON text pretty-printed and coloured; shown as it is when it does not parse. */
export function JsonView({ raw, className }: { raw: string; className?: string }) {
  const lines = prettyJsonLines(raw);
  return (
    <pre className={className}>
      {lines
        ? lines.map((line, i) => (
            <div
              key={i}
              className="[overflow-wrap:anywhere] whitespace-pre-wrap"
              style={{ paddingLeft: `${line.indent * 2 + 2}ch`, textIndent: "-2ch" }}
            >
              {line.tokens.map((t, j) => (
                <span key={j} className={TOKEN_CLASS[t.kind]}>
                  {t.text}
                </span>
              ))}
            </div>
          ))
        : raw}
    </pre>
  );
}
