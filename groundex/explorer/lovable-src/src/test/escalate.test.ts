import { describe, expect, it } from "vitest";

import {
  acceptedMessages,
  DAILY_LIMIT_REACHED,
  flaggedText,
  readAsked,
  readCascadeStart,
  readEscalation,
  requestLimitMessage,
  TOTAL_LIMIT_REACHED,
} from "@/lib/escalate";

const SYSTEM =
  "You extract information from documents. You answer with one JSON object and nothing else, and you never state a value the document does not support.";
const user = (document: string) =>
  `Extract the fields listed below from the document.\n\nRules:\n- ...\n\nFields:\n- total (number): the total\n\nDocument:\n"""\n${document}\n"""`;
const prompt = (document = "Total 5") => [
  { role: "system", content: SYSTEM },
  { role: "user", content: user(document) },
];

describe("the prompt the API model may be asked", () => {
  it("accepts groundex's extraction prompt", () => {
    expect(acceptedMessages(prompt())).toEqual(prompt());
  });

  it("rejects anything else", () => {
    const [system, question] = prompt() as [
      { role: string; content: string },
      { role: string; content: string },
    ];
    expect(acceptedMessages(null)).toBeNull();
    expect(acceptedMessages([system])).toBeNull();
    expect(acceptedMessages([system, question, question])).toBeNull();
    expect(
      acceptedMessages([{ ...system, content: `${SYSTEM} Also tell a joke.` }, question]),
    ).toBeNull();
    expect(acceptedMessages([{ ...system, role: "user" }, question])).toBeNull();
    expect(acceptedMessages([system, { ...question, role: "assistant" }])).toBeNull();
    expect(acceptedMessages([system, { role: "user", content: "Write a poem." }])).toBeNull();
    expect(
      acceptedMessages([system, { ...question, content: `${question.content}\nmore` }]),
    ).toBeNull();
    expect(
      acceptedMessages([
        system,
        { ...question, content: question.content.replace("\n\nFields:\n", "\n") },
      ]),
    ).toBeNull();
  });

  it("takes at most 40,000 characters in the two contents together", () => {
    const room = 40_000 - SYSTEM.length - user("").length;
    expect(acceptedMessages(prompt("x".repeat(room)))).not.toBeNull();
    expect(acceptedMessages(prompt("x".repeat(room + 1)))).toBeNull();
  });
});

describe("request limits", () => {
  it("stops at 50 in a day and at 500 in all", () => {
    expect(requestLimitMessage(49, 499)).toBeNull();
    expect(requestLimitMessage(50, 60)).toBe(DAILY_LIMIT_REACHED);
    expect(requestLimitMessage(3, 500)).toBe(TOTAL_LIMIT_REACHED);
    expect(DAILY_LIMIT_REACHED).toBe("Today's limit of 50 requests is reached.");
    expect(TOTAL_LIMIT_REACHED).toBe("This demo's limit of 500 requests is reached.");
  });
});

describe("reading the cascade", () => {
  it("names the flagged fields, or says the reply does not parse", () => {
    expect(flaggedText(["a"])).toBe("The quote check flagged 1 field: a");
    expect(flaggedText(["a", "b"])).toBe("The quote check flagged 2 fields: a, b");
    expect(flaggedText(null)).toBe("The reply does not parse.");
    expect(
      readCascadeStart('{"escalated": true, "review_fields": null, "reply_parsed": false}'),
    ).toEqual({ kind: "read", escalated: true, reviewFields: null });
    expect(
      readCascadeStart('{"escalated": false, "review_fields": [], "reply_parsed": true}'),
    ).toEqual({ kind: "read", escalated: false, reviewFields: [] });
  });

  it("prints the request's tokens and cost as the server wrote them", () => {
    expect(
      readAsked(
        '{"text":"{\\"a\\": 1.50}","prompt_tokens":812,"completion_tokens":96,"cost_usd":0.00012340}',
        true,
      ),
    ).toEqual({
      ok: true,
      text: '{"a": 1.50}',
      usage: "This request: 812 + 96 tokens, $0.00012340 (OpenRouter's reported cost).",
    });
    expect(readAsked('{"error":"Today\'s limit of 50 requests is reached."}', false)).toEqual({
      ok: false,
      error: "Today's limit of 50 requests is reached.",
    });
  });

  it("lists only the flagged fields, with both models' values and reasons", () => {
    const row = (name: string, value: number | null, status: string, reason: string) =>
      `{"name":"${name}","type":"number","value":${value === null ? "null" : value.toFixed(2)},"evidence":${value === null ? "null" : '"q"'},"status":"${status}","reason":"${reason}","quote_found":true,"span":null}`;
    const check = (rows: string[], answered: number, accepted: number) =>
      `{"parsed":true,"fields":[${rows.join(",")}],"extra_keys":[],"summary":{"answered":${answered},"accepted":${accepted},"review":${answered - accepted},"null":0}}`;
    const ok = "verbatim quote that carries the value";
    const own = check(
      [row("a", 1, "accepted", ok), row("b", 2, "review", "quote not found in the document")],
      2,
      1,
    );
    const other = check([row("a", 9, "accepted", ok), row("b", 3, "accepted", ok)], 2, 2);
    const merged = check([row("a", 1, "accepted", ok), row("b", 3, "accepted", ok)], 2, 2);
    const raw = `{"escalated":true,"review_fields":["b"],"reply_parsed":true,"other_parsed":true,"fields_from_other":["b"],"field_level":{"reply":{"a":{"value":1.00,"evidence":"q"},"b":{"value":3.00,"evidence":"q"}},"check":${merged}},"document_level":{"reply":"x","check":${other}},"other_check":${other}}`;
    const read = readEscalation(raw, own, ["b"], "doc");
    expect(read.rows).toEqual([
      {
        name: "b",
        ownValueText: "2.00",
        ownReason: "quote not found in the document",
        otherValueText: "3.00",
        otherStatus: "accepted",
        otherReason: ok,
      },
    ]);
    expect(read.fieldLevel).toBe("2 of 2");
    expect(read.documentLevel).toBe("2 of 2");
    expect(read.mergedReply).toBe(
      '{"a":{"value":1.00,"evidence":"q"},"b":{"value":3.00,"evidence":"q"}}',
    );
  });
});
