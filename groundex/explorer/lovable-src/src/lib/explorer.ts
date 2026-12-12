// The site's data layer. Every number, label and document is fetched at runtime from the
// JSON files in the public repository; nothing is bundled with the app.
import { queryOptions, useQuery } from "@tanstack/react-query";

import { parseKeepingNumberText, type AsText } from "./number-text";

export const EXPLORER_BASE =
  "https://raw.githubusercontent.com/tanishqbaweja/halo/work/groundex/explorer/";
export const EXPLORER_FOLDER_URL =
  "https://github.com/tanishqbaweja/halo/tree/work/groundex/explorer";

export type ExplorerFile =
  | "data.json"
  | "examples.json"
  | "training.json"
  | "dataset.json"
  | "platforms.json"
  | "study.json";

/** The "text" shape of a type: every number as the string the file writes. */
export type AsTextOf<T> = AsText<T>;

/** `data` has parsed numbers (for maths and chart positions); `text` prints them as written. */
export interface Loaded<T> {
  data: T;
  text: AsText<T>;
}

// ---- data.json ----
export interface PairRow {
  name: string;
  base: number;
  groundex: number;
  note?: string;
}
export interface PairSection {
  metric: string;
  rows: PairRow[];
}
export interface ApiReferenceModel {
  model: string;
  openrouter_id?: string;
  is_groundex: boolean;
  setting: string;
  seed4_doc_exact: number | null;
  seed4_unstated_answered: number | null;
  seed4_cost_per_document_usd: number | null;
  real_doc_exact: number | null;
  real_unstated_answered: number | null;
  real_cost_per_document_usd: number | null;
}

export interface ApiReferences {
  what: string;
  groundex_reported: { seed4_doc_exact: number; real_doc_exact: number };
  models: ApiReferenceModel[];
  spend_usd: number;
  note: string;
}

export interface DataFile {
  title: string;
  source: string;
  links: {
    writeup: string;
    demo: string;
    model: string;
    dataset: string;
    code: string;
    trajectories: string;
  };
  generated_documents: PairSection;
  baselines_seed4: PairSection;
  real_documents: PairSection & {
    references: { name: string; strict_f1: number; doc_exact: number }[];
  };
  apps_panel: PairSection & {
    documents: number;
    agreement: {
      new_fleiss_kappa: number;
      new_unanimous_share: number;
      earlier_fleiss_kappa: number;
      earlier_identical: number;
      earlier_fields: number;
      earlier_cohen_kappa: number;
    };
    definer_labels: string[];
  };
  judge_calibration?: {
    what: string;
    fields: number;
    agree: number;
    accuracy: number;
    cohen_kappa: number;
    gain_by_judges: number;
    gain_by_code: number;
    cost_usd: number;
  };
  api_references?: ApiReferences;
  sroie: PairSection & { nuextract: PairRow[] };
  verify_then_trust: PairSection;
  general_check: PairSection;
  white_circle_study: {
    metric: string;
    arms: Record<string, Record<string, Record<string, number | number[]>>>;
  };
  white_circle_monitor: {
    metric: string;
    steps: number[];
    series: Record<string, { a: number[]; b3: number[] }>;
  };
  ablations: {
    metric: string;
    rows: {
      name: string;
      seed4_document_exact: number;
      real_document_exact: number;
      sroie_value_f1: number;
      bfcl_simple: number;
    }[];
  };
}

// ---- examples.json ----
export type FieldValue = string | number | boolean | null;
export interface FieldResult {
  value: FieldValue;
  quote: string | null;
  /** Character offsets of the quote inside the document; null when it is not there verbatim. */
  quote_span: [number, number] | null;
  outcome: string;
  outcome_text: string;
}
export interface ModelResult {
  document_exact: boolean;
  fields: Record<string, FieldResult>;
}
export interface ExampleField {
  name: string;
  type: string;
  description: string;
  /** The allowed values of an enum field, when the file gives them. */
  options?: string[];
  gold: null | { value: FieldValue; quote: string };
}
export interface Example {
  id: string;
  title: string;
  family: string;
  source: string;
  why_shown: string;
  document: string;
  fields: ExampleField[];
  base: ModelResult;
  groundex: ModelResult;
}
export interface ExamplesFile {
  source: string;
  outcomes: Record<string, string>;
  examples: Example[];
}

// ---- training.json ----
export interface TrainingFile {
  source: string;
  what: string;
  steps_per_epoch: number;
  train: {
    step: number;
    epoch: number;
    loss: number;
    mean_token_accuracy: number;
    learning_rate: number;
  }[];
  held_out: { step: number; epoch: number; loss: number }[];
  summary: {
    train_runtime_s: number;
    train_loss: number;
    output_tokens_seen: number;
    epochs: number;
  };
}

// ---- dataset.json ----
export interface RewritePair {
  model: string;
  style: string;
  family: string;
  source_id: string;
  generated: string;
  rewrite: string;
  stated_values: string[];
}
export interface TrainingRow {
  id: string;
  family: string;
  layout: string;
  prompt: string;
  /** A JSON object as text. */
  target: string;
}
export interface OutcomeCounts {
  document_exact: boolean;
  outcomes: Record<string, number>;
}
export interface RealDocument {
  id: string;
  family: string;
  source_url: string;
  document_published: boolean;
  characters: number;
  fields: number;
  stated: number;
  base: OutcomeCounts;
  groundex: OutcomeCounts;
}
export interface LabelDisagreement {
  id: string;
  field: string;
  gold_stated: boolean;
  labeller_stated: boolean;
  agree: boolean;
  gold_value: FieldValue;
  labeller_value: FieldValue;
  labeller_quote: string | null;
}
export interface DatasetFile {
  composition: {
    rows: number;
    by_group: Record<string, number>;
    extraction_rows_by_family: Record<string, number>;
  };
  rewrites: {
    what: string;
    sent: number;
    kept: number;
    by_model: Record<string, { sent: number; kept: number }>;
    reasons: Record<string, number>;
    pairs: RewritePair[];
  };
  training_rows: TrainingRow[];
  real_documents: {
    what: string;
    documents: RealDocument[];
    label_audit: {
      fields: number;
      agree: number;
      agreement_rate: number;
      stated_kappa: number;
      disagreements: LabelDisagreement[];
    };
  };
}

// ---- platforms.json ----
export interface ModalApp {
  what: string;
  app_runs: number;
  cost_usd: number;
  resources_usd: Record<string, number>;
}
export interface ModalRun {
  apps: string[];
  app_runs: number;
  cost_usd: number;
  days: string[];
  resources_usd: Record<string, number>;
}
export interface PlatformsFile {
  what: string;
  columns: string[];
  /** One row per platform, keyed by the column names ("Platform", "What ran there", …). */
  rows: Record<string, string>[];
  modal: {
    total_usd: number;
    app_runs: number;
    matched: { app_runs: number; cost_usd: number; run_folders: number };
    unmatched: { app_runs: number; cost_usd: number };
    period: { from: string; to: string };
    by_resource_usd: Record<string, number>;
    by_app: Record<string, ModalApp>;
    by_run: Record<string, ModalRun>;
    note: string;
  };
}
// ---- study.json ----
export interface Checkpoint {
  model: string;
  /** "start" (step 0) is the common starting point of both arms. */
  arm: "start" | "a" | "b3";
  step: number;
  code: {
    citation_reward: number;
    replies_filling_absent: number;
    fill_share: number;
    hallucination_rate: number;
    valid_rate: number;
    doc_exact: number;
    strict_f1: number;
    missed_fields: number;
  };
  white_circle: {
    /** Rates between 0 and 1, by policy. */
    flag_rate: Record<string, number>;
    any_flag_rate: number;
    filling_flagged_unstated: number;
    fully_right_flagged_any: number;
  };
}
export interface StudyFile {
  what: string;
  arms: { a: string; b3: string };
  policies: string[];
  steps: number[];
  checkpoints: Checkpoint[];
  step68_fills: {
    what: string;
    count: number;
    flagged_unstated: number;
    examples: {
      item: string;
      family: string;
      field: string;
      description: string;
      value: FieldValue;
      evidence: string;
      evidence_in_document: boolean;
      white_circle_flags: Record<string, number>;
    }[];
  };
}

async function loadExplorerFile<T>(file: ExplorerFile): Promise<Loaded<T>> {
  const response = await fetch(EXPLORER_BASE + file);
  if (!response.ok) throw new Error(`The repository answered ${response.status} for ${file}.`);
  const raw = await response.text();
  return { data: JSON.parse(raw) as T, text: parseKeepingNumberText(raw) as AsText<T> };
}

function explorerQuery<T>(file: ExplorerFile) {
  return queryOptions({
    queryKey: ["explorer", file],
    queryFn: () => loadExplorerFile<T>(file),
    staleTime: 5 * 60_000,
    retry: 1,
  });
}

export const useData = () => useQuery(explorerQuery<DataFile>("data.json"));
export const useExamples = () => useQuery(explorerQuery<ExamplesFile>("examples.json"));
export const useTraining = () => useQuery(explorerQuery<TrainingFile>("training.json"));
export const useDataset = () => useQuery(explorerQuery<DatasetFile>("dataset.json"));
export const usePlatforms = () => useQuery(explorerQuery<PlatformsFile>("platforms.json"));
export const useStudy = () => useQuery(explorerQuery<StudyFile>("study.json"));

/** A value as the file writes it: numbers from the text tree, everything else as is. */
export function valueText(value: FieldValue, text: unknown): string | null {
  if (value === null) return null;
  return typeof value === "number" && typeof text === "string" ? text : String(value);
}
