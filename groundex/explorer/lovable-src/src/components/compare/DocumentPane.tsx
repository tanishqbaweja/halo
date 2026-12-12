import type { RefObject } from "react";

import { OutcomeBadge, outcomeStyle } from "@/components/OutcomeBadge";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { DocLine } from "@/lib/highlight";
import { mostSerious } from "@/lib/outcomes";
import { cn } from "@/lib/utils";

export interface MarkInfo {
  /** The value as the file writes it; null when not stated. */
  value: string | null;
  /** The outcome code; null for the gold label. */
  outcome: string | null;
}

export function DocumentPane({
  containerRef,
  lines,
  info,
  labels,
  wrap,
  selectedField,
  pulseKey,
  onSelect,
}: {
  containerRef: RefObject<HTMLDivElement | null>;
  lines: DocLine[];
  info: Record<string, MarkInfo>;
  labels: Record<string, string>;
  wrap: boolean;
  selectedField: string | null;
  pulseKey: number;
  onSelect: (field: string) => void;
}) {
  const gutter = `${String(lines.length).length + 1.5}ch`;
  return (
    <div
      ref={containerRef}
      tabIndex={0}
      role="region"
      aria-label="Document"
      className="relative max-h-[70vh] overflow-auto rounded-lg border border-border bg-card py-3 font-mono text-[12.5px] leading-[1.7] text-foreground"
    >
      <div className={cn(!wrap && "w-max min-w-full")}>
        {lines.map((line) => (
          <div key={line.number} className="flex">
            <span
              aria-hidden
              style={{ width: gutter }}
              className="sticky left-0 z-10 shrink-0 border-r border-border bg-card pr-2 text-right text-muted-foreground/70 select-none"
            >
              {line.number}
            </span>
            <span
              className={cn(
                "min-h-[1.7em] min-w-0 flex-1 px-3",
                wrap ? "whitespace-pre-wrap [overflow-wrap:anywhere]" : "whitespace-pre",
              )}
            >
              {line.segments.map((seg) => {
                if (seg.fields.length === 0) return <span key={seg.start}>{seg.text}</span>;
                const outcomes = seg.fields.flatMap((f) => info[f]?.outcome ?? []);
                const serious = mostSerious(outcomes);
                const active = selectedField !== null && seg.fields.includes(selectedField);
                return (
                  <Tooltip key={`${seg.start}-${active ? pulseKey : ""}`}>
                    <TooltipTrigger asChild>
                      <mark
                        data-fields={seg.fields.join(" ")}
                        onClick={() => onSelect(seg.fields[0] ?? "")}
                        className={cn(
                          "mark-pen cursor-pointer",
                          serious ? outcomeStyle(serious).mark : "mark-gold",
                          active && "mark-active",
                        )}
                      >
                        {seg.text}
                      </mark>
                    </TooltipTrigger>
                    <TooltipContent className="max-w-xs border border-border bg-card p-3 font-sans text-foreground shadow-sm">
                      <ul className="space-y-3">
                        {seg.fields.map((name) => {
                          const item = info[name];
                          return (
                            <li key={name} className="space-y-1">
                              <div className="font-mono text-xs font-medium">{name}</div>
                              <div className="font-mono text-xs [overflow-wrap:anywhere]">
                                {item?.value ?? (
                                  <span className="text-muted-foreground italic">— not stated</span>
                                )}
                              </div>
                              {item?.outcome ? (
                                <OutcomeBadge outcome={item.outcome} labels={labels} />
                              ) : (
                                <span className="inline-block rounded-sm border border-groundex px-1.5 py-0.5 text-xs text-groundex">
                                  Gold label
                                </span>
                              )}
                            </li>
                          );
                        })}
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
