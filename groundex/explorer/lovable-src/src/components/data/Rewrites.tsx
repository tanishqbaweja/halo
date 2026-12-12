import type { ReactNode } from "react";

import { ChartBlock } from "@/components/charts/ChartBlock";
import { HBarChart } from "@/components/charts/HBarChart";
import { SimpleTable } from "@/components/charts/SimpleTable";
import { PillTabs } from "@/components/site/PillTabs";
import type { DatasetFile, Loaded, RewritePair } from "@/lib/explorer";
import { markOccurrences } from "@/lib/dataset";

const TEAL = "var(--series-groundex)";
const SLATE = "var(--series-base)";

function Tile({
  label,
  caption,
  children,
}: {
  label: ReactNode;
  caption?: string;
  children: ReactNode;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <dt className="text-xs [overflow-wrap:anywhere] text-muted-foreground">{label}</dt>
      <dd className="mt-1.5 font-mono text-xl font-medium text-foreground tabular-nums">
        {children}
      </dd>
      {caption ? <dd className="mt-1 text-xs text-muted-foreground">{caption}</dd> : null}
    </div>
  );
}

export function RewriteNumbers({ loaded }: { loaded: Loaded<DatasetFile> }) {
  const data = loaded.data.rewrites;
  const text = loaded.text.rewrites;
  const reasons = Object.entries(data.reasons).map(([reason, count]) => ({
    reason,
    count,
    text: text.reasons[reason] ?? String(count),
    fill: reason === "kept" ? TEAL : SLATE,
  }));
  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <dl className="grid grid-cols-2 content-start gap-3">
        <Tile label="Sent">{text.sent}</Tile>
        <Tile label="Kept">{text.kept}</Tile>
        {Object.keys(data.by_model).map((model) => {
          const m = text.by_model[model];
          return (
            <Tile
              key={model}
              label={<span className="font-mono">{model}</span>}
              caption="kept of sent"
            >
              {m ? `${m.kept} of ${m.sent}` : null}
            </Tile>
          );
        })}
      </dl>
      <div className="min-w-0">
        <p className="mb-3 text-xs font-medium text-muted-foreground">
          What happened to each rewrite
        </p>
        <ChartBlock
          legend={[
            { label: "Kept", color: TEAL },
            { label: "Not kept", color: SLATE },
          ]}
          chart={
            <HBarChart
              rows={reasons.map((r) => ({
                key: r.reason,
                title: r.reason,
                bars: [{ series: "Rewrites", value: r.count, text: r.text, fill: r.fill }],
              }))}
            />
          }
          table={
            <SimpleTable
              caption="What happened to each rewrite"
              rows={reasons}
              rowKey={(r) => r.reason}
              columns={[
                { header: "Outcome", cell: (r) => r.reason },
                { header: "Rewrites", numeric: true, cell: (r) => r.text },
              ]}
            />
          }
        />
      </div>
    </div>
  );
}

function MarkedText({ text, values }: { text: string; values: readonly string[] }) {
  return (
    <pre className="[overflow-wrap:anywhere] p-4 font-mono text-[12.5px] leading-relaxed whitespace-pre-wrap text-foreground">
      {markOccurrences(text, values).map((part, i) =>
        part.marked ? (
          <mark key={i} className="mark-pen mark-ok text-inherit">
            {part.text}
          </mark>
        ) : (
          <span key={i}>{part.text}</span>
        ),
      )}
    </pre>
  );
}

function PairView({ pair }: { pair: RewritePair }) {
  return (
    <div>
      <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        <span className="mr-1">
          Stated values, highlighted wherever they occur as a whole token in both columns:
        </span>
        {pair.stated_values.map((v, i) => (
          <span
            key={i}
            className="mark-pen mark-ok rounded-sm px-1 font-mono text-[11px] text-foreground"
          >
            {v}
          </span>
        ))}
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <figure className="min-w-0 rounded-lg border border-border bg-card">
          <figcaption className="border-b border-border px-4 py-2.5 text-xs font-medium text-foreground">
            Generated document
          </figcaption>
          <MarkedText text={pair.generated} values={pair.stated_values} />
        </figure>
        <figure className="min-w-0 rounded-lg border border-border bg-card">
          <figcaption className="border-b border-border px-4 py-2.5 text-xs font-medium text-foreground">
            Rewritten by <span className="font-mono">{pair.model}</span> as {pair.style}
          </figcaption>
          <MarkedText text={pair.rewrite} values={pair.stated_values} />
        </figure>
      </div>
    </div>
  );
}

export function RewritePairs({ loaded }: { loaded: Loaded<DatasetFile> }) {
  return (
    <PillTabs
      label="Rewrite pairs"
      tabs={loaded.data.rewrites.pairs.map((pair) => ({
        key: pair.source_id,
        label: `${pair.family} · ${pair.model}`,
        content: <PairView pair={pair} />,
      }))}
    />
  );
}
