// Runs groundex's own quote check (Python) in the browser with Pyodide. Browser only:
// import this module from an event handler, never at the top of a page.

const PYODIDE_BASE = "https://cdn.jsdelivr.net/pyodide/v0.29.5/full/";
const SOURCE_BASE = "https://raw.githubusercontent.com/tanishqbaweja/halo/work/groundex/groundex/";
const SOURCE_FILES = [
  "__init__.py",
  "core.py",
  "text.py",
  "score.py",
  "prompt.py",
  "rl.py",
  "rewards.py",
  "quote_check.py",
] as const;
const PACKAGE_DIR = "/home/pyodide/groundex";

interface Pyodide {
  FS: { mkdirTree(path: string): void; writeFile(path: string, data: string): void };
  runPython(code: string): unknown;
  globals: { get(name: string): unknown };
}
declare global {
  interface Window {
    loadPyodide?: (options: { indexURL: string }) => Promise<Pyodide>;
  }
}

export interface Checker {
  /** Takes the document, the field lines and the reply; returns check_text's JSON text. */
  check(document: string, fieldsText: string, replyText: string): string;
  /** Takes the replies and the items as JSON lines; returns check_batch_text's JSON text. */
  checkBatch(rowsText: string, itemsText: string): string;
  /** cascade_text's JSON text; `other` is the API model's reply, or "" before it was asked. */
  cascade(document: string, fieldsText: string, replyText: string, other?: string): string;
  /** messages_text's JSON text: groundex's prompt as chat messages. */
  messages(document: string, fieldsText: string): string;
}

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.onload = () => resolve();
    script.onerror = () => {
      script.remove();
      reject(new Error(`Could not load ${src}`));
    };
    document.head.appendChild(script);
  });
}

async function sourceText(file: string): Promise<string> {
  // The files change in the repository, so every page load reads them afresh.
  const response = await fetch(SOURCE_BASE + file, { cache: "no-store" });
  if (!response.ok) throw new Error(`Could not load groundex/${file} (${response.status})`);
  return response.text();
}

async function start(): Promise<Checker> {
  const sources = Promise.all(SOURCE_FILES.map(sourceText));
  // Reported below with the rest; this only keeps an early failure from going unhandled.
  sources.catch(() => undefined);
  if (!window.loadPyodide) await loadScript(`${PYODIDE_BASE}pyodide.js`);
  if (!window.loadPyodide) throw new Error("Pyodide did not start");
  const pyodide = await window.loadPyodide({ indexURL: PYODIDE_BASE });
  const texts = await sources;
  pyodide.FS.mkdirTree(PACKAGE_DIR);
  SOURCE_FILES.forEach((file, i) => pyodide.FS.writeFile(`${PACKAGE_DIR}/${file}`, texts[i] ?? ""));
  pyodide.runPython(
    'import sys; sys.path.insert(0, "/home/pyodide"); from groundex.quote_check import check_text, check_batch_text',
  );
  const checkText = pyodide.globals.get("check_text") as (...args: string[]) => unknown;
  const checkBatchText = pyodide.globals.get("check_batch_text") as (...args: string[]) => unknown;
  // Newer functions are looked up one by one, so a module without them still checks quotes.
  pyodide.runPython("import groundex.quote_check as _groundex_quote_check");
  const later = (name: string) => {
    const fn = pyodide.runPython(`getattr(_groundex_quote_check, "${name}", None)`) as
      ((...args: string[]) => unknown) | undefined;
    return (...args: string[]) => {
      if (!fn) throw new Error(`groundex/quote_check.py in the repository has no ${name} yet.`);
      return String(fn(...args));
    };
  };
  const cascadeText = later("cascade_text");
  const messagesText = later("messages_text");
  return {
    check: (document, fieldsText, replyText) => String(checkText(document, fieldsText, replyText)),
    checkBatch: (rowsText, itemsText) => String(checkBatchText(rowsText, itemsText)),
    cascade: (document, fieldsText, replyText, other = "") =>
      cascadeText(document, fieldsText, replyText, other),
    messages: (document, fieldsText) => messagesText(document, fieldsText),
  };
}

let ready: Promise<Checker> | null = null;

/** Loads Pyodide and the eight groundex files once; a failed load is tried again next time. */
export function loadChecker(): Promise<Checker> {
  ready ??= start().catch((error: unknown) => {
    ready = null;
    throw error;
  });
  return ready;
}
