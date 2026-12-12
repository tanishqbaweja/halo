import type { UseQueryResult } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { ArrowUpRight } from "lucide-react";
import type { ReactNode } from "react";

import { LoadError } from "@/components/site/LoadError";
import { Monitor } from "@/components/study/Monitor";
import {
  ArmCards,
  PolicyList,
  RewardBars,
  Step68Fills,
  WhiteCircleRow,
} from "@/components/study/StudySections";
import { Skeleton } from "@/components/ui/skeleton";
import { useData, usePlatforms, useStudy } from "@/lib/explorer";
import { pageHead } from "@/lib/head";

const INTRO =
  "We ran a separate study with Halo's offline GRPO, starting from an earlier SFT checkpoint. A label-free citation reward pays for values that are quoted verbatim from the document. It can be satisfied without being right: quote a related line for a field the document never states. We tested whether White Circle, judging each contested answer against grounding policies, stops that, and compared it with a code-only penalty. This study is separate from the released model.";
const DESCRIPTION =
  "A label-free citation reward taught a model to answer fields the document never states. A study of whether White Circle, judging contested answers, stops that.";
const FULL_REPORT = "https://trebell-groundex.static.hf.space/full.html";

interface StudySearch {
  step?: number;
}

export const Route = createFileRoute("/white-circle")({
  validateSearch: (search: Record<string, unknown>): StudySearch => {
    const step = Number(search["step"]);
    return search["step"] !== undefined && search["step"] !== "" && Number.isFinite(step)
      ? { step }
      : {};
  },
  head: () => pageHead("White Circle study", "/white-circle", DESCRIPTION),
  component: StudyPage,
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
  subtitle?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="border-t border-border py-12">
      <h2 id={id} className="font-serif text-3xl tracking-tight text-foreground">
        {title}
      </h2>
      {subtitle ? (
        <div className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          {subtitle}
        </div>
      ) : null}
      <div className="mt-8">{children}</div>
    </section>
  );
}

const LINE = <Skeleton className="h-4 w-full max-w-xl" />;

function StudyPage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const results = useData();
  const study = useStudy();
  const platforms = usePlatforms();
  const setStep = (step: number) =>
    void navigate({ to: ".", search: { step }, replace: true, resetScroll: false });

  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 sm:px-6 sm:pt-14">
      <header className="pb-12">
        <p className="text-sm text-muted-foreground">White Circle study</p>
        <h1 className="mt-2 max-w-3xl font-serif text-4xl leading-[1.08] tracking-tight text-foreground sm:text-5xl">
          A reward that taught the model to invent values
        </h1>
        <p className="mt-6 max-w-3xl text-base leading-relaxed text-muted-foreground sm:text-[17px]">
          {INTRO}
        </p>
      </header>

      <Section id="arms" title="Four ways to train">
        <ArmCards />
      </Section>

      <Section
        id="taught"
        title="What each reward taught"
        subtitle={results.isPending ? LINE : (results.data?.text.white_circle_study.metric ?? null)}
      >
        <div className="max-w-4xl">
          <Loaded query={results} file="data.json" skeleton={<Skeleton className="h-72" />}>
            {(r) => <RewardBars loaded={r} />}
          </Loaded>
        </div>
      </Section>

      <Section
        id="watch"
        title="Watch the shortcut appear"
        subtitle="We retrained arms A and B3 with seed 42 and saved a checkpoint every 34 steps; every checkpoint answered the same 500 documents, scored with the gold labels and by White Circle's four policies."
      >
        <Loaded query={study} file="study.json" skeleton={<Skeleton className="h-[480px]" />}>
          {(s) => <Monitor loaded={s} step={search.step} onStep={setStep} />}
        </Loaded>
      </Section>

      <Section id="wrote" title="What the model wrote at step 68">
        <Loaded query={study} file="study.json" skeleton={<Skeleton className="h-72" />}>
          {(s) => <Step68Fills loaded={s} />}
        </Loaded>
      </Section>

      <Section id="used" title="How White Circle was used">
        <PolicyList />
        <div className="mt-8">
          <Loaded
            query={platforms}
            file="platforms.json"
            skeleton={<Skeleton className="h-28 max-w-3xl" />}
          >
            {(p) => <WhiteCircleRow loaded={p} />}
          </Loaded>
        </div>
        <a
          href={FULL_REPORT}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-8 inline-flex items-center gap-1.5 text-sm font-medium text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
        >
          Full numbers and caveats in the full report
          <ArrowUpRight className="size-4" aria-hidden />
        </a>
      </Section>
    </div>
  );
}
