import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

import { usePrefersReducedMotion } from "@/hooks/use-reduced-motion";
import { valueText, type Example } from "@/lib/explorer";
import { buildLines, withoutTags } from "@/lib/highlight";
import type { AsText } from "@/lib/number-text";
import { cn } from "@/lib/utils";

const EXCERPT_LINES = 26;
const STEP_MS = 1800;

const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);

/** An excerpt of one document beside groundex's answer, stepping through its verbatim quotes. */
export function EvidenceTrail({ ex, exText }: { ex: Example; exText: AsText<Example> }) {
  // Shown without HTML tags; each quote span is moved to the same words in the shown text.
  const { excerpt, spans } = useMemo(() => {
    const shown = withoutTags(ex.document);
    const text = shown.text.split("\n").slice(0, EXCERPT_LINES).join("\n");
    const moved = new Map<string, [number, number]>();
    for (const f of ex.fields) {
      const r = ex.groundex.fields[f.name];
      if (r?.outcome !== "correct" || !r.quote_span) continue;
      const start = shown.at(r.quote_span[0]);
      const end = shown.at(r.quote_span[1]);
      // Fields groundex got right whose quote lies inside the excerpt.
      if (start >= 0 && end > start && end <= text.length) moved.set(f.name, [start, end]);
    }
    return { excerpt: text, spans: moved };
  }, [ex]);
  const steps = useMemo(
    () => ex.fields.map((f) => f.name).filter((name) => spans.has(name)),
    [ex, spans],
  );

  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const reducedMotion = usePrefersReducedMotion();
  const active = steps.length > 0 ? steps[index % steps.length] : undefined;
  const span = active ? (spans.get(active) ?? null) : null;

  useEffect(() => {
    if (paused || reducedMotion || steps.length < 2) return;
    const timer = window.setInterval(() => setIndex((i) => (i + 1) % steps.length), STEP_MS);
    return () => window.clearInterval(timer);
  }, [paused, reducedMotion, steps.length]);

  const lines = useMemo(
    () =>
      buildLines(excerpt, span && active ? [{ start: span[0], end: span[1], field: active }] : []),
    [excerpt, span, active],
  );

  const wrapRef = useRef<HTMLDivElement>(null);
  const docRef = useRef<HTMLDivElement>(null);
  const jsonRef = useRef<HTMLDivElement>(null);
  const [connector, setConnector] = useState<{
    d: string;
    from: [number, number];
    to: [number, number];
  } | null>(null);

  const measure = useCallback(() => {
    const wrap = wrapRef.current;
    const doc = docRef.current;
    const json = jsonRef.current;
    const mark = doc?.querySelector<HTMLElement>("mark");
    const row = json?.querySelector<HTMLElement>("[data-active='true']");
    if (!wrap || !doc || !json || !mark || !row) {
      setConnector(null);
      return;
    }
    const w = wrap.getBoundingClientRect();
    const d = doc.getBoundingClientRect();
    const j = json.getBoundingClientRect();
    const m = mark.getBoundingClientRect();
    const r = row.getBoundingClientRect();
    const y2 = r.top + r.height / 2 - w.top;
    if (j.left >= d.right - 1) {
      // Side by side: from the excerpt's right edge to the JSON card's left edge.
      const x1 = d.right - w.left;
      const y1 = clamp(m.top + m.height / 2, d.top + 10, d.bottom - 10) - w.top;
      const x2 = j.left - w.left;
      const mid = (x1 + x2) / 2;
      setConnector({ d: `M${x1} ${y1}H${mid}V${y2}H${x2}`, from: [x1, y1], to: [x2, y2] });
    } else {
      // Stacked: down from the excerpt, along the JSON card's left lane, to the line.
      const x = j.left - w.left + 14;
      const y1 = d.bottom - w.top;
      setConnector({ d: `M${x} ${y1}V${y2}H${x + 10}`, from: [x, y1], to: [x + 10, y2] });
    }
  }, []);

  useLayoutEffect(() => {
    const doc = docRef.current;
    const mark = doc?.querySelector<HTMLElement>("mark");
    if (doc && mark) {
      const d = doc.getBoundingClientRect();
      const m = mark.getBoundingClientRect();
      doc.scrollTop = Math.max(
        0,
        m.top - d.top + doc.scrollTop - (doc.clientHeight - m.height) / 2,
      );
    }
    measure();
  }, [active, measure]);

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => measure());
    observer.observe(wrap);
    void document.fonts?.ready.then(() => measure());
    return () => observer.disconnect();
  }, [measure]);

  return (
    <figure>
      <div
        ref={wrapRef}
        className="relative grid gap-5 sm:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] sm:items-center sm:gap-6"
        onMouseEnter={() => setPaused(true)}
        onMouseLeave={() => setPaused(false)}
        onFocus={() => setPaused(true)}
        onBlur={() => setPaused(false)}
      >
        <div
          ref={docRef}
          onScroll={measure}
          tabIndex={0}
          role="region"
          aria-label={`Excerpt of the document: ${ex.title}`}
          className="h-[340px] overflow-y-auto rounded-lg border border-border bg-card px-4 py-3 font-mono text-[10.5px] leading-[1.65] text-foreground shadow-[0_1px_0_0_var(--border)] sm:h-[420px]"
        >
          {lines.map((line) => (
            <div
              key={line.number}
              className="min-h-[1.65em] whitespace-pre-wrap [overflow-wrap:anywhere]"
            >
              {line.segments.map((seg) =>
                seg.fields.length > 0 ? (
                  <mark key={seg.start} className="mark-pen mark-ok">
                    {seg.text}
                  </mark>
                ) : (
                  <span key={seg.start}>{seg.text}</span>
                ),
              )}
            </div>
          ))}
        </div>

        <div
          ref={jsonRef}
          className="rounded-lg border border-border bg-card py-3 font-mono text-[11px] leading-[1.7] text-foreground"
        >
          <div className="pl-6 text-muted-foreground">{"{"}</div>
          {ex.fields.map((f, i) => {
            const result = ex.groundex.fields[f.name];
            const shown = result
              ? valueText(result.value, exText.groundex.fields[f.name]?.value)
              : null;
            const printed =
              shown === null
                ? "null"
                : typeof result?.value === "string"
                  ? JSON.stringify(shown)
                  : shown;
            const isActive = f.name === active;
            const stepIndex = steps.indexOf(f.name);
            const content = (
              <>
                <span className="text-muted-foreground">"{f.name}":</span>{" "}
                <span
                  className={cn(
                    "[overflow-wrap:anywhere]",
                    shown === null && "text-muted-foreground",
                  )}
                >
                  {printed}
                  {i < ex.fields.length - 1 ? "," : ""}
                </span>
              </>
            );
            const rowClass = cn(
              "block w-full border-l-2 border-transparent py-px pr-3 pl-12 -indent-3 text-left",
              isActive && "border-ok bg-ok/15",
            );
            return stepIndex >= 0 ? (
              <button
                key={f.name}
                type="button"
                data-active={isActive}
                aria-pressed={isActive}
                onClick={() => setIndex(stepIndex)}
                className={cn(
                  rowClass,
                  "cursor-pointer hover:bg-secondary",
                  isActive && "hover:bg-ok/15",
                )}
              >
                {content}
              </button>
            ) : (
              <div key={f.name} className={rowClass}>
                {content}
              </div>
            );
          })}
          <div className="pl-6 text-muted-foreground">{"}"}</div>
        </div>

        {connector ? (
          <svg
            className="pointer-events-none absolute inset-0 size-full overflow-visible"
            aria-hidden
          >
            <path d={connector.d} fill="none" stroke="var(--ok)" strokeWidth={1} />
            <circle cx={connector.from[0]} cy={connector.from[1]} r={2.5} fill="var(--ok)" />
            <circle cx={connector.to[0]} cy={connector.to[1]} r={2.5} fill="var(--ok)" />
          </svg>
        ) : null}
      </div>
      <figcaption className="mt-3 text-sm text-muted-foreground">{ex.title}</figcaption>
    </figure>
  );
}
