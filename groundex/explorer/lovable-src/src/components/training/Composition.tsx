import { Bar, BarChart, LabelList, ResponsiveContainer, XAxis, YAxis } from "recharts";

import { ChartBlock } from "@/components/charts/ChartBlock";
import { HBarChart } from "@/components/charts/HBarChart";
import { SimpleTable } from "@/components/charts/SimpleTable";
import type { DatasetFile, Loaded } from "@/lib/explorer";

const PARTS = 4; // --part-1 … --part-4 in styles.css

export function Composition({ loaded }: { loaded: Loaded<DatasetFile> }) {
  const { data, text } = loaded;
  const groups = Object.entries(data.composition.by_group).map(([name, value], i) => ({
    name,
    value,
    text: text.composition.by_group[name] ?? "",
    fill: `var(--part-${(i % PARTS) + 1})`,
    foreground: `var(--part-${(i % PARTS) + 1}-foreground)`,
  }));
  const stacked: Record<string, string | number> = { key: "rows" };
  groups.forEach((g, i) => {
    stacked[`g${i}`] = g.value;
  });
  const families = Object.entries(data.composition.extraction_rows_by_family).map(
    ([name, value]) => ({
      name,
      value,
      text: text.composition.extraction_rows_by_family[name] ?? "",
    }),
  );

  return (
    <div className="grid gap-x-12 gap-y-10 lg:grid-cols-2">
      <div className="min-w-0">
        <h3 className="mb-4 text-sm font-medium text-foreground">Rows by source</h3>
        <ChartBlock
          chart={
            <div>
              <ResponsiveContainer width="100%" height={44}>
                <BarChart
                  data={[stacked]}
                  layout="vertical"
                  stackOffset="expand"
                  margin={{ top: 0, right: 0, bottom: 0, left: 0 }}
                  barCategoryGap={0}
                >
                  <XAxis type="number" domain={[0, 1]} hide />
                  <YAxis type="category" dataKey="key" hide />
                  {groups.map((g, i) => (
                    <Bar
                      key={g.name}
                      dataKey={`g${i}`}
                      stackId="rows"
                      fill={g.fill}
                      stroke="var(--card)"
                      strokeWidth={1}
                      isAnimationActive={false}
                    >
                      <LabelList
                        content={(p) => {
                          const [x, y, w, h] = [
                            Number(p.x),
                            Number(p.y),
                            Number(p.width),
                            Number(p.height),
                          ];
                          // Print the count inside its part only where it fits; the legend has them all.
                          if (!Number.isFinite(w) || w < g.text.length * 8 + 10) return null;
                          return (
                            <text
                              x={x + w / 2}
                              y={y + h / 2}
                              textAnchor="middle"
                              dominantBaseline="central"
                              fill={g.foreground}
                              fontSize={12}
                              fontFamily="var(--font-mono)"
                            >
                              {g.text}
                            </text>
                          );
                        }}
                      />
                    </Bar>
                  ))}
                </BarChart>
              </ResponsiveContainer>
              <ul className="mt-4 space-y-2 text-sm">
                {groups.map((g) => (
                  <li
                    key={g.name}
                    className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-baseline gap-x-2.5"
                  >
                    <span
                      className="size-2.5 translate-y-px rounded-sm"
                      style={{ background: g.fill }}
                      aria-hidden
                    />
                    <span className="text-foreground">{g.name}</span>
                    <span className="font-mono text-[13px] text-foreground tabular-nums">
                      {g.text}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          }
          table={
            <SimpleTable
              caption="Training rows by source"
              rows={groups}
              rowKey={(g) => g.name}
              columns={[
                { header: "Source", cell: (g) => g.name },
                { header: "Rows", numeric: true, cell: (g) => g.text },
              ]}
            />
          }
        />
      </div>

      <div className="min-w-0">
        <h3 className="mb-4 text-sm font-medium text-foreground">
          Extraction rows by document family
        </h3>
        <ChartBlock
          chart={
            <HBarChart
              rowHeight={34}
              rows={families.map((f) => ({
                key: f.name,
                title: f.name,
                label: <span className="font-mono text-xs">{f.name}</span>,
                bars: [
                  { series: "rows", value: f.value, text: f.text, fill: "var(--series-groundex)" },
                ],
              }))}
            />
          }
          table={
            <SimpleTable
              caption="Extraction rows by document family"
              rows={families}
              rowKey={(f) => f.name}
              columns={[
                {
                  header: "Family",
                  cell: (f) => <span className="font-mono text-[13px]">{f.name}</span>,
                },
                { header: "Rows", numeric: true, cell: (f) => f.text },
              ]}
            />
          }
        />
      </div>
    </div>
  );
}
