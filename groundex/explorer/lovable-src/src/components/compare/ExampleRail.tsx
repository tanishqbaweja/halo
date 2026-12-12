import { Link } from "@tanstack/react-router";
import { useEffect, useRef } from "react";

import type { Example } from "@/lib/explorer";
import { countFullyRight } from "@/lib/outcomes";
import { cn } from "@/lib/utils";

import type { Model } from "./types";

function ScoreBar({ label, k, n, bar }: { label: string; k: number; n: number; bar: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="w-[104px] shrink-0 font-mono text-[11px] text-muted-foreground">
        {label} {k}/{n}
      </span>
      <span className="h-1 flex-1 rounded-full bg-secondary">
        <span
          className={cn("block h-1 rounded-full", bar)}
          style={{ width: `${n > 0 ? (k / n) * 100 : 0}%` }}
        />
      </span>
    </div>
  );
}

export function ExampleRail({
  examples,
  selectedId,
  model,
}: {
  examples: Example[];
  selectedId: string;
  model: Model;
}) {
  const listRef = useRef<HTMLUListElement>(null);

  // On the mobile strip, bring the selected card into view without moving the page.
  useEffect(() => {
    const list = listRef.current;
    const current = list?.querySelector<HTMLElement>("[aria-current='true']");
    if (list && current && list.scrollWidth > list.clientWidth) {
      list.scrollLeft = current.offsetLeft - list.offsetLeft - 16;
    }
  }, [selectedId]);

  return (
    <nav aria-label="Examples" className="min-w-0 lg:sticky lg:top-4 lg:self-start">
      <ul
        ref={listRef}
        className="-mx-4 flex gap-3 overflow-x-auto px-4 pb-2 sm:-mx-6 sm:px-6 lg:mx-0 lg:max-h-[calc(100vh-2rem)] lg:flex-col lg:overflow-x-visible lg:overflow-y-auto lg:px-0 lg:pr-1 lg:pb-0"
      >
        {examples.map((e) => {
          const selected = e.id === selectedId;
          const n = e.fields.length;
          return (
            <li key={e.id} className="w-[260px] shrink-0 lg:w-auto">
              <Link
                to="/compare"
                search={model === "groundex" ? { id: e.id } : { id: e.id, model }}
                resetScroll={false}
                aria-current={selected ? "true" : undefined}
                className={cn(
                  "block h-full rounded-lg border border-l-[3px] border-border bg-card p-3 transition-colors hover:border-primary",
                  selected ? "border-l-primary" : "border-l-border",
                )}
              >
                <span className="block text-sm leading-snug font-medium text-foreground">
                  {e.title}
                </span>
                <span className="mt-1.5 inline-block rounded-sm border border-border bg-secondary px-1.5 py-px font-mono text-[11px] text-muted-foreground">
                  {e.family}
                </span>
                <span className="mt-2 line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                  {e.why_shown}
                </span>
                <span className="mt-3 block space-y-1">
                  <ScoreBar
                    label="Base"
                    k={countFullyRight(e.base, e.fields)}
                    n={n}
                    bar="bg-basemodel"
                  />
                  <ScoreBar
                    label="groundex"
                    k={countFullyRight(e.groundex, e.fields)}
                    n={n}
                    bar="bg-groundex"
                  />
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
