import { createFileRoute, Link } from "@tanstack/react-router";

import { pageHead } from "@/lib/head";
import { SOURCE_FILES, WHOLE_SOURCE_NOTE } from "@/lib/source-files";

export const Route = createFileRoute("/source_/all")({
  head: () => pageHead("All source", "/source/all", WHOLE_SOURCE_NOTE),
  component: AllSourcePage,
});

function AllSourcePage() {
  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 py-10 sm:px-6 sm:py-14">
      <header className="pb-10">
        <h1 className="font-serif text-4xl text-foreground sm:text-5xl">All source</h1>
        <p className="mt-6 text-muted-foreground">{WHOLE_SOURCE_NOTE}</p>
        <Link
          to="/source"
          className="mt-4 inline-block text-sm text-primary underline underline-offset-4"
        >
          Back to Source
        </Link>
      </header>
      {SOURCE_FILES.map((file) => (
        <section key={file.path} className="mb-8 min-w-0">
          <h2 className="mb-3 font-mono text-sm font-medium text-foreground [overflow-wrap:anywhere]">
            {file.path}
          </h2>
          <pre
            data-path={file.path}
            className="overflow-x-auto whitespace-pre rounded-lg border border-border bg-card p-4 font-mono text-xs leading-relaxed text-foreground"
          >
            {file.text}
          </pre>
        </section>
      ))}
    </div>
  );
}
