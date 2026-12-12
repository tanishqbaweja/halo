import { createFileRoute } from "@tanstack/react-router";
import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { LoadError } from "@/components/site/LoadError";
import { Ablations } from "@/components/training/Ablations";
import { Composition } from "@/components/training/Composition";
import { LossChart } from "@/components/training/LossChart";
import { Skeleton } from "@/components/ui/skeleton";
import { useData, useDataset, usePlatforms, useTraining } from "@/lib/explorer";
import { minutesText, thousandsText, usdText } from "@/lib/format";
import { pageHead } from "@/lib/head";

const DESCRIPTION =
  "How the released groundex model was trained: the loss curve of the run, what the training data is made of, and what each part of the data adds.";
const REPO_FILE_BASE = "https://github.com/tanishqbaweja/halo/blob/work/groundex/";
const RELEASED_RUN = "20261205-sft-v3";

export const Route = createFileRoute("/training")({
  head: () => pageHead("Training", "/training", DESCRIPTION),
  component: TrainingPage,
});

/** Skeleton while pending, error with retry on failure, otherwise the content. */
function Loaded<T>({
  query,
  file,
  skeleton,
  children,
}: {
  query: UseQueryResult<T>;
  file: string;
  skeleton: ReactNode;
  children: (data: T) => ReactNode;
}) {
  if (query.isPending) return <div aria-busy="true">{skeleton}</div>;
  if (query.isError)
    return (
      <LoadError
        file={file}
        error={query.error}
        onRetry={() => void query.refetch()}
        retrying={query.isFetching}
        className="max-w-xl"
      />
    );
  return <>{children(query.data)}</>;
}

function Section({
  id,
  title,
  subtitle,
  children,
}: {
  id: string;
  title: string;
  subtitle: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="border-t border-border py-12">
      <h2 id={id} className="font-serif text-3xl tracking-tight text-foreground">
        {title}
      </h2>
      <div className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-foreground">{subtitle}</div>
      <div className="mt-8">{children}</div>
    </section>
  );
}

function Tile({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1.5 font-mono text-xl font-medium text-foreground tabular-nums">
        {children}
      </dd>
    </div>
  );
}

const LINE = <Skeleton className="h-4 w-full max-w-xl" />;

function TrainingPage() {
  const training = useTraining();
  const dataset = useDataset();
  const platforms = usePlatforms();
  const results = useData();

  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 sm:px-6 sm:pt-12">
      <h1 className="mb-10 font-serif text-4xl tracking-tight text-foreground sm:text-5xl">
        Training
      </h1>

      <Section
        id="run"
        title="Training the released model"
        subtitle={
          training.isPending ? LINE : training.data ? ((t) => t.text.what)(training.data) : null
        }
      >
        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_260px]">
          <div className="min-w-0">
            <Loaded
              query={training}
              file="training.json"
              skeleton={<Skeleton className="h-[340px]" />}
            >
              {(t) => (
                <>
                  <LossChart loaded={t} />
                  <p className="mt-6 text-sm text-muted-foreground">
                    From the run's Halo log:{" "}
                    <a
                      href={REPO_FILE_BASE + t.data.source}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-mono text-[13px] break-all text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
                    >
                      {t.data.source}
                    </a>
                  </p>
                </>
              )}
            </Loaded>
          </div>
          <dl className="grid grid-cols-2 content-start gap-3 lg:grid-cols-1">
            <Loaded
              query={training}
              file="training.json"
              skeleton={
                <div className="col-span-full grid grid-cols-2 gap-3 lg:grid-cols-1">
                  {[0, 1, 2].map((i) => (
                    <Skeleton key={i} className="h-[76px]" />
                  ))}
                </div>
              }
            >
              {(t) => (
                <>
                  <Tile label="Training time">
                    {minutesText(t.data.summary.train_runtime_s)} min
                  </Tile>
                  <Tile label="Output tokens trained on">
                    {thousandsText(t.data.summary.output_tokens_seen)}
                  </Tile>
                  <Tile label="Epochs">{t.text.summary.epochs}</Tile>
                </>
              )}
            </Loaded>
            <Loaded
              query={platforms}
              file="platforms.json"
              skeleton={<Skeleton className="h-[76px]" />}
            >
              {(p) => {
                const run = p.data.modal.by_run[RELEASED_RUN];
                return (
                  <Tile label="Modal cost of this run">
                    {run ? (
                      usdText(run.cost_usd)
                    ) : (
                      <span className="font-sans text-sm font-normal text-muted-foreground">
                        Run {RELEASED_RUN} is not in platforms.json.
                      </span>
                    )}
                  </Tile>
                );
              }}
            </Loaded>
          </dl>
        </div>
      </Section>

      <Section
        id="made-of"
        title="What the training data is made of"
        subtitle={
          dataset.isPending
            ? LINE
            : dataset.data
              ? ((d) => `${d.text.composition.rows} training rows`)(dataset.data)
              : null
        }
      >
        <Loaded query={dataset} file="dataset.json" skeleton={<Skeleton className="h-64" />}>
          {(d) => <Composition loaded={d} />}
        </Loaded>
      </Section>

      <Section
        id="ablations"
        title="What each part of the data adds"
        subtitle={
          results.isPending
            ? LINE
            : results.data
              ? ((r) => r.text.ablations.metric)(results.data)
              : null
        }
      >
        <Loaded query={results} file="data.json" skeleton={<Skeleton className="h-72" />}>
          {(r) => <Ablations loaded={r} />}
        </Loaded>
        <p className="mt-6 max-w-3xl text-sm text-muted-foreground">
          A change counts only if it is larger than the difference between training seeds 42 and 7;
          see the writeup.
        </p>
      </Section>
    </div>
  );
}
