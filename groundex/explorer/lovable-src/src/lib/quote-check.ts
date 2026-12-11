// The Quote check page: building the example inputs from examples.json and reading what
// groundex/quote_check.py returns. The verdicts themselves come from that Python file.
import type { ExampleField, ModelResult } from "./explorer";
import { percentOneDecimalText } from "./format";
import { parseKeepingNumberText, type AsText } from "./number-text";

export const QUOTE_CHECK_SOURCE_URL =
  "https://github.com/tanishqbaweja/halo/blob/work/groundex/groundex/quote_check.py";

/**
 * A reply built from a saved model result: null for a null value, otherwise the value and
 * its quote as evidence. Pretty-printed with 2 spaces; numbers keep the characters the
 * file writes them with.
 */
export function exampleReplyText(
  fields: readonly Pick<ExampleField, "name">[],
  result: ModelResult["fields"],
  resultText: AsText<ModelResult["fields"]>,
): string {
  const entries = fields.map(({ name }) => {
    const key = JSON.stringify(name);
    const field = result[name];
    if (!field || field.value === null) return `  ${key}: null`;
    const value =
      typeof field.value === "number"
        ? String(resultText[name]?.value)
        : JSON.stringify(field.value);
    return `  ${key}: {\n    "value": ${value},\n    "evidence": ${JSON.stringify(field.quote)}\n  }`;
  });
  return entries.length > 0 ? `{\n${entries.join(",\n")}\n}` : "{}";
}

export type CheckStatus = "accepted" | "review" | "null";
export interface CheckedField {
  name: string;
  type: string;
  /** The value as the checker wrote it (a number keeps its characters); null when not answered. */
  valueText: string | null;
  evidence: string | null;
  status: CheckStatus;
  reason: string;
  quoteFound: boolean;
  /** Offsets of the quote in the document, as JavaScript string indices. */
  span: [number, number] | null;
}
export type CheckOutcome =
  | { kind: "error"; message: string }
  | { kind: "unparsed" }
  | {
      kind: "checked";
      fields: CheckedField[];
      extraKeys: string[];
      summary: { answered: string; accepted: string; review: string; null: string };
    };

const SURROGATE = /[\uD800-\uDBFF]/;

/**
 * Python counts characters, JavaScript counts UTF-16 units; they differ after an emoji or
 * another character outside the basic plane.
 */
export function utf16Span(document: string, span: readonly number[]): [number, number] | null {
  const [from, to] = span;
  if (from === undefined || to === undefined || from < 0 || to < from) return null;
  if (!SURROGATE.test(document)) return to <= document.length ? [from, to] : null;
  let start = -1;
  let unit = 0;
  for (let point = 0; unit <= document.length; point++) {
    if (point === from) start = unit;
    if (point === to) return [start, unit];
    const code = document.codePointAt(unit);
    if (code === undefined) break;
    unit += code > 0xffff ? 2 : 1;
  }
  return null;
}

function shown(value: unknown, text: unknown): string | null {
  if (value === null || value === undefined) return null;
  if (typeof value === "string") return value;
  if (typeof value === "number" && typeof text === "string") return text;
  return JSON.stringify(value);
}

const record = (v: unknown): Record<string, unknown> =>
  typeof v === "object" && v !== null ? (v as Record<string, unknown>) : {};

/** Reads the JSON text check_text returns, for the document that was checked. */
export function readCheckResult(raw: string, document: string): CheckOutcome {
  return readCheckObject(JSON.parse(raw), parseKeepingNumberText(raw), document);
}

/** The same for a check that sits inside a larger reply: its parsed value and its text tree. */
export function readCheckObject(
  parsed: unknown,
  parsedText: unknown,
  document: string,
): CheckOutcome {
  const data = record(parsed);
  const text = record(parsedText);
  if (typeof data["error"] === "string") return { kind: "error", message: data["error"] };
  if (data["parsed"] !== true) return { kind: "unparsed" };
  const rows = Array.isArray(data["fields"]) ? data["fields"] : [];
  const rowsText = Array.isArray(text["fields"]) ? text["fields"] : [];
  const fields = rows.map((row, i): CheckedField => {
    const r = record(row);
    const status = r["status"];
    const span = r["span"];
    return {
      name: String(r["name"]),
      type: String(r["type"]),
      valueText: shown(r["value"], record(rowsText[i])["value"]),
      evidence: shown(r["evidence"], record(rowsText[i])["evidence"]),
      status: status === "accepted" || status === "null" ? status : "review",
      reason: typeof r["reason"] === "string" ? r["reason"] : "",
      quoteFound: r["quote_found"] === true,
      span: Array.isArray(span) ? utf16Span(document, span as number[]) : null,
    };
  });
  const summary = record(text["summary"]);
  const count = (key: string) => String(summary[key] ?? "");
  return {
    kind: "checked",
    fields,
    extraKeys: Array.isArray(data["extra_keys"]) ? data["extra_keys"].map(String) : [],
    summary: {
      answered: count("answered"),
      accepted: count("accepted"),
      review: count("review"),
      null: count("null"),
    },
  };
}

export function verdictText(field: Pick<CheckedField, "status" | "reason">): string {
  if (field.status === "null") return "Not answered";
  return `${field.status === "accepted" ? "Accepted" : "Review"}: ${field.reason}`;
}

export const BATCH_ITEMS_URL =
  "https://huggingface.co/datasets/trebell/groundex-data/resolve/main/real/items.jsonl";
export const BATCH_REPLIES_URL =
  "https://raw.githubusercontent.com/tanishqbaweja/halo/work/groundex/results/runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl";
/** How many rows of a whole-file check are listed on the page. */
export const BATCH_ROWS_SHOWN = 200;

export interface BatchRow {
  line: string;
  id: string;
  completion: string;
  parsed: boolean;
  answered: string;
  accepted: string;
  review: string;
  null: string;
}
export interface BatchResult {
  summary: { replies: string; answered: string; accepted: string; review: string };
  /** Accepted over answered, in percent with one decimal; null when nothing was answered. */
  acceptanceRate: string | null;
  reviewReasons: { reason: string; count: string }[];
  rows: BatchRow[];
  skipped: { line: string; reason: string }[];
}

/** Reads the JSON text check_batch_text returns; counts keep the characters it wrote. */
export function readBatchResult(raw: string): BatchResult {
  const text = record(parseKeepingNumberText(raw));
  const summary = record(text["summary"]);
  const str = (v: unknown) => (v === null || v === undefined ? "" : String(v));
  const rate = summary["acceptance_rate"];
  const list = (v: unknown) => (Array.isArray(v) ? v.map(record) : []);
  return {
    summary: {
      replies: str(summary["replies"]),
      answered: str(summary["answered"]),
      accepted: str(summary["accepted"]),
      review: str(summary["review"]),
    },
    acceptanceRate: typeof rate === "string" ? percentOneDecimalText(rate) : null,
    reviewReasons: Object.entries(record(text["review_reasons"])).map(([reason, count]) => ({
      reason,
      count: str(count),
    })),
    rows: list(text["rows"]).map((r) => ({
      line: str(r["line"]),
      id: str(r["id"]),
      completion: str(r["completion"]),
      parsed: r["parsed"] === true,
      answered: str(r["answered"]),
      accepted: str(r["accepted"]),
      review: str(r["review"]),
      null: str(r["null"]),
    })),
    skipped: list(text["skipped"]).map((s) => ({ line: str(s["line"]), reason: str(s["reason"]) })),
  };
}

/** The rows listed on the page, and the "showing 200 of N" note when there are more. */
export function shownBatchRows(rows: readonly BatchRow[]): {
  rows: BatchRow[];
  note: string | null;
} {
  if (rows.length <= BATCH_ROWS_SHOWN) return { rows: [...rows], note: null };
  return {
    rows: rows.slice(0, BATCH_ROWS_SHOWN),
    note: `showing ${BATCH_ROWS_SHOWN} of ${rows.length}`,
  };
}
