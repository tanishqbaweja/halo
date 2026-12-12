import { valueText, type DatasetFile, type FieldValue, type Loaded } from "@/lib/explorer";

function Label({ title, value, text }: { title: string; value: FieldValue; text: unknown }) {
  const shown = valueText(value, text);
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted-foreground">{title}</dt>
      <dd className="mt-1 [overflow-wrap:anywhere] font-mono text-[12.5px] leading-relaxed whitespace-pre-wrap text-foreground">
        {shown === null ? (
          <span className="font-sans text-sm text-muted-foreground italic">not stated</span>
        ) : (
          shown
        )}
      </dd>
    </div>
  );
}

export function LabelAudit({ loaded }: { loaded: Loaded<DatasetFile> }) {
  const audit = loaded.data.real_documents.label_audit;
  const text = loaded.text.real_documents.label_audit;
  return (
    <div>
      <p className="max-w-3xl text-base leading-relaxed text-foreground">
        Gemini 3.1 Pro, labelling the 22 documents blind through OpenRouter, agrees with our labels
        on <span className="font-mono">{text.agree}</span> of{" "}
        <span className="font-mono">{text.fields}</span> fields (kappa on stated vs not stated:{" "}
        <span className="font-mono">{text.stated_kappa}</span>).
      </p>
      <ul className="mt-6 grid gap-4 sm:grid-cols-2">
        {audit.disagreements.map((d, i) => (
          <li key={`${d.id}-${d.field}`} className="rounded-lg border border-border bg-card p-5">
            <p className="flex flex-wrap items-center gap-2 font-mono text-xs">
              <span className="text-muted-foreground">{d.id}</span>
              <span className="rounded-sm border border-border px-1.5 py-0.5 text-foreground">
                {d.field}
              </span>
            </p>
            <dl className="mt-4 grid gap-4 sm:grid-cols-2">
              <Label
                title="Our label"
                value={d.gold_value}
                text={text.disagreements[i]?.gold_value}
              />
              <Label
                title="Gemini"
                value={d.labeller_value}
                text={text.disagreements[i]?.labeller_value}
              />
            </dl>
          </li>
        ))}
      </ul>
    </div>
  );
}
