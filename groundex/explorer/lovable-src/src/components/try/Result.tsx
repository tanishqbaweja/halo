import { Check, CircleDashed, Unlink } from "lucide-react";
import { useRef, useState } from "react";

import { JsonView } from "@/components/data/JsonView";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { usePrefersReducedMotion } from "@/hooks/use-reduced-motion";
import { buildLines, findQuoteSpans } from "@/lib/highlight";
import { fieldRows, valueShown, type FieldRow } from "@/lib/try-it";
import { cn } from "@/lib/utils";

export interface Reply {
  /** The document as it was sent. */
  document: string;
  /** The field lines as they were sent. */
  fields: string;
  /** The Space's outputs: the reply as JSON text, an HTML view, the field rows. */
  outputs: unknown[];
  /** Set when Modal answered: the line saying how it was served. */
  served?: string;
}

function Value({ shown }: { shown: string | null }) {
  return shown === null ? (
    <span className="text-muted-foreground italic">
      — <span className="text-xs">not stated</span>
    </span>
  ) : (
    <span className="font-mono text-xs [overflow-wrap:anywhere]">{shown}</span>
  );
}

function VerbatimBadge({ verbatim }: { verbatim: boolean }) {
  const Icon = verbatim ? Check : Unlink;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-sm px-1.5 py-0.5 text-xs leading-snug whitespace-nowrap",
        verbatim ? "bg-ok-soft text-ok" : "bg-warn-soft text-warn",
      )}
    >
      <Icon className="size-3 shrink-0" strokeWidth={2.5} aria-hidden />
      {verbatim ? "verbatim" : "not found verbatim"}
    </span>
  );
}

export function Result({ reply, fieldsOnly = false }: { reply: Reply; fieldsOnly?: boolean }) {
  const reducedMotion = usePrefersReducedMotion();
  const pane = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState<{ field: string; n: number } | null>(null);

  const rows = fieldRows(reply.outputs[2]);
  const byField = new Map<string, FieldRow>(rows.map((r) => [r.field, r]));
  const spans = findQuoteSpans(
    reply.document,
    rows.map((r) => ({ field: r.field, quote: r.evidence })),
  );
  // Without the document pane there is nothing to scroll to.
  const inDocument = new Set(fieldsOnly ? [] : spans.map((s) => s.field));
  const lines = buildLines(reply.document, spans);
  const gutter = `${String(lines.length).length + 1.5}ch`;
  const raw =
    typeof reply.outputs[0] === "string" ? reply.outputs[0] : JSON.stringify(reply.outputs[0]);

  const select = (field: string) => {
    setSelected((s) => ({ field, n: (s?.n ?? 0) + 1 }));
    const container = pane.current;
    if (!container) return;
    const mark = [...container.querySelectorAll<HTMLElement>("mark[data-fields]")].find((m) =>
      (m.dataset["fields"] ?? "").split(" ").includes(field),
    );
    const behavior = reducedMotion ? "auto" : "smooth";
    if (mark) {
      container.scrollTo({
        top: mark.offsetTop - container.clientHeight / 2,
        behavior,
      });
    }
    container.scrollIntoView({ block: "nearest", behavior });
  };

  return (
    <div>
      <div
        className={cn("grid gap-6", !fieldsOnly && "lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]")}
      >
        <div
          ref={pane}
          hidden={fieldsOnly}
          tabIndex={0}
          role="region"
          aria-label="Document with the evidence highlighted"
          className={cn(
            "relative max-h-[70vh] overflow-auto rounded-lg border border-border bg-card py-3 font-mono text-[12.5px] leading-[1.7] text-foreground lg:sticky lg:top-4",
            fieldsOnly && "hidden",
          )}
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
                  const active = selected !== null && seg.fields.includes(selected.field);
                  return (
                    <Tooltip key={`${seg.start}-${active ? selected.n : ""}`}>
                      <TooltipTrigger asChild>
                        <mark
                          data-fields={seg.fields.join(" ")}
                          className={cn("mark-pen mark-ok text-inherit", active && "mark-active")}
                        >
                          {seg.text}
                        </mark>
                      </TooltipTrigger>
                      <TooltipContent className="max-w-xs border border-border bg-card p-3 font-sans text-foreground shadow-sm">
                        <ul className="space-y-3">
                          {seg.fields.map((name) => (
                            <li key={name} className="space-y-1">
                              <div className="font-mono text-xs font-medium">{name}</div>
                              <Value shown={valueShown(byField.get(name)?.valueJson ?? "null")} />
                            </li>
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

        <div className="relative min-w-0 self-start overflow-auto rounded-lg border border-border bg-card">
          <table className="w-full border-collapse text-sm">
            <caption className="sr-only">Fields returned by groundex</caption>
            <thead>
              <tr className="border-b border-border text-left text-xs font-medium text-muted-foreground">
                <th scope="col" className="px-3 py-2.5">
                  Field
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Value
                </th>
                <th scope="col" className="px-3 py-2.5">
                  Evidence
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => {
                const shown = valueShown(row.valueJson);
                const canScroll = inDocument.has(row.field);
                return (
                  <tr
                    key={`${row.field}-${i}`}
                    onClick={canScroll ? () => select(row.field) : undefined}
                    className={cn(
                      "border-b border-border align-top last:border-b-0",
                      canScroll && "cursor-pointer hover:bg-secondary/60",
                      selected?.field === row.field && "bg-secondary/60",
                    )}
                  >
                    <th scope="row" className="px-3 py-2.5 text-left font-normal">
                      {canScroll ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            select(row.field);
                          }}
                          title="Show the evidence in the document"
                          className="rounded-sm text-left font-mono text-xs font-medium whitespace-nowrap text-foreground underline decoration-border underline-offset-4 hover:decoration-primary"
                        >
                          {row.field}
                        </button>
                      ) : (
                        <span className="font-mono text-xs font-medium whitespace-nowrap">
                          {row.field}
                        </span>
                      )}
                    </th>
                    <td className="px-3 py-2.5">
                      <Value shown={shown} />
                    </td>
                    <td className="px-3 py-2.5">
                      {row.evidence && shown !== null ? (
                        <p className="mb-1.5 font-mono text-xs leading-relaxed [overflow-wrap:anywhere] whitespace-pre-wrap text-foreground">
                          {row.evidence}
                        </p>
                      ) : null}
                      {shown === null ? (
                        <span className="inline-flex items-center gap-1 rounded-sm border border-border bg-secondary px-1.5 py-0.5 text-xs leading-snug whitespace-nowrap text-muted-foreground">
                          <CircleDashed className="size-3 shrink-0" strokeWidth={2.5} aria-hidden />
                          not stated
                        </span>
                      ) : (
                        <VerbatimBadge verbatim={row.verbatim} />
                      )}
                    </td>
                  </tr>
                );
              })}
              {rows.length === 0 ? (
                <tr>
                  <td colSpan={3} className="px-3 py-4 text-muted-foreground">
                    The reply has no field rows; the raw reply is below.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </div>

      <details hidden={fieldsOnly} className="mt-6 rounded-lg border border-border bg-card">
        <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-foreground">
          Raw reply
        </summary>
        <JsonView
          raw={raw ?? ""}
          className="max-h-[60vh] overflow-auto border-t border-border p-4 font-mono text-[12.5px] leading-relaxed text-foreground"
        />
      </details>
    </div>
  );
}
