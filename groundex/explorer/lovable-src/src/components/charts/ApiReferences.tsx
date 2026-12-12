import {
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  apiChartPoints,
  apiReferenceRows,
  logCostTicks,
  type ApiChartPoint,
} from "@/lib/api-references";
import type { DataFile, Loaded } from "@/lib/explorer";
import { percentTwoDecimalsText, significantUsdText } from "@/lib/format";

import { ChartBlock } from "./ChartBlock";
import { SimpleTable } from "./SimpleTable";

const TEAL = "var(--series-groundex)";
const SLATE = "var(--series-base)";
const MUTED = "var(--muted-foreground)";

function ModelLabel({
  x,
  y,
  value,
  fill,
}: {
  x?: number | string;
  y?: number | string;
  value?: number | string;
  fill?: string;
}) {
  const px = Number(x);
  const py = Number(y);
  if (!Number.isFinite(px) || !Number.isFinite(py) || value === undefined) return null;
  return (
    <text
      x={px}
      y={py - 13}
      textAnchor="middle"
      fill={fill ?? "var(--foreground)"}
      stroke="none"
      pointerEvents="none"
      style={{ fontFamily: "var(--font-sans)", fontSize: 11 }}
    >
      {value}
    </text>
  );
}

export function ApiReferences({ loaded }: { loaded: Loaded<DataFile> }) {
  const data = loaded.data.api_references;
  const panel = loaded.text.api_references;
  if (!data || !panel) return null;

  const rows = apiReferenceRows(data, panel);
  const points = apiChartPoints(rows);
  const costs = points.map((point) => point.cost);
  const domain: [number, number] = [Math.min(...costs) * 0.65, Math.max(...costs) * 1.6];
  const axis = { fontSize: 11, fill: MUTED };

  return (
    <>
      <SimpleTable
        caption="API models compared with groundex"
        rows={rows}
        rowKey={(row) => row.data.model}
        rowClassName={(row) => (row.data.is_groundex ? "bg-groundex/5" : undefined)}
        columns={[
          {
            header: "Model",
            cell: (row) =>
              row.data.is_groundex ? (
                <span className="inline-flex items-center gap-2 font-medium text-groundex">
                  <span className="size-2 shrink-0 rounded-full bg-groundex" aria-hidden />
                  {row.data.model}
                </span>
              ) : (
                row.data.model
              ),
          },
          {
            header: "Seed 4: every field right",
            numeric: true,
            cell: (row) => row.text.seed4_doc_exact ?? "not run",
          },
          {
            header: "22 real documents: every field right",
            numeric: true,
            cell: (row) => row.text.real_doc_exact ?? "not run",
          },
          {
            header: "Unstated fields answered (seed 4 / real)",
            numeric: true,
            cell: (row) =>
              `${percentTwoDecimalsText(row.text.seed4_unstated_answered)} / ${percentTwoDecimalsText(row.text.real_unstated_answered)}`,
          },
          {
            header: "Cost per document (seed 4 / real)",
            numeric: true,
            cell: (row) =>
              `${significantUsdText(row.data.seed4_cost_per_document_usd)} / ${significantUsdText(row.data.real_cost_per_document_usd)}`,
          },
        ]}
      />

      <div>
        <h3 className="font-serif text-xl tracking-tight text-foreground">
          Cost against accuracy on the 22 real documents
        </h3>
        <div className="mt-4">
          <ChartBlock
            legend={[
              { label: "groundex", color: TEAL, shape: "dot" },
              { label: "API models", color: SLATE, shape: "dot" },
            ]}
            chart={
              <div className="overflow-x-auto">
                <div className="min-w-[680px]">
                  <ResponsiveContainer width="100%" height={460}>
                    <ScatterChart margin={{ top: 36, right: 56, bottom: 44, left: 8 }}>
                      <CartesianGrid stroke="var(--border)" />
                      <XAxis
                        dataKey="cost"
                        type="number"
                        scale="log"
                        domain={domain}
                        ticks={logCostTicks(domain)}
                        tickFormatter={(value: number) => significantUsdText(value)}
                        tick={axis}
                        tickLine={false}
                        axisLine={{ stroke: "var(--border)" }}
                        label={{
                          value: "cost per document (log scale)",
                          position: "insideBottom",
                          offset: -28,
                          ...axis,
                        }}
                      />
                      <YAxis
                        dataKey="exact"
                        type="number"
                        domain={[0, 1]}
                        ticks={[0, 0.25, 0.5, 0.75, 1]}
                        tick={axis}
                        tickLine={false}
                        axisLine={false}
                        width={44}
                        label={{
                          value: "every field right",
                          angle: -90,
                          position: "insideLeft",
                          offset: 4,
                          ...axis,
                        }}
                      />
                      <Tooltip
                        isAnimationActive={false}
                        cursor={{ stroke: MUTED, strokeDasharray: "2 3" }}
                        content={({ active, payload }) => {
                          const point = payload?.[0]?.payload as ApiChartPoint | undefined;
                          if (!active || !point) return null;
                          return (
                            <div className="max-w-xs rounded-md border border-border bg-card p-3 text-xs shadow-sm">
                              <p className="font-medium text-foreground">{point.model}</p>
                              <dl className="mt-2 grid grid-cols-[auto_auto] gap-x-4 gap-y-1">
                                <dt className="text-muted-foreground">Every field right</dt>
                                <dd className="text-right font-mono text-foreground">
                                  {point.exactText}
                                </dd>
                                <dt className="text-muted-foreground">Cost per document</dt>
                                <dd className="text-right font-mono text-foreground">
                                  {significantUsdText(point.cost)}
                                </dd>
                                <dt className="text-muted-foreground">Setting</dt>
                                <dd className="text-right text-foreground">
                                  {point.setting || "—"}
                                </dd>
                              </dl>
                            </div>
                          );
                        }}
                      />
                      <Scatter data={points} isAnimationActive={false}>
                        {points.map((point) => (
                          <Cell
                            key={point.model}
                            fill={point.isGroundex ? TEAL : SLATE}
                            stroke="var(--card)"
                            strokeWidth={1.5}
                          />
                        ))}
                        <LabelList dataKey="model" content={<ModelLabel />} />
                      </Scatter>
                    </ScatterChart>
                  </ResponsiveContainer>
                </div>
              </div>
            }
            table={
              <SimpleTable
                caption="Cost against accuracy on the 22 real documents"
                rows={points}
                rowKey={(point) => point.model}
                rowClassName={(point) => (point.isGroundex ? "bg-groundex/5" : undefined)}
                columns={[
                  {
                    header: "Model",
                    cell: (point) => (
                      <span className={point.isGroundex ? "font-medium text-groundex" : undefined}>
                        {point.model}
                      </span>
                    ),
                  },
                  {
                    header: "Cost per document",
                    numeric: true,
                    cell: (point) => significantUsdText(point.cost),
                  },
                  {
                    header: "Every field right",
                    numeric: true,
                    cell: (point) => point.exactText,
                  },
                  { header: "Setting", cell: (point) => point.setting || "—" },
                ]}
              />
            }
          />
        </div>
      </div>

      <div className="max-w-3xl space-y-2 text-sm leading-relaxed text-muted-foreground">
        <p>{panel.note}</p>
        <p>
          groundex&apos;s reported evaluation on an H100: seed 4{" "}
          {panel.groundex_reported.seed4_doc_exact}, real documents{" "}
          {panel.groundex_reported.real_doc_exact}.
        </p>
      </div>
    </>
  );
}
