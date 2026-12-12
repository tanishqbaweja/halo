import { Link } from "@tanstack/react-router";
import { LoaderCircle, Play } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import { Escalate } from "@/components/escalate/Escalate";
import { QueryBlock } from "@/components/site/Page";
import { Result, type Reply } from "@/components/try/Result";
import { Skeleton } from "@/components/ui/skeleton";
import { useExamples } from "@/lib/explorer";
import { fetchedText, httpUrl, NOT_A_URL, type FetchedDocument } from "@/lib/fetch-document";
import { thousandsText } from "@/lib/format";
import { askModal, fallbackText, replyOutputs, WARM_STORAGE_KEY, warmDue } from "@/lib/modal";
import {
  classifyFailure,
  differingFields,
  fieldRows,
  MAX_DOCUMENT_CHARS,
  PHASE_TEXT,
  PRESET_IDS,
  presetFieldsText,
  savedExample,
  savedMatchText,
  shownPhase,
  type Failure,
  type Phase,
} from "@/lib/try-it";
import { exampleReplyText } from "@/lib/quote-check";
import { cn } from "@/lib/utils";

const BUTTON =
  "inline-flex items-center rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium text-foreground transition-colors hover:border-primary hover:text-primary disabled:pointer-events-none disabled:opacity-60";
const TEXTAREA =
  "block w-full resize-y rounded-lg border border-border bg-card p-3 font-mono text-[12.5px] leading-relaxed text-foreground placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden";

interface Running {
  phase: Phase;
  /** Seconds since the run started, and since the phase began. */
  elapsed: number;
  inPhase: number;
}

export function TryIt() {
  const examples = useExamples();
  const documentId = useId();
  const fieldsId = useId();
  const [document, setDocument] = useState("");
  const [fields, setFields] = useState("");
  const [running, setRunning] = useState<Running | null>(null);
  const [reply, setReply] = useState<Reply | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  /** Why Modal was given up on in this run, when the Space was asked instead. */
  const [fallback, setFallback] = useState<string | null>(null);
  /** Modal refused the input (an unreadable field line, say): shown, and the Space is not asked. */
  const [inputError, setInputError] = useState<string | null>(null);
  /** groundex's saved reply, when the run is one of the examples as it stands in examples.json. */
  const [saved, setSaved] = useState<Reply | null>(null);
  const abort = useRef<AbortController | null>(null);
  const urlId = useId();
  const [url, setUrl] = useState("");
  const [fetching, setFetching] = useState(false);
  const [fetched, setFetched] = useState<{ ok: boolean; text: string } | null>(null);

  // Stop waiting when the visitor leaves the page.
  useEffect(() => () => abort.current?.abort(), []);

  // Ask Modal to load the model while the visitor fills in the boxes: in the background, at
  // most once every 3 minutes per browser, and without showing what comes back.
  useEffect(() => {
    try {
      const now = Date.now();
      if (!warmDue(window.localStorage.getItem(WARM_STORAGE_KEY), now)) return;
      window.localStorage.setItem(WARM_STORAGE_KEY, String(now));
    } catch {
      // Without storage the time cannot be remembered, so nothing is asked.
      return;
    }
    void fetch("/api/warm-modal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    }).catch(() => undefined);
  }, []);

  const isRunning = running !== null;
  useEffect(() => {
    if (!isRunning) return;
    const timer = setInterval(
      () => setRunning((r) => (r ? { ...r, elapsed: r.elapsed + 1, inPhase: r.inPhase + 1 } : r)),
      1000,
    );
    return () => clearInterval(timer);
  }, [isRunning]);

  const tooLong = document.length > MAX_DOCUMENT_CHARS;
  const canRun = !isRunning && document.trim() !== "" && fields.trim() !== "" && !tooLong;

  const run = async () => {
    const controller = new AbortController();
    abort.current = controller;
    const sent = { document, fields_text: fields };
    let requestSent = false;
    setReply(null);
    setFailure(null);
    setFallback(null);
    setInputError(null);
    const loaded = examples.data;
    const example = loaded ? savedExample(loaded.data.examples, document, fields) : null;
    const exampleText = example
      ? loaded?.text.examples[loaded.data.examples.indexOf(example)]
      : null;
    setSaved(
      example && exampleText
        ? {
            document,
            fields,
            outputs: replyOutputs(
              exampleReplyText(
                example.fields,
                example.groundex.fields,
                exampleText.groundex.fields,
              ),
              document,
            ),
          }
        : null,
    );
    setRunning({ phase: "modal", elapsed: 0, inPhase: 0 });
    try {
      const modal = await askModal(
        { document: sent.document, fields: sent.fields_text },
        controller.signal,
      );
      if (controller.signal.aborted) return;
      if (modal.ok) {
        setReply({
          document: sent.document,
          fields: sent.fields_text,
          outputs: replyOutputs(modal.reply, sent.document),
          served: modal.served,
        });
        return;
      }
      if (modal.input) {
        setInputError(modal.reason);
        return;
      }
      setFallback(fallbackText(modal.reason));
      setRunning((r) => (r ? { ...r, phase: "connecting", inPhase: 0 } : r));
      // Loaded here, on the button press, so that opening the page contacts nothing.
      const { runExtraction } = await import("@/lib/space");
      const outputs = await runExtraction(sent, {
        signal: controller.signal,
        onPhase: (phase) =>
          setRunning((r) => (r && r.phase !== phase ? { ...r, phase, inPhase: 0 } : r)),
        onRequestSent: () => {
          requestSent = true;
        },
      });
      if (controller.signal.aborted) return;
      setReply({ document: sent.document, fields: sent.fields_text, outputs });
    } catch (error) {
      if (controller.signal.aborted) return;
      setFailure(classifyFailure(error, requestSent));
    } finally {
      if (abort.current === controller) {
        abort.current = null;
        setRunning(null);
      }
    }
  };

  const fetchUrl = async () => {
    const address = httpUrl(url);
    if (!address) {
      setFetched({ ok: false, text: NOT_A_URL });
      return;
    }
    setFetching(true);
    setFetched(null);
    try {
      const response = await fetch("/api/fetch-document", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: address.href }),
      });
      const body = (await response.json().catch(() => null)) as
        (Partial<FetchedDocument> & { error?: unknown }) | null;
      if (!response.ok || typeof body?.markdown !== "string") {
        const message = typeof body?.error === "string" && body.error !== "" ? body.error : null;
        setFetched({ ok: false, text: message ?? "Could not fetch that page." });
        return;
      }
      setDocument(body.markdown);
      setReply(null);
      setSaved(null);
      setFailure(null);
      setFetched({
        ok: true,
        text: fetchedText(
          typeof body.chars === "number" ? body.chars : body.markdown.length,
          address.host,
          body.truncated === true,
        ),
      });
    } catch {
      setFetched({ ok: false, text: "Could not fetch that page." });
    } finally {
      setFetching(false);
    }
  };

  const cancel = () => {
    abort.current?.abort();
    abort.current = null;
    setRunning(null);
  };

  const clear = () => {
    setDocument("");
    setFields("");
    setReply(null);
    setSaved(null);
    setFailure(null);
    setFallback(null);
    setInputError(null);
    setFetched(null);
  };

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-1 text-sm text-muted-foreground">Start from an example:</span>
        <QueryBlock
          query={examples}
          file="examples.json"
          skeleton={
            <span className="flex max-w-full flex-wrap gap-2">
              <Skeleton className="h-8 w-44" />
              <Skeleton className="h-8 w-44" />
              <Skeleton className="h-8 w-44" />
            </span>
          }
        >
          {(e) =>
            PRESET_IDS.flatMap((id) => e.data.examples.find((x) => x.id === id) ?? []).map((ex) => (
              <button
                key={ex.id}
                type="button"
                disabled={isRunning}
                onClick={() => {
                  setDocument(ex.document);
                  setFields(presetFieldsText(ex.fields));
                  setReply(null);
                  setSaved(null);
                  setFailure(null);
                }}
                className={BUTTON}
              >
                {ex.title}
              </button>
            ))
          }
        </QueryBlock>
        <button type="button" disabled={isRunning} onClick={clear} className={BUTTON}>
          Clear
        </button>
      </div>

      <form
        className="mt-5"
        onSubmit={(e) => {
          e.preventDefault();
          if (!fetching && !isRunning) void fetchUrl();
        }}
      >
        <div className="flex flex-col gap-2 sm:flex-row">
          <label htmlFor={urlId} className="sr-only">
            Address of a public web page or PDF
          </label>
          <input
            id={urlId}
            type="url"
            inputMode="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            readOnly={fetching}
            spellCheck={false}
            autoComplete="off"
            aria-describedby={`${urlId}-help`}
            placeholder="https://... a public web page or PDF"
            className="block min-w-0 flex-1 rounded-md border border-border bg-card px-3 py-1.5 font-mono text-[12.5px] text-foreground placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-hidden"
          />
          <button
            type="submit"
            disabled={fetching || isRunning || url.trim() === ""}
            className={cn(BUTTON, "shrink-0 justify-center")}
          >
            {fetching ? "Fetching..." : "Fetch with Firecrawl"}
          </button>
        </div>
        <p
          role="status"
          className={cn(
            "text-xs [overflow-wrap:anywhere]",
            fetched ? "mt-1.5" : "",
            fetched && !fetched.ok ? "text-bad" : "text-foreground",
          )}
        >
          {fetched ? fetched.text : null}
        </p>
        <p id={`${urlId}-help`} className="mt-1.5 text-xs text-muted-foreground">
          The page is fetched by a small server function that calls Firecrawl (PDFs are read up to
          10 pages; at most 100 Firecrawl credits a day for everyone); the text then goes to the
          groundex demo exactly like pasted text.
        </p>
      </form>

      <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="min-w-0">
          <div className="mb-1.5 flex items-baseline justify-between gap-3">
            <label htmlFor={documentId} className="text-sm font-medium text-foreground">
              Document
            </label>
            <span
              className={cn(
                "font-mono text-xs tabular-nums",
                tooLong ? "text-bad" : "text-muted-foreground",
              )}
            >
              {thousandsText(document.length)} / {thousandsText(MAX_DOCUMENT_CHARS)} characters
            </span>
          </div>
          <textarea
            id={documentId}
            value={document}
            onChange={(e) => setDocument(e.target.value)}
            readOnly={isRunning}
            spellCheck={false}
            aria-invalid={tooLong}
            aria-describedby={`${documentId}-help`}
            placeholder="Paste a document as plain text or Markdown"
            className={cn(TEXTAREA, "h-[420px]", tooLong && "border-bad")}
          />
          <p id={`${documentId}-help`} className="mt-1.5 text-xs text-muted-foreground">
            {tooLong
              ? `The document is longer than ${thousandsText(MAX_DOCUMENT_CHARS)} characters; shorten it to run.`
              : `Plain text or Markdown, at most ${thousandsText(MAX_DOCUMENT_CHARS)} characters.`}
          </p>
        </div>
        <div className="min-w-0">
          <label htmlFor={fieldsId} className="mb-1.5 block text-sm font-medium text-foreground">
            Fields
          </label>
          <textarea
            id={fieldsId}
            value={fields}
            onChange={(e) => setFields(e.target.value)}
            readOnly={isRunning}
            spellCheck={false}
            aria-describedby={`${fieldsId}-help`}
            placeholder="name (type): description"
            wrap="off"
            className={cn(TEXTAREA, "h-[420px] whitespace-pre")}
          />
          <p id={`${fieldsId}-help`} className="mt-1.5 text-xs text-muted-foreground">
            One field per line in the form{" "}
            <code className="font-mono text-foreground">name (type): description</code>, where type
            is string, number, integer, date or{" "}
            <code className="font-mono text-foreground">enum[a|b|c]</code>.
          </p>
        </div>
      </div>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void run()}
          disabled={!canRun}
          className="inline-flex items-center gap-2 rounded-md border border-primary bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 disabled:pointer-events-none disabled:opacity-60"
        >
          <Play className="size-4" aria-hidden />
          Run groundex
        </button>
        {running ? (
          <button type="button" onClick={cancel} className={cn(BUTTON, "py-2.5")}>
            Cancel
          </button>
        ) : null}
        <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
          {running ? (
            <>
              <LoaderCircle
                className="size-4 animate-spin text-primary motion-reduce:animate-none"
                aria-hidden
              />
              <span>{PHASE_TEXT[shownPhase(running.phase, running.inPhase)]}</span>
              <span className="font-mono tabular-nums" aria-hidden>
                {running.elapsed} s
              </span>
            </>
          ) : null}
        </p>
      </div>

      {fallback ? <p className="mt-3 text-sm text-muted-foreground">{fallback}</p> : null}
      {inputError ? (
        <p role="alert" className="mt-3 text-sm [overflow-wrap:anywhere] text-bad">
          {inputError}
        </p>
      ) : null}

      {failure ? (
        <div
          role="alert"
          className="mt-8 max-w-3xl rounded-lg border border-border bg-card p-5 text-sm leading-relaxed text-foreground"
        >
          {failure.kind === "space" ? (
            <>
              <p className="font-medium">The Space returned an error:</p>
              <p className="mt-2 font-mono text-[13px] [overflow-wrap:anywhere] whitespace-pre-wrap">
                {failure.text}
              </p>
            </>
          ) : (
            <>
              <p>
                The live model is not available right now (the Space may be paused to stay within
                its compute budget). Saved replies for both models are on the{" "}
                <Link
                  to="/compare"
                  className="font-medium underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
                >
                  Compare page
                </Link>
                .
              </p>
              <p className="mt-3 font-mono text-xs [overflow-wrap:anywhere] whitespace-pre-wrap text-muted-foreground">
                {failure.text}
              </p>
            </>
          )}
        </div>
      ) : null}

      {saved ? (
        <section aria-labelledby="saved-reply" className="mt-10 border-t border-border pt-10">
          <h2 id="saved-reply" className="mb-6 font-serif text-3xl tracking-tight text-foreground">
            Saved reply from our evaluation run (instant)
          </h2>
          <Result reply={saved} fieldsOnly />
        </section>
      ) : null}

      {reply ? (
        <section aria-labelledby="result" className="mt-10 border-t border-border pt-10">
          <h2 id="result" className="mb-6 font-serif text-3xl tracking-tight text-foreground">
            {saved ? "Live reply" : "Result"}
          </h2>
          {saved ? (
            <p role="status" className="mb-6 text-sm text-foreground">
              {savedMatchText(
                differingFields(fieldRows(saved.outputs[2]), fieldRows(reply.outputs[2])),
              )}
            </p>
          ) : null}
          <Result reply={reply} />
          {reply.served ? (
            <p className="mt-4 text-sm text-muted-foreground">{reply.served}</p>
          ) : null}
          {typeof reply.outputs[0] === "string" ? (
            <Escalate
              key={reply.outputs[0]}
              document={reply.document}
              fieldsText={reply.fields}
              reply={reply.outputs[0]}
            />
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
