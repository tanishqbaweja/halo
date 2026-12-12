// Rules of the Try it page: how a preset is written into the Fields box, how the Space's
// outputs are read, which phase the status line shows, and how a failure is explained.

export const MAX_DOCUMENT_CHARS = 30_000;
export const PRESET_IDS = ["real-0006", "real-0012", "eval-4-000000"] as const;
/** Seconds without an answer after which the status line says the model is waking. */
export const WAKING_AFTER_SECONDS = 15;

export interface PresetField {
  name: string;
  type: string;
  description: string;
  options?: readonly string[];
}

/** One line per field, in the form `name (type): description`. */
export function presetFieldsText(fields: readonly PresetField[]): string {
  return fields
    .map((f) => {
      // An enum whose options the file does not list is asked for as a string: the Space
      // cannot read "enum" without its options.
      const type =
        f.type === "enum"
          ? f.options && f.options.length > 0
            ? `enum[${f.options.join("|")}]`
            : "string"
          : f.type;
      return `${f.name} (${type}): ${f.description}`;
    })
    .join("\n");
}

export interface FieldRow {
  field: string;
  /** The value as JSON text, as the Space returns it. */
  valueJson: string;
  evidence: string;
  /** The Space found the evidence verbatim in the document. */
  verbatim: boolean;
}

const cellText = (cell: unknown): string =>
  cell === null || cell === undefined ? "" : typeof cell === "string" ? cell : String(cell);

/** Reads the third output: a list of rows, or an object {headers, data}. */
export function fieldRows(output: unknown): FieldRow[] {
  const rows = Array.isArray(output)
    ? output
    : typeof output === "object" && output !== null && "data" in output
      ? (output as { data: unknown }).data
      : [];
  if (!Array.isArray(rows)) return [];
  return rows.flatMap((row: unknown) =>
    Array.isArray(row)
      ? [
          {
            field: cellText(row[0]),
            valueJson: row[1] === null || row[1] === undefined ? "null" : cellText(row[1]),
            evidence: cellText(row[2]),
            verbatim: cellText(row[3]).trim().toLowerCase() === "yes",
          },
        ]
      : [],
  );
}

/** A value for display: null when not stated, a string without its quotes, else as written. */
export function valueShown(valueJson: string): string | null {
  const text = valueJson.trim();
  // The Space writes a field it left empty as null, or as "null (not stated)".
  if (text === "" || /^null(?![\w"])/.test(text)) return null;
  if (text.startsWith('"')) {
    try {
      const parsed: unknown = JSON.parse(text);
      if (typeof parsed === "string") return parsed;
    } catch {
      // Not JSON after all: shown as it came.
    }
  }
  return text;
}

export type Phase = "modal" | "modalWaking" | "connecting" | "waking" | "extracting";
export const PHASE_TEXT: Record<Phase, string> = {
  modal: "Running on Modal (one NVIDIA L4)",
  modalWaking: "Waking the model on Modal: after a quiet spell it takes about two minutes to load",
  connecting: "Connecting to the Space",
  waking: "Waking the model: this can take a few minutes",
  extracting: "Extracting",
};

/** The phase the status line shows: "waking" once a phase has had no answer for 15 seconds. */
export function shownPhase(phase: Phase, secondsInPhase: number): Phase {
  if (phase === "modal" || phase === "modalWaking") {
    return secondsInPhase >= WAKING_AFTER_SECONDS ? "modalWaking" : phase;
  }
  return secondsInPhase >= WAKING_AFTER_SECONDS ? "waking" : phase;
}

/** What to do for a stage Hugging Face reports for the Space. */
export function stageAction(stage: unknown): "ready" | "wake" | "wait" | "fail" {
  switch (stage) {
    case "RUNNING":
    case "RUNNING_BUILDING":
      return "ready";
    case "SLEEPING":
    case "STOPPED":
      return "wake";
    case "BUILDING":
    case "APP_STARTING":
    case "RUNNING_APP_STARTING":
      return "wait";
    default:
      return "fail";
  }
}

export function errorText(error: unknown): string {
  if (error instanceof Error) return error.message;
  if (typeof error === "string") return error;
  if (typeof error === "object" && error !== null) {
    const message = (error as { message?: unknown }).message;
    if (typeof message === "string" && message !== "") return message;
    try {
      return JSON.stringify(error);
    } catch {
      return String(error);
    }
  }
  return String(error);
}

export interface Failure {
  /** "space": an answer from the Space itself, shown as it came. "unavailable": no answer. */
  kind: "space" | "unavailable";
  text: string;
}

/**
 * An error the Space raised while handling the request (for example an unreadable field
 * line) is its answer; anything else means the live model could not be reached.
 */
export function classifyFailure(error: unknown, requestSent: boolean): Failure {
  const text = errorText(error);
  // The client throws an Error carrying the status fields (older versions: the status itself).
  if (requestSent && typeof error === "object" && error !== null) {
    const e = error as { stage?: unknown; message?: unknown; broken?: unknown };
    if (
      e.stage === "error" &&
      e.broken !== true &&
      typeof e.message === "string" &&
      e.message.trim() !== "" &&
      !e.message.startsWith("Connection errored out") &&
      !e.message.startsWith("An unknown error occurred")
    ) {
      return { kind: "space", text: e.message };
    }
  }
  return { kind: "unavailable", text };
}

/** An example whose document and field lines are exactly what is being run, so its saved reply applies. */
export function savedExample<E extends { document: string; fields: readonly PresetField[] }>(
  examples: readonly E[],
  document: string,
  fieldsText: string,
): E | null {
  return (
    examples.find(
      (ex) => ex.document === document && presetFieldsText(ex.fields).trim() === fieldsText.trim(),
    ) ?? null
  );
}

function sameValue(a: string, b: string): boolean {
  const x = valueShown(a);
  const y = valueShown(b);
  if (x === null || y === null) return x === y;
  try {
    return JSON.stringify(JSON.parse(a)) === JSON.stringify(JSON.parse(b));
  } catch {
    return a.trim() === b.trim();
  }
}

/**
 * The fields whose value or quote differs between the saved and the live reply, in the saved
 * reply's order. A field one reply leaves out counts as not stated; a quote is compared
 * character for character, and only when the field has a value.
 */
export function differingFields(saved: readonly FieldRow[], live: readonly FieldRow[]): string[] {
  const liveBy = new Map(live.map((r) => [r.field, r]));
  const savedNames = new Set(saved.map((r) => r.field));
  const differs = (a: FieldRow | undefined, b: FieldRow | undefined) => {
    const av = a?.valueJson ?? "null";
    const bv = b?.valueJson ?? "null";
    if (!sameValue(av, bv)) return true;
    return valueShown(av) !== null && (a?.evidence ?? "") !== (b?.evidence ?? "");
  };
  return [
    ...saved.filter((r) => differs(r, liveBy.get(r.field))).map((r) => r.field),
    ...live.filter((r) => !savedNames.has(r.field) && differs(undefined, r)).map((r) => r.field),
  ];
}

export function savedMatchText(differing: readonly string[]): string {
  return differing.length === 0
    ? "Every field's value and quote match the saved reply."
    : `${differing.length === 1 ? "This field differs" : "These fields differ"} from the saved reply: ${differing.join(", ")}.`;
}
