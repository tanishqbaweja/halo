import { describe, expect, it } from "vitest";

import type { ExampleField, ModelResult } from "@/lib/explorer";
import { buildLines, findQuoteSpans } from "@/lib/highlight";
import { parseKeepingNumberText } from "@/lib/number-text";
import { countFullyRight, isFullyRight } from "@/lib/outcomes";
import { meanText } from "@/lib/stats";

describe("fully right", () => {
  it("means correct or correct_null, and nothing else", () => {
    expect(isFullyRight("correct")).toBe(true);
    expect(isFullyRight("correct_null")).toBe(true);
    for (const o of ["bad_evidence", "wrong_value", "missed", "hallucinated", undefined])
      expect(isFullyRight(o)).toBe(false);
  });

  it("counts k of N fields", () => {
    const fields = ["a", "b", "c", "d"].map((name): ExampleField => ({
      name,
      type: "string",
      description: "",
      gold: null,
    }));
    const result = (outcome: string) => ({
      value: null,
      quote: null,
      quote_span: null,
      outcome,
      outcome_text: "",
    });
    const model: ModelResult = {
      document_exact: false,
      fields: { a: result("correct"), b: result("correct_null"), c: result("bad_evidence") },
    };
    expect(countFullyRight(model, fields)).toBe(2);
  });
});

describe("stat tile mean", () => {
  it("is the mean of the rows with 3 decimals", () => {
    expect(meanText([0.5, 0.6, 0.7], 3)).toBe("0.600");
    expect(meanText([0.1, 0.2, 0.2], 3)).toBe("0.167");
  });
  it("is not shown when a row is missing", () => {
    expect(meanText([0.5, undefined, 0.7], 3)).toBeNull();
  });
});

describe("numbers are printed as the files write them", () => {
  it("keeps trailing zeros", () => {
    expect(parseKeepingNumberText('{"a":[1.0,0.920],"s":"seed 4, 1.0"}')).toEqual({
      a: ["1.0", "0.920"],
      s: "seed 4, 1.0",
    });
  });
});

describe("document highlights", () => {
  const doc = "alpha beta\ngamma delta";

  it("keeps every character and numbers the lines", () => {
    const lines = buildLines(doc, [{ start: 6, end: 16, field: "x" }]);
    expect(lines.map((l) => l.number)).toEqual([1, 2]);
    expect(lines.map((l) => l.segments.map((s) => s.text).join("")).join("\n")).toBe(doc);
  });

  it("carries a quote across a line break and merges overlapping quotes", () => {
    const lines = buildLines(doc, [
      { start: 6, end: 16, field: "x" },
      { start: 0, end: 10, field: "y" },
    ]);
    expect(lines[0]?.segments.map((s) => [s.text, s.fields])).toEqual([
      ["alpha ", ["y"]],
      ["beta", ["x", "y"]],
    ]);
    expect(lines[1]?.segments.map((s) => [s.text, s.fields])).toEqual([
      ["gamma", ["x"]],
      [" delta", []],
    ]);
  });

  it("finds gold quotes by exact search only", () => {
    expect(
      findQuoteSpans(doc, [
        { field: "a", quote: "beta\ngamma" },
        { field: "b", quote: "beta gamma" },
      ]),
    ).toEqual([{ start: 6, end: 16, field: "a" }]);
  });

  it("finds a quote only where it stands as a whole token", () => {
    expect(findQuoteSpans("Total 116.0 due 16 May", [{ field: "day", quote: "16" }])).toEqual([
      { start: 16, end: 18, field: "day" },
    ]);
    expect(findQuoteSpans("HEMOGLOBIN", [{ field: "f", quote: "N" }])).toEqual([]);
  });
});

describe("training stat tiles", () => {
  it("shows the training time in minutes with one decimal", async () => {
    const { minutesText } = await import("@/lib/format");
    expect(minutesText(2999)).toBe("50.0");
    expect(minutesText(90)).toBe("1.5");
  });
  it("shows token counts with thousands separators and costs as US dollars", async () => {
    const { thousandsText, usdText } = await import("@/lib/format");
    expect(thousandsText(6856110)).toBe("6,856,110");
    expect(usdText(4.5)).toBe("$4.50");
    expect(usdText(1234.56)).toBe("$1,234.56");
  });
});

describe("generated documents grouping", () => {
  it("puts seeds 1-3 first, then the untouched seeds, then the rest", async () => {
    const { groupGeneratedRows } = await import("@/lib/results");
    const names = [
      "Seed 4 with reworded field names",
      "Eval seed 4 (never used for a decision)",
      "Eval seed 1",
      "Eval seed 2",
      "Eval seed 5 (never used for a decision)",
      "Eval seed 3",
    ];
    const groups = groupGeneratedRows(names.map((name) => ({ name })));
    expect(groups.map((g) => [g.untouched, g.rows.map((r) => r.name)])).toEqual([
      [false, ["Eval seed 1", "Eval seed 2", "Eval seed 3"]],
      [
        true,
        ["Eval seed 4 (never used for a decision)", "Eval seed 5 (never used for a decision)"],
      ],
      [false, ["Seed 4 with reworded field names"]],
    ]);
  });
});

describe("open-model panel", () => {
  it("shows unanimous agreement as a percentage with one decimal", async () => {
    const { percentOneDecimalText } = await import("@/lib/format");
    expect(percentOneDecimalText("0.9119")).toBe("91.2%");
    expect(percentOneDecimalText("1.0")).toBe("100.0%");
  });

  it("treats only rows starting with Judge as supporting detail", async () => {
    const { isSupportingJudgeRow } = await import("@/lib/results");
    expect(isSupportingJudgeRow("Judge DeepSeek-V4-Pro")).toBe(true);
    expect(isSupportingJudgeRow("Judge GLM-5.4")).toBe(true);
    expect(isSupportingJudgeRow("27 new documents: judges' majority")).toBe(false);
    expect(isSupportingJudgeRow("14 earlier documents, rejudged: judges' majority")).toBe(false);
    expect(isSupportingJudgeRow("A Judge")).toBe(false);
  });
});

describe("White Circle study", () => {
  it("shows a rate in percent by moving the decimal point, without rounding", async () => {
    const { percentText } = await import("@/lib/format");
    expect(percentText("0.124")).toBe("12.4");
    expect(percentText("0.01")).toBe("1");
    expect(percentText("0.5714")).toBe("57.14");
    expect(percentText("1.0")).toBe("100");
    expect(percentText("0.78")).toBe("78");
    expect(percentText("0.002")).toBe("0.2");
    expect(percentText("0")).toBe("0");
  });

  it("draws the start checkpoint as the first point of both arms", async () => {
    const { armSeries } = await import("@/lib/study");
    const cp = (arm: string, step: number, fills: number) => ({
      model: `${arm}-${step}`,
      arm,
      step,
      code: { replies_filling_absent: fills },
      white_circle: { flag_rate: {} },
    });
    const data = [cp("start", 0, 7), cp("a", 34, 8), cp("b3", 34, 2)];
    const text = data.map((c) => ({
      ...c,
      step: String(c.step),
      code: { replies_filling_absent: String(c.code.replies_filling_absent) },
    }));
    const points = armSeries(data as never, text as never, {
      key: "fills",
      label: "fills",
      percent: false,
      pick: (c) => c.code.replies_filling_absent,
    });
    expect(points).toEqual([
      { step: 0, stepText: "0", a: 7, aText: "7", b3: 7, b3Text: "7" },
      { step: 34, stepText: "34", a: 8, aText: "8", b3: 2, b3Text: "2" },
    ]);
  });
});
