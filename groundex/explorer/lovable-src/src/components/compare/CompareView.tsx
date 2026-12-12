import { Check, Unlink, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import { OutcomeBadge } from "@/components/OutcomeBadge";
import { usePrefersReducedMotion } from "@/hooks/use-reduced-motion";
import { valueText, type Example, type ExamplesFile, type Loaded } from "@/lib/explorer";
import { buildLines, findQuoteSpans, type QuoteSpan } from "@/lib/highlight";
import type { AsText } from "@/lib/number-text";
import { OUTCOME_CODES, countFullyRight } from "@/lib/outcomes";
import { cn } from "@/lib/utils";

import { DocumentPane, type MarkInfo } from "./DocumentPane";
import { ExampleRail } from "./ExampleRail";
import { FieldTable } from "./FieldTable";
import { MODEL_LABEL, type Model } from "./types";

const MODELS: Model[] = ["base", "groundex", "gold"];

function Linkified({ text }: { text: string }) {
  return (
    <>
      {text.split(/(https?:\/\/[^\s)]+)/g).map((part, i) =>
        i % 2 === 1 ? (
          <a
            key={i}
            href={part}
            target="_blank"
            rel="noopener noreferrer"
            className="break-all text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
          >
            {part}
          </a>
        ) : (
          part
        ),
      )}
    </>
  );
}

function Chip({ children }: { children: React.ReactNode }) {
  return (
    <li className="inline-flex items-center gap-1.5 rounded-sm border border-border bg-card px-2 py-1 text-xs text-foreground">
      {children}
    </li>
  );
}

function ExactChip({ label, exact }: { label: string; exact: boolean }) {
  return (
    <Chip>
      {exact ? (
        <Check className="size-3.5 text-ok" strokeWidth={2.5} aria-hidden />
      ) : (
        <X className="size-3.5 text-bad" strokeWidth={2.5} aria-hidden />
      )}
      {label} document exact: {exact ? "yes" : "no"}
    </Chip>
  );
}

function ExampleDetail({
  ex,
  exText,
  labels,
  model,
  onModel,
}: {
  ex: Example;
  exText: AsText<Example>;
  labels: Record<string, string>;
  model: Model;
  onModel: (model: Model) => void;
}) {
  const [selected, setSelected] = useState<{ field: string; n: number } | null>(null);
  const [wrap, setWrap] = useState(true);
  const containerRef = useRef<HTMLDivElement>(null);
  const reducedMotion = usePrefersReducedMotion();
  const select = (field: string) => setSelected((s) => ({ field, n: (s?.n ?? 0) + 1 }));

  const { lines, info } = useMemo(() => {
    const info: Record<string, MarkInfo> = {};
    let spans: QuoteSpan[];
    if (model === "gold") {
      spans = findQuoteSpans(
        ex.document,
        ex.fields.flatMap((f) => (f.gold ? [{ field: f.name, quote: f.gold.quote }] : [])),
      );
      ex.fields.forEach((f, i) => {
        info[f.name] = {
          value: f.gold ? valueText(f.gold.value, exText.fields[i]?.gold?.value) : null,
          outcome: null,
        };
      });
    } else {
      spans = [];
      for (const f of ex.fields) {
        const r = ex[model].fields[f.name];
        if (!r) continue;
        info[f.name] = {
          value: valueText(r.value, exText[model].fields[f.name]?.value),
          outcome: r.outcome,
        };
        if (r.quote_span)
          spans.push({ start: r.quote_span[0], end: r.quote_span[1], field: f.name });
      }
    }
    return { lines: buildLines(ex.document, spans), info };
  }, [ex, exText, model]);

  /** The quote the selected model wrote for a field, when it is not in the document verbatim. */
  const quoteNotInDocument = (field: string): string | null => {
    if (model === "gold") {
      const gold = ex.fields.find((f) => f.name === field)?.gold;
      return gold?.quote && !ex.document.includes(gold.quote) ? gold.quote : null;
    }
    const r = ex[model].fields[field];
    return r?.quote && !r.quote_span ? r.quote : null;
  };
  const notVerbatim = ex.fields.filter((f) => quoteNotInDocument(f.name) !== null).length;
  const selectedMissingQuote = selected ? quoteNotInDocument(selected.field) : null;

  // Scroll the document to the selected field's quote.
  useEffect(() => {
    const container = containerRef.current;
    if (!selected || !container) return;
    const mark = [...container.querySelectorAll<HTMLElement>("mark[data-fields]")].find((m) =>
      (m.dataset["fields"] ?? "").split(" ").includes(selected.field),
    );
    if (!mark) return;
    const c = container.getBoundingClientRect();
    const m = mark.getBoundingClientRect();
    const behavior = reducedMotion ? "auto" : "smooth";
    container.scrollTo({
      top:
        m.top - c.top + container.scrollTop - Math.max(24, (container.clientHeight - m.height) / 2),
      left: wrap ? 0 : Math.max(0, m.left - c.left + container.scrollLeft - 96),
      behavior,
    });
    if (c.top < 0 || c.bottom > window.innerHeight)
      container.scrollIntoView({ block: "nearest", behavior });
  }, [selected, model, wrap, reducedMotion]);

  const n = ex.fields.length;
  const legendCodes = [
    ...OUTCOME_CODES,
    ...Object.keys(labels).filter((c) => !OUTCOME_CODES.includes(c as never)),
  ];

  return (
    <div className="min-w-0">
      <header>
        <h2 className="font-serif text-3xl leading-tight tracking-tight text-foreground">
          {ex.title}
        </h2>
        <p className="mt-2 text-sm text-muted-foreground">
          <Linkified text={ex.source} />
        </p>
        <p className="mt-3 max-w-3xl text-base leading-relaxed text-foreground first-letter:uppercase">
          {ex.why_shown}
        </p>
        <ul className="mt-4 flex flex-wrap gap-2">
          <Chip>
            <span className="size-2 rounded-full bg-basemodel" aria-hidden />
            Base: {countFullyRight(ex.base, ex.fields)} of {n} fully right
          </Chip>
          <Chip>
            <span className="size-2 rounded-full bg-groundex" aria-hidden />
            groundex: {countFullyRight(ex.groundex, ex.fields)} of {n} fully right
          </Chip>
          <ExactChip label="Base" exact={ex.base.document_exact} />
          <ExactChip label="groundex" exact={ex.groundex.document_exact} />
        </ul>
      </header>

      <div className="mt-8 flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <span id="show-quotes" className="text-sm text-muted-foreground">
            Quotes highlighted
          </span>
          <div
            role="group"
            aria-labelledby="show-quotes"
            className="inline-flex rounded-md border border-border bg-card p-0.5"
          >
            {MODELS.map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={m === model}
                onClick={() => onModel(m)}
                className={cn(
                  "rounded-sm px-3 py-1.5 text-sm transition-colors",
                  m === model
                    ? m === "base"
                      ? "bg-basemodel text-primary-foreground"
                      : "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                {MODEL_LABEL[m]}
              </button>
            ))}
          </div>
        </div>
        <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-muted-foreground">
          <input
            type="checkbox"
            checked={wrap}
            onChange={(e) => setWrap(e.target.checked)}
            className="size-4 accent-(--primary)"
          />
          Wrap long lines
        </label>
      </div>

      <div className="mt-4 grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="min-w-0 xl:sticky xl:top-4 xl:self-start">
          <DocumentPane
            containerRef={containerRef}
            lines={lines}
            info={info}
            labels={labels}
            wrap={wrap}
            selectedField={selected?.field ?? null}
            pulseKey={selected?.n ?? 0}
            onSelect={select}
          />
        </div>
        <div className="min-w-0 space-y-4">
          <FieldTable
            ex={ex}
            exText={exText}
            labels={labels}
            model={model}
            selectedField={selected?.field ?? null}
            onSelect={select}
          />
          {selected && selectedMissingQuote !== null ? (
            <div
              role="status"
              className="rounded-lg border border-warn bg-warn-soft p-4 text-sm text-foreground"
            >
              <p className="flex items-start gap-2 font-medium text-warn">
                <Unlink className="mt-0.5 size-4 shrink-0" aria-hidden />
                This quote is not in the document verbatim:
              </p>
              <p className="mt-2 font-mono text-xs text-muted-foreground">
                {selected.field} · {MODEL_LABEL[model]}
              </p>
              <blockquote className="mt-1 font-mono text-xs leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere]">
                {selectedMissingQuote}
              </blockquote>
            </div>
          ) : notVerbatim > 0 ? (
            <p className="text-sm leading-relaxed text-muted-foreground">
              {notVerbatim} of the quotes for {MODEL_LABEL[model]}{" "}
              {notVerbatim === 1 ? "is" : "are"} not in the document verbatim, so{" "}
              {notVerbatim === 1 ? "it has" : "they have"} no highlight. Select a field to read what
              was written.
            </p>
          ) : null}
        </div>
      </div>

      <section aria-labelledby="legend" className="mt-8 border-t border-border pt-5">
        <h3
          id="legend"
          className="text-xs font-medium tracking-wide text-muted-foreground uppercase"
        >
          Outcomes
        </h3>
        <ul className="mt-3 flex flex-wrap gap-2">
          {legendCodes.map((code) => (
            <li key={code}>
              <OutcomeBadge outcome={code} labels={labels} />
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export function CompareView({
  loaded,
  id,
  model,
  onModel,
}: {
  loaded: Loaded<ExamplesFile>;
  id: string | undefined;
  model: Model;
  onModel: (model: Model) => void;
}) {
  const { data, text } = loaded;
  const found = data.examples.findIndex((e) => e.id === id);
  const index = found >= 0 ? found : 0;
  const ex = data.examples[index];
  const exText = text.examples[index];
  if (!ex || !exText) {
    return <p className="text-sm text-muted-foreground">examples.json has no examples.</p>;
  }
  return (
    <div className="grid gap-8 lg:grid-cols-[264px_minmax(0,1fr)]">
      <ExampleRail examples={data.examples} selectedId={ex.id} model={model} />
      <ExampleDetail
        key={ex.id}
        ex={ex}
        exText={exText}
        labels={data.outcomes}
        model={model}
        onModel={onModel}
      />
    </div>
  );
}
