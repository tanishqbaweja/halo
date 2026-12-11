import { createFileRoute } from "@tanstack/react-router";

import { extractInput, modalLimitMessage, MODAL_CALL_TIMEOUT_MS } from "@/lib/modal";
import { askAndRelay, callerHash, refuse } from "@/lib/modal.server";

export const Route = createFileRoute("/api/extract-modal-start")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        const input = extractInput(await request.json().catch(() => null));
        if ("error" in input) return refuse(input.error, 400);

        const { supabaseAdmin } = await import("@/integrations/supabase/client.server");
        const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
        const ipHash = await callerHash(request);
        if (ipHash === null) {
          console.error("extract-modal-start: IP_HASH_SALT is not set");
          return refuse("The request counter is not available right now.", 500);
        }
        // Only requests the endpoint accepted count; the ones it refuses use up no limit.
        const accepted = () =>
          supabaseAdmin
            .from("modal_extractions")
            .select("id", { count: "exact", head: true })
            .eq("ok", true);
        const [lastDay, inAll, sameAddress] = await Promise.all([
          accepted().gte("created_at", since),
          accepted(),
          accepted().gte("created_at", since).eq("ip_hash", ipHash),
        ]);
        if (
          lastDay.error ||
          inAll.error ||
          sameAddress.error ||
          lastDay.count === null ||
          inAll.count === null ||
          sameAddress.count === null
        ) {
          console.error(
            "extract-modal-start: could not count requests",
            lastDay.error?.message ?? inAll.error?.message ?? sameAddress.error?.message,
          );
          return refuse("The request counter is not available right now.", 500);
        }
        const limit = modalLimitMessage(lastDay.count, inAll.count, sameAddress.count);
        if (limit) return refuse(limit, 429);

        const { response, status } = await askAndRelay(
          "POST",
          "/extract",
          input,
          MODAL_CALL_TIMEOUT_MS,
        );
        const saved = await supabaseAdmin
          .from("modal_extractions")
          .insert({ chars: input.document.length, ok: status === 202, ip_hash: ipHash });
        if (saved.error) {
          console.error("extract-modal-start: could not record the request", saved.error.message);
        }
        return response;
      },
    },
  },
});
