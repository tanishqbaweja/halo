import {
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from "recharts";

import type { StepRow } from "@/lib/completions-file";

const MUTED = "var(--muted-foreground)";
const INK = "var(--foreground)";

/** The acceptance rate at each step; every point carries the rate the table prints. */
export function StepRateChart({ steps }: { steps: StepRow[] }) {
  const points = steps
    .filter((s) => s.ratePercent !== null && Number.isFinite(Number(s.step)))
    .map((s) => ({ step: Number(s.step), rate: s.ratePercent, rateText: s.rate }));
  if (points.length < 2) return null;
  const axis = { fontSize: 12, fill: MUTED };
  return (
    <figure className="mt-4 max-w-xl rounded-lg border border-border bg-card p-4">
      <figcaption className="mb-2 text-xs text-muted-foreground">Acceptance rate by step</figcaption>
      <div role="img" aria-label="Line chart of the acceptance rate by step; the table above holds the same numbers">
        <ResponsiveContainer width="100%" height={180}>
          <LineChart data={points} margin={{ top: 20, right: 28, bottom: 18, left: 0 }}>
            <CartesianGrid stroke="var(--border)" vertical={false} />
            <XAxis
              dataKey="step"
              type="number"
              domain={["dataMin", "dataMax"]}
              {...(points.length <= 12 ? { ticks: points.map((p) => p.step) } : {})}
              allowDecimals={false}
              tick={axis}
              tickLine={false}
              axisLine={{ stroke: "var(--border)" }}
              padding={{ left: 24, right: 24 }}
              label={{ value: "step", position: "insideBottom", offset: -10, ...axis }}
            />
            <YAxis
              domain={[0, 100]}
              ticks={[0, 50, 100]}
              tick={axis}
              tickLine={false}
              axisLine={false}
              width={44}
              tickFormatter={(v: number) => `${v}%`}
            />
            <Line
              dataKey="rate"
              stroke={INK}
              strokeWidth={2}
              dot={{ r: 3, fill: INK, strokeWidth: 0 }}
              activeDot={false}
              isAnimationActive={false}
            >
              {points.length <= 12 ? (
                <LabelList
                  dataKey="rateText"
                  position="top"
                  offset={8}
                  style={{ fontSize: 11, fill: INK, fontFamily: "var(--font-mono)" }}
                />
              ) : null}
            </Line>
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
