import { createFileRoute } from "@tanstack/react-router";

import { QuoteCheck } from "@/components/quote-check/QuoteCheck";
import { pageHead } from "@/lib/head";

const NOTE =
  "Paste a document, the fields you asked for and any model's JSON reply. Each value is accepted only if its quote appears verbatim in the document and carries the value; everything else goes to a person.";

export const Route = createFileRoute("/quote-check")({
  head: () => pageHead("Quote check", "/quote-check", NOTE),
  component: QuoteCheckPage,
});

function QuoteCheckPage() {
  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 pb-4 sm:px-6 sm:pt-14">
      <header className="pb-10">
        <h1 className="font-serif text-4xl leading-[1.08] tracking-tight text-foreground sm:text-5xl">
          Quote check
        </h1>
        <p className="mt-6 max-w-3xl text-base leading-relaxed text-muted-foreground sm:text-[17px]">
          {NOTE}
        </p>
      </header>
      <QuoteCheck />
    </div>
  );
}
