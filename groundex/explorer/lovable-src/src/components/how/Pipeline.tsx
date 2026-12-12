// The pipeline as plain boxes and arrows. Every box is a button that opens a side panel
// with the platform's row of platforms.json, or a one-line description when it has none.
import type { UseQueryResult } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Fragment, useState } from "react";

import { LinkedText } from "@/components/site/LinkedText";
import { LoadError } from "@/components/site/LoadError";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import type { Loaded, PlatformsFile } from "@/lib/explorer";
import { cn } from "@/lib/utils";

interface Step {
  label: string;
  /** Values of the "Platform" column of platforms.json. */
  platforms?: string[];
  description?: string;
  page?: { to: "/white-circle" | "/training"; label: string };
}

const LANES: { name: string; flows: Step[][] }[] = [
  {
    name: "Training data",
    flows: [
      [
        {
          label: "groundex generator: documents and training rows",
          description:
            "The generator in the code repository writes synthetic documents and their training rows.",
        },
        {
          label: "Nebius Token Factory: rewrites of generated documents",
          platforms: ["Nebius Token Factory"],
          description:
            "Three open models reworded 1,036 generated documents; 841 kept as training rows.",
        },
      ],
    ],
  },
  {
    name: "Training",
    flows: [
      [
        { label: "Halo SFT on Modal", platforms: ["Modal"] },
        {
          label: "Released model on Hugging Face",
          description: "The model from the Halo SFT run, published on Hugging Face.",
          page: { to: "/training", label: "See the Training page" },
        },
      ],
      [
        {
          label: "Halo offline GRPO on Modal + White Circle reward",
          platforms: ["Modal", "White Circle"],
        },
        {
          label: "The White Circle study",
          description:
            "A separate study of a citation reward, with and without White Circle; it is not the released model.",
          page: { to: "/white-circle", label: "See the White Circle study page" },
        },
      ],
    ],
  },
  {
    name: "Evaluation data",
    flows: [
      [
        {
          label: "Firecrawl: public documents, for evaluation only",
          platforms: ["Firecrawl"],
          description: "Scraped specimen documents; none is used for training.",
        },
        {
          label: "Labels and judges from other model families",
          platforms: ["OpenRouter", "Nebius Token Factory"],
          description:
            "Gemini 3.1 Pro (OpenRouter) and Nemotron-3-Ultra (Nebius) labelled documents; three open models on Nebius judged replies.",
        },
      ],
    ],
  },
  {
    name: "Evaluation and showcase",
    flows: [
      [
        { label: "vLLM evaluation on Modal", platforms: ["Modal"] },
        {
          label: "OpenRouter: ten API models compared, and the cascade's second model",
          platforms: ["OpenRouter"],
        },
        { label: "Hugging Face: model, data, demo", platforms: ["Hugging Face"] },
        { label: "Lovable: this site; Try it runs on Modal", platforms: ["Lovable", "Modal"] },
      ],
    ],
  },
];

const DETAIL_COLUMNS = ["What ran there", "How much", "Why"];

function Arrow() {
  return (
    <svg
      viewBox="0 0 28 12"
      className="mx-auto my-1 h-3 w-7 shrink-0 rotate-90 self-center text-muted-foreground md:mx-1 md:my-0 md:rotate-0"
      aria-hidden
    >
      <path d="M0 6h24M19 1.5 25 6l-6 4.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

function PlatformRows({
  names,
  query,
}: {
  names: string[];
  query: UseQueryResult<Loaded<PlatformsFile>>;
}) {
  if (query.isPending)
    return (
      <div aria-busy="true" className="space-y-3">
        <Skeleton className="h-4" />
        <Skeleton className="h-4" />
        <Skeleton className="h-4 w-2/3" />
      </div>
    );
  if (query.isError)
    return (
      <LoadError
        file="platforms.json"
        error={query.error}
        onRetry={() => void query.refetch()}
        retrying={query.isFetching}
      />
    );
  return (
    <div className="space-y-8">
      {names.map((name) => {
        const row = query.data.text.rows.find((r) => r["Platform"] === name);
        return (
          <section key={name}>
            <h3 className="text-sm font-semibold text-foreground">{name}</h3>
            {row ? (
              <dl className="mt-3 space-y-4">
                {DETAIL_COLUMNS.map((column) => (
                  <div key={column}>
                    <dt className="text-xs text-muted-foreground">{column}</dt>
                    <dd className="mt-1 text-sm leading-relaxed text-foreground">
                      <LinkedText text={row[column] ?? ""} />
                    </dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="mt-2 text-sm text-muted-foreground">
                The {name} row is not in platforms.json.
              </p>
            )}
          </section>
        );
      })}
    </div>
  );
}

export function Pipeline({ query }: { query: UseQueryResult<Loaded<PlatformsFile>> }) {
  const [open, setOpen] = useState<Step | null>(null);
  // Keeps the panel's content in place while it slides out.
  const [shown, setShown] = useState<Step | null>(null);
  const select = (step: Step) => {
    setShown(step);
    setOpen(step);
  };

  return (
    <>
      <ol className="overflow-hidden rounded-lg border border-border bg-card">
        {LANES.map((lane) => (
          <li
            key={lane.name}
            className="grid gap-x-6 gap-y-3 border-b border-border p-4 last:border-b-0 sm:p-5 md:grid-cols-[150px_minmax(0,1fr)]"
          >
            <p className="font-serif text-lg leading-snug text-foreground md:pt-2">{lane.name}</p>
            <div className="space-y-4">
              {lane.flows.map((flow, i) => (
                <div key={i} className="flex flex-col md:flex-row md:items-stretch">
                  {flow.map((step, j) => (
                    <Fragment key={step.label}>
                      {j > 0 ? <Arrow /> : null}
                      <button
                        type="button"
                        aria-haspopup="dialog"
                        onClick={() => select(step)}
                        className={cn(
                          "min-w-0 rounded-lg border bg-background px-3 py-2.5 text-left text-sm leading-snug text-foreground transition-colors hover:border-primary hover:text-primary md:flex-1",
                          open === step ? "border-primary text-primary" : "border-border",
                        )}
                      >
                        {step.label}
                      </button>
                    </Fragment>
                  ))}
                </div>
              ))}
            </div>
          </li>
        ))}
      </ol>
      <p className="mt-3 text-sm text-muted-foreground">
        Select a box to read what ran there, how much, and why.
      </p>

      <Sheet open={open !== null} onOpenChange={(next) => (next ? undefined : setOpen(null))}>
        <SheetContent className="w-full overflow-y-auto border-border bg-card sm:max-w-md">
          {shown ? (
            <>
              <SheetHeader className="pr-6 text-left">
                <SheetTitle className="font-serif text-2xl leading-tight font-normal tracking-tight">
                  {shown.label}
                </SheetTitle>
                <SheetDescription className={shown.description ? "leading-relaxed" : "sr-only"}>
                  {shown.description ?? "This platform's row of platforms.json."}
                </SheetDescription>
              </SheetHeader>
              <div className="mt-6">
                {shown.platforms ? <PlatformRows names={shown.platforms} query={query} /> : null}
                {shown.page ? (
                  <Link
                    to={shown.page.to}
                    className="text-sm font-medium text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
                  >
                    {shown.page.label}
                  </Link>
                ) : null}
              </div>
            </>
          ) : null}
        </SheetContent>
      </Sheet>
    </>
  );
}
