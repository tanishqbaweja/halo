import type { DataFile, Loaded } from "@/lib/explorer";
import { percentOneDecimalText } from "@/lib/format";
import { zipPairRows } from "@/lib/results";

import { PairBars } from "./PairBars";

export function AppsPanel({ loaded }: { loaded: Loaded<DataFile> }) {
  const { data, text } = loaded;
  const panel = text.apps_panel;
  const agreement = panel.agreement;
  return (
    <>
      <p className="max-w-3xl text-sm leading-relaxed text-foreground">
        {panel.documents} more public documents, mostly of kinds groundex never saw in training,
        picked from Firecrawl search results and scraped with Firecrawl, each with fields written by
        another open model. Three open models on Nebius Token Factory judged both models’ replies
        without knowing which model wrote which.
      </p>
      <PairBars
        title="More real documents, judged by open models"
        groups={[{ rows: zipPairRows(data.apps_panel.rows, panel.rows) }]}
        supportingJudgeRows
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <AgreementTile label="Judges agree (Fleiss’ kappa)" value={agreement.new_fleiss_kappa} />
        <AgreementTile
          label="All three judges gave the same verdict"
          value={percentOneDecimalText(agreement.new_unanimous_share)}
        />
        <AgreementTile
          label="Agreement with our earlier verdicts on 14 documents"
          value={`${agreement.earlier_identical} of ${agreement.earlier_fields} field verdicts`}
          note={`Cohen’s kappa ${agreement.earlier_cohen_kappa}`}
        />
      </div>
      <details className="border-y border-border py-4">
        <summary className="cursor-pointer text-sm font-medium text-foreground">
          How the field-writing model named the documents
        </summary>
        <ul className="mt-4 list-disc space-y-2 pl-5 text-sm text-muted-foreground">
          {panel.definer_labels.map((label, index) => (
            <li key={`${index}-${label}`}>{label}</li>
          ))}
        </ul>
      </details>
      <p className="max-w-3xl text-sm leading-relaxed text-muted-foreground">
        No gold labels: this is a check judged by models, not a benchmark. Nearly all of the
        difference is quotes that are not verbatim; the values themselves are close.
      </p>
      {text.judge_calibration ? (
        <div>
          <h3 className="font-serif text-xl tracking-tight text-foreground">
            Checked against labels first
          </h3>
          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <AgreementTile
              label="Judges agree with the labels"
              value={`${text.judge_calibration.agree} of ${text.judge_calibration.fields} field verdicts`}
            />
            <AgreementTile label="Cohen’s kappa" value={text.judge_calibration.cohen_kappa} />
            <AgreementTile
              label="Gain measured by the judges / by our scorer"
              value={`${text.judge_calibration.gain_by_judges} / ${text.judge_calibration.gain_by_code}`}
            />
          </div>
          <p className="mt-3 max-w-3xl text-sm leading-relaxed text-muted-foreground">
            {text.judge_calibration.what} Cost: ${text.judge_calibration.cost_usd}.
          </p>
        </div>
      ) : null}
    </>
  );
}

function AgreementTile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="min-w-0 rounded-lg border border-border bg-card p-4">
      <p className="text-sm leading-relaxed text-muted-foreground">{label}</p>
      <p className="mt-3 break-words font-mono text-2xl text-foreground">{value}</p>
      {note ? <p className="mt-2 text-xs text-muted-foreground">{note}</p> : null}
    </div>
  );
}
