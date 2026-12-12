import { Download, FileUp, LoaderCircle, ScanSearch } from "lucide-react";
import { useId, useRef, useState } from "react";

import {
  BATCH_ITEMS_URL,
  BATCH_REPLIES_URL,
  readBatchResult,
  shownBatchRows,
  type BatchResult,
} from "@/lib/quote-check";

const BUTTON =
  "inline-flex items-center gap-2 rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium text-foreground transition-colors hover:border-primary hover:text-primary disabled:pointer-events-none disabled:opacity-60";
const CODE = "font-mono text-[12.5px] text-foreground";
const TH = "px-3 py-2.5";
const NUM = "px-3 py-2 text-right font-mono text-xs tabular-nums";

interface Picked {
  name: string;
  text: string;
}
type Busy = "fetching" | "loading" | "checking";
interface Done {
  /** The checker's reply, character for character: this is what the download saves. */
  raw: string;
  result: BatchResult;
}

function FileInput({
  label,
  note,
  picked,
  onPick,
  disabled,
}: {
  label: string;
  note: string;
  picked: Picked | null;
  onPick: (file: Picked | null) => void;
  disabled: boolean;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  return (
    <div className="min-w-0 rounded-lg border border-border bg-card p-4">
      <label htmlFor={id} className="block text-sm font-medium text-foreground">
        {label} <span className="font-normal text-muted-foreground">({note})</span>
      </label>
      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
        <input
          ref={input}
          id={id}
          type="file"
          accept=".jsonl,.json,.ndjson,.txt,application/json,text/plain"
          disabled={disabled}
          className="peer sr-only"
          onChange={(e) => {
            const file = e.target.files?.[0];
            // Cleared so that picking the same file again is noticed.
            e.target.value = "";
            if (!file) return;
            // Read here in the page; the file is not sent anywhere.
            void file.text().then((text) => onPick({ name: file.name, text }));
          }}
        />
        <button
          type="button"
          tabIndex={-1}
          aria-hidden
          disabled={disabled}
          onClick={() => input.current?.click()}
          className={`${BUTTON} peer-focus-visible:ring-2 peer-focus-visible:ring-ring`}
        >
          <FileUp className="size-4" aria-hidden />
          Choose file
        </button>
        {picked ? (
          <span className="flex min-w-0 items-center gap-3 text-sm">
            <span className="min-w-0 truncate font-mono text-xs text-foreground">
              {picked.name}
            </span>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onPick(null)}
              className="shrink-0 text-muted-foreground underline decoration-border underline-offset-4 hover:text-primary disabled:pointer-events-none"
            >
              Remove<span className="sr-only"> {picked.name}</span>
            </button>
          </span>
        ) : (
          <span className="text-sm text-muted-foreground">No file chosen</span>
        )}
      </div>
    </div>
  );
}

function BatchResults({ raw, result }: Done) {
  const { summary, acceptanceRate, reviewReasons, skipped } = result;
  const { rows, note } = shownBatchRows(result.rows);
  const tiles = [
    { label: "Replies", value: summary.replies },
    { label: "Answered fields", value: summary.answered },
    { label: "Accepted", value: summary.accepted },
    { label: "Sent to review", value: summary.review },
    { label: "Acceptance rate", value: acceptanceRate ?? "—" },
  ];
  const download = () => {
    const url = URL.createObjectURL(new Blob([raw], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "quote-check-results.json";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30_000);
  };

  return (
    <div className="mt-8">
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        {tiles.map((t) => (
          <div key={t.label} className="rounded-lg border border-border bg-card p-4">
            <dt className="text-sm text-muted-foreground">{t.label}</dt>
            <dd className="mt-1 font-serif text-3xl tracking-tight text-foreground tabular-nums">
              {t.value}
            </dd>
          </div>
        ))}
      </dl>

      <h3 className="mt-8 mb-2 text-sm font-medium text-foreground">Review reasons</h3>
      {reviewReasons.length > 0 ? (
        <div className="max-w-xl overflow-auto rounded-lg border border-border bg-card">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs font-medium text-muted-foreground">
                <th scope="col" className={TH}>
                  Reason
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Fields
                </th>
              </tr>
            </thead>
            <tbody>
              {reviewReasons.map((r) => (
                <tr key={r.reason} className="border-b border-border last:border-b-0">
                  <th scope="row" className="px-3 py-2 text-left font-normal">
                    {r.reason}
                  </th>
                  <td className={NUM}>{r.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">No field was sent to review.</p>
      )}

      <h3 className="mt-8 mb-2 flex flex-wrap items-baseline gap-x-3 text-sm font-medium text-foreground">
        Replies
        {note ? <span className="font-normal text-muted-foreground">{note}</span> : null}
      </h3>
      {rows.length > 0 ? (
        <div
          tabIndex={0}
          role="region"
          aria-label="The count for each reply"
          className="max-h-[60vh] overflow-auto rounded-lg border border-border bg-card"
        >
          <table className="w-full min-w-[640px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-border text-xs font-medium text-muted-foreground">
                {[
                  "Line",
                  "Id",
                  "Completion",
                  "Parsed",
                  "Answered",
                  "Accepted",
                  "Sent to review",
                  "Null",
                ].map((h, i) => (
                  <th
                    key={h}
                    scope="col"
                    className={`sticky top-0 bg-card ${TH} ${i === 1 || i === 3 ? "text-left" : "text-right"}`}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i} className="border-b border-border last:border-b-0">
                  <td className={NUM}>{r.line}</td>
                  <td className="px-3 py-2 font-mono text-xs [overflow-wrap:anywhere]">
                    {r.id || <span className="text-muted-foreground">—</span>}
                  </td>
                  <td className={NUM}>{r.completion}</td>
                  <td className="px-3 py-2 text-xs">{r.parsed ? "Yes" : "No"}</td>
                  <td className={NUM}>{r.answered}</td>
                  <td className={NUM}>{r.accepted}</td>
                  <td className={NUM}>{r.review}</td>
                  <td className={NUM}>{r.null}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">No reply could be checked.</p>
      )}

      <h3 className="mt-8 mb-2 text-sm font-medium text-foreground">Skipped lines</h3>
      {skipped.length > 0 ? (
        <ul className="max-h-[40vh] max-w-3xl space-y-1 overflow-auto rounded-lg border border-border bg-card p-4 text-sm">
          {skipped.map((s) => (
            <li key={s.line} className="[overflow-wrap:anywhere]">
              <span className="font-mono text-xs text-muted-foreground">Line {s.line}:</span>{" "}
              {s.reason}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">No line was skipped.</p>
      )}

      <button type="button" onClick={download} className={`${BUTTON} mt-8`}>
        <Download className="size-4" aria-hidden />
        Download results (JSON)
      </button>
    </div>
  );
}

async function textOf(url: string, name: string): Promise<string> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`Could not load ${name} (${response.status})`);
  return response.text();
}

/** The last line of a Python error is the message; the lines before it are the traceback. */
function messageOf(error: unknown): string {
  const text = error instanceof Error ? error.message : String(error);
  return text.trim().split("\n").pop() ?? text;
}

export function BatchCheck() {
  const [replies, setReplies] = useState<Picked | null>(null);
  const [items, setItems] = useState<Picked | null>(null);
  const [busy, setBusy] = useState<Busy | null>(null);
  const [done, setDone] = useState<Done | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  const run = async (rows: Picked, itemRows: Picked | null) => {
    setDone(null);
    setFailure(null);
    setBusy("loading");
    try {
      // Loaded here, when first needed: Pyodide only runs in the browser.
      const { loadChecker } = await import("@/lib/pyodide-checker");
      const { checkBatch } = await loadChecker();
      setBusy("checking");
      // Lets the status line paint before Python holds the page for a moment.
      await new Promise((resolve) => setTimeout(resolve, 0));
      const raw = checkBatch(rows.text, itemRows?.text ?? "");
      setDone({ raw, result: readBatchResult(raw) });
    } catch (error) {
      setFailure(messageOf(error));
    } finally {
      setBusy(null);
    }
  };

  const example = async () => {
    setDone(null);
    setFailure(null);
    setBusy("fetching");
    try {
      const [itemsText, repliesText] = await Promise.all([
        textOf(BATCH_ITEMS_URL, "items.jsonl"),
        textOf(BATCH_REPLIES_URL, "replies-real-v2.jsonl"),
      ]);
      const rows = { name: "replies-real-v2.jsonl", text: repliesText };
      const itemRows = { name: "items.jsonl", text: itemsText };
      setReplies(rows);
      setItems(itemRows);
      await run(rows, itemRows);
    } catch (error) {
      setFailure(messageOf(error));
      setBusy(null);
    }
  };

  const pick = (set: (file: Picked | null) => void) => (file: Picked | null) => {
    set(file);
    setDone(null);
    setFailure(null);
  };

  return (
    <section aria-labelledby="whole-file" className="mt-12 border-t border-border pt-10">
      <h2 id="whole-file" className="font-serif text-3xl tracking-tight text-foreground">
        Check a whole file
      </h2>
      <p className="mt-4 max-w-3xl text-base leading-relaxed text-muted-foreground">
        For people who train or evaluate extraction models (for example with Halo) and want to check
        every reply at once. The files are read in your browser; nothing is uploaded.
      </p>

      <div className="mt-6">
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => void example()}
          className={BUTTON}
        >
          Example: groundex's replies to 22 public specimen forms
        </button>
      </div>

      <div className="mt-5 grid gap-5 md:grid-cols-2">
        <FileInput
          label="Replies (JSON lines)"
          note="required"
          picked={replies}
          onPick={pick(setReplies)}
          disabled={busy !== null}
        />
        <FileInput
          label="Items (JSON lines)"
          note="optional"
          picked={items}
          onPick={pick(setItems)}
          disabled={busy !== null}
        />
      </div>

      <p className="mt-4 max-w-3xl text-sm leading-relaxed text-muted-foreground">
        Each line of the replies file is one of: a line with{" "}
        <code className={CODE}>"document"</code>, <code className={CODE}>"fields"</code> and{" "}
        <code className={CODE}>"reply"</code>; a Halo training or eval row whose{" "}
        <code className={CODE}>"prompt"</code> is groundex's prompt (chat messages or text) with a{" "}
        <code className={CODE}>"completion"</code> or a <code className={CODE}>"completions"</code>{" "}
        list; or a reply <code className={CODE}>{'{"id", "text"}'}</code> whose document and fields
        come from the items file (groundex's eval items:{" "}
        <code className={CODE}>{'{"id", "document", "fields"}'}</code>).
      </p>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => (replies ? void run(replies, items) : undefined)}
          disabled={busy !== null || replies === null}
          className="inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 disabled:pointer-events-none disabled:opacity-60"
        >
          <ScanSearch className="size-4" aria-hidden />
          Check file
        </button>
        <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
          {busy ? (
            <>
              <LoaderCircle
                className="size-4 shrink-0 animate-spin text-primary motion-reduce:animate-none"
                aria-hidden
              />
              <span>
                {busy === "fetching"
                  ? "Fetching the example files"
                  : busy === "loading"
                    ? "Loading the checker (Python in your browser, about 10 MB, once)..."
                    : "Checking"}
              </span>
            </>
          ) : null}
        </p>
      </div>

      {failure !== null ? (
        <div
          role="alert"
          className="mt-8 max-w-3xl rounded-lg border border-bad bg-card p-5 text-sm leading-relaxed text-foreground"
        >
          <p className="font-medium">The file could not be checked.</p>
          <p className="mt-2 font-mono text-xs [overflow-wrap:anywhere] whitespace-pre-wrap text-muted-foreground">
            {failure}
          </p>
        </div>
      ) : null}

      {done ? <BatchResults raw={done.raw} result={done.result} /> : null}
    </section>
  );
}
