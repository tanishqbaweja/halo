import { JsonView } from "@/components/data/JsonView";
import { PillTabs } from "@/components/site/PillTabs";
import type { DatasetFile, Loaded } from "@/lib/explorer";

const PANE =
  "max-h-[60vh] overflow-auto p-4 font-mono text-[12.5px] leading-relaxed text-foreground";

export function TrainingRows({ loaded }: { loaded: Loaded<DatasetFile> }) {
  return (
    <PillTabs
      label="Training rows"
      tabs={loaded.data.training_rows.map((row) => ({
        key: row.id,
        label: row.family,
        content: (
          <div>
            <p className="flex flex-wrap gap-1.5 font-mono text-[11px] text-muted-foreground">
              <span className="rounded-sm border border-border px-1.5 py-0.5">{row.id}</span>
              <span className="rounded-sm border border-border px-1.5 py-0.5">{row.layout}</span>
            </p>
            <div className="mt-3 grid gap-4 lg:grid-cols-2">
              <figure className="min-w-0 rounded-lg border border-border bg-card">
                <figcaption className="border-b border-border px-4 py-2.5 text-xs font-medium text-foreground">
                  Prompt
                </figcaption>
                <pre
                  tabIndex={0}
                  className={`${PANE} [overflow-wrap:anywhere] whitespace-pre-wrap`}
                >
                  {row.prompt}
                </pre>
              </figure>
              <figure className="min-w-0 rounded-lg border border-border bg-card">
                <figcaption className="border-b border-border px-4 py-2.5 text-xs font-medium text-foreground">
                  Target
                </figcaption>
                <JsonView raw={row.target} className={PANE} />
              </figure>
            </div>
          </div>
        ),
      }))}
    />
  );
}
