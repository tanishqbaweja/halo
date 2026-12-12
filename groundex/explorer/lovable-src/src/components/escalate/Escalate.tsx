import { Check, CircleDashed, Eye, LoaderCircle, Send } from "lucide-react";
import { useEffect, useState } from "react";

import { JsonView } from "@/components/data/JsonView";
import {
  flaggedText,
  readAsked,
  readCascadeStart,
  readEscalation,
  type CascadeStart,
  type Escalation,
  type EscalatedRow,
} from "@/lib/escalate";
import { cn } from "@/lib/utils";

type Start = { kind: "loading" } | { kind: "failed"; message: string } | CascadeStart;
type Answer =
  | { kind: "asking" }
  | { kind: "error"; message: string }
  | { kind: "done"; escalation: Escalation; otherReply: string; usage: string };

const MUTED = "max-w-3xl text-sm leading-relaxed text-muted-foreground";
const JSON_BOX =
  "max-h-[60vh] overflow-auto border-t border-border p-4 font-mono text-[12.5px] leading-relaxed text-foreground";

function Value({ shown }: { shown: string | null }) {
  return shown === null ? (
    <span className="text-muted-foreground">—</span>
  ) : (
    <span className="font-mono text-xs [overflow-wrap:anywhere]">{shown}</span>
  );
}

function OtherCheck({ row }: { row: EscalatedRow }) {
  const accepted = row.otherStatus === "accepted";
  const review = row.otherStatus === "review";
  const Icon = accepted ? Check : review ? Eye : CircleDashed;
  return (
    <span
      className={cn(
        "inline-flex items-start gap-1 rounded-sm px-1.5 py-0.5 text-xs leading-snug",
        accepted
          ? "bg-ok-soft text-ok"
          : review
            ? "bg-warn-soft text-warn"
            : "border border-border bg-secondary text-muted-foreground",
      )}
    >
      <Icon className="mt-0.5 size-3 shrink-0" strokeWidth={2.5} aria-hidden />
      {accepted
        ? `accepted: ${row.otherReason}`
        : review
          ? `sent to review: ${row.otherReason}`
          : row.otherReason}
    </span>
  );
}

function Answered({ answer, replySource }: {
  answer: Extract<Answer, { kind: "done" }>;
  replySource: "groundex" | "this reply";
}) {
  const { escalation, otherReply, usage } = answer;
  const tiles = [
    { label: "Flagged fields swapped (the registered rule)", value: escalation.fieldLevel },
    { label: "Whole document from DeepSeek", value: escalation.documentLevel },
  ];
  return (
    <div className="mt-6 space-y-6">
      {escalation.otherParsed ? null : (
        <p role="alert" className="text-sm text-foreground">
          DeepSeek's reply could not be read as a JSON object.
        </p>
      )}
      <div className="relative overflow-auto rounded-lg border border-border">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <caption className="sr-only">The flagged fields, from {replySource} and from DeepSeek</caption>
          <thead>
            <tr className="border-b border-border text-left text-xs font-medium text-muted-foreground">
              {[
                "Field",
                replySource === "this reply"
                  ? "This reply's value and why it was flagged"
                  : "groundex's value and why it was flagged",
                "DeepSeek's value",
                "DeepSeek's quote check",
              ].map((h) => (
                <th key={h} scope="col" className="px-3 py-2.5">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {escalation.rows.map((row, i) => (
              <tr
                key={`${row.name}-${i}`}
                className="border-b border-border align-top last:border-b-0"
              >
                <th
                  scope="row"
                  className="px-3 py-2.5 text-left font-mono text-xs font-medium whitespace-nowrap"
                >
                  {row.name}
                </th>
                <td className="px-3 py-2.5">
                  <Value shown={row.ownValueText} />
                  <p className="mt-1 text-xs text-muted-foreground">{row.ownReason}</p>
                </td>
                <td className="min-w-[7.5rem] px-3 py-2.5">
                  <Value shown={row.otherValueText} />
                </td>
                <td className="w-[17rem] px-3 py-2.5">
                  <OtherCheck row={row} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <dl className="grid gap-4 sm:grid-cols-2">
        {tiles.map((t) => (
          <div key={t.label} className="min-w-0 rounded-lg border border-border bg-card p-4">
            <dt className="text-sm text-muted-foreground">{t.label}</dt>
            <dd className="mt-1 font-serif text-3xl tracking-tight text-foreground tabular-nums">
              {t.value}
            </dd>
            <dd className="mt-1 text-xs text-muted-foreground">
              answered fields accepted by the quote check
            </dd>
          </div>
        ))}
      </dl>

      <div className="space-y-3">
        <details className="rounded-lg border border-border bg-card">
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-foreground">
            Merged reply (JSON)
          </summary>
          <JsonView raw={escalation.mergedReply} className={JSON_BOX} />
        </details>
        <details className="rounded-lg border border-border bg-card">
          <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-foreground">
            DeepSeek's reply (JSON)
          </summary>
          <JsonView raw={otherReply} className={JSON_BOX} />
        </details>
      </div>

      <p className={MUTED}>{usage}</p>
    </div>
  );
}

/**
 * Under a reply: runs the cascade rule of groundex/quote_check.py on it and, when the rule
 * flags a field, offers to ask an API model. Give it a `key` so a new reply starts afresh.
 */
export function Escalate({
  document,
  fieldsText,
  reply,
  replySource = "groundex",
}: {
  document: string;
  fieldsText: string;
  reply: string;
  replySource?: "groundex" | "this reply";
}) {
  const [start, setStart] = useState<Start>({ kind: "loading" });
  const [answer, setAnswer] = useState<Answer | null>(null);

  useEffect(() => {
    let live = true;
    void (async () => {
      try {
        // Pyodide only runs in the browser, and only once there is a reply to check.
        const { loadChecker } = await import("@/lib/pyodide-checker");
        const checker = await loadChecker();
        const read = readCascadeStart(checker.cascade(document, fieldsText, reply));
        if (live) setStart(read);
      } catch (error) {
        if (live) {
          setStart({
            kind: "failed",
            message: error instanceof Error ? error.message : String(error),
          });
        }
      }
    })();
    return () => {
      live = false;
    };
  }, [document, fieldsText, reply]);

  if (start.kind === "loading") {
    return (
      <p role="status" className={cn(MUTED, "mt-8 flex items-center gap-2")}>
        <LoaderCircle
          className="size-4 shrink-0 animate-spin text-primary motion-reduce:animate-none"
          aria-hidden
        />
        Loading the checker (Python in your browser, about 10 MB, once)...
      </p>
    );
  }
  if (start.kind === "failed" || start.kind === "error") {
    return (
      <p className={cn(MUTED, "mt-8 [overflow-wrap:anywhere]")}>
        The cascade rule could not be run on this reply: {start.message}
      </p>
    );
  }
  if (!start.escalated) {
    return (
      <p className={cn(MUTED, "mt-8")}>
        The quote check flagged no field, so under the cascade rule this document stays on your
        machine. A passing quote is not proof: on 22 specimen forms the check accepted 7 of
        groundex's 9 wrong values.
      </p>
    );
  }

  const ask = async () => {
    setAnswer({ kind: "asking" });
    try {
      const { loadChecker } = await import("@/lib/pyodide-checker");
      const checker = await loadChecker();
      const messages: unknown = JSON.parse(checker.messages(document, fieldsText));
      if (!Array.isArray(messages)) {
        const error = (messages as { error?: unknown } | null)?.error;
        throw new Error(typeof error === "string" ? error : "The prompt could not be built.");
      }
      const response = await fetch("/api/escalate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ messages }),
      });
      const asked = readAsked(await response.text(), response.ok);
      if (!asked.ok) {
        setAnswer({ kind: "error", message: asked.error });
        return;
      }
      const escalation = readEscalation(
        checker.cascade(document, fieldsText, reply, asked.text),
        checker.check(document, fieldsText, reply),
        start.reviewFields,
        document,
      );
      setAnswer({ kind: "done", escalation, otherReply: asked.text, usage: asked.usage });
    } catch (error) {
      setAnswer({ kind: "error", message: error instanceof Error ? error.message : String(error) });
    }
  };

  return (
    <section
      aria-labelledby="escalate"
      className="mt-8 rounded-lg border border-border bg-card p-5 sm:p-6"
    >
      <h3 id="escalate" className="font-serif text-xl tracking-tight text-foreground">
        Ask an API model about the flagged fields
      </h3>
      <p className="mt-3 max-w-3xl text-sm leading-relaxed [overflow-wrap:anywhere] text-foreground">
        {flaggedText(start.reviewFields)}
      </p>
      <p className="mt-3 max-w-3xl text-sm leading-relaxed text-foreground">
        In our registered replay of saved replies (20261211-cascade), sending only the documents the
        check flags to DeepSeek-V4.1-Flash got 16 of 22 specimen forms fully right when the whole
        flagged document was sent (14 when only the flagged fields were swapped), as many as sending
        all 22, while 13 forms stayed local.
      </p>
      <p className={cn(MUTED, "mt-3")}>
        This sends the document and the field list to DeepSeek-V4.1-Flash through OpenRouter, from a
        small server function (at most 50 requests a day and 500 in all, for everyone).
      </p>
      {answer?.kind === "done" ? null : (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => void ask()}
            disabled={answer?.kind === "asking"}
            className="inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 disabled:pointer-events-none disabled:opacity-60"
          >
            <Send className="size-4" aria-hidden />
            Ask DeepSeek-V4.1-Flash
          </button>
          <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
            {answer?.kind === "asking" ? (
              <>
                <LoaderCircle
                  className="size-4 shrink-0 animate-spin text-primary motion-reduce:animate-none"
                  aria-hidden
                />
                Asking...
              </>
            ) : null}
          </p>
        </div>
      )}
      {answer?.kind === "error" ? (
        <p role="alert" className="mt-4 text-sm [overflow-wrap:anywhere] text-bad">
          {answer.message}
        </p>
      ) : null}
      {answer?.kind === "done" ? <Answered answer={answer} replySource={replySource} /> : null}
    </section>
  );
}
