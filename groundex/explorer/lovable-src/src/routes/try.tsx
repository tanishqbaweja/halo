import { createFileRoute } from "@tanstack/react-router";

import { TryIt } from "@/components/try/TryIt";
import { pageHead } from "@/lib/head";

const NOTE =
  "This runs the released groundex model on Modal: one NVIDIA L4 (24 GB), scaled to zero when nobody uses it, so the first request after a quiet spell waits while the model loads (151 seconds from Run to answer in our test of this page); after that a document took 48 seconds. If Modal does not answer, the page falls back to our Hugging Face Space, which sleeps when idle and can take several minutes to wake. At most 20 Modal requests a day for everyone and 10 per visitor.";
const DESCRIPTION =
  "Run the released groundex model on your own document: list the fields, and every value comes back with the quote that states it, or null.";

export const Route = createFileRoute("/try")({
  head: () => pageHead("Try it", "/try", DESCRIPTION),
  component: TryPage,
});

function TryPage() {
  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 pb-4 sm:px-6 sm:pt-14">
      <header className="pb-10">
        <p className="text-sm text-muted-foreground">Try it</p>
        <h1 className="mt-2 font-serif text-4xl leading-[1.08] tracking-tight text-foreground sm:text-5xl">
          Try it on your document
        </h1>
        <p className="mt-6 max-w-3xl text-base leading-relaxed text-muted-foreground sm:text-[17px]">
          {NOTE}
        </p>
      </header>
      <TryIt />
    </div>
  );
}
