import type { ExampleField, ModelResult } from "./explorer";

/** The six outcome codes, in the order the legend shows them. */
export const OUTCOME_CODES = [
  "correct",
  "correct_null",
  "bad_evidence",
  "wrong_value",
  "missed",
  "hallucinated",
] as const;

/** "Fully right" means the right value with a verbatim quote, or rightly null. */
export function isFullyRight(outcome: string | undefined): boolean {
  return outcome === "correct" || outcome === "correct_null";
}

export function countFullyRight(model: ModelResult, fields: readonly ExampleField[]): number {
  return fields.filter((f) => isFullyRight(model.fields[f.name]?.outcome)).length;
}

const SEVERITY: Record<string, number> = {
  correct_null: 0,
  correct: 1,
  bad_evidence: 2,
  missed: 3,
  wrong_value: 4,
  hallucinated: 5,
};

/** When several fields quote the same text, the highlight takes the most serious outcome. */
export function mostSerious(outcomes: readonly string[]): string | undefined {
  return [...outcomes].sort((a, b) => (SEVERITY[b] ?? -1) - (SEVERITY[a] ?? -1))[0];
}
