import { createFileRoute } from "@tanstack/react-router";

import { MODAL_CALL_TIMEOUT_MS, warmLimitMessage } from "@/lib/modal";
import { askAndRelay, callerHash, refuse } from "@/lib/modal.server";

export const Route = createFileRoute("/api/warm-modal")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        const { supabaseAdmin } = await import("@/integrations/supabase/client.server");
        const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
        const ipHash = await callerHash(request);
        if (ipHash === null) {
          console.error("warm-modal: IP_HASH_SALT is not set");
          return refuse("The request counter is not available right now.", 500);
        }
        const recent = () =>
          supabaseAdmin
            .from("modal_warmups")
            .select("id", { count: "exact", head: true })
            .gte("created_at", since);
        const [lastDay, sameAddress] = await Promise.all([
          recent(),
          recent().eq("ip_hash", ipHash),
        ]);
        if (
          lastDay.error ||
          sameAddress.error ||
          lastDay.count === null ||
          sameAddress.count === null
        ) {
          console.error(
            "warm-modal: could not count warm-ups",
            lastDay.error?.message ?? sameAddress.error?.message,
          );
          return refuse("The request counter is not available right now.", 500);
        }
        const limit = warmLimitMessage(lastDay.count, sameAddress.count);
        if (limit) return refuse(limit, 429);

        // The endpoint answers 202 {"status": "warming"} at once.
        const { response, status } = await askAndRelay("POST", "/warm", {}, MODAL_CALL_TIMEOUT_MS);
        const saved = await supabaseAdmin
          .from("modal_warmups")
          .insert({ ok: status !== null && status >= 200 && status < 300, ip_hash: ipHash });
        if (saved.error) {
          console.error("warm-modal: could not record the warm-up", saved.error.message);
        }
        return response;
      },
    },
  },
});
