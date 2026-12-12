import { createFileRoute } from "@tanstack/react-router";

import { CompareView } from "@/components/compare/CompareView";
import type { Model } from "@/components/compare/types";
import { LoadError } from "@/components/site/LoadError";
import { Skeleton } from "@/components/ui/skeleton";
import { useExamples } from "@/lib/explorer";
import { pageHead } from "@/lib/head";

interface CompareSearch {
  id?: string;
  model?: string;
}

const DESCRIPTION =
  "The base model and groundex on the same documents: every field, its value, and the quote each model gave, highlighted in the document.";

export const Route = createFileRoute("/compare")({
  validateSearch: (search: Record<string, unknown>): CompareSearch => {
    const out: CompareSearch = {};
    const id = search["id"];
    const model = search["model"];
    if ((typeof id === "string" || typeof id === "number") && String(id)) out.id = String(id);
    if (typeof model === "string" && model) out.model = model;
    return out;
  },
  head: () => pageHead("Compare", "/compare", DESCRIPTION),
  component: ComparePage,
});

function CompareSkeleton() {
  return (
    <div
      className="grid gap-8 lg:grid-cols-[264px_minmax(0,1fr)]"
      aria-busy="true"
      aria-label="Loading examples"
    >
      <div className="flex gap-3 overflow-hidden lg:flex-col">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-36 w-[260px] shrink-0 lg:w-full" />
        ))}
      </div>
      <div className="min-w-0 space-y-4">
        <Skeleton className="h-9 w-2/3" />
        <Skeleton className="h-4 w-full max-w-xl" />
        <Skeleton className="h-4 w-full max-w-lg" />
        <div className="grid gap-6 pt-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <Skeleton className="h-[60vh]" />
          <Skeleton className="h-[60vh]" />
        </div>
      </div>
    </div>
  );
}

function ComparePage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const query = useExamples();
  const model: Model =
    search.model === "base" || search.model === "gold" ? search.model : "groundex";

  const setModel = (next: Model) =>
    void navigate({
      to: ".",
      search: (prev) => {
        const out: CompareSearch = {};
        if (prev.id) out.id = prev.id;
        if (next !== "groundex") out.model = next;
        return out;
      },
      replace: true,
      resetScroll: false,
    });

  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 py-10 sm:px-6 sm:py-12">
      <h1 className="font-serif text-4xl tracking-tight text-foreground">Compare</h1>
      <p className="mt-2 mb-8 text-base text-muted-foreground">
        See both models on the same documents.
      </p>
      {query.isPending ? (
        <CompareSkeleton />
      ) : query.isError ? (
        <LoadError
          file="examples.json"
          error={query.error}
          onRetry={() => void query.refetch()}
          retrying={query.isFetching}
          className="max-w-xl"
        />
      ) : (
        <CompareView loaded={query.data} id={search.id} model={model} onModel={setModel} />
      )}
    </div>
  );
}
