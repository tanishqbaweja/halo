import { createFileRoute } from "@tanstack/react-router";

import {
  creditLimitReached,
  creditsOf,
  cutMarkdown,
  FETCH_TIMEOUT_MS,
  httpUrl,
  LIMIT_REACHED,
  MAX_PDF_PAGES,
  NOT_A_URL,
  type FetchedDocument,
} from "@/lib/fetch-document";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "content-type",
  "Access-Control-Max-Age": "86400",
};

const json = (body: FetchedDocument | { error: string }, status = 200) =>
  Response.json(body, { status, headers: { ...CORS, "Cache-Control": "no-store" } });

const failed = (message: string) => json({ error: `Could not fetch that page: ${message}` }, 502);

const text = (value: unknown): string => (typeof value === "string" ? value : "");

export const Route = createFileRoute("/api/fetch-document")({
  server: {
    handlers: {
      OPTIONS: () => new Response(null, { status: 204, headers: CORS }),
      POST: async ({ request }) => {
        const body: unknown = await request.json().catch(() => null);
        const url = httpUrl(
          typeof body === "object" && body !== null ? (body as { url?: unknown }).url : null,
        );
        if (!url) return json({ error: NOT_A_URL }, 400);

        const { supabaseAdmin } = await import("@/integrations/supabase/client.server");
        const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
        const spent = await supabaseAdmin
          .from("document_fetches")
          .select("credits")
          .gte("created_at", since);
        if (spent.error) {
          console.error("fetch-document: could not sum credits", spent.error.message);
          return json(
            {
              error:
                "The fetch counter is not available right now. Paste the document text instead.",
            },
            500,
          );
        }
        if (creditLimitReached(spent.data.map((row) => row.credits))) {
          return json({ error: LIMIT_REACHED }, 429);
        }

        const key = process.env["FIRECRAWL_API_KEY"];
        if (!key) return failed("the Firecrawl key is not set.");

        let status: number;
        let reply: unknown;
        try {
          const response = await fetch("https://api.firecrawl.dev/v2/scrape", {
            method: "POST",
            headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
            body: JSON.stringify({
              url: url.href,
              formats: ["markdown"],
              onlyMainContent: true,
              parsers: [{ type: "pdf", maxPages: MAX_PDF_PAGES }],
            }),
            signal: AbortSignal.timeout(FETCH_TIMEOUT_MS),
          });
          status = response.status;
          reply = await response.json().catch(() => null);
        } catch (error) {
          const timedOut =
            error instanceof Error &&
            (error.name === "TimeoutError" || error.name === "AbortError");
          return failed(
            timedOut
              ? "Firecrawl did not answer within 60 seconds."
              : "Firecrawl could not be reached.",
          );
        }

        const r = (typeof reply === "object" && reply !== null ? reply : {}) as {
          success?: unknown;
          error?: unknown;
          data?: {
            markdown?: unknown;
            metadata?: { title?: unknown; sourceURL?: unknown; creditsUsed?: unknown };
          };
        };
        if (status < 200 || status >= 300 || r.success === false) {
          return failed(text(r.error) || `Firecrawl answered with status ${status}.`);
        }
        const markdown = text(r.data?.markdown);
        if (markdown.trim() === "") return failed("Firecrawl returned no text for it.");

        const cut = cutMarkdown(markdown);
        const saved = await supabaseAdmin.from("document_fetches").insert({
          url_host: url.host,
          chars: cut.chars,
          credits: creditsOf(r.data?.metadata?.creditsUsed),
        });
        if (saved.error) {
          console.error("fetch-document: could not record the fetch", saved.error.message);
        }

        return json({
          ...cut,
          title: text(r.data?.metadata?.title),
          sourceURL: text(r.data?.metadata?.sourceURL) || url.href,
        });
      },
    },
  },
});
