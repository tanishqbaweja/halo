import { createFileRoute, Link } from "@tanstack/react-router";

import { AppCosts, ModalSentence, RunsTable, type RunsView } from "@/components/how/ModalRuns";
import { Pipeline } from "@/components/how/Pipeline";
import { PlatformsTable } from "@/components/how/PlatformsTable";
import { QueryBlock, Section, SUBTITLE_SKELETON } from "@/components/site/Page";
import { Skeleton } from "@/components/ui/skeleton";
import { usePlatforms } from "@/lib/explorer";
import { pageHead } from "@/lib/head";

const INTRO = "One Halo project, several platforms, each used for the part it is good at.";

interface HowSearch {
  q?: string;
  sort?: string;
  dir?: string;
}

export const Route = createFileRoute("/how")({
  validateSearch: (search: Record<string, unknown>): HowSearch => {
    const out: HowSearch = {};
    for (const key of ["q", "sort", "dir"] as const) {
      const value = search[key];
      if (typeof value === "string" && value !== "") out[key] = value;
      else if (typeof value === "number") out[key] = String(value);
    }
    return out;
  },
  head: () => pageHead("How it was made", "/how", `What ran where. ${INTRO}`),
  component: HowPage,
});

function HowPage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const platforms = usePlatforms();

  const view: RunsView = {
    q: search.q ?? "",
    sort: search.sort === "cost" || search.sort === "days" ? search.sort : "folder",
    dir: search.dir === "desc" ? "desc" : "asc",
  };
  const setView = (next: RunsView) => {
    const s: HowSearch = {};
    if (next.q) s.q = next.q;
    if (next.sort !== "folder") s.sort = next.sort;
    if (next.dir !== "asc") s.dir = next.dir;
    void navigate({ to: ".", search: s, replace: true, resetScroll: false });
  };

  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 sm:px-6 sm:pt-14">
      <header className="pb-10">
        <p className="text-sm text-muted-foreground">How it was made</p>
        <h1 className="mt-2 font-serif text-4xl leading-[1.08] tracking-tight text-foreground sm:text-5xl">
          What ran where
        </h1>
        <p className="mt-6 max-w-3xl text-base leading-relaxed text-muted-foreground sm:text-[17px]">
          {INTRO}
        </p>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          The code of this app's server routes and of the quote check is on the{" "}
          <Link
            to="/source"
            className="font-medium text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
          >
            Source
          </Link>{" "}
          page.
        </p>
      </header>

      <section aria-label="Pipeline" className="pb-12">
        <Pipeline query={platforms} />
      </section>

      <Section id="modal" title="Every Modal run">
        <QueryBlock
          query={platforms}
          file="platforms.json"
          skeleton={<Skeleton className="h-[520px]" />}
        >
          {(p) => (
            <>
              <ModalSentence loaded={p} />
              <div className="mt-8 max-w-4xl">
                <p className="mb-3 text-xs font-medium text-muted-foreground">
                  Metered cost per Modal app
                </p>
                <AppCosts loaded={p} />
              </div>
              <div className="mt-10">
                <RunsTable loaded={p} view={view} onView={setView} />
              </div>
            </>
          )}
        </QueryBlock>
      </Section>

      <Section
        id="platforms"
        title="Platforms used"
        subtitle={platforms.isPending ? SUBTITLE_SKELETON : (platforms.data?.text.what ?? null)}
      >
        <QueryBlock
          query={platforms}
          file="platforms.json"
          skeleton={<Skeleton className="h-96" />}
        >
          {(p) => <PlatformsTable loaded={p} />}
        </QueryBlock>
      </Section>
    </div>
  );
}
