import { createHash } from "node:crypto";

import { describe, expect, it, vi } from "vitest";

import {
  ADDRESS_MODAL_LIMIT_REACHED,
  ADDRESS_WARM_LIMIT_REACHED,
  DAILY_MODAL_LIMIT_REACHED,
  DAILY_WARM_LIMIT_REACHED,
  extractInput,
  fallbackText,
  modalLimitMessage,
  readResult,
  readStart,
  replyOutputs,
  TOTAL_MODAL_LIMIT_REACHED,
  warmDue,
  warmLimitMessage,
} from "@/lib/modal";
import { callerHash } from "@/lib/modal.server";

const sha256Hex = (text: string) => createHash("sha256").update(text).digest("hex");

describe("running groundex on Modal", () => {
  it("refuses an empty document or fields, a document over 30,000 or fields over 4,000 characters", () => {
    expect(extractInput({ document: "Total 5", fields: "total (number): the total" })).toEqual({
      document: "Total 5",
      fields: "total (number): the total",
    });
    expect(extractInput({ document: " ", fields: "a (string): b" })).toHaveProperty("error");
    expect(extractInput({ document: "x", fields: "" })).toHaveProperty("error");
    expect(extractInput({ document: "x".repeat(30_001), fields: "a" })).toHaveProperty("error");
    expect(extractInput({ document: "x".repeat(30_000), fields: "a" })).not.toHaveProperty("error");
    expect(extractInput({ document: "x", fields: "a".repeat(4_001) })).toHaveProperty("error");
    expect(extractInput({ document: "x", fields: "a".repeat(4_000) })).not.toHaveProperty("error");
    expect(extractInput(null)).toHaveProperty("error");
  });

  it("stops at 20 accepted requests in a day, 100 in all and 10 a day from one address", () => {
    expect(modalLimitMessage(19, 99, 9)).toBeNull();
    expect(modalLimitMessage(20, 60, 0)).toBe(DAILY_MODAL_LIMIT_REACHED);
    expect(modalLimitMessage(3, 100, 0)).toBe(TOTAL_MODAL_LIMIT_REACHED);
    expect(modalLimitMessage(12, 40, 10)).toBe(ADDRESS_MODAL_LIMIT_REACHED);
    expect(DAILY_MODAL_LIMIT_REACHED).toBe("Today's limit of 20 Modal requests is reached.");
    expect(TOTAL_MODAL_LIMIT_REACHED).toBe(
      "The Modal endpoint's limit of 100 requests is reached.",
    );
    expect(ADDRESS_MODAL_LIMIT_REACHED).toBe(
      "This address has used its 10 Modal requests for today.",
    );
  });

  it("stops warm-ups at 10 in a day and at 4 a day from one address", () => {
    expect(warmLimitMessage(9, 3)).toBeNull();
    expect(warmLimitMessage(10, 0)).toBe(DAILY_WARM_LIMIT_REACHED);
    expect(warmLimitMessage(5, 4)).toBe(ADDRESS_WARM_LIMIT_REACHED);
    expect(DAILY_WARM_LIMIT_REACHED).toBe("Today's limit of 10 warm-ups is reached.");
  });

  it("stores the caller's address only as the SHA-256 of the salt and the address", async () => {
    vi.stubEnv("IP_HASH_SALT", "");
    expect(
      await callerHash(
        new Request("https://example.test/", { headers: { "x-real-ip": "1.2.3.4" } }),
      ),
    ).toBeNull();
    vi.stubEnv("IP_HASH_SALT", "test-salt:");
    const from = (headers: Record<string, string>) =>
      callerHash(new Request("https://example.test/api/warm-modal", { headers }));
    const hash = await from({
      "cf-connecting-ip": "203.0.113.7",
      "x-forwarded-for": "198.51.100.1",
    });
    expect(hash).toBe(sha256Hex("test-salt:203.0.113.7"));
    expect(hash).not.toBe(sha256Hex("203.0.113.7"));
    expect(await from({ "x-forwarded-for": "203.0.113.7, 10.0.0.1" })).toBe(hash);
    expect(await from({ "x-forwarded-for": "198.51.100.1" })).not.toBe(hash);
    vi.unstubAllEnvs();
  });

  it("falls back when the call id is unknown (404) or the call is over or failed (502)", () => {
    expect(readResult('{"error": "unknown call id"}', 404)).toEqual({
      kind: "failed",
      reason: "unknown call id",
    });
    expect(readResult('{"error": "The call is over."}', 502)).toEqual({
      kind: "failed",
      reason: "The call is over",
    });
    expect(readResult("Not Found", 404)).toEqual({ kind: "failed", reason: "status 404" });
  });

  it("warms the endpoint at most once every 3 minutes per browser", () => {
    const now = 1_000_000_000;
    expect(warmDue(null, now)).toBe(true);
    expect(warmDue(String(now - 179_999), now)).toBe(false);
    expect(warmDue(String(now - 180_000), now)).toBe(true);
    expect(warmDue("nonsense", now)).toBe(true);
  });

  it("starts on a 202 with a call_id", () => {
    expect(readStart('{"call_id": "fc-01ABC"}', 202)).toEqual({
      kind: "started",
      callId: "fc-01ABC",
    });
    expect(readStart('{"call_id": "a/b"}', 202)).toEqual({ kind: "failed", reason: "status 202" });
    expect(readStart('{"call_id": "fc-01ABC"}', 200)).toHaveProperty("kind", "failed");
  });

  it("keeps asking while the result is running", () => {
    expect(readResult('{"status": "running"}', 202)).toEqual({ kind: "running" });
  });

  it("writes the served line with the seconds as written, and the wait only when over 5 s", () => {
    expect(readResult('{"reply": "{}", "seconds": 24.50, "waited_seconds": 5.0}', 200)).toEqual({
      kind: "done",
      reply: "{}",
      served: "Served by Modal on one NVIDIA L4: 24.50 s to generate.",
    });
    expect(readResult('{"reply": "{}", "seconds": 31.2, "waited_seconds": 118.40}', 200)).toEqual({
      kind: "done",
      reply: "{}",
      served:
        "Served by Modal on one NVIDIA L4: 31.2 s to generate, after 118.40 s waiting for the model to load.",
    });
  });

  it("shows a 400 as the input's error and does not fall back", () => {
    const line = '{"error": "Cannot read field line 2: total"}';
    expect(readStart(line, 400)).toEqual({
      kind: "input",
      error: "Cannot read field line 2: total",
    });
    expect(readResult(line, 400)).toEqual({
      kind: "input",
      error: "Cannot read field line 2: total",
    });
  });

  it("gives the reason for falling back to the Space", () => {
    expect(readStart(`{"error": "${DAILY_MODAL_LIMIT_REACHED}"}`, 429)).toEqual({
      kind: "failed",
      reason: "Today's limit of 20 Modal requests is reached",
    });
    expect(readResult("<html>", 502)).toEqual({ kind: "failed", reason: "status 502" });
    expect(readResult('{"seconds": 1}', 200)).toEqual({ kind: "failed", reason: "status 200" });
    expect(fallbackText("status 502")).toBe(
      "Modal did not answer (status 502); trying our Hugging Face Space",
    );
  });

  it("turns the reply into the Space's outputs, numbers as written", () => {
    const reply =
      '{"net_pay": {"value": 2403.850, "evidence": "Net pay: 2,403.85"}, "name": {"value": "Emily Park", "evidence": "not in it"}, "role": null}';
    expect(replyOutputs(reply, "Statement\nNet pay: 2,403.85\n")).toEqual([
      reply,
      null,
      [
        ["net_pay", "2403.850", "Net pay: 2,403.85", "yes"],
        ["name", '"Emily Park"', "not in it", "no"],
        ["role", "null", "", "no"],
      ],
    ]);
    expect(replyOutputs("not json", "x")).toEqual(["not json", null, []]);
  });
});
