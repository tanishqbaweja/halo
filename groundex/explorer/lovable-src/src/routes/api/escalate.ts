import { createFileRoute } from "@tanstack/react-router";

import {
  acceptedMessages,
  ESCALATION_MODEL,
  ESCALATION_TIMEOUT_MS,
  NOT_THE_PROMPT,
  requestLimitMessage,
  type EscalateReply,
} from "@/lib/escalate";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Access-Control-Allow-Headers": "content-type",
  "Access-Control-Max-Age": "86400",
};

const json = (body: EscalateReply | { error: string }, status = 200) =>
  Response.json(body, { status, headers: { ...CORS, "Cache-Control": "no-store" } });

const failed = (message: string) => json({ error: `OpenRouter: ${message}` }, 502);

const text = (value: unknown): string => (typeof value === "string" ? value : "");
const count = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) ? Math.round(value) : null;

interface Completion {
  model?: unknown;
  error?: { message?: unknown };
  choices?: {
    finish_reason?: unknown;
    message?: { content?: unknown };
    error?: { message?: unknown };
  }[];
  usage?: { prompt_tokens?: unknown; completion_tokens?: unknown; cost?: unknown };
}

export const Route = createFileRoute("/api/escalate")({
  server: {
    handlers: {
      OPTIONS: () => new Response(null, { status: 204, headers: CORS }),
      POST: async ({ request }) => {
        const body: unknown = await request.json().catch(() => null);
        const messages = acceptedMessages(
          typeof body === "object" && body !== null
            ? (body as { messages?: unknown }).messages
            : null,
        );
        if (!messages) return json({ error: NOT_THE_PROMPT }, 400);

        const { supabaseAdmin } = await import("@/integrations/supabase/client.server");
        const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
        const [lastDay, inAll] = await Promise.all([
          supabaseAdmin
            .from("escalations")
            .select("id", { count: "exact", head: true })
            .gte("created_at", since),
          supabaseAdmin.from("escalations").select("id", { count: "exact", head: true }),
        ]);
        if (lastDay.error || inAll.error || lastDay.count === null || inAll.count === null) {
          console.error(
            "escalate: could not count requests",
            lastDay.error?.message ?? inAll.error?.message,
          );
          return json({ error: "The request counter is not available right now." }, 500);
        }
        const refusal = requestLimitMessage(lastDay.count, inAll.count);
        if (refusal) return json({ error: refusal }, 429);

        const key = process.env["OPENROUTER_API_KEY"];
        if (!key) return failed("the OpenRouter key is not set.");

        let status: number;
        let reply: Completion;
        try {
          const response = await fetch("https://openrouter.ai/api/v1/chat/completions", {
            method: "POST",
            headers: {
              Authorization: `Bearer ${key}`,
              "Content-Type": "application/json",
              "HTTP-Referer": "https://groundex-results-atlas.lovable.app",
              "X-Title": "groundex results atlas",
            },
            body: JSON.stringify({
              model: ESCALATION_MODEL,
              messages,
              temperature: 0,
              top_p: 1,
              seed: 0,
              max_tokens: 2048,
              reasoning: { enabled: false },
              usage: { include: true },
            }),
            signal: AbortSignal.timeout(ESCALATION_TIMEOUT_MS),
          });
          status = response.status;
          const parsed: unknown = await response.json().catch(() => null);
          reply = (typeof parsed === "object" && parsed !== null ? parsed : {}) as Completion;
        } catch (error) {
          const timedOut =
            error instanceof Error &&
            (error.name === "TimeoutError" || error.name === "AbortError");
          return failed(
            timedOut ? "no answer within 90 seconds." : "the service could not be reached.",
          );
        }

        const choice = reply.choices?.[0];
        const problem = text(reply.error?.message) || text(choice?.error?.message);
        if (status < 200 || status >= 300 || problem !== "" || !choice) {
          return failed(problem || `answered with status ${status}.`);
        }

        const cost =
          typeof reply.usage?.cost === "number" && Number.isFinite(reply.usage.cost)
            ? reply.usage.cost
            : null;
        const promptTokens = count(reply.usage?.prompt_tokens);
        const completionTokens = count(reply.usage?.completion_tokens);
        const saved = await supabaseAdmin.from("escalations").insert({
          chars: messages[0].content.length + messages[1].content.length,
          prompt_tokens: promptTokens,
          completion_tokens: completionTokens,
          cost_usd: cost,
        });
        if (saved.error) {
          console.error("escalate: could not record the request", saved.error.message);
        }

        return json({
          text: text(choice.message?.content),
          model: text(reply.model),
          finish_reason: text(choice.finish_reason) || null,
          prompt_tokens: promptTokens,
          completion_tokens: completionTokens,
          cost_usd: cost,
        });
      },
    },
  },
});
