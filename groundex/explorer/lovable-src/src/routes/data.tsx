import { createFileRoute } from "@tanstack/react-router";

import { LabelAudit } from "@/components/data/LabelAudit";
import { RealDocuments } from "@/components/data/RealDocuments";
import { RewriteNumbers, RewritePairs } from "@/components/data/Rewrites";
import { TrainingRows } from "@/components/data/TrainingRows";
import { LoadError } from "@/components/site/LoadError";
import { QueryBlock, Section, SUBTITLE_SKELETON } from "@/components/site/Page";
import { Skeleton } from "@/components/ui/skeleton";
import { useDataset, useExamples } from "@/lib/explorer";
import { pageHead } from "@/lib/head";

const DESCRIPTION =
  "The data behind groundex: document rewrites made on Nebius Token Factory, example training rows, the 22 real documents and a second, blind labelling of them.";

export const Route = createFileRoute("/data")({
  head: () => pageHead("Data", "/data", DESCRIPTION),
  component: DataPage,
});

function DataPage() {
  const dataset = useDataset();
  const examples = useExamples();
  const exampleIds = new Set(examples.data?.data.examples.map((e) => e.id) ?? []);

  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 sm:px-6 sm:pt-12">
      <h1 className="mb-10 font-serif text-4xl tracking-tight text-foreground sm:text-5xl">Data</h1>

      <Section
        id="rewrites"
        title="Rewrites made on Nebius Token Factory"
        subtitle={
          dataset.isPending ? SUBTITLE_SKELETON : (dataset.data?.text.rewrites.what ?? null)
        }
      >
        <QueryBlock
          query={dataset}
          file="dataset.json"
          skeleton={<Skeleton className="h-[520px]" />}
        >
          {(d) => (
            <>
              <RewriteNumbers loaded={d} />
              <div className="mt-10">
                <RewritePairs loaded={d} />
              </div>
            </>
          )}
        </QueryBlock>
      </Section>

      <Section id="rows" title="Training rows">
        <QueryBlock query={dataset} file="dataset.json" skeleton={<Skeleton className="h-96" />}>
          {(d) => <TrainingRows loaded={d} />}
        </QueryBlock>
      </Section>

      <Section
        id="real"
        title="The 22 real documents"
        subtitle={
          dataset.isPending ? SUBTITLE_SKELETON : (dataset.data?.text.real_documents.what ?? null)
        }
      >
        <QueryBlock query={dataset} file="dataset.json" skeleton={<Skeleton className="h-96" />}>
          {(d) => (
            <>
              <RealDocuments
                loaded={d}
                labels={examples.data?.data.outcomes ?? {}}
                exampleIds={exampleIds}
              />
              {examples.isPending ? (
                <Skeleton className="mt-4 h-4 max-w-md" />
              ) : examples.isError ? (
                <LoadError
                  file="examples.json"
                  error={examples.error}
                  onRetry={() => void examples.refetch()}
                  retrying={examples.isFetching}
                  className="mt-4 max-w-xl"
                />
              ) : (
                <p className="mt-4 text-sm text-muted-foreground">
                  A linked document opens on the Compare page.
                </p>
              )}
            </>
          )}
        </QueryBlock>
      </Section>

      <Section id="audit" title="A second, blind labelling">
        <QueryBlock query={dataset} file="dataset.json" skeleton={<Skeleton className="h-72" />}>
          {(d) => <LabelAudit loaded={d} />}
        </QueryBlock>
      </Section>
    </div>
  );
}
