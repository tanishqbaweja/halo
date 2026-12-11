// The one place that talks to the Modal endpoint. The address and the key are read here,
// inside a request, and are never logged or returned.

const AGAIN_WITH_GET = new Set([301, 302, 303]);
const AGAIN_AS_SENT = new Set([307, 308]);
const NO_STORE = { "Cache-Control": "no-store" };

/**
 * Sends one request to the endpoint (JSON body for POST, none for GET) and follows its
 * redirects by hand, so the key goes only to the endpoint's own address. Returns null when
 * the secrets are not set; throws when the endpoint cannot be reached or does not answer in
 * time.
 */
export async function callModal(
  method: "GET" | "POST",
  path: string,
  body: unknown,
  timeoutMs: number,
): Promise<{ status: number; text: string } | null> {
  const base = (process.env["GROUNDEX_SERVE_URL"] ?? "").trim().replace(/\/+$/, "");
  const key = (process.env["GROUNDEX_SERVE_KEY"] ?? "").trim();
  if (base === "" || key === "") return null;

  const signal = AbortSignal.timeout(timeoutMs);
  const origin = new URL(base).origin;
  const sent = JSON.stringify(body);
  const send = (at: URL, as: "GET" | "POST") => {
    const auth: Record<string, string> = at.origin === origin ? { "x-groundex-key": key } : {};
    return as === "GET"
      ? fetch(at, { method: "GET", headers: auth, redirect: "manual", signal })
      : fetch(at, {
          method: "POST",
          headers: { "Content-Type": "application/json", ...auth },
          body: sent,
          redirect: "manual",
          signal,
        });
  };
  let at = new URL(base + path);
  let as = method;
  let response = await send(at, as);
  for (let hops = 0; hops < 10; hops += 1) {
    const location = response.headers.get("location");
    const get = AGAIN_WITH_GET.has(response.status);
    if (!location || (!get && !AGAIN_AS_SENT.has(response.status))) break;
    at = new URL(location, at);
    if (get) as = "GET";
    response = await send(at, as);
  }
  return { status: response.status, text: await response.text() };
}

/**
 * SHA-256 of the secret IP_HASH_SALT followed by the caller's address, as hex; neither the
 * address nor the salt is stored, logged or returned. The hosting's own header comes first,
 * since a visitor cannot set it. Callers whose address is not known share one hash, so they
 * share one visitor's limit. Null when the salt is not set: no unsalted hash is ever stored.
 */
export async function callerHash(request: Request): Promise<string | null> {
  const salt = process.env["IP_HASH_SALT"] ?? "";
  if (salt === "") return null;
  const address =
    request.headers.get("cf-connecting-ip")?.trim() ||
    request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
    request.headers.get("x-real-ip")?.trim() ||
    "unknown";
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(salt + address));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export const refuse = (error: string, status: number) =>
  Response.json({ error }, { status, headers: NO_STORE });

/** The endpoint's status and JSON, character for character; anything else as an error. */
export function relay(answer: { status: number; text: string }): Response {
  let json = false;
  try {
    const parsed: unknown = JSON.parse(answer.text);
    json = typeof parsed === "object" && parsed !== null;
  } catch {
    // Not JSON: reported below by its status.
  }
  const { status } = answer;
  if (
    json &&
    status >= 200 &&
    status <= 599 &&
    status !== 204 &&
    status !== 205 &&
    status !== 304
  ) {
    return new Response(answer.text, {
      status,
      headers: { "Content-Type": "application/json", ...NO_STORE },
    });
  }
  return refuse(
    `The Modal endpoint answered with status ${status}.`,
    status >= 400 && status <= 599 ? status : 502,
  );
}

/** Asks the endpoint and relays its answer; a 502 when it is not set up or not reachable. */
export async function askAndRelay(
  method: "GET" | "POST",
  path: string,
  body: unknown,
  timeoutMs: number,
): Promise<{ response: Response; status: number | null }> {
  let answer: Awaited<ReturnType<typeof callModal>>;
  try {
    answer = await callModal(method, path, body, timeoutMs);
  } catch {
    return { response: refuse("The Modal endpoint could not be reached.", 502), status: null };
  }
  if (!answer) return { response: refuse("The Modal endpoint is not set up.", 502), status: null };
  return { response: relay(answer), status: answer.status };
}
