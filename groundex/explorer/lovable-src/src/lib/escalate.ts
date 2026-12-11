// "Ask an API model about the flagged fields": the rules of the server route that calls
// OpenRouter, and reading what groundex/quote_check.py's cascade_text returns. Which fields
// are flagged and how the replies are merged is decided by that Python file, not here.
import { parseKeepingNumberText } from "./number-text";
import { readCheckObject, type CheckOutcome, type CheckStatus } from "./quote-check";

export const ESCALATION_MODEL = "deepseek/deepseek-v4.1-flash";
export const ESCALATION_TIMEOUT_MS = 90_000;
/** The two message contents together. */
export const MAX_PROMPT_CHARS = 40_000;
export const DAILY_REQUEST_LIMIT = 50;
export const TOTAL_REQUEST_LIMIT = 500;

export const NOT_THE_PROMPT = "Only groundex's extraction prompt is accepted.";
export const DAILY_LIMIT_REACHED = "Today's limit of 50 requests is reached.";
export const TOTAL_LIMIT_REACHED = "This demo's limit of 500 requests is reached.";

const SYSTEM_CONTENT =
  "You extract information from documents. You answer with one JSON object and nothing else, and you never state a value the document does not support.";
const USER_START = "Extract the fields listed below from the document.";
const USER_FIELDS = "\n\nFields:\n";
const USER_DOCUMENT = '\n\nDocument:\n"""\n';
const USER_END = '\n"""';

export interface ChatMessage {
  role: string;
  content: string;
}

const record = (v: unknown): Record<string, unknown> =>
  typeof v === "object" && v !== null ? (v as Record<string, unknown>) : {};
const str = (v: unknown): string => (v === null || v === undefined ? "" : String(v));

/** The two messages when they are groundex's extraction prompt, else null. */
export function acceptedMessages(value: unknown): [ChatMessage, ChatMessage] | null {
  if (!Array.isArray(value) || value.length !== 2) return null;
  const system = record(value[0]);
  const user = record(value[1]);
  const content = user["content"];
  if (system["role"] !== "system" || system["content"] !== SYSTEM_CONTENT) return null;
  if (user["role"] !== "user" || typeof content !== "string") return null;
  if (
    !content.startsWith(USER_START) ||
    !content.includes(USER_FIELDS) ||
    !content.includes(USER_DOCUMENT) ||
    !content.endsWith(USER_END)
  ) {
    return null;
  }
  if (SYSTEM_CONTENT.length + content.length > MAX_PROMPT_CHARS) return null;
  return [
    { role: "system", content: SYSTEM_CONTENT },
    { role: "user", content },
  ];
}

/** The refusal once a limit is reached: the day's 50 first, then the 500 in all. */
export function requestLimitMessage(lastDay: number, inAll: number): string | null {
  if (lastDay >= DAILY_REQUEST_LIMIT) return DAILY_LIMIT_REACHED;
  if (inAll >= TOTAL_REQUEST_LIMIT) return TOTAL_LIMIT_REACHED;
  return null;
}

export interface EscalateReply {
  text: string;
  model: string;
  finish_reason: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  cost_usd: number | null;
}

export type Asked = { ok: false; error: string } | { ok: true; text: string; usage: string };

/** Reads the server route's answer; the numbers keep the characters it wrote. */
export function readAsked(raw: string, ok: boolean): Asked {
  let body: Record<string, unknown>;
  try {
    body = record(parseKeepingNumberText(raw));
  } catch {
    body = {};
  }
  const error = body["error"];
  if (!ok || typeof body["text"] !== "string") {
    return {
      ok: false,
      error: typeof error === "string" && error !== "" ? error : "The request failed.",
    };
  }
  const cost = body["cost_usd"];
  const tokens = `This request: ${str(body["prompt_tokens"]) || "?"} + ${str(body["completion_tokens"]) || "?"} tokens`;
  return {
    ok: true,
    // The reply is the model's own text, so it is read without touching its numbers.
    text: str(record(JSON.parse(raw))["text"]),
    usage:
      typeof cost === "string"
        ? `${tokens}, $${cost} (OpenRouter's reported cost).`
        : `${tokens}; OpenRouter reported no cost.`,
  };
}

export type CascadeStart =
  | { kind: "error"; message: string }
  | {
      kind: "read";
      escalated: boolean;
      /** The flagged field names; null when the reply does not parse. */
      reviewFields: string[] | null;
    };

/** Reads cascade_text's answer before the API model was asked. */
export function readCascadeStart(raw: string): CascadeStart {
  const data = record(JSON.parse(raw));
  if (typeof data["error"] === "string") return { kind: "error", message: data["error"] };
  const names = data["review_fields"];
  return {
    kind: "read",
    escalated: data["escalated"] === true,
    reviewFields: Array.isArray(names) ? names.map(String) : null,
  };
}

/** The first line of the panel. */
export function flaggedText(reviewFields: readonly string[] | null): string {
  if (reviewFields === null) return "The reply does not parse.";
  const n = reviewFields.length;
  return `The quote check flagged ${n} ${n === 1 ? "field" : "fields"}: ${reviewFields.join(", ")}`;
}

export interface EscalatedRow {
  name: string;
  /** groundex's value and why it was flagged. */
  ownValueText: string | null;
  ownReason: string;
  /** The API model's value and its own quote check; status null when its reply does not parse. */
  otherValueText: string | null;
  otherStatus: CheckStatus | null;
  otherReason: string;
}
export interface Escalation {
  otherParsed: boolean;
  rows: EscalatedRow[];
  /** "accepted of answered" for the two ways of using the API model's reply. */
  fieldLevel: string;
  documentLevel: string;
  /** field_level.reply as JSON text. */
  mergedReply: string;
}

/** A parsed value written back as JSON text, each number with the characters it came with. */
function jsonText(value: unknown, text: unknown): string {
  if (typeof value === "number") return typeof text === "string" ? text : String(value);
  if (Array.isArray(value)) {
    const texts = Array.isArray(text) ? text : [];
    return `[${value.map((v, i) => jsonText(v, texts[i])).join(",")}]`;
  }
  if (typeof value === "object" && value !== null) {
    const texts = record(text);
    return `{${Object.entries(value)
      .map(([k, v]) => `${JSON.stringify(k)}:${jsonText(v, texts[k])}`)
      .join(",")}}`;
  }
  return JSON.stringify(value) ?? "null";
}

const fieldsOf = (outcome: CheckOutcome) => (outcome.kind === "checked" ? outcome.fields : []);
const ofAnswered = (outcome: CheckOutcome) =>
  outcome.kind === "checked" ? `${outcome.summary.accepted} of ${outcome.summary.answered}` : "—";

/**
 * Reads cascade_text's answer once the API model replied. `ownCheckRaw` is check_text's
 * answer for groundex's reply, which gives each flagged field's value and reason.
 */
export function readEscalation(
  raw: string,
  ownCheckRaw: string,
  reviewFields: readonly string[] | null,
  document: string,
): Escalation {
  const data = record(JSON.parse(raw));
  const text = record(parseKeepingNumberText(raw));
  if (typeof data["error"] === "string") throw new Error(data["error"]);
  const check = (level: string) =>
    readCheckObject(record(data[level])["check"], record(text[level])["check"], document);
  const other = readCheckObject(data["other_check"], text["other_check"], document);
  const otherParsed = data["other_parsed"] === true;
  const own = new Map(
    fieldsOf(
      readCheckObject(JSON.parse(ownCheckRaw), parseKeepingNumberText(ownCheckRaw), document),
    ).map((f) => [f.name, f]),
  );
  const theirs = new Map(fieldsOf(other).map((f) => [f.name, f]));
  // An unparsed reply flags every field the API model was asked for.
  const names = reviewFields ?? fieldsOf(other).map((f) => f.name);
  const merged = record(data["field_level"])["reply"];
  return {
    otherParsed,
    rows: names.map((name) => {
      const mine = own.get(name);
      const their = theirs.get(name);
      return {
        name,
        ownValueText: mine?.valueText ?? null,
        ownReason: mine ? mine.reason : "the reply does not parse",
        otherValueText: their?.valueText ?? null,
        otherStatus: their ? their.status : null,
        otherReason: their ? their.reason : "the reply does not parse",
      };
    }),
    fieldLevel: ofAnswered(check("field_level")),
    documentLevel: ofAnswered(check("document_level")),
    mergedReply:
      typeof merged === "string" ? merged : jsonText(merged, record(text["field_level"])["reply"]),
  };
}
