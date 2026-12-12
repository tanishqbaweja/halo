// The few places where a number is reformatted instead of printed as the file writes it.

/** Seconds shown in minutes with one decimal. */
export function minutesText(seconds: number): string {
  return (seconds / 60).toFixed(1);
}

/** A whole number with thousands separators. */
export function thousandsText(value: number): string {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(value);
}

/** An amount in US dollars. */
export function usdText(value: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(value);
}

/** A judge agreement share shown as a percentage with exactly one decimal. */
export function percentOneDecimalText(rateText: string): string {
  return (Number(rateText) * 100).toFixed(1) + "%";
}

/** An answered-unstated share shown as a percentage with exactly two decimals. */
export function percentTwoDecimalsText(rateText: string | null): string {
  return rateText === null ? "not run" : (Number(rateText) * 100).toFixed(2) + "%";
}

/** A small model-run cost with four significant digits, retaining any trailing zero. */
export function significantUsdText(value: number | null): string {
  return value === null ? "not run" : "$" + value.toPrecision(4);
}

/**
 * A rate between 0 and 1, as written in a file, shown in percent. The decimal point is moved
 * in the text itself, so "0.124" becomes "12.4" with no rounding and no floating-point noise.
 */
export function percentText(rateText: string): string {
  const m = /^(-?)(\d+)(?:\.(\d+))?$/.exec(rateText.trim());
  if (!m) {
    const n = Number(rateText);
    return Number.isFinite(n) ? String(Number((n * 100).toPrecision(12))) : rateText;
  }
  const [, sign = "", whole = "0", fraction = ""] = m;
  const padded = fraction.padEnd(2, "0");
  const int = (whole + padded.slice(0, 2)).replace(/^0+(?=\d)/, "");
  const rest = padded.slice(2).replace(/0+$/, "");
  return sign + int + (rest ? "." + rest : "");
}
