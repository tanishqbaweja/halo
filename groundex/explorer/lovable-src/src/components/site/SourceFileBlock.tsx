import { Check, Copy } from "lucide-react";
import { useState } from "react";

import type { SourceFile } from "@/lib/source-files";

/** One file: its path, a copy button, and its text in a block that scrolls sideways. */
export function SourceFileBlock({ file }: { file: SourceFile }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(file.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };
  const Icon = copied ? Check : Copy;
  return (
    <article className="min-w-0 rounded-lg border border-border bg-card">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border-b border-border px-4 py-2.5">
        <h3 className="min-w-0 font-mono text-[13px] font-medium [overflow-wrap:anywhere] text-foreground">
          {file.path}
        </h3>
        <button
          type="button"
          onClick={() => void copy()}
          aria-label={`Copy ${file.path}`}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-border bg-card px-2.5 py-1 text-xs font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
        >
          <Icon className="size-3.5" aria-hidden />
          <span aria-live="polite">{copied ? "Copied" : "Copy"}</span>
        </button>
      </div>
      <pre
        tabIndex={0}
        aria-label={`Source of ${file.path}`}
        className="max-h-[70vh] overflow-auto p-4 font-mono text-[12.5px] leading-relaxed [font-variant-ligatures:none] whitespace-pre text-foreground"
      >
        {file.text}
      </pre>
    </article>
  );
}
