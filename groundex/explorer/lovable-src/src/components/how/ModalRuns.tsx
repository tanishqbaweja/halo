import { ArrowDown, ArrowUp, ArrowUpDown, Search } from "lucide-react";

import { ChartBlock } from "@/components/charts/ChartBlock";
import { HBarChart } from "@/components/charts/HBarChart";
import { SimpleTable } from "@/components/charts/SimpleTable";
import type { Loaded, PlatformsFile } from "@/lib/explorer";
import { usdText } from "@/lib/format";
import { filterAndSortRuns, topResource, type RunSort, type SortDir } from "@/lib/platforms";
import { cn } from "@/lib/utils";

const RUN_FOLDER_BASE = "https://github.com/tanishqbaweja/halo/tree/work/groundex/results/runs/";
const TEAL = "var(--series-groundex)";

export function ModalSentence({ loaded }: { loaded: Loaded<PlatformsFile> }) {
  const m = loaded.text.modal;
  const d = loaded.data.modal;
  const n = "font-mono";
  return (
    <p className="max-w-3xl text-base leading-relaxed text-foreground">
      <span className={n}>{m.app_runs}</span> Modal app runs from{" "}
      <span className={n}>{m.period.from}</span> to <span className={n}>{m.period.to}</span>,{" "}
      <span className={n}>{usdText(d.total_usd)}</span> metered in all (paid from credits);{" "}
      <span className={n}>{m.matched.app_runs}</span> of them,{" "}
      <span className={n}>{usdText(d.matched.cost_usd)}</span>, are matched to their run folders
      through the app ids in the saved logs.
    </p>
  );
}

function resourcesText(resources: Record<string, number>): string {
  return Object.entries(resources)
    .map(([name, usd]) => `${name} ${usdText(usd)}`)
    .join(", ");
}

/** Cost per Modal app. */
export function AppCosts({ loaded }: { loaded: Loaded<PlatformsFile> }) {
  const apps = Object.entries(loaded.data.modal.by_app).map(([name, app]) => {
    const text = loaded.text.modal.by_app[name];
    return {
      name,
      app,
      runs: text?.app_runs ?? String(app.app_runs),
      cost: usdText(app.cost_usd),
      resources: resourcesText(app.resources_usd),
    };
  });
  return (
    <ChartBlock
      chart={
        <HBarChart
          rowHeight={48}
          rows={apps.map((a) => ({
            key: a.name,
            title: a.name,
            label: (
              <>
                <span className="[overflow-wrap:anywhere] font-mono text-[12px]">{a.name}</span>
                <span className="mt-0.5 text-[11px] text-muted-foreground">
                  {a.runs} {a.runs === "1" ? "run" : "runs"}
                </span>
              </>
            ),
            detail: (
              <div className="mt-2 space-y-1.5 border-t border-border pt-2 text-muted-foreground">
                <p>{a.app.what}</p>
                <p className="font-mono text-[11px]">{a.resources}</p>
              </div>
            ),
            bars: [{ series: "Metered cost", value: a.app.cost_usd, text: a.cost, fill: TEAL }],
          }))}
        />
      }
      table={
        <SimpleTable
          caption="Cost per Modal app"
          rows={apps}
          rowKey={(a) => a.name}
          columns={[
            { header: "App", cell: (a) => <span className="font-mono text-[13px]">{a.name}</span> },
            { header: "What", cell: (a) => a.app.what },
            { header: "Runs", numeric: true, cell: (a) => a.runs },
            { header: "Cost", numeric: true, cell: (a) => a.cost },
            {
              header: "Resources",
              cell: (a) => <span className="font-mono text-[12px]">{a.resources}</span>,
            },
          ]}
        />
      }
    />
  );
}

export interface RunsView {
  q: string;
  sort: RunSort;
  dir: SortDir;
}

const SORTABLE: { header: string; sort?: RunSort; numeric?: boolean }[] = [
  { header: "Run folder", sort: "folder" },
  { header: "Apps" },
  { header: "Days", sort: "days" },
  { header: "Cost", sort: "cost", numeric: true },
  { header: "Top resource" },
];

/** Every run folder with its Modal cost; the search and the order live in the URL. */
export function RunsTable({
  loaded,
  view,
  onView,
}: {
  loaded: Loaded<PlatformsFile>;
  view: RunsView;
  onView: (next: RunsView) => void;
}) {
  const all = Object.entries(loaded.data.modal.by_run).map(([folder, run]) => {
    const top = topResource(run.resources_usd);
    return {
      folder,
      apps: run.apps,
      days: run.days,
      cost: run.cost_usd,
      top,
      topUsd: top ? run.resources_usd[top] : undefined,
    };
  });
  const rows = filterAndSortRuns(all, view.q, view.sort, view.dir);
  const sortBy = (sort: RunSort) =>
    onView({
      ...view,
      sort,
      dir:
        view.sort === sort
          ? view.dir === "asc"
            ? "desc"
            : "asc"
          : sort === "cost"
            ? "desc"
            : "asc",
    });

  return (
    <div>
      <label className="relative block max-w-sm">
        <span className="sr-only">Search run folders, apps or days</span>
        <Search
          className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden
        />
        <input
          type="search"
          value={view.q}
          onChange={(e) => onView({ ...view, q: e.target.value })}
          placeholder="Search run folders, apps or days"
          className="h-10 w-full rounded-md border border-border bg-card pr-3 pl-9 text-sm text-foreground placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
        />
      </label>

      <div className="mt-4 max-h-[640px] overflow-auto rounded-lg border border-border bg-card">
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">Every Modal run, by run folder</caption>
          <thead>
            <tr>
              {SORTABLE.map((c) => {
                const active = c.sort !== undefined && view.sort === c.sort;
                const Icon = !active ? ArrowUpDown : view.dir === "asc" ? ArrowUp : ArrowDown;
                return (
                  <th
                    key={c.header}
                    scope="col"
                    aria-sort={
                      active ? (view.dir === "asc" ? "ascending" : "descending") : undefined
                    }
                    className={cn(
                      "sticky top-0 z-10 border-b border-border bg-card px-4 py-2.5 text-xs font-medium whitespace-nowrap text-muted-foreground",
                      c.numeric ? "text-right" : "text-left",
                    )}
                  >
                    {c.sort ? (
                      <button
                        type="button"
                        onClick={() => sortBy(c.sort as RunSort)}
                        className={cn(
                          "inline-flex items-center gap-1 rounded-sm hover:text-foreground",
                          active && "text-foreground",
                        )}
                      >
                        {c.header}
                        <Icon className="size-3" aria-hidden />
                      </button>
                    ) : (
                      c.header
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.folder} className="border-b border-border last:border-b-0">
                <td className="px-4 py-2.5 align-top">
                  <a
                    href={RUN_FOLDER_BASE + r.folder}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-mono text-[13px] text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
                  >
                    {r.folder}
                  </a>
                </td>
                <td className="px-4 py-2.5 align-top">
                  <span className="flex flex-wrap gap-1">
                    {r.apps.map((app) => (
                      <span
                        key={app}
                        className="rounded-sm border border-border px-1.5 py-0.5 font-mono text-[11px] whitespace-nowrap text-foreground"
                      >
                        {app}
                      </span>
                    ))}
                  </span>
                </td>
                <td className="px-4 py-2.5 align-top font-mono text-[13px] whitespace-nowrap text-muted-foreground">
                  {r.days.map((day) => (
                    <span key={day} className="block">
                      {day}
                    </span>
                  ))}
                </td>
                <td className="px-4 py-2.5 text-right align-top font-mono text-[13px] whitespace-nowrap tabular-nums">
                  {usdText(r.cost)}
                </td>
                <td className="px-4 py-2.5 align-top whitespace-nowrap text-muted-foreground">
                  {r.top ?? null}
                  {r.topUsd !== undefined ? (
                    <span className="ml-2 font-mono text-[12px]">{usdText(r.topUsd)}</span>
                  ) : null}
                </td>
              </tr>
            ))}
            {rows.length === 0 ? (
              <tr>
                <td colSpan={SORTABLE.length} className="px-4 py-6 text-muted-foreground">
                  No run folder matches this search.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
      <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted-foreground">
        {loaded.text.modal.note}
      </p>
    </div>
  );
}
