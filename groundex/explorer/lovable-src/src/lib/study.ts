import type { Checkpoint } from "./explorer";
import { percentText } from "./format";
import type { AsText } from "./number-text";

/** One measure of a checkpoint, e.g. the citation reward or a White Circle flag rate. */
export interface Measure {
  key: string;
  label: string;
  /** The file holds a rate between 0 and 1 that the page shows in percent. */
  percent: boolean;
  pick: (c: Checkpoint) => number | undefined;
}

export interface ArmPoint {
  step: number;
  stepText: string;
  /** Plot positions (percent measures are already multiplied by 100). */
  a?: number;
  b3?: number;
  /** What the page prints: the file's characters, in percent where the measure says so. */
  aText?: string;
  b3Text?: string;
}

/**
 * Both arms of one measure against the training step. The "start" checkpoint is the common
 * starting point of both arms, so it is the first point of both lines.
 */
export function armSeries(
  checkpoints: readonly Checkpoint[],
  text: readonly AsText<Checkpoint>[],
  measure: Measure,
): ArmPoint[] {
  const byStep = new Map<number, ArmPoint>();
  checkpoints.forEach((c, i) => {
    const t = text[i];
    const value = measure.pick(c);
    // The text tree has the same shape, with every number kept as its characters.
    const raw = t ? (measure.pick(t as unknown as Checkpoint) as unknown) : undefined;
    if (!t || value === undefined || typeof raw !== "string") return;
    const plot = measure.percent ? value * 100 : value;
    const printed = measure.percent ? `${percentText(raw)}%` : raw;
    let p = byStep.get(c.step);
    if (!p) {
      p = { step: c.step, stepText: t.step };
      byStep.set(c.step, p);
    }
    if (c.arm === "a" || c.arm === "start") {
      p.a = plot;
      p.aText = printed;
    }
    if (c.arm === "b3" || c.arm === "start") {
      p.b3 = plot;
      p.b3Text = printed;
    }
  });
  return [...byStep.values()].sort((x, y) => x.step - y.step);
}

/** "unstated_field" is shown as "unstated field". */
export function policyLabel(policy: string): string {
  return policy.replaceAll("_", " ");
}

/** The pooled share (%) of one arm on one evaluation set, whichever key the file uses for it. */
export function pooledShare<T>(arm: Record<string, T>): T | undefined {
  return arm["hallucination_pct_pooled"] ?? arm["unstated_fields_answered_pct"];
}
