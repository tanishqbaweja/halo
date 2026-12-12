// Splits a document into numbered lines, and each line into runs of text that are either
// plain or covered by one or more quotes. Quotes may overlap, share the same span, or run
// across line breaks.

export interface QuoteSpan {
  start: number;
  end: number;
  field: string;
}
export interface Segment {
  start: number;
  text: string;
  /** Fields whose quote covers this run; empty for plain text. */
  fields: string[];
}
export interface DocLine {
  number: number;
  segments: Segment[];
}

export function buildLines(document: string, spans: readonly QuoteSpan[]): DocLine[] {
  const valid = spans.filter((s) => s.start >= 0 && s.end > s.start && s.end <= document.length);
  const lines: DocLine[] = [];
  let lineStart = 0;
  let number = 1;
  for (const lineText of document.split("\n")) {
    const lineEnd = lineStart + lineText.length;
    const cuts = new Set<number>([lineStart, lineEnd]);
    for (const s of valid) {
      if (s.start > lineStart && s.start < lineEnd) cuts.add(s.start);
      if (s.end > lineStart && s.end < lineEnd) cuts.add(s.end);
    }
    const points = [...cuts].sort((a, b) => a - b);
    const segments: Segment[] = [];
    for (let i = 0; i + 1 < points.length; i++) {
      const a = points[i]!;
      const b = points[i + 1]!;
      segments.push({
        start: a,
        text: document.slice(a, b),
        fields: valid.filter((s) => s.start <= a && s.end >= b).map((s) => s.field),
      });
    }
    lines.push({ number, segments });
    lineStart = lineEnd + 1;
    number += 1;
  }
  return lines;
}

const WORD_CHAR = /[\p{L}\p{N}]/u;
const DIGIT = /\p{N}/u;

/**
 * Whether the text between start and end stands as a whole token: the character before it
 * is not a letter or digit, and the character after it is not a letter or digit and is not
 * a decimal point followed by a digit. ("N" is not a token inside "HEMOGLOBIN", nor "16"
 * inside "16.0".)
 */
export function isWholeToken(text: string, start: number, end: number): boolean {
  const before = start > 0 ? [...text.slice(Math.max(0, start - 2), start)].pop() : undefined;
  if (before !== undefined && WORD_CHAR.test(before)) return false;
  const [after, second] = [...text.slice(end, end + 4)];
  if (after === undefined) return true;
  if (WORD_CHAR.test(after)) return false;
  return !(after === "." && second !== undefined && DIGIT.test(second));
}

/** The start of every whole-token occurrence of a value in a text. */
export function tokenOccurrences(text: string, value: string): number[] {
  const found: number[] = [];
  if (!value) return found;
  for (let at = text.indexOf(value); at >= 0; at = text.indexOf(value, at + 1)) {
    if (isWholeToken(text, at, at + value.length)) found.push(at);
  }
  return found;
}

/** Finds each quote in the document by exact string search, as a whole token. */
export function findQuoteSpans(
  document: string,
  quotes: readonly { field: string; quote: string }[],
): QuoteSpan[] {
  return quotes.flatMap(({ field, quote }) => {
    const start = tokenOccurrences(document, quote)[0];
    return start === undefined ? [] : [{ start, end: start + quote.length, field }];
  });
}

const TAG = /<[^>]+>/g;

/**
 * A text with its HTML tags removed, and a function that maps an offset in the original
 * text to the same place in the shown text, so a quote span still covers the same words.
 */
export function withoutTags(original: string): { text: string; at: (offset: number) => number } {
  // Each removed tag as [start, end) in the original.
  const tags = [...original.matchAll(TAG)].map((m) => [m.index, m.index + m[0].length] as const);
  const at = (offset: number) => {
    let removed = 0;
    for (const [start, end] of tags) {
      if (start >= offset) break;
      removed += Math.min(end, offset) - start;
    }
    return offset - removed;
  };
  return { text: original.replace(TAG, ""), at };
}
