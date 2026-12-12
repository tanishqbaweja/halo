// Horizontal bars with the row labels in an HTML column (so they can wrap and carry chips and
// footnotes) and the bars drawn by Recharts. No axis numbers: each bar prints its own value.
import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { usePrefersReducedMotion } from "@/hooks/use-reduced-motion";
import { cn } from "@/lib/utils";

export interface HBar {
  series: string;
  /** Bar length. */
  value: number;
  /** The value as the file writes it; printed at the bar's end. */
  text: string;
  /** A CSS colour, from the tokens in styles.css. */
  fill: string;
}
export interface HBarRow {
  key: string;
  title: string;
  /** Replaces the title in the label column, for chips and footnotes. */
  label?: ReactNode;
  /** Extra lines for the tooltip. */
  detail?: ReactNode;
  bars: HBar[];
}

export function HBarChart({
  rows,
  rowHeight,
  labels = "side",
  domainMax,
}: {
  rows: HBarRow[];
  rowHeight?: number;
  /** "side": labels in a column left of the bars. "above": each label over its bar. */
  labels?: "side" | "above";
  /** Share one scale between several charts. */
  domainMax?: number;
}) {
  const reducedMotion = usePrefersReducedMotion();
  const series = Math.max(0, ...rows.map((r) => r.bars.length));
  const height = rowHeight ?? (labels === "above" ? 46 : Math.max(44, series * 13 + 42));
  const max = domainMax ?? chartMax(rows);
  const data = rows.map((r) => {
    const d: Record<string, string | number> = { key: r.key };
    r.bars.forEach((b, i) => {
      d[`v${i}`] = b.value;
      d[`t${i}`] = b.text;
    });
    return d;
  });

  const chart = (
    <ResponsiveContainer width="100%" height={rows.length * height}>
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 0, right: 64, bottom: 0, left: 0 }}
        barGap={3}
        barCategoryGap={0}
      >
        <CartesianGrid horizontal={false} stroke="var(--border)" />
        <XAxis type="number" domain={[0, max]} hide />
        <YAxis type="category" dataKey="key" hide />
        <Tooltip
          cursor={{ fill: "var(--secondary)" }}
          isAnimationActive={false}
          content={({ active, payload }) => {
            const key = (payload?.[0]?.payload as { key?: string } | undefined)?.key;
            const row = rows.find((r) => r.key === key);
            if (!active || !row) return null;
            return (
              <div className="max-w-xs rounded-md border border-border bg-card p-3 text-xs shadow-sm">
                <p className="font-medium text-foreground">{row.title}</p>
                <ul className="mt-1.5 space-y-1">
                  {row.bars.map((b) => (
                    <li key={b.series} className="flex items-center gap-2">
                      <span
                        className="size-2 shrink-0 rounded-full"
                        style={{ background: b.fill }}
                      />
                      <span className="text-muted-foreground">{b.series}</span>
                      <span className="ml-auto pl-3 font-mono text-foreground">{b.text}</span>
                    </li>
                  ))}
                </ul>
                {row.detail}
              </div>
            );
          }}
        />
        {Array.from({ length: series }, (_, i) => (
          <Bar
            key={i}
            dataKey={`v${i}`}
            barSize={10}
            radius={[0, 4, 4, 0]}
            isAnimationActive={!reducedMotion}
            animationDuration={500}
          >
            {rows.map((r) => (
              <Cell key={r.key} fill={r.bars[i]?.fill ?? "transparent"} />
            ))}
            <LabelList
              dataKey={`t${i}`}
              position="right"
              offset={6}
              style={{ fontFamily: "var(--font-mono)", fontSize: 12, fill: "var(--foreground)" }}
            />
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  );

  if (labels === "above") {
    return (
      <div className="relative">
        {chart}
        <ul className="pointer-events-none absolute inset-0">
          {rows.map((r) => (
            <li
              key={r.key}
              style={{ height }}
              className="truncate pr-2 text-xs leading-[16px] text-muted-foreground"
            >
              {r.label ?? r.title}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-[132px_minmax(0,1fr)] gap-x-3 sm:grid-cols-[230px_minmax(0,1fr)] sm:gap-x-4">
      <ul>
        {rows.map((r) => (
          <li
            key={r.key}
            style={{ height }}
            className={cn("flex flex-col justify-center text-[13px] leading-tight text-foreground")}
          >
            {r.label ?? r.title}
          </li>
        ))}
      </ul>
      <div className="min-w-0">{chart}</div>
    </div>
  );
}

/** The scale's end: the largest value, and at least 1 so that shares keep their meaning. */
export function chartMax(rows: readonly HBarRow[]): number {
  return Math.max(1, ...rows.flatMap((r) => r.bars.map((b) => b.value)));
}
