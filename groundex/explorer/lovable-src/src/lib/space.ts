// The live call to the released model in the Hugging Face Space. Nothing here runs until
// the visitor presses the button: every request wakes a sleeping GPU Space.
import { stageAction, type Phase } from "./try-it";

export const SPACE_ID = "trebell/groundex-demo";
const SPACE_API = `https://huggingface.co/api/spaces/${SPACE_ID}`;
const POLL_MS = 3000;

export interface RunHooks {
  signal: AbortSignal;
  onPhase: (phase: Phase) => void;
  /** Called once the extraction request is on its way to the Space. */
  onRequestSent: () => void;
}

function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener(
      "abort",
      () => {
        clearTimeout(timer);
        reject(new DOMException("Cancelled", "AbortError"));
      },
      { once: true },
    );
  });
}

/** Asks Hugging Face for the Space's stage until it runs; wakes it once when it sleeps. */
async function waitUntilRunning({ signal, onPhase }: RunHooks): Promise<void> {
  let woken = false;
  for (;;) {
    const response = await fetch(SPACE_API, { signal });
    if (!response.ok) {
      throw new Error(`Hugging Face answered ${response.status} for the Space's status.`);
    }
    const info = (await response.json()) as { runtime?: { stage?: unknown } };
    const stage = info.runtime?.stage;
    const action = stageAction(stage);
    if (action === "ready") return;
    if (action === "fail") throw new Error(`The Space is not running (stage: ${String(stage)}).`);
    onPhase("waking");
    if (action === "wake" && !woken) {
      woken = true;
      // Any request to the Space's own address wakes it; the answer does not matter.
      void fetch(`${SPACE_API}/host`, { signal })
        .then((r) => r.json() as Promise<{ host?: string }>)
        .then(({ host }) => (host ? fetch(host, { mode: "no-cors", signal }) : undefined))
        .catch(() => undefined);
    }
    await pause(POLL_MS, signal);
  }
}

/** Runs one extraction; resolves with the Space's three outputs. */
export async function runExtraction(
  input: { document: string; fields_text: string },
  hooks: RunHooks,
): Promise<unknown[]> {
  await waitUntilRunning(hooks);
  const { Client } = await import("@gradio/client");
  const client = await Client.connect(SPACE_ID);
  const close = () => client.close();
  hooks.signal.addEventListener("abort", close, { once: true });
  try {
    if (hooks.signal.aborted) throw new DOMException("Cancelled", "AbortError");
    hooks.onPhase("extracting");
    hooks.onRequestSent();
    const result = await client.predict("/extract", input);
    return Array.isArray(result.data) ? (result.data as unknown[]) : [result.data];
  } finally {
    hooks.signal.removeEventListener("abort", close);
    close();
  }
}
