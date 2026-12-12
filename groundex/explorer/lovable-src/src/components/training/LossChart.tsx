import {
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ChartBlock } from "@/components/charts/ChartBlock";
import { SimpleTable } from "@/components/charts/SimpleTable";
import type { Loaded, TrainingFile } from "@/lib/explorer";

const TEAL = "var(--series-groundex)";
const SLATE = "var(--series-base)";
const MUTED = "var(--muted-foreground)";

interface Point {
  step: number;
  stepText: string;
  epochText: string;
  train?: number;
  trainText?: string;
  heldOut?: number;
  heldOutText?: string;
}

/** Training loss and held-out loss on one step axis. */
function mergePoints({ data, text }: Loaded<TrainingFile>): Point[] {
  const byStep = new Map<number, Point>();
  const at = (step: number, stepText: string, epochText: string) => {
    let p = byStep.get(step);
    if (!p) {
      p = { step, stepText, epochText };
      byStep.set(step, p);
    }
    return p;
  };
  data.train.forEach((row, i) => {
    const t = text.train[i];
    if (!t) return;
    const p = at(row.step, t.step, t.epoch);
    p.train = row.loss;
    p.trainText = t.loss;
  });
  data.held_out.forEach((row, i) => {
    const t = text.held_out[i];
    if (!t) return;
    const p = at(row.step, t.step, t.epoch);
    p.heldOut = row.loss;
    p.heldOutText = t.loss;
  });
  return [...byStep.values()].sort((a, b) => a.step - b.step);
}

export function LossChart({ loaded }: { loaded: Loaded<TrainingFile> }) {
  const points = mergePoints(loaded);
  const axis = { fontSize: 12, fill: MUTED };

  return (
    <ChartBlock
      legend={[
        { label: "Training loss", color: TEAL, shape: "line" },
        { label: "Held-out loss", color: SLATE, shape: "dashed" },
      ]}
      chart={
        <ResponsiveContainer width="100%" height={340}>
          <ComposedChart data={points} margin={{ top: 24, right: 16, bottom: 24, left: 8 }}>
            <CartesianGrid stroke="var(--border)" />
            <XAxis
              dataKey="step"
              type="number"
              domain={[0, "dataMax"]}
              tick={axis}
              tickLine={false}
              axisLine={{ stroke: "var(--border)" }}
              label={{ value: "training step", position: "insideBottom", offset: -14, ...axis }}
            />
            <YAxis
              tick={axis}
              tickLine={false}
              axisLine={false}
              width={52}
              domain={[0, "auto"]}
              label={{ value: "loss", angle: -90, position: "insideLeft", offset: 4, ...axis }}
            />
            <Tooltip
              isAnimationActive={false}
              cursor={{ stroke: MUTED, strokeDasharray: "2 3" }}
              content={({ active, payload }) => {
                const p = payload?.[0]?.payload as Point | undefined;
                if (!active || !p) return null;
                return (
                  <dl className="grid grid-cols-[auto_auto] gap-x-4 gap-y-1 rounded-md border border-border bg-card p-3 text-xs shadow-sm">
                    <dt className="text-muted-foreground">step</dt>
                    <dd className="text-right font-mono">{p.stepText}</dd>
                    <dt className="text-muted-foreground">epoch</dt>
                    <dd className="text-right font-mono">{p.epochText}</dd>
                    {p.trainText !== undefined ? (
                      <>
                        <dt className="text-groundex">training loss</dt>
                        <dd className="text-right font-mono">{p.trainText}</dd>
                      </>
                    ) : null}
                    {p.heldOutText !== undefined ? (
                      <>
                        <dt className="text-basemodel">held-out loss</dt>
                        <dd className="text-right font-mono">{p.heldOutText}</dd>
                      </>
                    ) : null}
                  </dl>
                );
              }}
            />
            <ReferenceLine
              x={loaded.data.steps_per_epoch}
              stroke={MUTED}
              strokeDasharray="1 4"
              strokeLinecap="round"
              strokeWidth={1.5}
              label={{ value: "epoch 2 starts", position: "top", ...axis }}
            />
            <Line
              dataKey="train"
              name="Training loss"
              stroke={TEAL}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 3 }}
              connectNulls
              isAnimationActive={false}
            />
            <Line
              dataKey="heldOut"
              name="Held-out loss"
              stroke={SLATE}
              strokeWidth={1.5}
              strokeDasharray="5 4"
              dot={{
                r: 4.5,
                fill: SLATE,
                stroke: "var(--card)",
                strokeWidth: 1.5,
                strokeDasharray: "0",
              }}
              activeDot={{ r: 6 }}
              connectNulls
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      }
      table={
        <SimpleTable
          caption="Training loss and held-out loss per logging step"
          className="max-h-[420px]"
          rows={points}
          rowKey={(p) => p.stepText}
          columns={[
            { header: "Step", numeric: true, cell: (p) => p.stepText },
            { header: "Epoch", numeric: true, cell: (p) => p.epochText },
            { header: "Training loss", numeric: true, cell: (p) => p.trainText ?? "" },
            { header: "Held-out loss", numeric: true, cell: (p) => p.heldOutText ?? "" },
          ]}
        />
      }
    />
  );
}
