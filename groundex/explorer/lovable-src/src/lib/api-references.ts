import type { ApiReferenceModel, ApiReferences, AsTextOf } from "./explorer";

export type ApiReferenceText = AsTextOf<ApiReferenceModel>;

export interface ApiReferenceRow {
  data: ApiReferenceModel;
  text: ApiReferenceText;
}

/** Keep the file's order, except that groundex always leads the comparison. */
export function groundexFirst<T extends { is_groundex: boolean }>(rows: readonly T[]): T[] {
  return rows
    .map((row, index) => ({ row, index }))
    .sort((a, b) => Number(b.row.is_groundex) - Number(a.row.is_groundex) || a.index - b.index)
    .map(({ row }) => row);
}

/** Pair each parsed model with the strings its numbers were written with. */
export function apiReferenceRows(
  data: ApiReferences,
  text: AsTextOf<ApiReferences>,
): ApiReferenceRow[] {
  return groundexFirst(data.models).flatMap((model) => {
    const modelText = text.models[data.models.indexOf(model)];
    return modelText ? [{ data: model, text: modelText }] : [];
  });
}

/** Readable 1–2–5 ticks across a positive log-scale domain. */
export function logCostTicks([min, max]: readonly [number, number]): number[] {
  const ticks: number[] = [];
  for (
    let exponent = Math.floor(Math.log10(min));
    exponent <= Math.ceil(Math.log10(max));
    exponent++
  ) {
    for (const factor of [1, 2, 5]) {
      const tick = factor * 10 ** exponent;
      if (tick >= min && tick <= max) ticks.push(tick);
    }
  }
  return ticks;
}

export interface ApiChartPoint {
  model: string;
  setting: string;
  isGroundex: boolean;
  cost: number;
  exact: number;
  costText: string;
  exactText: string;
}

/** Only models with both real-document measurements can appear on the scatter plot. */
export function apiChartPoints(rows: readonly ApiReferenceRow[]): ApiChartPoint[] {
  return rows.flatMap(({ data, text }) => {
    const cost = data.real_cost_per_document_usd;
    const exact = data.real_doc_exact;
    const costText = text.real_cost_per_document_usd;
    const exactText = text.real_doc_exact;
    if (cost === null || exact === null || costText === null || exactText === null) return [];
    return [
      {
        model: data.model,
        setting: data.setting,
        isGroundex: data.is_groundex,
        cost,
        exact,
        costText,
        exactText,
      },
    ];
  });
}
