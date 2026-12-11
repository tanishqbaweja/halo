// Rules of "fetch a document from a URL" on the Try it page, shared by the page and by the
// server route that calls Firecrawl.

import { thousandsText } from "@/lib/format";
import { MAX_DOCUMENT_CHARS } from "@/lib/try-it";

/** Fetched text is cut to what the document box accepts. */
export const MAX_FETCHED_CHARS = MAX_DOCUMENT_CHARS;
/** Firecrawl credits allowed in any 24 hours, for all visitors together. */
export const DAILY_CREDIT_LIMIT = 100;
/** A PDF costs one credit per page; this many pages are read at most. */
export const MAX_PDF_PAGES = 10;
export const FETCH_TIMEOUT_MS = 60_000;

export const NOT_A_URL = "Give a full http(s) address.";
export const LIMIT_REACHED =
  "Today's limit for fetching is reached. Paste the document text instead.";

/** The credits Firecrawl reports for one fetch: 1 when it reports none. */
export function creditsOf(creditsUsed: unknown): number {
  return typeof creditsUsed === "number" && Number.isInteger(creditsUsed) && creditsUsed > 0
    ? creditsUsed
    : 1;
}

/** True once the credits spent in the last 24 hours reach the daily limit. */
export function creditLimitReached(credits: readonly (number | null)[]): boolean {
  return credits.reduce<number>((sum, c) => sum + (c ?? 1), 0) >= DAILY_CREDIT_LIMIT;
}

/** The address as a URL when it is a full http or https address, else null. */
export function httpUrl(value: unknown): URL | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value.trim());
    return (url.protocol === "http:" || url.protocol === "https:") && url.hostname !== ""
      ? url
      : null;
  } catch {
    return null;
  }
}

export interface FetchedDocument {
  markdown: string;
  title: string;
  sourceURL: string;
  /** Characters before cutting. */
  chars: number;
  truncated: boolean;
}

/** Cuts the text to the first 30,000 characters and reports its length before cutting. */
export function cutMarkdown(
  markdown: string,
): Pick<FetchedDocument, "markdown" | "chars" | "truncated"> {
  const truncated = markdown.length > MAX_FETCHED_CHARS;
  return {
    markdown: truncated ? markdown.slice(0, MAX_FETCHED_CHARS) : markdown,
    chars: markdown.length,
    truncated,
  };
}

/** The line shown under the URL row after a fetch. */
export function fetchedText(chars: number, host: string, truncated: boolean): string {
  return (
    `Fetched ${thousandsText(chars)} characters from ${host} with Firecrawl` +
    (truncated ? `, cut to the first ${thousandsText(MAX_FETCHED_CHARS)}` : "") +
    ". Check the text and the fields, then extract."
  );
}
