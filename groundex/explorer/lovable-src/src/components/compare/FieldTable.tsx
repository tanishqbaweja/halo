import { OutcomeBadge } from "@/components/OutcomeBadge";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { valueText, type Example, type FieldResult } from "@/lib/explorer";
import type { AsText } from "@/lib/number-text";
import { cn } from "@/lib/utils";

import { MODEL_LABEL, type Model } from "./types";

function Value({ shown }: { shown: string | null }) {
  return shown === null ? (
    <span className="text-muted-foreground italic">
      — <span className="text-xs">not stated</span>
    </span>
  ) : (
    <span className="font-mono text-xs [overflow-wrap:anywhere]">{shown}</span>
  );
}

function ResultCell({
  result,
  text,
  labels,
  shownInDocument,
}: {
  result: FieldResult | undefined;
  text: AsText<FieldResult> | undefined;
  labels: Record<string, string>;
  shownInDocument: boolean;
}) {
  return (
    <td className={cn("px-3 pt-1 pb-3 align-top", shownInDocument && "bg-secondary/60")}>
      {result ? (
        <div className="flex flex-col items-start gap-1.5">
          <Value shown={valueText(result.value, text?.value)} />
          <OutcomeBadge outcome={result.outcome} labels={labels} />
        </div>
      ) : (
        <span className="text-xs text-muted-foreground">no reply in examples.json</span>
      )}
    </td>
  );
}

const COLUMNS: Model[] = ["base", "groundex"];
const COLUMN_HEAD: Record<Model, string> = { gold: "Gold", base: "Base", groundex: "groundex" };

export function FieldTable({
  ex,
  exText,
  labels,
  model,
  selectedField,
  onSelect,
}: {
  ex: Example;
  exText: AsText<Example>;
  labels: Record<string, string>;
  model: Model;
  selectedField: string | null;
  onSelect: (field: string) => void;
}) {
  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-card">
      <table className="w-full min-w-[300px] table-fixed border-collapse text-sm">
        <caption className="sr-only">
          One group per field: its gold value, then the base model's value and groundex's value with
          their outcomes. Select a field to find its quote in the document.
        </caption>
        <thead>
          <tr className="border-b border-border">
            {COLUMNS.map((c) => (
              <th
                key={c}
                scope="col"
                className={cn(
                  "px-3 py-2.5 text-left text-xs font-medium text-muted-foreground",
                  c === model && "bg-secondary/60 text-foreground",
                )}
              >
                <span className="inline-flex items-center gap-1.5">
                  <span
                    className={cn(
                      "size-2 rounded-full",
                      c === "base" ? "bg-basemodel" : "bg-groundex",
                    )}
                    aria-hidden
                  />
                  {COLUMN_HEAD[c]}
                </span>
                {c === model ? (
                  <span className="sr-only">
                    {" "}
                    ({MODEL_LABEL[c]} is highlighted in the document)
                  </span>
                ) : null}
              </th>
            ))}
          </tr>
        </thead>
        {ex.fields.map((f, i) => {
          const selected = f.name === selectedField;
          const gold = exText.fields[i]?.gold ?? null;
          return (
            <tbody
              key={f.name}
              onClick={() => onSelect(f.name)}
              className={cn(
                "cursor-pointer border-b border-border transition-colors last:border-b-0 hover:bg-secondary/50",
                selected && "shadow-[inset_3px_0_0_0_var(--primary)]",
              )}
            >
              <tr>
                <th colSpan={2} scope="rowgroup" className="px-3 pt-3 pb-1.5 text-left font-normal">
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button
                        type="button"
                        aria-pressed={selected}
                        className={cn(
                          "rounded-sm font-mono text-[13px] font-medium underline decoration-border decoration-dotted underline-offset-4",
                          selected ? "text-primary" : "text-foreground",
                        )}
                      >
                        {f.name}
                      </button>
                    </TooltipTrigger>
                    <TooltipContent className="max-w-xs border border-border bg-card p-3 text-foreground shadow-sm">
                      <p className="text-xs leading-relaxed">{f.description}</p>
                      <p className="mt-1 font-mono text-[11px] text-muted-foreground">{f.type}</p>
                    </TooltipContent>
                  </Tooltip>
                  <div
                    className={cn(
                      "mt-1.5 flex items-baseline gap-2",
                      model === "gold" && "-mx-1.5 rounded-sm bg-secondary px-1.5 py-1",
                    )}
                  >
                    <span className="shrink-0 text-xs text-muted-foreground">Gold</span>
                    <span className="min-w-0">
                      <Value shown={f.gold ? valueText(f.gold.value, gold?.value) : null} />
                    </span>
                  </div>
                </th>
              </tr>
              <tr>
                <ResultCell
                  result={ex.base.fields[f.name]}
                  text={exText.base.fields[f.name]}
                  labels={labels}
                  shownInDocument={model === "base"}
                />
                <ResultCell
                  result={ex.groundex.fields[f.name]}
                  text={exText.groundex.fields[f.name]}
                  labels={labels}
                  shownInDocument={model === "groundex"}
                />
              </tr>
            </tbody>
          );
        })}
      </table>
    </div>
  );
}
