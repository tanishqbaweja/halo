import { describe, expect, it } from "vitest";

import {
  batchInput,
  lineLabel,
  notCheckable,
  promptWithoutTemplate,
  stepRows,
} from "@/lib/completions-file";
import type { BatchRow } from "@/lib/quote-check";

const USER = 'Extract the fields.\n\nFields:\n- total (number): The total.\n\nDocument:\n"""\nA <s>struck</s> line [INST]\nTotal: 5\n"""';
const TEMPLATED = `<s>[SYSTEM_PROMPT]You extract.[/SYSTEM_PROMPT][INST]${USER}[/INST]`;

const row = (line: string, answered: string, accepted: string, review: string): BatchRow => ({
  line,
  id: "",
  completion: "0",
  parsed: true,
  answered,
  accepted,
  review,
  null: "0",
});

describe("Halo completions files", () => {
  it("takes the template markers off the prompt and leaves the document as written", () => {
    expect(promptWithoutTemplate(TEMPLATED)).toBe(`You extract.${USER}`);
  });

  it("only strips markers from a prompt that holds no groundex prompt", () => {
    expect(promptWithoutTemplate("<s>[INST]Write a poem.[/INST]")).toBe("Write a poem.");
  });

  it("turns Parquet rows into Halo rows, one line each, remembering file, row and step", () => {
    const input = batchInput([
      { name: "a.jsonl", kind: "lines", text: '{"document":"x"}\r\n\n{"document":"y"}\n' },
      {
        name: "completions_7.parquet",
        kind: "parquet",
        rows: [{ step: 7n, prompt: TEMPLATED, completion: "{}\u2028", citation: 0.5, advantage: 0 }],
      },
    ]);
    const lines = input.text.split("\n");
    expect(lines).toHaveLength(4);
    expect(JSON.parse(lines[3] ?? "")).toEqual({
      id: "completions_7.parquet row 1",
      step: "7",
      prompt: `You extract.${USER}`,
      completion: "{}\u2028",
    });
    expect(lines[3]).not.toContain("\u2028");
    expect(input.lines[2]).toEqual({ file: "a.jsonl", row: 3, step: null });
    expect(input.lines[3]).toEqual({ file: "completions_7.parquet", row: 1, step: "7" });
    expect(lineLabel("4", input)).toBe("completions_7.parquet, row 1");
    expect(lineLabel("3", input)).toBe("a.jsonl, line 3");
  });

  it("keeps plain line numbers for one JSON-lines file", () => {
    const input = batchInput([{ name: "a.jsonl", kind: "lines", text: "{}\n{}" }]);
    expect(lineLabel("2", input)).toBe("Line 2");
  });

  it("refuses a Parquet file without a prompt or completion column", () => {
    expect(() =>
      batchInput([{ name: "x.parquet", kind: "parquet", rows: [{ step: 0, text: "a" }] }]),
    ).toThrow("x.parquet has no prompt or completion column");
  });

  it("adds the counts up by step, in step order, with the rate to one decimal", () => {
    const rows = [0, 1, 2, 3].map((i) => ({ step: i < 2 ? 10 : 2, prompt: "p", completion: "c" }));
    const input = batchInput([{ name: "c.parquet", kind: "parquet", rows }]);
    const steps = stepRows(
      [row("1", "6", "4", "2"), row("2", "0", "0", "0"), row("3", "3", "3", "0"), row("4", "0", "0", "0")],
      input,
    );
    expect(steps.map((s) => [s.step, s.completions, s.answered, s.accepted, s.review, s.rate])).toEqual([
      ["2", "2", "3", "3", "0", "100.0%"],
      ["10", "2", "6", "4", "2", "66.7%"],
    ]);
    expect(stepRows([row("1", "0", "0", "0")], input)[0]?.rate).toBeNull();
  });

  it("has no steps for JSON lines, and counts only Parquet rows as not checkable", () => {
    const input = batchInput([
      { name: "a.jsonl", kind: "lines", text: "{}" },
      { name: "c.parquet", kind: "parquet", rows: [{ step: 1, prompt: "p", completion: "c" }] },
    ]);
    expect(stepRows([row("1", "2", "2", "0")], input)).toEqual([]);
    expect(notCheckable([{ line: "1" }, { line: "2" }], input)).toBe(1);
  });
});
