import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";

import { SourceFileBlock } from "@/components/site/SourceFileBlock";
import { SourceTree } from "@/components/site/SourceTree";
import { pageHead } from "@/lib/head";
import { SOURCE_FILES, SOURCE_NOTE, WHOLE_SOURCE_NOTE } from "@/lib/source-files";

export const Route = createFileRoute("/source")({
  head: () => pageHead("Source", "/source", SOURCE_NOTE),
  component: SourcePage,
});

function SourcePage() {
  const [selectedPath, setSelectedPath] = useState(SOURCE_FILES[0]?.path ?? "");
  const selected = SOURCE_FILES.find((file) => file.path === selectedPath);
  return (
    <div className="mx-auto w-full max-w-[1200px] px-4 pt-10 sm:px-6 sm:pt-14">
      <header className="pb-10">
        <h1 className="font-serif text-4xl leading-[1.08] tracking-tight text-foreground sm:text-5xl">
          Source
        </h1>
        <p className="mt-6 max-w-3xl text-base leading-relaxed text-muted-foreground sm:text-[17px]">
          {SOURCE_NOTE} {WHOLE_SOURCE_NOTE}
        </p>
        <Link
          to="/source/all"
          className="mt-4 inline-block text-sm text-primary underline underline-offset-4"
        >
          Read all source on one page
        </Link>
      </header>
      <div className="grid items-start gap-6 pb-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,3fr)]">
        <nav
          aria-label="Source files"
          className="min-w-0 max-h-[70vh] overflow-auto rounded-lg border border-border bg-card p-4"
        >
          <SourceTree files={SOURCE_FILES} selectedPath={selectedPath} onSelect={setSelectedPath} />
        </nav>
        {selected ? <SourceFileBlock key={selected.path} file={selected} /> : null}
      </div>
    </div>
  );
}
