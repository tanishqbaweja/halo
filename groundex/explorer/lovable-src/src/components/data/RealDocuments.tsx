import { Link } from "@tanstack/react-router";
import { Check, X } from "lucide-react";

import { SimpleTable } from "@/components/charts/SimpleTable";
import { OutcomeBadge, outcomeStyle } from "@/components/OutcomeBadge";
import {
  valueText,
  type AsTextOf,
  type DatasetFile,
  type Loaded,
  type OutcomeCounts,
} from "@/lib/explorer";
import { hostName } from "@/lib/dataset";
import { OUTCOME_CODES } from "@/lib/outcomes";
import { cn } from "@/lib/utils";

const KNOWN: readonly string[] = OUTCOME_CODES;

/** A tiny stacked bar of a model's outcomes on one document, and whether it was exact. */
function Outcomes({
  counts,
  text,
  labels,
}: {
  counts: OutcomeCounts;
  text: AsTextOf<OutcomeCounts>;
  labels: Record<string, string>;
}) {
  const codes = [
    ...KNOWN.filter((c) => c in counts.outcomes),
    ...Object.keys(counts.outcomes).filter((c) => !KNOWN.includes(c)),
  ];
  const summary = codes
    .map((c) => `${text.outcomes[c] ?? ""} ${labels[c] ?? c}`)
    .concat(counts.document_exact ? "document exact" : "not document exact")
    .join("; ");
  return (
    <span className="inline-flex items-center gap-2" title={summary}>
      <span className="flex h-2.5 w-20 gap-px overflow-hidden rounded-sm" aria-hidden>
        {codes.map((c) => (
          <span
            key={c}
            className={cn("min-w-[3px] basis-0", outcomeStyle(c).bar)}
            style={{ flexGrow: counts.outcomes[c] ?? 0 }}
          />
        ))}
      </span>
      {counts.document_exact ? (
        <Check className="size-3.5 text-ok" strokeWidth={2.5} aria-hidden />
      ) : (
        <X className="size-3.5 text-bad" strokeWidth={2.5} aria-hidden />
      )}
      <span className="sr-only">{summary}</span>
    </span>
  );
}

export function RealDocuments({
  loaded,
  labels,
  exampleIds,
}: {
  loaded: Loaded<DatasetFile>;
  /** The "outcomes" map of examples.json; codes are shown until it has loaded. */
  labels: Record<string, string>;
  /** The documents that can be opened on the Compare page. */
  exampleIds: ReadonlySet<string>;
}) {
  const rows = loaded.data.real_documents.documents.map((doc, i) => ({
    doc,
    text: loaded.text.real_documents.documents[i],
  }));
  return (
    <div>
      <ul className="mb-4 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        {OUTCOME_CODES.map((code) => (
          <li key={code} className="inline-flex items-center gap-1.5">
            <span className={cn("h-2.5 w-3 rounded-sm", outcomeStyle(code).bar)} aria-hidden />
            <OutcomeBadge outcome={code} labels={labels} />
          </li>
        ))}
        <li className="inline-flex items-center gap-1">
          <Check className="size-3.5 text-ok" strokeWidth={2.5} aria-hidden />
          document exact
        </li>
        <li className="inline-flex items-center gap-1">
          <X className="size-3.5 text-bad" strokeWidth={2.5} aria-hidden />
          not document exact
        </li>
      </ul>
      <SimpleTable
        caption="The real documents"
        rows={rows}
        rowKey={({ doc }) => doc.id}
        columns={[
          {
            header: "Document",
            cell: ({ doc }) => (
              <>
                {exampleIds.has(doc.id) ? (
                  <Link
                    to="/compare"
                    search={{ id: doc.id }}
                    className="font-mono text-[13px] text-primary underline decoration-border underline-offset-4 hover:decoration-primary"
                  >
                    {doc.id}
                  </Link>
                ) : (
                  <span className="font-mono text-[13px]">{doc.id}</span>
                )}
                {doc.document_published ? null : (
                  <span className="mt-1 block max-w-[16rem] text-[11px] leading-snug text-muted-foreground">
                    text not redistributed; rebuilt from the source with our script
                  </span>
                )}
              </>
            ),
          },
          {
            header: "Family",
            cell: ({ doc }) => (
              <span className="rounded-sm border border-border px-1.5 py-0.5 font-mono text-[11px] whitespace-nowrap text-foreground">
                {doc.family}
              </span>
            ),
          },
          {
            header: "Source",
            cell: ({ doc }) => (
              <a
                href={doc.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
              >
                {hostName(doc.source_url)}
              </a>
            ),
          },
          {
            header: "Characters",
            numeric: true,
            cell: ({ doc, text }) => valueText(doc.characters, text?.characters),
          },
          {
            header: "Fields (stated / total)",
            numeric: true,
            cell: ({ text }) => (text ? `${text.stated} / ${text.fields}` : null),
          },
          {
            header: "Base model",
            cell: ({ doc, text }) =>
              text ? <Outcomes counts={doc.base} text={text.base} labels={labels} /> : null,
          },
          {
            header: "groundex",
            cell: ({ doc, text }) =>
              text ? <Outcomes counts={doc.groundex} text={text.groundex} labels={labels} /> : null,
          },
        ]}
      />
    </div>
  );
}
