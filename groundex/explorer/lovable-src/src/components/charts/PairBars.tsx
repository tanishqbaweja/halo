import { isSupportingJudgeRow, type PairDatum } from "@/lib/results";

import { ChartBlock } from "./ChartBlock";
import { HBarChart, chartMax, type HBarRow } from "./HBarChart";
import { SimpleTable, type Column } from "./SimpleTable";

const SLATE = "var(--series-base)";
const TEAL = "var(--series-groundex)";

export interface PairGroup {
  label?: string;
  /** A small chip beside every row of the group. */
  chip?: string;
  rows: PairDatum[];
}

/** Grouped horizontal bars for base/groundex rows, with a legend and a table view. */
export function PairBars({
  title,
  groups,
  baseLabel = "Base model",
  supportingJudgeRows = false,
}: {
  title: string;
  groups: PairGroup[];
  /** The slate series; in some blocks the "base" column is an alternative, not the base model. */
  baseLabel?: string;
  supportingJudgeRows?: boolean;
}) {
  const toRows = (group: PairGroup): HBarRow[] =>
    group.rows.map((r, index) => ({
      key: `${index}-${r.name}`,
      title: r.name,
      label: (
        <>
          <span
            className={
              supportingJudgeRows && isSupportingJudgeRow(r.name)
                ? "pl-3 text-muted-foreground"
                : undefined
            }
          >
            {r.name}
          </span>
          {group.chip ? (
            <span className="mt-1 self-start rounded-sm border border-groundex px-1.5 py-px text-[11px] leading-snug text-groundex">
              {group.chip}
            </span>
          ) : null}
          {r.note ? <span className="mt-1 text-[11px] text-muted-foreground">{r.note}</span> : null}
        </>
      ),
      bars: [
        {
          series: baseLabel,
          value: r.base,
          text: r.baseText,
          fill:
            supportingJudgeRows && isSupportingJudgeRow(r.name)
              ? "var(--series-base-supporting)"
              : SLATE,
        },
        {
          series: "groundex",
          value: r.groundex,
          text: r.groundexText,
          fill:
            supportingJudgeRows && isSupportingJudgeRow(r.name)
              ? "var(--series-groundex-supporting)"
              : TEAL,
        },
      ],
    }));
  const chartGroups = groups.map((g) => ({ ...g, chartRows: toRows(g) }));
  const max = chartMax(chartGroups.flatMap((g) => g.chartRows));
  const all = groups.flatMap((g) => g.rows.map((row) => ({ row, chip: g.chip })));
  const hasNotes = all.some(({ row, chip }) => row.note || chip);

  const columns: Column<(typeof all)[number]>[] = [
    { header: "Row", cell: ({ row }) => row.name },
    { header: baseLabel, numeric: true, cell: ({ row }) => row.baseText },
    {
      header: "groundex",
      numeric: true,
      cell: ({ row }) => <span className="text-groundex">{row.groundexText}</span>,
    },
  ];
  if (hasNotes)
    columns.push({
      header: "Note",
      cell: ({ row, chip }) => [chip, row.note].filter(Boolean).join("; "),
    });

  return (
    <ChartBlock
      legend={[
        { label: baseLabel, color: SLATE },
        { label: "groundex", color: TEAL },
      ]}
      chart={
        <div className="space-y-5">
          {chartGroups.map((g, i) => (
            <div key={g.label || i} className={i > 0 ? "border-t border-border pt-5" : undefined}>
              {g.label ? (
                <p className="mb-2 text-xs font-medium text-muted-foreground">{g.label}</p>
              ) : null}
              <HBarChart
                rows={g.chartRows}
                domainMax={max}
                {...(supportingJudgeRows ? { rowHeight: 120 } : {})}
              />
            </div>
          ))}
        </div>
      }
      table={
        <SimpleTable
          caption={title}
          rows={all}
          columns={columns}
          rowKey={({ row }, index) => `${index}-${row.name}`}
        />
      }
    />
  );
}
