// The whole-file check's inputs: turning the chosen files (JSON lines, or Halo's GRPO
// completions Parquet files) into the JSON lines check_batch_text reads, and adding its
// per-reply counts up by training step. The verdicts come from groundex/quote_check.py.
import type { BatchRow } from "./quote-check";

export const HALO_EXAMPLE_URL =
  "https://raw.githubusercontent.com/tanishqbaweja/halo/work/groundex/explorer/halo-completions-example.parquet";
export const HALO_EXAMPLE_NAME = "halo-completions-example.parquet";

/** One chosen file: JSON lines as text, or the rows read from a Parquet file. */
export type BatchFile =
  | { name: string; kind: "lines"; text: string }
  | { name: string; kind: "parquet"; rows: readonly Record<string, unknown>[] };

/** Where a line handed to the checker came from. */
export interface LineSource {
  file: string;
  /** The line of a JSON-lines file or the row of a Parquet file, counted from 1. */
  row: number;
  /** A Parquet row's step as written; null for a JSON line. */
  step: string | null;
}
export interface BatchInput {
  /** The JSON lines given to check_batch_text. */
  text: string;
  /** One entry per line of `text`, in order. */
  lines: LineSource[];
}

export const isParquetName = (name: string) => /\.parquet$/i.test(name);

const FIELDS_MARK = "Fields:\n";
const DOC_MARK = 'Document:\n"""\n';
const DOC_END = '\n"""';
// Mistral's markers, and the <|...|> tokens other chat templates use.
const TEMPLATE_MARKERS =
  /<\/?s>|\[\/?SYSTEM_PROMPT\]|\[\/?INST\]|<\|[A-Za-z0-9_]+\|>|<\/?(?:bos|eos|start_of_turn|end_of_turn)>/g;

/**
 * A chat-templated prompt without its template markers. Where groundex's prompt is found
 * (the "Fields:" list and the Document block between triple quotes), markers are removed
 * before the field list and everything after the closing quotes is dropped; the document
 * itself is left character for character, because quotes are looked up in it.
 */
export function promptWithoutTemplate(prompt: string): string {
  const fields = prompt.indexOf(FIELDS_MARK);
  const doc = prompt.indexOf(DOC_MARK, Math.max(fields, 0));
  if (fields < 0 || doc < 0) return prompt.replace(TEMPLATE_MARKERS, "");
  const close = prompt.lastIndexOf(DOC_END);
  const end = close >= doc + DOC_MARK.length ? close + DOC_END.length : prompt.length;
  return prompt.slice(0, fields).replace(TEMPLATE_MARKERS, "") + prompt.slice(fields, end);
}

// Python's str.splitlines breaks on all of these, so a line count made here matches the
// line numbers the checker reports.
const PY_LINE_BREAK = /\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/;
function pythonLines(text: string): string[] {
  const lines = text.split(PY_LINE_BREAK);
  if (lines[lines.length - 1] === "") lines.pop();
  return lines;
}
/** One JSON line: JSON.stringify leaves these three raw, and Python would split on them. */
const jsonLine = (value: unknown) =>
  JSON.stringify(value).replace(
    /[\x85\u2028\u2029]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );

const text = (v: unknown) => (typeof v === "string" ? v : v === null || v === undefined ? "" : String(v));

/**
 * The chosen files as one JSON-lines text. A Parquet row becomes a Halo row
 * {"id", "step", "prompt", "completion"} with the template markers taken off its prompt.
 */
export function batchInput(files: readonly BatchFile[]): BatchInput {
  const out: string[] = [];
  const lines: LineSource[] = [];
  for (const file of files) {
    if (file.kind === "lines") {
      pythonLines(file.text).forEach((line, i) => {
        out.push(line);
        lines.push({ file: file.name, row: i + 1, step: null });
      });
      continue;
    }
    const first = file.rows[0];
    if (first) {
      const missing = ["prompt", "completion"].filter((c) => !(c in first));
      if (missing.length > 0)
        throw new Error(`${file.name} has no ${missing.join(" or ")} column`);
    }
    file.rows.forEach((row, i) => {
      const step = row["step"];
      const stepText = step === null || step === undefined ? null : String(step);
      out.push(
        jsonLine({
          id: `${file.name} row ${i + 1}`,
          ...(stepText === null ? {} : { step: stepText }),
          prompt: promptWithoutTemplate(text(row["prompt"])),
          completion: text(row["completion"]),
        }),
      );
      lines.push({ file: file.name, row: i + 1, step: stepText });
    });
  }
  return { text: out.join("\n"), lines };
}

/** How a checker line number is named on the page: "Line 3", or the file and its row. */
export function lineLabel(line: string, input: BatchInput): string {
  const source = input.lines[Number(line) - 1];
  const oneLinesFile =
    input.lines.every((l) => l.step === null) && new Set(input.lines.map((l) => l.file)).size <= 1;
  if (!source || oneLinesFile) return `Line ${line}`;
  return `${source.file}, ${isParquetName(source.file) ? "row" : "line"} ${source.row}`;
}

export interface StepRow {
  step: string;
  completions: string;
  answered: string;
  accepted: string;
  review: string;
  /** Accepted over answered, in percent with one decimal; null when nothing was answered. */
  rate: string | null;
  /** The same share as a number from 0 to 100, for placing the chart's point. */
  ratePercent: number | null;
}

/** The checker's per-reply counts added up by step, in step order; empty without steps. */
export function stepRows(rows: readonly BatchRow[], input: BatchInput): StepRow[] {
  const sums = new Map<string, { n: number; answered: number; accepted: number; review: number }>();
  for (const row of rows) {
    const step = input.lines[Number(row.line) - 1]?.step;
    if (step === null || step === undefined) continue;
    const sum = sums.get(step) ?? { n: 0, answered: 0, accepted: 0, review: 0 };
    sum.n += 1;
    sum.answered += Number(row.answered);
    sum.accepted += Number(row.accepted);
    sum.review += Number(row.review);
    sums.set(step, sum);
  }
  return [...sums.entries()]
    .sort(([a], [b]) => Number(a) - Number(b) || a.localeCompare(b))
    .map(([step, s]) => {
      const ratePercent = s.answered > 0 ? (s.accepted / s.answered) * 100 : null;
      return {
        step,
        completions: String(s.n),
        answered: String(s.answered),
        accepted: String(s.accepted),
        review: String(s.review),
        rate: ratePercent === null ? null : ratePercent.toFixed(1) + "%",
        ratePercent,
      };
    });
}

/** How many Parquet rows the checker could not check (their prompt holds no groundex prompt). */
export function notCheckable(skipped: readonly { line: string }[], input: BatchInput): number {
  return skipped.filter((s) => {
    const step = input.lines[Number(s.line) - 1]?.step;
    return step !== null && step !== undefined;
  }).length;
}
