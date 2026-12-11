import { createFileRoute } from "@tanstack/react-router";

import { callIdOf, MODAL_CALL_TIMEOUT_MS } from "@/lib/modal";
import { askAndRelay, refuse } from "@/lib/modal.server";

export const Route = createFileRoute("/api/extract-modal-result")({
  server: {
    handlers: {
      GET: async ({ request }) => {
        const callId = callIdOf(new URL(request.url).searchParams.get("call_id"));
        if (!callId) return refuse("Give the call_id of a started request.", 400);
        // The endpoint itself waits up to 20 seconds before it says "running".
        return (await askAndRelay("GET", `/result/${callId}`, null, MODAL_CALL_TIMEOUT_MS))
          .response;
      },
    },
  },
});
