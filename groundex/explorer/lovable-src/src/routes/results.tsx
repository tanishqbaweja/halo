import { createFileRoute } from "@tanstack/react-router";
import type { ReactNode } from "react";

import { PairBars } from "@/components/charts/PairBars";
import { AppsPanel } from "@/components/charts/AppsPanel";
import { ApiReferences } from "@/components/charts/ApiReferences";
import { SimpleTable } from "@/components/charts/SimpleTable";
import { LoadError } from "@/components/site/LoadError";
import { Skeleton } from "@/components/ui/skeleton";
import { useData, type DataFile, type Loaded } from "@/lib/explorer";
import { groupGeneratedRows, zipPairRows } from "@/lib/results";
import { pageHead } from "@/lib/head";

const INTRO =
  "Every result below is base model vs groundex on the same items, with greedy decoding and the same prompt.";

export const Route = createFileRoute("/results")({
  head: () => pageHead("Results", "/results", INTRO),
  component: ResultsPage,
});

const SECTIONS = [
  { id: "generated", title: "Generated documents" },
  { id: "alternatives", title: "Instead of fine-tuning" },
  { id: "real", title: "Real public documents" },
  { id: "apps", title: "More real documents, judged by open models" },
  { id: "api", title: "Against API models" },
  { id: "sroie", title: "SROIE scanned receipts" },
  { id: "verify", title: "Checking the quotes instead of the documents" },
  { id: "general", title: "General skills" },
] as const;
type SectionId = (typeof SECTIONS)[number]["id"];
const titleOf = (id: SectionId) => SECTIONS.find((s) => s.id === id)?.title ?? "";

function Section({
  id,
  subtitle,
  metric,
  children,
}: {
  id: SectionId;
  subtitle?: string;
  metric: string;
  children: ReactNode;
}) {
  return (
    <section
      aria-labelledby={id}
      className="scroll-mt-6 border-t border-border py-12"
      id={`${id}-section`}
    >
      <h2 id={id} className="scroll-mt-6 font-serif text-3xl tracking-tight text-foreground">
        {titleOf(id)}
      </h2>
      {subtitle ? <p className="mt-2 max-w-3xl text-base text-foreground">{subtitle}</p> : null}
      <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-foreground">{metric}</p>
      <div className="mt-8 max-w-4xl space-y-10">{children}</div>
    </section>
  );
}

function SubTable({
  title,
  note,
  children,
}: {
  title: string;
  note?: string;
  children: ReactNode;
}) {
  return (
    <div>
      <h3 className="font-serif text-xl tracking-tight text-foreground">{title}</h3>
      {note ? <p className="mt-1 text-sm text-muted-foreground">{note}</p> : null}
      <div className="mt-4">{children}</div>
    </div>
  );
}

function Sections({ loaded }: { loaded: Loaded<DataFile> }) {
  const { data, text } = loaded;
  const generated = zipPairRows(data.generated_documents.rows, text.generated_documents.rows);
  const real = zipPairRows(data.real_documents.rows, text.real_documents.rows);
  const nuextract = zipPairRows(data.sroie.nuextract, text.sroie.nuextract);

  // groundex's own line for the comparison with larger models.
  const own = (name: string) => real.find((r) => r.name === name)?.groundexText ?? null;
  const references = [
    {
      name: "groundex",
      strict_f1: own("Strict field F1"),
      doc_exact: own("Document exact"),
      own: true,
    },
    ...text.real_documents.references.map((r) => ({ ...r, own: false })),
  ];

  return (
    <>
      <Section id="generated" metric={text.generated_documents.metric}>
        <PairBars
          title={titleOf("generated")}
          groups={groupGeneratedRows(generated).map((g) => ({
            label: g.label,
            rows: g.rows,
            ...(g.untouched ? { chip: "untouched" } : {}),
          }))}
        />
      </Section>

      <Section id="alternatives" metric={text.baselines_seed4.metric}>
        <PairBars
          title={titleOf("alternatives")}
          baseLabel="Alternative"
          groups={[{ rows: zipPairRows(data.baselines_seed4.rows, text.baselines_seed4.rows) }]}
        />
      </Section>

      <Section id="real" metric={text.real_documents.metric}>
        <PairBars title={titleOf("real")} groups={[{ rows: real }]} />
        <SubTable title="Larger models on the same 22 documents">
          <SimpleTable
            caption="Larger models on the same 22 documents"
            rows={references}
            rowKey={(r) => r.name}
            columns={[
              {
                header: "Model",
                cell: (r) =>
                  r.own ? (
                    <span className="inline-flex items-center gap-2 font-medium text-groundex">
                      <span className="size-2 rounded-full bg-groundex" aria-hidden />
                      {r.name}
                    </span>
                  ) : (
                    r.name
                  ),
              },
              {
                header: "Strict F1",
                numeric: true,
                cell: (r) => r.strict_f1 ?? "not in data.json",
              },
              {
                header: "Document exact",
                numeric: true,
                cell: (r) => r.doc_exact ?? "not in data.json",
              },
            ]}
          />
        </SubTable>
      </Section>

      <Section id="apps" metric={text.apps_panel.metric}>
        <AppsPanel loaded={loaded} />
      </Section>

      {text.api_references ? (
        <Section id="api" metric={text.api_references.what}>
          <ApiReferences loaded={loaded} />
        </Section>
      ) : null}

      <aside
        aria-labelledby="cascade"
        className="mb-12 max-w-4xl rounded-lg border border-border bg-card p-5 sm:p-6"
      >
        <h3 id="cascade" className="font-serif text-xl tracking-tight text-foreground">
          groundex first, an API model for what it flags
        </h3>
        <p className="mt-3 text-sm leading-relaxed text-foreground">
          Registered replay of saved replies (20261211-cascade). Seed 4, 500 generated documents:
          the quote check sends 14 out; swapping their flagged fields gets 0.952 fully right,
          against 0.932 for groundex alone and 0.902 for DeepSeek-V4.1-Flash alone. 22 specimen
          forms: 9 sent out; 16 of 22 fully right with the whole flagged documents (14 with flagged
          fields only), as many as sending all 22 to DeepSeek, while 13 stay local. groundex's own
          GPU time comes on top of the API cost, so the saving is documents sent out, not money.
          We also tried White Circle's four policies as a second router (20261211-wc-router):
          White Circle's API sees every document, the gain with DeepSeek on the forms is within
          noise (18 against 16 of 22, 95% interval 0.0 to 0.227), and with most other API models
          and on generated documents it does worse than the quote check alone, so the cascade
          keeps the quote check.{" "}
          <a
            href="https://github.com/tanishqbaweja/halo/blob/work/groundex/results/cascade.json"
            target="_blank"
            rel="noopener noreferrer"
            className="font-mono text-[13px] underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
          >
            results/cascade.json
          </a>{" "}
          <a
            href="https://github.com/tanishqbaweja/halo/blob/work/groundex/results/wc_router.json"
            target="_blank"
            rel="noopener noreferrer"
            className="font-mono text-[13px] underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
          >
            results/wc_router.json
          </a>
        </p>
      </aside>

      <Section id="sroie" metric={text.sroie.metric}>
        <PairBars
          title={titleOf("sroie")}
          groups={[{ rows: zipPairRows(data.sroie.rows, text.sroie.rows) }]}
        />
        <SubTable
          title="NuExtract 2.0 8B, an open extraction model"
          note="NuExtract returns values without evidence, so only values are compared."
        >
          <SimpleTable
            caption="NuExtract 2.0 8B, an open extraction model"
            rows={nuextract}
            rowKey={(r) => r.name}
            columns={[
              { header: "Comparison", cell: (r) => r.name },
              { header: "NuExtract 2.0 8B", numeric: true, cell: (r) => r.baseText },
              {
                header: "groundex",
                numeric: true,
                cell: (r) => <span className="text-groundex">{r.groundexText}</span>,
              },
              ...(nuextract.some((r) => r.note)
                ? [{ header: "Note", cell: (r: (typeof nuextract)[number]) => r.note }]
                : []),
            ]}
          />
        </SubTable>
      </Section>

      <Section id="verify" metric={text.verify_then_trust.metric}>
        <PairBars
          title={titleOf("verify")}
          groups={[{ rows: zipPairRows(data.verify_then_trust.rows, text.verify_then_trust.rows) }]}
        />
      </Section>

      <Section
        id="general"
        subtitle="A check for regressions on general tasks"
        metric={text.general_check.metric}
      >
        <PairBars
          title={titleOf("general")}
          groups={[{ rows: zipPairRows(data.general_check.rows, text.general_check.rows) }]}
        />
      </Section>
    </>
  );
}

function ResultsPage() {
  const query = useData();
  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 sm:px-6 sm:pt-12">
      <h1 className="font-serif text-4xl tracking-tight text-foreground sm:text-5xl">Results</h1>
      <p className="mt-4 max-w-3xl text-base leading-relaxed text-muted-foreground sm:text-[17px]">
        {INTRO}
      </p>
      <nav aria-label="Sections" className="mt-6 mb-10">
        <ul className="flex flex-wrap gap-2">
          {SECTIONS.filter((s) => s.id !== "api" || Boolean(query.data?.text.api_references)).map(
            (s) => (
              <li key={s.id}>
                <a
                  href={`#${s.id}`}
                  className="inline-block rounded-sm border border-border bg-card px-2.5 py-1.5 text-sm text-foreground transition-colors hover:border-primary hover:text-primary"
                >
                  {s.title}
                </a>
              </li>
            ),
          )}
        </ul>
      </nav>
      {query.isPending ? (
        <div
          className="space-y-10 border-t border-border py-12"
          aria-busy="true"
          aria-label="Loading results"
        >
          {[0, 1].map((i) => (
            <div key={i} className="space-y-3">
              <Skeleton className="h-9 w-72" />
              <Skeleton className="h-4 w-full max-w-xl" />
              <Skeleton className="h-64 w-full max-w-4xl" />
            </div>
          ))}
        </div>
      ) : query.isError ? (
        <LoadError
          file="data.json"
          error={query.error}
          onRetry={() => void query.refetch()}
          retrying={query.isFetching}
          className="max-w-xl"
        />
      ) : (
        <Sections loaded={query.data} />
      )}
    </div>
  );
}
