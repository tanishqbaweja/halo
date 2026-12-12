import { BarChart3, Table2 } from "lucide-react";
import { useState, type ReactNode } from "react";

export interface LegendItem {
  label: string;
  /** A CSS colour, from the tokens in styles.css. */
  color: string;
  shape?: "bar" | "line" | "dashed" | "dot";
}

export function ChartLegend({ items }: { items: LegendItem[] }) {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
      {items.map((item) => (
        <li key={item.label} className="inline-flex items-center gap-2">
          {item.shape === "dot" ? (
            <span
              className="size-2.5 rounded-full"
              style={{ backgroundColor: item.color }}
              aria-hidden
            />
          ) : item.shape === "dashed" ? (
            <span
              className="w-5 border-t-2 border-dashed"
              style={{ borderColor: item.color }}
              aria-hidden
            />
          ) : item.shape === "line" ? (
            <span className="w-5 border-t-2" style={{ borderColor: item.color }} aria-hidden />
          ) : (
            <span className="h-2.5 w-4 rounded-sm" style={{ background: item.color }} aria-hidden />
          )}
          {item.label}
        </li>
      ))}
    </ul>
  );
}

/** A chart with its legend on top and a "Show as table" toggle underneath. */
export function ChartBlock({
  legend,
  chart,
  table,
}: {
  legend?: LegendItem[];
  chart: ReactNode;
  table: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  return (
    <div>
      {legend && !asTable ? <ChartLegend items={legend} /> : null}
      <div className={legend && !asTable ? "mt-4" : undefined}>{asTable ? table : chart}</div>
      <button
        type="button"
        aria-pressed={asTable}
        onClick={() => setAsTable((v) => !v)}
        className="mt-4 inline-flex items-center gap-2 rounded-md border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
      >
        {asTable ? (
          <BarChart3 className="size-3.5" aria-hidden />
        ) : (
          <Table2 className="size-3.5" aria-hidden />
        )}
        {asTable ? "Show as chart" : "Show as table"}
      </button>
    </div>
  );
}
