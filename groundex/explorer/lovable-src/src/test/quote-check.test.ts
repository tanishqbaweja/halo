import { describe, expect, it } from "vitest";

import { exampleReplyText, readCheckResult, utf16Span, verdictText } from "@/lib/quote-check";

const result = (value: number | string | null, quote: string | null) => ({
  value,
  quote,
  quote_span: null,
  outcome: "",
  outcome_text: "",
});

const asText = (value: string | null, quote: string | null) => ({
  value,
  quote,
  quote_span: null,
  outcome: "",
  outcome_text: "",
});

describe("example reply for the quote check", () => {
  it("writes null for a null value, otherwise the value and its quote as evidence", () => {
    const text = exampleReplyText(
      [{ name: "net_pay" }, { name: "tax_code" }, { name: "name" }],
      {
        net_pay: result(587.2, "Net 587.20"),
        tax_code: result(null, null),
        name: result("J", "J"),
      },
      {
        net_pay: asText("587.20", "Net 587.20"),
        tax_code: asText(null, null),
        name: asText("J", "J"),
      },
    );
    expect(text).toBe(
      '{\n  "net_pay": {\n    "value": 587.20,\n    "evidence": "Net 587.20"\n  },\n  "tax_code": null,\n  "name": {\n    "value": "J",\n    "evidence": "J"\n  }\n}',
    );
    expect(JSON.parse(text)).toEqual({
      net_pay: { value: 587.2, evidence: "Net 587.20" },
      tax_code: null,
      name: { value: "J", evidence: "J" },
    });
  });
});

describe("verdict wording", () => {
  it("uses the checker's reason for an accepted field", () => {
    expect(
      verdictText({ status: "accepted", reason: "verbatim quote that carries the value" }),
    ).toBe("Accepted: verbatim quote that carries the value");
  });

  it("uses the checker's reason for a review field", () => {
    expect(verdictText({ status: "review", reason: "quote longer than 200 characters" })).toBe(
      "Review: quote longer than 200 characters",
    );
    expect(verdictText({ status: "review", reason: "quote not found in the document" })).toBe(
      "Review: quote not found in the document",
    );
  });

  it("reports a null field as not answered", () => {
    expect(verdictText({ status: "null", reason: "not answered" })).toBe("Not answered");
  });
});

describe("reading the checker's result", () => {
  it("shows a field-line error and an unreadable reply as such", () => {
    expect(readCheckResult('{"error": "unknown type \'x\'"}', "")).toEqual({
      kind: "error",
      message: "unknown type 'x'",
    });
    expect(readCheckResult('{"parsed": false, "fields": []}', "")).toEqual({ kind: "unparsed" });
  });

  it("keeps values, reasons, review spans and counts from the checker", () => {
    const raw =
      '{"parsed": true, "fields": [{"name": "tax", "type": "number", "value": 44.0, "evidence": "Tax 44", "status": "review", "reason": "quote longer than 200 characters", "quote_found": true, "value_in_quote": true, "span": [0, 6]}, {"name": "pay", "type": "number", "value": 5, "evidence": "pay 5", "status": "accepted", "reason": "verbatim quote that carries the value", "quote_found": true, "value_in_quote": true, "span": [7, 12]}], "extra_keys": ["x"], "summary": {"answered": 2, "accepted": 1, "review": 1, "null": 0}}';
    const out = readCheckResult(raw, "Tax 44 pay 5");
    if (out.kind !== "checked") throw new Error("expected a checked result");
    expect(out.fields[0]).toMatchObject({
      valueText: "44.0",
      status: "review",
      reason: "quote longer than 200 characters",
      span: [0, 6],
    });
    expect(out.fields[1]).toMatchObject({
      valueText: "5",
      status: "accepted",
      reason: "verbatim quote that carries the value",
      span: [7, 12],
    });
    expect(out.extraKeys).toEqual(["x"]);
    expect(out.summary).toEqual({ answered: "2", accepted: "1", review: "1", null: "0" });
  });

  it("turns Python character offsets into JavaScript ones after an emoji", () => {
    const doc = "😀 total 12";
    expect(utf16Span(doc, [2, 10])).toEqual([3, 11]);
    expect(doc.slice(3, 11)).toBe("total 12");
    expect(utf16Span("total 12", [0, 5])).toEqual([0, 5]);
  });
});

describe("whole-file check", () => {
  it("reads the counts as written and shows the acceptance rate with one decimal", async () => {
    const { readBatchResult } = await import("@/lib/quote-check");
    const out = readBatchResult(
      JSON.stringify({
        summary: {
          replies: 2,
          parsed: 2,
          answered: 8,
          accepted: 7,
          review: 1,
          null: 3,
          acceptance_rate: 0.875,
        },
        review_reasons: { "quote not found in the document": 1 },
        rows: [
          {
            line: 1,
            id: "a",
            completion: 0,
            parsed: true,
            answered: 4,
            accepted: 4,
            review: 0,
            null: 1,
          },
        ],
        skipped: [{ line: 3, reason: "no document" }],
      }),
    );
    expect(out.summary).toEqual({ replies: "2", answered: "8", accepted: "7", review: "1" });
    expect(out.acceptanceRate).toBe("87.5%");
    expect(out.reviewReasons).toEqual([{ reason: "quote not found in the document", count: "1" }]);
    expect(out.rows[0]).toMatchObject({ line: "1", id: "a", parsed: true, accepted: "4" });
    expect(out.skipped).toEqual([{ line: "3", reason: "no document" }]);
  });

  it("has no acceptance rate when nothing was answered", async () => {
    const { readBatchResult } = await import("@/lib/quote-check");
    const out = readBatchResult(
      '{"summary":{"acceptance_rate":null},"review_reasons":{},"rows":[],"skipped":[]}',
    );
    expect(out.acceptanceRate).toBeNull();
  });

  it("lists the first 200 rows and says so when there are more", async () => {
    const { shownBatchRows } = await import("@/lib/quote-check");
    const row = {
      line: "1",
      id: "",
      completion: "0",
      parsed: true,
      answered: "0",
      accepted: "0",
      review: "0",
      null: "0",
    };
    expect(shownBatchRows(Array(200).fill(row)).note).toBeNull();
    const many = shownBatchRows(Array(201).fill(row));
    expect(many.rows).toHaveLength(200);
    expect(many.note).toBe("showing 200 of 201");
  });
});

describe("a document shown without HTML tags", () => {
  it("removes the tags and keeps a quote on the same words", async () => {
    const { withoutTags } = await import("@/lib/highlight");
    const original = "<u><strong>LEAVE STATEMENT</strong></u>\n\nNet Pay <b>587.20</b> USD";
    const shown = withoutTags(original);
    expect(shown.text).toBe("LEAVE STATEMENT\n\nNet Pay 587.20 USD");
    for (const quote of ["LEAVE STATEMENT", "587.20", "USD", "Net Pay <b>587.20</b>"]) {
      const start = original.indexOf(quote);
      const [a, b] = [shown.at(start), shown.at(start + quote.length)];
      expect(shown.text.slice(a, b)).toBe(quote.replace(/<[^>]+>/g, ""));
    }
  });
});
