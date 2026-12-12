import { describe, expect, it } from "vitest";

import { hostName, markOccurrences } from "@/lib/dataset";
import { prettyJsonLines } from "@/lib/json-pretty";
import { filterAndSortRuns, markdownLinkParts, topResource } from "@/lib/platforms";

describe("Data page", () => {
  it("highlights every whole-token occurrence of every stated value", () => {
    const parts = markOccurrences("Pay 12 on the 12th, then 12. To Emily Ramos", [
      "12",
      "Emily Ramos",
    ]);
    expect(parts.filter((p) => p.marked).map((p) => p.text)).toEqual(["12", "12", "Emily Ramos"]);
    expect(parts.map((p) => p.text).join("")).toBe("Pay 12 on the 12th, then 12. To Emily Ramos");
  });

  it("does not highlight a stated value inside a longer word or number", () => {
    const marked = (text: string, value: string) =>
      markOccurrences(text, [value])
        .filter((p) => p.marked)
        .map((p) => p.text);
    expect(marked("HEMOGLOBIN_RESULT: N", "N")).toEqual(["N"]);
    expect(marked("range 12.0-16.0, ALT: 16 U/L", "16")).toEqual(["16"]);
    expect(marked("C$1,070.00 and 21,070.00", "1,070.00")).toEqual(["1,070.00"]);
    expect(marked("141 mmol/L (135-145), x141", "141")).toEqual(["141"]);
  });

  it("merges overlapping stated values into one highlight and ignores empty ones", () => {
    const parts = markOccurrences("Emily Ramos Park", ["Emily Ramos", "Ramos Park", ""]);
    expect(parts).toEqual([{ text: "Emily Ramos Park", marked: true }]);
  });

  it("names a source by its host only", () => {
    expect(hostName("https://files.consumerfinance.gov/f/documents/sample.pdf")).toBe(
      "files.consumerfinance.gov",
    );
  });

  it("pretty-prints a target keeping numbers as written", () => {
    const lines = prettyJsonLines('{"a": {"value": 123.0, "evidence": null}, "b": []}');
    expect(lines?.map((l) => "  ".repeat(l.indent) + l.tokens.map((t) => t.text).join(""))).toEqual(
      ["{", '  "a": {', '    "value": 123.0,', '    "evidence": null', "  },", '  "b": []', "}"],
    );
    expect(lines?.[1]?.tokens[0]?.kind).toBe("key");
    expect(lines?.[2]?.tokens[2]?.kind).toBe("number");
  });

  it("falls back when a target is not JSON", () => {
    expect(prettyJsonLines('{"a": ')).toBeNull();
  });
});

describe("How it was made page", () => {
  it("turns markdown links in a cell into links", () => {
    expect(markdownLinkParts("See [the report](https://example.org/r) here")).toEqual([
      { text: "See " },
      { text: "the report", href: "https://example.org/r" },
      { text: " here" },
    ]);
    expect(markdownLinkParts("438 credits")).toEqual([{ text: "438 credits" }]);
  });

  it("names the resource a run spent the most on", () => {
    expect(topResource({ CPU: 0.04, H100: 0.67, Memory: 0.01 })).toBe("H100");
    expect(topResource({})).toBeUndefined();
  });

  it("searches runs by folder, app or day and sorts them", () => {
    const runs = [
      { folder: "20261204-eval-base", apps: ["groundex-eval"], days: ["2026-12-04"], cost: 0.72 },
      { folder: "20261205-sft-v3", apps: ["groundex-sft"], days: ["2026-12-05"], cost: 3.85 },
      { folder: "20261206-eval-v3", apps: ["groundex-eval"], days: ["2026-12-06"], cost: 1.1 },
    ];
    expect(filterAndSortRuns(runs, "EVAL", "cost", "desc").map((r) => r.folder)).toEqual([
      "20261206-eval-v3",
      "20261204-eval-base",
    ]);
    expect(filterAndSortRuns(runs, "2026-12-05", "folder", "asc")).toHaveLength(1);
    expect(filterAndSortRuns(runs, "", "folder", "desc")[0]?.folder).toBe("20261206-eval-v3");
  });
});

describe("API model comparisons", () => {
  it("shows unanswered-unstated shares with two decimals", async () => {
    const { percentTwoDecimalsText } = await import("@/lib/format");
    expect(percentTwoDecimalsText("0.0154")).toBe("1.54%");
    expect(percentTwoDecimalsText("0.027")).toBe("2.70%");
    expect(percentTwoDecimalsText(null)).toBe("not run");
  });

  it("shows small costs with four significant digits", async () => {
    const { significantUsdText } = await import("@/lib/format");
    expect(significantUsdText(0.0003192)).toBe("$0.0003192");
    expect(significantUsdText(0.0066062)).toBe("$0.006606");
    expect(significantUsdText(0.000318)).toBe("$0.0003180");
    expect(significantUsdText(null)).toBe("not run");
  });

  it("places readable dollar ticks across the log-scale domain", async () => {
    const { logCostTicks } = await import("@/lib/api-references");
    expect(logCostTicks([0.000154115, 0.01056992])).toEqual([
      0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01,
    ]);
  });

  it("puts groundex first without reordering the other models", async () => {
    const { groundexFirst } = await import("@/lib/api-references");
    const rows = [
      { model: "A", is_groundex: false },
      { model: "B", is_groundex: false },
      { model: "groundex", is_groundex: true },
      { model: "C", is_groundex: false },
    ];
    expect(groundexFirst(rows).map((row) => row.model)).toEqual(["groundex", "A", "B", "C"]);
  });
});

describe("page head", () => {
  it("titles a page '<Page> · groundex' and shares one card everywhere", async () => {
    const { pageHead, SHARE_TITLE, WHAT_GROUNDEX_IS } = await import("@/lib/head");
    const { meta, links } = pageHead("Data", "/data", "About the data.");
    expect(meta).toContainEqual({ title: "Data · groundex" });
    expect(meta).toContainEqual({ name: "description", content: "About the data." });
    expect(meta).toContainEqual({ property: "og:title", content: SHARE_TITLE });
    expect(meta).toContainEqual({ name: "twitter:description", content: WHAT_GROUNDEX_IS });
    expect(links[0]?.href).toBe("https://groundex-results-atlas.lovable.app/data");
  });
});
