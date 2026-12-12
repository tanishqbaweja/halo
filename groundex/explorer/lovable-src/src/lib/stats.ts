/** Mean of the values with a fixed number of decimals; null when a value is missing. */
export function meanText(values: readonly (number | undefined)[], digits: number): string | null {
  if (values.length === 0) return null;
  let sum = 0;
  for (const v of values) {
    if (typeof v !== "number" || !Number.isFinite(v)) return null;
    sum += v;
  }
  return (sum / values.length).toFixed(digits);
}
