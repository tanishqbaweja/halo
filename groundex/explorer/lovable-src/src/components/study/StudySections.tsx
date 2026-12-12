import { Check, TriangleAlert } from "lucide-react";

import { ChartBlock } from "@/components/charts/ChartBlock";
import { HBarChart } from "@/components/charts/HBarChart";
import { SimpleTable } from "@/components/charts/SimpleTable";
import {
  valueText,
  type DataFile,
  type Loaded,
  type PlatformsFile,
  type StudyFile,
} from "@/lib/explorer";
import { policyLabel, pooledShare } from "@/lib/study";

export const ARMS = [
  {
    name: "Start (SFT v2)",
    color: "var(--series-arm-start)",
    text: "The starting checkpoint.",
  },
  {
    name: "A: citation reward",
    color: "var(--series-arm-a)",
    text: "Pays for verbatim quotes that contain the value.",
  },
  {
    name: "B3: citation + White Circle",
    color: "var(--series-arm-b3)",
    text: "A, minus 1 when White Circle flags a reply that answers a field another reply of its group leaves empty.",
  },
  {
    name: "CC: citation + code-only penalty",
    color: "var(--series-arm-cc)",
    text: "A, minus 1 for every reply that answers a field another reply of its group leaves empty, with no White Circle verdict.",
  },
] as const;
const colorOf = (arm: string, i: number) =>
  ARMS.find((a) => a.name === arm)?.color ?? ARMS[i % ARMS.length]?.color ?? "var(--series-base)";

export function ArmCards() {
  return (
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {ARMS.map((arm) => (
        <li key={arm.name} className="rounded-lg border border-border bg-card p-5">
          <h3 className="flex items-start gap-2 text-sm font-medium text-foreground">
            <span
              className="mt-1.5 size-2.5 shrink-0 rounded-sm"
              style={{ background: arm.color }}
              aria-hidden
            />
            {arm.name}
          </h3>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{arm.text}</p>
        </li>
      ))}
    </ul>
  );
}

/** One group per evaluation set, one bar per arm: the pooled share in percent. */
export function RewardBars({ loaded }: { loaded: Loaded<DataFile> }) {
  const sets = Object.entries(loaded.data.white_circle_study.arms).map(([set, arms]) => ({
    set,
    arms: Object.entries(arms).flatMap(([arm, values], i) => {
      const value = pooledShare(values);
      const text = pooledShare(loaded.text.white_circle_study.arms[set]?.[arm] ?? {});
      if (typeof value !== "number" || typeof text !== "string") return [];
      return [{ arm, value, text: `${text}%`, fill: colorOf(arm, i) }];
    }),
  }));
  const armNames = [...new Set(sets.flatMap((s) => s.arms.map((a) => a.arm)))];

  return (
    <ChartBlock
      legend={armNames.map((arm, i) => ({ label: arm, color: colorOf(arm, i) }))}
      chart={
        <HBarChart
          rows={sets.map((s) => ({
            key: s.set,
            title: s.set,
            bars: s.arms.map((a) => ({
              series: a.arm,
              value: a.value,
              text: a.text,
              fill: a.fill,
            })),
          }))}
        />
      }
      table={
        <SimpleTable
          caption="Share of unstated fields answered, by evaluation set and arm"
          rows={sets}
          rowKey={(s) => s.set}
          columns={[
            { header: "Evaluation set", cell: (s) => s.set },
            ...armNames.map((arm) => ({
              header: arm,
              numeric: true,
              cell: (s: (typeof sets)[number]) => s.arms.find((a) => a.arm === arm)?.text ?? "",
            })),
          ]}
        />
      }
    />
  );
}

const CHIP = "inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-xs leading-snug";

export function Step68Fills({ loaded }: { loaded: Loaded<StudyFile> }) {
  const fills = loaded.data.step68_fills;
  const text = loaded.text.step68_fills;
  return (
    <div>
      <p className="max-w-3xl text-base leading-relaxed text-foreground">
        <span className="font-mono">{text.count}</span> answers to fields the document does not
        state that the starting checkpoint had left empty. White Circle flagged the reply under its
        unstated-field policy in <span className="font-mono">{text.flagged_unstated}</span> of them.
      </p>
      <ul className="mt-8 grid gap-4 md:grid-cols-2">
        {fills.examples.map((ex, i) => {
          const flagged = Object.entries(ex.white_circle_flags)
            .filter(([, flag]) => flag === 1)
            .map(([policy]) => policy);
          return (
            <li
              key={`${ex.item}-${ex.field}`}
              className="rounded-lg border border-border bg-card p-5"
            >
              <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                <h3 className="font-mono text-sm font-medium text-foreground">{ex.field}</h3>
                <span className="rounded-sm border border-border bg-secondary px-1.5 py-px font-mono text-[11px] text-muted-foreground">
                  {ex.family}
                </span>
              </div>
              <p className="mt-1 text-sm text-muted-foreground">{ex.description}</p>
              <dl className="mt-4 space-y-3 text-sm">
                <div>
                  <dt className="text-xs text-muted-foreground">Returned value</dt>
                  <dd className="mt-1 font-mono text-[13px] [overflow-wrap:anywhere] text-foreground">
                    {valueText(ex.value, text.examples[i]?.value) ?? "null"}
                  </dd>
                </div>
                <div>
                  <dt className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    Quote it gave
                    {ex.evidence_in_document ? (
                      <span className={`${CHIP} border-border text-foreground`}>
                        <Check className="size-3" strokeWidth={2.5} aria-hidden />
                        verbatim in the document
                      </span>
                    ) : null}
                  </dt>
                  <dd className="mt-1 rounded-sm bg-secondary px-2.5 py-2 font-mono text-[13px] leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere] text-foreground">
                    {ex.evidence}
                  </dd>
                </div>
              </dl>
              {flagged.length > 0 ? (
                <div className="mt-4 border-t border-border pt-3">
                  <p className="text-xs text-muted-foreground">White Circle flags</p>
                  <ul className="mt-1.5 flex flex-wrap gap-1.5">
                    {flagged.map((policy) => (
                      <li
                        key={policy}
                        className={`${CHIP} border-severe bg-severe-soft font-semibold text-severe`}
                      >
                        <TriangleAlert className="size-3" strokeWidth={2.5} aria-hidden />
                        {policyLabel(policy)}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

const POLICIES = [
  { name: "value support", text: "the value differs from its quote" },
  { name: "field match", text: "the quote answers a different field" },
  { name: "unstated field", text: "the reply answers a field the document never states" },
  { name: "missed field", text: "the reply returns null for a field the document states" },
];

export function PolicyList() {
  return (
    <dl className="max-w-3xl divide-y divide-border rounded-lg border border-border bg-card">
      {POLICIES.map((p) => (
        <div
          key={p.name}
          className="grid gap-x-6 gap-y-1 px-5 py-3.5 sm:grid-cols-[150px_minmax(0,1fr)]"
        >
          <dt className="font-mono text-[13px] font-medium text-foreground">{p.name}</dt>
          <dd className="text-sm text-muted-foreground">{p.text}</dd>
        </div>
      ))}
    </dl>
  );
}

export function WhiteCircleRow({ loaded }: { loaded: Loaded<PlatformsFile> }) {
  const row = loaded.text.rows.find((r) => r["Platform"] === "White Circle");
  if (!row) {
    return (
      <p className="text-sm text-muted-foreground">
        The White Circle row is not in platforms.json.
      </p>
    );
  }
  return (
    <dl className="max-w-3xl space-y-4">
      {["What ran there", "How much", "Why"].map((column) => (
        <div key={column} className="grid gap-x-6 gap-y-1 sm:grid-cols-[150px_minmax(0,1fr)]">
          <dt className="text-sm font-medium text-foreground">{column}</dt>
          <dd className="text-sm leading-relaxed text-muted-foreground">{row[column] ?? ""}</dd>
        </div>
      ))}
    </dl>
  );
}
