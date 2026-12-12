import type { PairRow } from "./explorer";
import type { AsText } from "./number-text";

/** A base/groundex row with both its parsed values (bar lengths) and its printed values. */
export interface PairDatum {
  name: string;
  base: number;
  groundex: number;
  baseText: string;
  groundexText: string;
  note: string;
}

/** Individual judge rows support the majority verdict immediately above them. */
export function isSupportingJudgeRow(name: string): boolean {
  return name.startsWith("Judge");
}

export function zipPairRows(
  data: readonly PairRow[],
  text: readonly AsText<PairRow>[],
): PairDatum[] {
  return data.flatMap((row, i) => {
    const t = text[i];
    if (!t) return [];
    return [
      {
        name: row.name,
        base: row.base,
        groundex: row.groundex,
        baseText: t.base,
        groundexText: t.groundex,
        note: row.note ?? "",
      },
    ];
  });
}

const SEEDS_1_TO_3 = ["Eval seed 1", "Eval seed 2", "Eval seed 3"];
export const UNTOUCHED_MARK = "never used for a decision";

export interface RowGroup<T> {
  label: string;
  untouched: boolean;
  rows: T[];
}

/** Generated documents: seeds 1-3, then the seeds never used for a decision, then the rest. */
export function groupGeneratedRows<T extends { name: string }>(rows: readonly T[]): RowGroup<T>[] {
  const first = rows.filter((r) => SEEDS_1_TO_3.includes(r.name));
  const untouched = rows.filter((r) => r.name.includes(UNTOUCHED_MARK));
  const rest = rows.filter((r) => !first.includes(r) && !untouched.includes(r));
  return [
    { label: "Seeds 1-3", untouched: false, rows: first },
    { label: "Seeds never used for a decision", untouched: true, rows: untouched },
    { label: "", untouched: false, rows: rest },
  ].filter((g) => g.rows.length > 0);
}
