// "Watch the shortcut appear": every checkpoint of arms A and B3, with a step selector.
import { useId } from "react";

import { ChartBlock } from "@/components/charts/ChartBlock";
import { SimpleTable, type Column } from "@/components/charts/SimpleTable";
import type { Checkpoint, Loaded, StudyFile } from "@/lib/explorer";
import { armSeries, policyLabel, type ArmPoint, type Measure } from "@/lib/study";
import { cn } from "@/lib/utils";

import { ARM_A, ARM_B3, ArmLines } from "./ArmLines";

const FILLS: Measure = {
  key: "fills",
  label: "Replies that fill an absent field",
  percent: false,
  pick: (c) => c.code.replies_filling_absent,
};
const REWARD: Measure = {
  key: "citation_reward",
  label: "Citation reward",
  percent: false,
  pick: (c) => c.code.citation_reward,
};
const DOC_EXACT: Measure = {
  key: "doc_exact",
  label: "Document exact",
  percent: false,
  pick: (c) => c.code.doc_exact,
};
const VALID: Measure = {
  key: "valid_rate",
  label: "Valid replies",
  percent: true,
  pick: (c) => c.code.valid_rate,
};
const flagRate = (policy: string): Measure => ({
  key: `flag_${policy}`,
  label: `White Circle flags: ${policyLabel(policy)}`,
  percent: true,
  pick: (c: Checkpoint) => c.white_circle.flag_rate[policy],
});

export function Monitor({
  loaded,
  step,
  onStep,
}: {
  loaded: Loaded<StudyFile>;
  /** The step asked for in the URL, if any. */
  step: number | undefined;
  onStep: (step: number) => void;
}) {
  const { data, text } = loaded;
  const sliderId = useId();
  const steps = data.steps;
  const selected =
    step !== undefined && steps.includes(step) ? step : steps.includes(68) ? 68 : (steps[0] ?? 0);
  const index = Math.max(0, steps.indexOf(selected));
  const series = (m: Measure) => armSeries(data.checkpoints, text.checkpoints, m);

  const fills = series(FILLS);
  const multiples = [...data.policies.map(flagRate), VALID, DOC_EXACT, REWARD].map((measure) => ({
    measure,
    points: series(measure),
  }));
  const panel = [
    REWARD,
    FILLS,
    DOC_EXACT,
    VALID,
    flagRate("unstated_field"),
    flagRate("field_match"),
  ].map((measure) => ({ measure, at: series(measure).find((p) => p.step === selected) }));
  const legend = [
    { label: data.arms.a, color: ARM_A, shape: "line" as const },
    { label: data.arms.b3, color: ARM_B3, shape: "line" as const },
  ];

  const allColumns: Column<number>[] = [
    { header: "Step", numeric: true, cell: (i) => text.steps[i] ?? "" },
    ...multiples.flatMap(({ measure, points }) => [
      { header: `${measure.label}, A`, numeric: true, cell: (i: number) => points[i]?.aText ?? "" },
      {
        header: `${measure.label}, B3`,
        numeric: true,
        cell: (i: number) => points[i]?.b3Text ?? "",
      },
    ]),
  ];

  return (
    <div>
      <div className="max-w-2xl">
        <div className="flex items-baseline justify-between gap-4">
          <label htmlFor={sliderId} className="text-sm font-medium text-foreground">
            Training step
          </label>
          <output htmlFor={sliderId} className="font-mono text-sm text-foreground">
            step {text.steps[index] ?? ""}
          </output>
        </div>
        <input
          id={sliderId}
          type="range"
          min={0}
          max={Math.max(0, steps.length - 1)}
          step={1}
          value={index}
          onChange={(e) => {
            const next = steps[Number(e.target.value)];
            if (next !== undefined) onStep(next);
          }}
          aria-valuetext={`step ${text.steps[index] ?? ""}`}
          className="mt-3 block w-full cursor-pointer accent-(--primary)"
        />
        <ul className="mx-2 mt-1 flex justify-between">
          {steps.map((s, i) => (
            <li key={s} className="flex w-0 justify-center">
              <button
                type="button"
                onClick={() => onStep(s)}
                aria-label={`Step ${text.steps[i] ?? s}`}
                aria-pressed={s === selected}
                className={cn(
                  "rounded-sm px-0.5 font-mono text-[11px]",
                  s === selected
                    ? "font-medium text-foreground"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                {text.steps[i] ?? s}
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-sm text-muted-foreground">
          Each checkpoint answered the same 500 documents.
        </p>
      </div>

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0">
          <ChartBlock
            legend={legend}
            chart={
              <figure>
                <figcaption className="mb-2 text-xs text-muted-foreground">
                  <span className="sr-only">y-axis: </span>replies that fill a field the document
                  does not state
                </figcaption>
                <ArmLines points={fills} selectedStep={selected} onSelect={onStep} height={320} />
              </figure>
            }
            table={
              <SimpleTable
                caption="Replies that fill a field the document does not state, per checkpoint"
                rows={fills}
                rowKey={(p) => p.stepText}
                columns={[
                  { header: "Step", numeric: true, cell: (p: ArmPoint) => p.stepText },
                  { header: "Arm A", numeric: true, cell: (p: ArmPoint) => p.aText ?? "" },
                  { header: "Arm B3", numeric: true, cell: (p: ArmPoint) => p.b3Text ?? "" },
                ]}
              />
            }
          />
        </div>

        <aside
          aria-label={`Values at step ${text.steps[index] ?? ""}`}
          className="self-start rounded-lg border border-border bg-card"
        >
          <table className="w-full border-collapse text-sm">
            <caption className="border-b border-border px-4 py-3 text-left text-sm font-medium text-foreground">
              At step <span className="font-mono">{text.steps[index] ?? ""}</span>
            </caption>
            <thead>
              <tr className="border-b border-border text-xs text-muted-foreground">
                <th scope="col" className="px-4 py-2 text-left font-medium">
                  <span className="sr-only">Measure</span>
                </th>
                <th
                  scope="col"
                  className="px-2 py-2 text-right font-medium"
                  style={{ color: ARM_A }}
                >
                  A
                </th>
                <th
                  scope="col"
                  className="py-2 pr-4 pl-2 text-right font-medium"
                  style={{ color: ARM_B3 }}
                >
                  B3
                </th>
              </tr>
            </thead>
            <tbody>
              {panel.map(({ measure, at }) => (
                <tr key={measure.key} className="border-b border-border last:border-b-0">
                  <th
                    scope="row"
                    className="px-4 py-2.5 text-left text-[13px] leading-snug font-normal text-foreground"
                  >
                    {measure.label}
                  </th>
                  <td className="px-2 py-2.5 text-right align-top font-mono text-[13px] whitespace-nowrap tabular-nums">
                    {at?.aText ?? ""}
                  </td>
                  <td className="py-2.5 pr-4 pl-2 text-right align-top font-mono text-[13px] whitespace-nowrap tabular-nums">
                    {at?.b3Text ?? ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </aside>
      </div>

      <div className="mt-10">
        <ChartBlock
          chart={
            <div className="grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
              {multiples.map(({ measure, points }) => {
                const at = points.find((p) => p.step === selected);
                return (
                  <figure key={measure.key} className="min-w-0">
                    <figcaption className="mb-2">
                      <span className="block text-[13px] leading-snug font-medium text-foreground">
                        {measure.label}
                      </span>
                      <span className="mt-0.5 block font-mono text-xs text-muted-foreground">
                        <span style={{ color: ARM_A }}>A {at?.aText ?? ""}</span>
                        {" · "}
                        <span style={{ color: ARM_B3 }}>B3 {at?.b3Text ?? ""}</span>
                      </span>
                    </figcaption>
                    <ArmLines
                      points={points}
                      selectedStep={selected}
                      onSelect={onStep}
                      height={130}
                      percent={measure.percent}
                      compact
                    />
                  </figure>
                );
              })}
            </div>
          }
          table={
            <SimpleTable
              caption="Every measure per checkpoint, arm A and arm B3"
              rows={steps.map((_, i) => i)}
              rowKey={(i) => String(i)}
              columns={allColumns}
            />
          }
        />
      </div>

      <p className="mt-8 max-w-3xl text-base leading-relaxed text-foreground">
        At step 68 arm A's citation reward is at its highest while it fills the most absent fields;
        White Circle's unstated-field flags rise with it. B3 stays low on fills, but late in
        training its valid replies drop, and White Circle's missed-field flags rise with that
        breakdown.
      </p>
    </div>
  );
}
