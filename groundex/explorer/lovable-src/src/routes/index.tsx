import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";

import { EvidenceTrail } from "@/components/overview/EvidenceTrail";
import { StatTiles } from "@/components/overview/StatTiles";
import { LoadError } from "@/components/site/LoadError";
import { Skeleton } from "@/components/ui/skeleton";
import { useData, useExamples } from "@/lib/explorer";
import { pageHead, WHAT_GROUNDEX_IS } from "@/lib/head";

const HERO_EXAMPLE_ID = "real-0006";

export const Route = createFileRoute("/")({
  head: () => pageHead("Overview", "/"),
  component: Index,
});

const NEXT = [
  { to: "/compare", title: "Compare", text: "See both models on the same documents" },
  { to: "/try", title: "Try it", text: "Run the model on your own document" },
  {
    to: "/quote-check",
    title: "Quote check",
    text: "Check any model's quotes against its document",
  },
  {
    to: "/white-circle",
    title: "White Circle study",
    text: "How a reward taught the model to invent values, and how White Circle reduced it",
  },
  {
    to: "/how",
    title: "How it was made",
    text: "What ran where: Modal, Nebius Token Factory, White Circle, OpenRouter, Firecrawl, Hugging Face, Lovable",
  },
] as const;

function HeroTrail() {
  const query = useExamples();
  if (query.isPending) {
    return (
      <div aria-busy="true" aria-label="Loading the example document">
        <div className="grid gap-5 sm:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] sm:items-center sm:gap-6">
          <Skeleton className="h-[340px] sm:h-[420px]" />
          <Skeleton className="h-[280px]" />
        </div>
        <Skeleton className="mt-3 h-4 w-56" />
      </div>
    );
  }
  if (query.isError) {
    return (
      <LoadError
        file="examples.json"
        error={query.error}
        onRetry={() => void query.refetch()}
        retrying={query.isFetching}
      />
    );
  }
  const index = query.data.data.examples.findIndex((e) => e.id === HERO_EXAMPLE_ID);
  const ex = query.data.data.examples[index];
  const exText = query.data.text.examples[index];
  if (!ex || !exText) {
    return (
      <p className="rounded-lg border border-border bg-card p-4 text-sm text-muted-foreground">
        Example {HERO_EXAMPLE_ID} is not in examples.json.
      </p>
    );
  }
  return <EvidenceTrail ex={ex} exText={exText} />;
}

function Stats() {
  const query = useData();
  if (query.isPending) {
    return (
      <div
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        aria-busy="true"
        aria-label="Loading results"
      >
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-44" />
        ))}
      </div>
    );
  }
  if (query.isError) {
    return (
      <LoadError
        file="data.json"
        error={query.error}
        onRetry={() => void query.refetch()}
        retrying={query.isFetching}
        className="max-w-xl"
      />
    );
  }
  return <StatTiles loaded={query.data} />;
}

function Index() {
  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 sm:px-6">
      <section className="grid gap-12 py-12 sm:py-16 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:items-center lg:gap-14 lg:py-20">
        <div>
          <h1 className="font-serif text-[2.75rem] leading-[1.05] tracking-tight text-foreground sm:text-6xl">
            Every value comes with a quote you can check.
          </h1>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-muted-foreground sm:text-[17px]">
            {WHAT_GROUNDEX_IS}
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to="/compare"
              className="inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90"
            >
              Compare with the base model
              <ArrowRight className="size-4" aria-hidden />
            </Link>
            <Link
              to="/try"
              className="inline-flex items-center rounded-md border border-border bg-card px-4 py-2.5 text-sm font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
            >
              Try it on your document
            </Link>
          </div>
        </div>
        <div className="min-w-0">
          <HeroTrail />
        </div>
      </section>

      <section aria-labelledby="stats" className="border-t border-border py-12">
        <h2 id="stats" className="sr-only">
          Base model and groundex, side by side
        </h2>
        <Stats />
      </section>

      <section aria-labelledby="tour" className="border-t border-border py-12">
        <h2 id="tour" className="font-serif text-3xl text-foreground">
          An 85-second tour
        </h2>
        <figure className="mt-6">
          <video
            className="aspect-video w-full rounded-lg bg-secondary object-contain"
            controls
            preload="metadata"
            aria-label="An 85-second tour of groundex"
            src="https://huggingface.co/spaces/trebell/groundex/resolve/main/demo.mp4"
          />
          <figcaption className="mt-3 text-sm leading-relaxed text-muted-foreground">
            A silent screen recording of this site: compare, a failure, the White Circle study, the
            live model, and how it was made.
          </figcaption>
        </figure>
      </section>

      <section aria-labelledby="next" className="border-t border-border py-12">
        <h2 id="next" className="sr-only">
          More on this site
        </h2>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {NEXT.map((card) => (
            <li key={card.to} className="flex">
              <Link
                to={card.to}
                className="group flex w-full flex-col rounded-lg border border-border bg-card p-5 transition-colors hover:border-primary"
              >
                <h3 className="font-serif text-xl tracking-tight text-foreground">{card.title}</h3>
                <p className="mt-2 flex-1 text-sm leading-relaxed text-muted-foreground">
                  {card.text}
                </p>
                <ArrowRight
                  className="mt-4 size-4 text-muted-foreground transition-colors group-hover:text-primary"
                  aria-hidden
                />
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
