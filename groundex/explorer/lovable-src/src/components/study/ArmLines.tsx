import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ArmPoint } from "@/lib/study";

export const ARM_A = "var(--series-arm-a)";
export const ARM_B3 = "var(--series-arm-b3)";
const MUTED = "var(--muted-foreground)";

/** Arm A against arm B3 over the training steps, with a marker at the selected step. */
export function ArmLines({
  points,
  selectedStep,
  onSelect,
  height,
  percent = false,
  compact = false,
}: {
  points: ArmPoint[];
  selectedStep: number;
  onSelect: (step: number) => void;
  height: number;
  percent?: boolean;
  /** Small multiple: fewer ticks, smaller dots. */
  compact?: boolean;
}) {
  const axis = { fontSize: compact ? 11 : 12, fill: MUTED };
  const steps = points.map((p) => p.step);
  const ends = steps.length > 1 ? [steps[0] ?? 0, steps[steps.length - 1] ?? 0] : steps;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart
        data={points}
        margin={{ top: 8, right: 12, bottom: compact ? 0 : 20, left: 0 }}
        onClick={(state) => {
          const step = Number(state?.activeLabel);
          if (state?.activeLabel !== undefined && Number.isFinite(step)) onSelect(step);
        }}
        style={{ cursor: "pointer" }}
      >
        <CartesianGrid stroke="var(--border)" vertical={!compact} />
        <XAxis
          dataKey="step"
          type="number"
          domain={["dataMin", "dataMax"]}
          ticks={compact ? ends : steps}
          tick={axis}
          tickLine={false}
          axisLine={{ stroke: "var(--border)" }}
          {...(compact
            ? {}
            : {
                label: {
                  value: "training step",
                  position: "insideBottom" as const,
                  offset: -12,
                  ...axis,
                },
              })}
        />
        <YAxis
          tick={axis}
          tickLine={false}
          axisLine={false}
          width={compact ? 40 : 44}
          tickCount={compact ? 3 : 5}
          domain={[0, "auto"]}
          tickFormatter={(v: number) => (percent ? `${v}%` : String(v))}
        />
        <Tooltip
          isAnimationActive={false}
          cursor={{ stroke: MUTED, strokeDasharray: "2 3" }}
          content={({ active, payload }) => {
            const p = payload?.[0]?.payload as ArmPoint | undefined;
            if (!active || !p) return null;
            return (
              <dl className="grid grid-cols-[auto_auto] gap-x-4 gap-y-1 rounded-md border border-border bg-card p-3 text-xs shadow-sm">
                <dt className="text-muted-foreground">step</dt>
                <dd className="text-right font-mono">{p.stepText}</dd>
                <dt style={{ color: ARM_A }}>A</dt>
                <dd className="text-right font-mono">{p.aText ?? ""}</dd>
                <dt style={{ color: ARM_B3 }}>B3</dt>
                <dd className="text-right font-mono">{p.b3Text ?? ""}</dd>
              </dl>
            );
          }}
        />
        <ReferenceLine
          x={selectedStep}
          stroke="var(--foreground)"
          strokeWidth={1}
          strokeDasharray="3 3"
        />
        <Line
          dataKey="a"
          stroke={ARM_A}
          strokeWidth={2}
          dot={{ r: compact ? 2 : 3, fill: ARM_A, strokeWidth: 0 }}
          activeDot={{ r: compact ? 3.5 : 5 }}
          isAnimationActive={false}
        />
        <Line
          dataKey="b3"
          stroke={ARM_B3}
          strokeWidth={2}
          dot={{ r: compact ? 2 : 3, fill: ARM_B3, strokeWidth: 0 }}
          activeDot={{ r: compact ? 3.5 : 5 }}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
