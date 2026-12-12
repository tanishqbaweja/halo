import { ChartLegend } from "@/components/charts/ChartBlock";
import { HBarChart } from "@/components/charts/HBarChart";
import { SimpleTable } from "@/components/charts/SimpleTable";
import type { DataFile, Loaded } from "@/lib/explorer";

const TEAL = "var(--series-groundex)";
const SLATE = "var(--series-base)";
const LIGHT = "var(--series-base-light)";

const MEASURES = [
  { key: "seed4_document_exact", label: "Seed 4 document exact" },
  { key: "real_document_exact", label: "Real-document exact" },
  { key: "sroie_value_f1", label: "SROIE value F1" },
  { key: "bfcl_simple", label: "BFCL simple" },
] as const;

const isReleased = (name: string) => name.startsWith("Released model");
const fillOf = (name: string) => (isReleased(name) ? TEAL : name === "Base model" ? LIGHT : SLATE);

export function Ablations({ loaded }: { loaded: Loaded<DataFile> }) {
  const rows = loaded.data.ablations.rows;
  const textRows = loaded.text.ablations.rows;
  return (
    <div className="space-y-8">
      <ChartLegend
        items={[
          { label: "Released model", color: TEAL },
          { label: "Variants of the recipe", color: SLATE },
          { label: "Base model", color: LIGHT },
        ]}
      />
      <div className="grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
        {MEASURES.map((m) => (
          <figure key={m.key} className="min-w-0">
            <figcaption className="mb-3 text-sm font-medium text-foreground">{m.label}</figcaption>
            <HBarChart
              labels="above"
              rows={rows.map((r, i) => ({
                key: r.name,
                title: r.name,
                bars: [
                  {
                    series: m.label,
                    value: r[m.key],
                    text: textRows[i]?.[m.key] ?? "",
                    fill: fillOf(r.name),
                  },
                ],
              }))}
            />
          </figure>
        ))}
      </div>
      <SimpleTable
        caption="Data ablations"
        rows={textRows}
        rowKey={(r) => r.name}
        columns={[
          {
            header: "Model",
            cell: (r) =>
              isReleased(r.name) ? (
                <span className="font-medium text-groundex">{r.name}</span>
              ) : (
                r.name
              ),
          },
          ...MEASURES.map((m) => ({
            header: m.label,
            numeric: true,
            cell: (r: (typeof textRows)[number]) => r[m.key],
          })),
        ]}
      />
    </div>
  );
}
