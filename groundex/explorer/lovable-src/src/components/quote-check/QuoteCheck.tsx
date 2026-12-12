import { Check, CircleDashed, Eye, LoaderCircle, ScanSearch } from "lucide-react";
import { useId, useState } from "react";

import { Escalate } from "@/components/escalate/Escalate";
import { BatchCheck } from "@/components/quote-check/BatchCheck";
import { QueryBlock } from "@/components/site/Page";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useExamples } from "@/lib/explorer";
import { buildLines } from "@/lib/highlight";
import {
  exampleReplyText,
  QUOTE_CHECK_SOURCE_URL,
  readCheckResult,
  verdictText,
  type CheckedField,
  type CheckOutcome,
  type CheckStatus,
} from "@/lib/quote-check";
import { presetFieldsText } from "@/lib/try-it";
import { cn } from "@/lib/utils";

const BUTTON =
  "inline-flex items-center rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium text-foreground transition-colors hover:border-primary hover:text-primary disabled:pointer-events-none disabled:opacity-60";
const TEXTAREA =
  "block h-[380px] w-full resize-y rounded-lg border border-border bg-card p-3 font-mono text-[12.5px] leading-relaxed text-foreground placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden";
const LINK =
  "text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary";

const VERDICT: Record<CheckStatus, { icon: typeof Check; className: string }> = {
  accepted: { icon: Check, className: "bg-ok-soft text-ok" },
  review: { icon: Eye, className: "bg-warn-soft text-warn" },
  null: {
    icon: CircleDashed,
    className: "border border-border bg-secondary text-muted-foreground",
  },
};

type Busy = "loading" | "checking";
interface Checked {
  /** The document as it was checked. */
  document: string;
  fields: string;
  reply: string;
  outcome: CheckOutcome;
}

function Input({
  label,
  value,
  onChange,
  placeholder,
  readOnly,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  readOnly: boolean;
}) {
  const id = useId();
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-foreground">
        {label}
      </label>
      <textarea
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        readOnly={readOnly}
        spellCheck={false}
        placeholder={placeholder}
        className={TEXTAREA}
      />
    </div>
  );
}

function VerdictBadge({ field }: { field: CheckedField }) {
  const { icon: Icon, className } = VERDICT[field.status];
  return (
    <span
      className={cn(
        "inline-flex items-start gap-1 rounded-sm px-1.5 py-0.5 text-xs leading-snug",
        className,
      )}
    >
      <Icon className="mt-0.5 size-3 shrink-0" strokeWidth={2.5} aria-hidden />
      {verdictText(field)}
    </span>
  );
}

function Results({ document, outcome }: { document: string; outcome: CheckOutcome }) {
  if (outcome.kind !== "checked") {
    return (
      <div
        role="alert"
        className="max-w-3xl rounded-lg border border-border bg-card p-5 text-sm leading-relaxed text-foreground"
      >
        {outcome.kind === "error" ? (
          <p className="font-mono text-[13px] [overflow-wrap:anywhere] whitespace-pre-wrap">
            {outcome.message}
          </p>
        ) : (
          <p>The reply could not be read as a JSON object, so no field was checked.</p>
        )}
      </div>
    );
  }

  const { fields, summary, extraKeys } = outcome;
  const statusOf = new Map(fields.map((f) => [f.name, f.status]));
  const lines = buildLines(
    document,
    fields.flatMap((f) => (f.span ? [{ start: f.span[0], end: f.span[1], field: f.name }] : [])),
  );
  const gutter = `${String(lines.length).length + 1.5}ch`;
  const counts = [
    { label: "Answered", value: summary.answered },
    { label: "Accepted", value: summary.accepted },
    { label: "Sent to review", value: summary.review },
    { label: "Null", value: summary.null },
  ];

  return (
    <div>
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {counts.map((c) => (
          <div key={c.label} className="rounded-lg border border-border bg-card p-4">
            <dt className="text-sm text-muted-foreground">{c.label}</dt>
            <dd className="mt-1 font-serif text-3xl tracking-tight text-foreground tabular-nums">
              {c.value}
            </dd>
          </div>
        ))}
      </dl>

      <div className="relative mt-6 overflow-auto rounded-lg border border-border bg-card">
        <table className="w-full min-w-[720px] border-collapse text-sm">
          <caption className="sr-only">The verdict for each field</caption>
          <thead>
            <tr className="border-b border-border text-left text-xs font-medium text-muted-foreground">
              {["Field", "Value", "Quote", "Verdict"].map((h) => (
                <th key={h} scope="col" className="px-3 py-2.5">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {fields.map((f, i) => (
              <tr
                key={`${f.name}-${i}`}
                className="border-b border-border align-top last:border-b-0"
              >
                <th
                  scope="row"
                  className="px-3 py-2.5 text-left font-mono text-xs font-medium whitespace-nowrap"
                >
                  {f.name}
                </th>
                <td className="min-w-[7.5rem] px-3 py-2.5">
                  {f.valueText === null ? (
                    <span className="text-muted-foreground">—</span>
                  ) : (
                    <span className="font-mono text-xs [overflow-wrap:anywhere]">
                      {f.valueText}
                    </span>
                  )}
                </td>
                <td className="px-3 py-2.5">
                  {f.status !== "null" && f.evidence ? (
                    <p className="font-mono text-xs leading-relaxed [overflow-wrap:anywhere] whitespace-pre-wrap">
                      {f.evidence}
                    </p>
                  ) : (
                    <span className="text-muted-foreground">—</span>
                  )}
                </td>
                <td className="w-[17rem] px-3 py-2.5">
                  <VerdictBadge field={f} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {extraKeys.length > 0 ? (
        <p className="mt-3 text-sm text-muted-foreground">
          In the reply but not in the field list:{" "}
          <span className="font-mono text-xs text-foreground">{extraKeys.join(", ")}</span>
        </p>
      ) : null}

      <p className="mt-8 mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
        <span className="font-medium text-foreground">Document</span>
        <span>
          <mark className="mark-pen mark-ok px-1 text-inherit">accepted quote</mark>
        </span>
        <span>
          <mark className="mark-pen mark-warn px-1 text-inherit">quote sent to review</mark>
        </span>
      </p>
      <div
        tabIndex={0}
        role="region"
        aria-label="Document with the quotes highlighted"
        className="max-h-[70vh] overflow-auto rounded-lg border border-border bg-card py-3 font-mono text-[12.5px] leading-[1.7] text-foreground"
      >
        {lines.map((line) => (
          <div key={line.number} className="flex">
            <span
              aria-hidden
              style={{ width: gutter }}
              className="shrink-0 border-r border-border pr-2 text-right text-muted-foreground/70 select-none"
            >
              {line.number}
            </span>
            <span className="min-h-[1.7em] min-w-0 flex-1 [overflow-wrap:anywhere] px-3 whitespace-pre-wrap">
              {line.segments.map((seg) => {
                if (seg.fields.length === 0) return <span key={seg.start}>{seg.text}</span>;
                const review = seg.fields.some((name) => statusOf.get(name) === "review");
                return (
                  <Tooltip key={seg.start}>
                    <TooltipTrigger asChild>
                      <mark
                        data-status={review ? "review" : "accepted"}
                        className={cn("mark-pen text-inherit", review ? "mark-warn" : "mark-ok")}
                      >
                        {seg.text}
                      </mark>
                    </TooltipTrigger>
                    <TooltipContent className="max-w-xs border border-border bg-card p-3 font-mono text-xs font-medium text-foreground shadow-sm">
                      <ul className="space-y-1">
                        {seg.fields.map((name) => (
                          <li key={name}>{name}</li>
                        ))}
                      </ul>
                    </TooltipContent>
                  </Tooltip>
                );
              })}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function QuoteCheck() {
  const examples = useExamples();
  const [document, setDocument] = useState("");
  const [fields, setFields] = useState("");
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState<Busy | null>(null);
  const [checked, setChecked] = useState<Checked | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const run = async () => {
    const sent = { document, fields, reply };
    setChecked(null);
    setLoadError(null);
    setBusy("loading");
    try {
      // Loaded here, when first needed: Pyodide only runs in the browser.
      const { loadChecker } = await import("@/lib/pyodide-checker");
      const { check } = await loadChecker();
      setBusy("checking");
      // Lets the status line paint before Python holds the page for a moment.
      await new Promise((resolve) => setTimeout(resolve, 0));
      const raw = check(sent.document, sent.fields, sent.reply);
      setChecked({ ...sent, outcome: readCheckResult(raw, sent.document) });
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : String(error));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <QueryBlock
          query={examples}
          file="examples.json"
          skeleton={
            <span className="flex max-w-full flex-wrap gap-2">
              <Skeleton className="h-8 w-52" />
              <Skeleton className="h-8 w-52" />
            </span>
          }
        >
          {(e) => {
            const ex = e.data.examples[0];
            const exText = e.text.examples[0];
            if (!ex || !exText) return null;
            return (["groundex", "base"] as const).map((model) => (
              <button
                key={model}
                type="button"
                disabled={busy !== null}
                title={ex.title}
                onClick={() => {
                  setDocument(ex.document);
                  setFields(presetFieldsText(ex.fields));
                  setReply(exampleReplyText(ex.fields, ex[model].fields, exText[model].fields));
                  setChecked(null);
                  setLoadError(null);
                }}
                className={BUTTON}
              >
                {model === "groundex" ? "Example: groundex's reply" : "Example: base model's reply"}
              </button>
            ));
          }}
        </QueryBlock>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,3fr)_minmax(0,4fr)]">
        <Input
          label="Document"
          value={document}
          onChange={setDocument}
          readOnly={busy !== null}
          placeholder="Paste the document as plain text or Markdown"
        />
        <Input
          label="Fields"
          value={fields}
          onChange={setFields}
          readOnly={busy !== null}
          placeholder="one per line, name (type): description; types string, number, integer, date, enum[a|b]"
        />
        <Input
          label="Reply"
          value={reply}
          onChange={setReply}
          readOnly={busy !== null}
          placeholder={'a JSON object, each field {"value": ..., "evidence": "..."} or null'}
        />
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void run()}
          disabled={busy !== null}
          className="inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 disabled:pointer-events-none disabled:opacity-60"
        >
          <ScanSearch className="size-4" aria-hidden />
          Check quotes
        </button>
        <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
          {busy ? (
            <>
              <LoaderCircle
                className="size-4 shrink-0 animate-spin text-primary motion-reduce:animate-none"
                aria-hidden
              />
              <span>
                {busy === "loading"
                  ? "Loading the checker (Python in your browser, about 10 MB, once)..."
                  : "Checking"}
              </span>
            </>
          ) : null}
        </p>
      </div>

      {loadError !== null ? (
        <div
          role="alert"
          className="mt-8 max-w-3xl rounded-lg border border-bad bg-card p-5 text-sm leading-relaxed text-foreground"
        >
          <p className="font-medium">
            The checker could not be loaded. Press Check quotes to try again.
          </p>
          <p className="mt-2 font-mono text-xs [overflow-wrap:anywhere] whitespace-pre-wrap text-muted-foreground">
            {loadError}
          </p>
        </div>
      ) : null}

      {checked ? (
        <section aria-labelledby="result" className="mt-10 border-t border-border pt-10">
          <h2 id="result" className="mb-6 font-serif text-3xl tracking-tight text-foreground">
            Result
          </h2>
          <Results document={checked.document} outcome={checked.outcome} />
          {checked.outcome.kind === "error" ? null : (
            <Escalate
              document={checked.document}
              fieldsText={checked.fields}
              reply={checked.reply}
              replySource="this reply"
            />
          )}
        </section>
      ) : null}

      <BatchCheck />

      <p className="mt-12 max-w-3xl border-t border-border pt-6 text-sm leading-relaxed text-muted-foreground">
        This runs{" "}
        <a href={QUOTE_CHECK_SOURCE_URL} target="_blank" rel="noopener noreferrer" className={LINK}>
          groundex/quote_check.py
        </a>{" "}
        from our public repository in your browser (Pyodide); nothing you paste leaves the page.
        Passing is not proof: on our 22 real documents the rule accepted 7 of groundex's 9 wrong
        values, so it narrows review rather than replacing it. It also has known gaps: numbers are
        matched without their sign, dates without checking the order of day and month, and an enum
        value only has to be one of the field's options. The same check from Python:{" "}
        <code className="font-mono text-[12.5px] [overflow-wrap:anywhere] text-foreground">
          python -m groundex.quote_check --document doc.md --fields fields.txt --reply reply.json
        </code>
      </p>
    </div>
  );
}
