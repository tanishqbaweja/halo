import { createFileRoute } from "@tanstack/react-router";

import { callIdOf, MODAL_CALL_TIMEOUT_MS } from "@/lib/modal";
import { askAndRelay, refuse } from "@/lib/modal.server";

export const Route = createFileRoute("/api/extract-modal-cancel")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        const body: unknown = await request.json().catch(() => null);
        const callId = callIdOf(
          typeof body === "object" && body !== null
            ? (body as Record<string, unknown>)["call_id"]
            : null,
        );
        if (!callId) return refuse("Give the call_id of a started request.", 400);
        return (await askAndRelay("POST", `/cancel/${callId}`, {}, MODAL_CALL_TIMEOUT_MS)).response;
      },
    },
  },
});
