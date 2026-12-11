// Rules of running groundex on the Modal endpoint from the Try it page, shared by the page
// and by the server routes that call the endpoint.
import { findQuoteSpans } from "./highlight";
import { parseKeepingNumberText } from "./number-text";
import { MAX_DOCUMENT_CHARS } from "./try-it";

export const MAX_FIELDS_CHARS = 4_000;
/** How long the page waits for Modal's result before it cancels and turns to the Space. */
export const MODAL_TIMEOUT_MS = 280_000;
/** Each call to the endpoint answers quickly; the result call waits up to 20 seconds. */
export const MODAL_CALL_TIMEOUT_MS = 30_000;
export const POLL_EVERY_MS = 3_000;
/** The page asks the endpoint to warm up at most this often per browser. */
export const WARM_EVERY_MS = 3 * 60 * 1000;
export const WARM_STORAGE_KEY = "groundex-modal-warmed-at";
export const DAILY_MODAL_LIMIT = 20;
export const TOTAL_MODAL_LIMIT = 100;
/** Per visitor (hash of the caller's address), in a day. */
export const ADDRESS_MODAL_LIMIT = 10;
export const DAILY_WARM_LIMIT = 10;
export const ADDRESS_WARM_LIMIT = 4;
/** Seconds of waiting for the model above which the served line mentions them. */
export const WAITED_SHOWN_OVER_SECONDS = 5;

export const DAILY_MODAL_LIMIT_REACHED = "Today's limit of 20 Modal requests is reached.";
export const TOTAL_MODAL_LIMIT_REACHED = "The Modal endpoint's limit of 100 requests is reached.";
export const ADDRESS_MODAL_LIMIT_REACHED = "This address has used its 10 Modal requests for today.";
export const DAILY_WARM_LIMIT_REACHED = "Today's limit of 10 warm-ups is reached.";
export const ADDRESS_WARM_LIMIT_REACHED = "This address has used its 4 warm-ups for today.";
export const NO_ANSWER_IN_TIME = "no answer within 280 seconds";

const record = (v: unknown): Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v) ? (v as Record<string, unknown>) : {};

/** The document and the field lines of a request, or the reason it is refused. */
export function extractInput(
  body: unknown,
): { document: string; fields: string } | { error: string } {
  const { document, fields } = record(body);
  if (typeof document !== "string" || document.trim() === "") {
    return { error: "Give a document." };
  }
  if (typeof fields !== "string" || fields.trim() === "") return { error: "Give the fields." };
  if (document.length > MAX_DOCUMENT_CHARS) {
    return { error: "The document is longer than 30,000 characters." };
  }
  if (fields.length > MAX_FIELDS_CHARS) {
    return { error: "The fields are longer than 4,000 characters." };
  }
  return { document, fields };
}

/**
 * The refusal once a limit is reached, counting only requests the endpoint accepted: the
 * day's 20 first, then the 100 in all, then the 10 a day from the same address.
 */
export function modalLimitMessage(
  lastDay: number,
  inAll: number,
  sameAddress: number,
): string | null {
  if (lastDay >= DAILY_MODAL_LIMIT) return DAILY_MODAL_LIMIT_REACHED;
  if (inAll >= TOTAL_MODAL_LIMIT) return TOTAL_MODAL_LIMIT_REACHED;
  if (sameAddress >= ADDRESS_MODAL_LIMIT) return ADDRESS_MODAL_LIMIT_REACHED;
  return null;
}

/** The refusal of a warm-up: the day's 10 first, then the 4 a day from the same address. */
export function warmLimitMessage(lastDay: number, sameAddress: number): string | null {
  if (lastDay >= DAILY_WARM_LIMIT) return DAILY_WARM_LIMIT_REACHED;
  if (sameAddress >= ADDRESS_WARM_LIMIT) return ADDRESS_WARM_LIMIT_REACHED;
  return null;
}

/** True when this browser has not asked for a warm-up in the last 3 minutes. */
export function warmDue(remembered: string | null, now: number): boolean {
  const last = remembered === null ? NaN : Number(remembered);
  return !Number.isFinite(last) || now - last >= WARM_EVERY_MS || last > now;
}

/** The id of a started request, safe to put in the endpoint's path, or null. */
export function callIdOf(value: unknown): string | null {
  return typeof value === "string" && /^[A-Za-z0-9_-]{1,200}$/.test(value) ? value : null;
}

/**
 * What a server route answered. "input": the endpoint refused the input (status 400), which
 * the visitor has to fix, so the Space is not asked.
 */
export type ModalStep =
  | { kind: "started"; callId: string }
  | { kind: "running" }
  | { kind: "done"; reply: string; served: string }
  | { kind: "input"; error: string }
  | { kind: "failed"; reason: string };

function parsed(
  raw: string,
): { data: Record<string, unknown>; text: Record<string, unknown> } | null {
  try {
    return { data: record(JSON.parse(raw)), text: record(parseKeepingNumberText(raw)) };
  } catch {
    return null;
  }
}

function refused(data: Record<string, unknown> | undefined, status: number): ModalStep {
  const error = data?.["error"];
  const said = typeof error === "string" && error.trim() !== "" ? error.trim() : null;
  if (status === 400)
    return { kind: "input", error: said ?? "The input was refused (status 400)." };
  return { kind: "failed", reason: said ? said.replace(/\.$/, "") : `status ${status}` };
}

/** Reads extract-modal-start's answer: 202 with a call_id means the request is running. */
export function readStart(raw: string, status: number): ModalStep {
  const body = parsed(raw);
  const callId = status === 202 ? callIdOf(body?.data["call_id"]) : null;
  return callId ? { kind: "started", callId } : refused(body?.data, status);
}

/** The line under a Modal result; the seconds keep the characters the endpoint wrote. */
export function servedText(seconds: string, waited: string | null, waitedSeconds: number): string {
  return (
    `Served by Modal on one NVIDIA L4: ${seconds} s to generate` +
    (waited !== null && waitedSeconds > WAITED_SHOWN_OVER_SECONDS
      ? `, after ${waited} s waiting for the model to load`
      : "") +
    "."
  );
}

/** Reads extract-modal-result's answer: 202 still running, 200 the result. */
export function readResult(raw: string, status: number): ModalStep {
  const body = parsed(raw);
  if (status === 202 && body) return { kind: "running" };
  const reply = body?.data["reply"];
  if (status !== 200 || !body || typeof reply !== "string") return refused(body?.data, status);
  const seconds = typeof body.text["seconds"] === "string" ? body.text["seconds"] : "?";
  const waited = body.data["waited_seconds"];
  const waitedText = body.text["waited_seconds"];
  return {
    kind: "done",
    reply,
    served: servedText(
      seconds,
      typeof waitedText === "string" ? waitedText : null,
      typeof waited === "number" ? waited : 0,
    ),
  };
}

export type ModalAnswer =
  | { ok: true; reply: string; served: string }
  /** `input`: the endpoint refused the input, so the error is shown and the Space is not asked. */
  | { ok: false; input: boolean; reason: string };

/** The line shown when the page gives up on Modal and turns to the Space. */
export function fallbackText(reason: string): string {
  return `Modal did not answer (${reason}); trying our Hugging Face Space`;
}

/**
 * The endpoint's reply in the shape of the Space's three outputs (reply text, HTML view,
 * field rows), so the result is shown by the same code. "verbatim" is whether the page
 * finds the quote in the document, as for the highlights.
 */
export function replyOutputs(reply: string, document: string): unknown[] {
  let data: Record<string, unknown>;
  let text: Record<string, unknown>;
  try {
    data = record(JSON.parse(reply));
    text = record(parseKeepingNumberText(reply));
  } catch {
    return [reply, null, []];
  }
  const rows = Object.keys(data).map((name) => {
    const entry = record(data[name]);
    const value = entry["value"];
    const evidence = typeof entry["evidence"] === "string" ? entry["evidence"] : "";
    const written = record(text[name])["value"];
    const valueJson =
      value === null || value === undefined
        ? "null"
        : typeof value === "number" && typeof written === "string"
          ? written
          : JSON.stringify(value);
    return { name, valueJson, evidence };
  });
  const found = new Set(
    findQuoteSpans(
      document,
      rows.map((r) => ({ field: r.name, quote: r.evidence })),
    ).map((s) => s.field),
  );
  return [
    reply,
    null,
    rows.map((r) => [r.name, r.valueJson, r.evidence, found.has(r.name) ? "yes" : "no"]),
  ];
}

const pause = (ms: number, signal: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason);
      return;
    }
    const stop = () => {
      clearTimeout(timer);
      reject(signal.reason);
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", stop);
      resolve();
    }, ms);
    signal.addEventListener("abort", stop, { once: true });
  });

/** Tells the endpoint to stop a request the page no longer waits for; nothing is shown. */
function cancelModal(callId: string): void {
  void fetch("/api/extract-modal-cancel", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ call_id: callId }),
    keepalive: true,
  }).catch(() => undefined);
}

/**
 * Starts groundex on Modal and asks for the result every 3 seconds, one request at a time,
 * for at most 280 seconds. Rejects only when `signal` is aborted. A started request the page
 * stops waiting for (no answer in time, a failure, the visitor cancelling) is cancelled.
 */
export async function askModal(
  input: { document: string; fields: string },
  signal: AbortSignal,
): Promise<ModalAnswer> {
  const deadline = AbortSignal.timeout(MODAL_TIMEOUT_MS);
  const either = AbortSignal.any([signal, deadline]);
  let running: string | null = null;
  const answer = (step: ModalStep): ModalAnswer =>
    step.kind === "done"
      ? { ok: true, reply: step.reply, served: step.served }
      : step.kind === "input"
        ? { ok: false, input: true, reason: step.error }
        : { ok: false, input: false, reason: step.kind === "failed" ? step.reason : "no result" };
  try {
    const started = await fetch("/api/extract-modal-start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
      signal: either,
    });
    const start = readStart(await started.text(), started.status);
    if (start.kind !== "started") return answer(start);
    running = start.callId;
    for (;;) {
      const response = await fetch(
        `/api/extract-modal-result?call_id=${encodeURIComponent(start.callId)}`,
        { cache: "no-store", signal: either },
      );
      const result = readResult(await response.text(), response.status);
      if (result.kind !== "running") {
        // With a result or a refused input the endpoint has nothing left to cancel.
        if (result.kind === "done" || result.kind === "input") running = null;
        return answer(result);
      }
      await pause(POLL_EVERY_MS, either);
    }
  } catch (error) {
    if (signal.aborted) throw error;
    return {
      ok: false,
      input: false,
      reason: deadline.aborted ? NO_ANSWER_IN_TIME : "the request failed",
    };
  } finally {
    if (running !== null) cancelModal(running);
  }
}
