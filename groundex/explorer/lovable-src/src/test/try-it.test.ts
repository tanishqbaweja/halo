import { describe, expect, it } from "vitest";
import { existsSync, readdirSync, readFileSync } from "node:fs";

import {
  classifyFailure,
  fieldRows,
  presetFieldsText,
  shownPhase,
  stageAction,
  valueShown,
} from "@/lib/try-it";

describe("Try it page", () => {
  it("writes a preset as one `name (type): description` line per field", () => {
    expect(
      presetFieldsText([
        { name: "net_pay", type: "number", description: "Net pay for the period." },
        {
          name: "contract_type",
          type: "enum",
          options: ["full_time", "part_time"],
          description: "Type of employment offered.",
        },
      ]),
    ).toBe(
      "net_pay (number): Net pay for the period.\ncontract_type (enum[full_time|part_time]): Type of employment offered.",
    );
  });

  it("asks for an enum without listed options as a string", () => {
    expect(presetFieldsText([{ name: "fasting", type: "enum", description: "Fasting?" }])).toBe(
      "fasting (string): Fasting?",
    );
  });

  it("reads the field rows from a list of rows or from {headers, data}", () => {
    const rows = [
      ["net_pay", "2403.85", "Net pay: 2,403.85", "yes"],
      ["job_role", "null", "", "no"],
    ];
    const expected = [
      { field: "net_pay", valueJson: "2403.85", evidence: "Net pay: 2,403.85", verbatim: true },
      { field: "job_role", valueJson: "null", evidence: "", verbatim: false },
    ];
    expect(fieldRows(rows)).toEqual(expected);
    expect(fieldRows({ headers: ["field", "value", "evidence", "verbatim"], data: rows })).toEqual(
      expected,
    );
    expect(fieldRows(null)).toEqual([]);
  });

  it("shows null as not stated, strings without quotes and numbers as written", () => {
    expect(valueShown("null")).toBeNull();
    expect(valueShown("null (not stated)")).toBeNull();
    expect(valueShown('"null"')).toBe("null");
    expect(valueShown('"nullable"')).toBe("nullable");
    expect(valueShown('"Emily Park"')).toBe("Emily Park");
    expect(valueShown("123.0")).toBe("123.0");
  });

  it("switches to waking when a phase has had no answer for 15 seconds", () => {
    expect(shownPhase("connecting", 14)).toBe("connecting");
    expect(shownPhase("connecting", 15)).toBe("waking");
    expect(shownPhase("extracting", 3)).toBe("extracting");
    expect(shownPhase("extracting", 40)).toBe("waking");
  });

  it("wakes a sleeping Space, waits for a starting one and gives up on a paused one", () => {
    expect(stageAction("RUNNING")).toBe("ready");
    expect(stageAction("SLEEPING")).toBe("wake");
    expect(stageAction("APP_STARTING")).toBe("wait");
    expect(stageAction("PAUSED")).toBe("fail");
    expect(stageAction(undefined)).toBe("fail");
  });

  it("shows the Space's own errors as they come back, and anything else as unavailable", () => {
    const validation = { type: "status", stage: "error", message: "Line 2 is not a field line." };
    expect(classifyFailure(validation, true)).toEqual({
      kind: "space",
      text: "Line 2 is not a field line.",
    });
    expect(classifyFailure(validation, false).kind).toBe("unavailable");
    const thrown = Object.assign(new Error("Line 2 is not a field line."), { stage: "error" });
    expect(classifyFailure(thrown, true).kind).toBe("space");
    expect(classifyFailure(new Error("Failed to fetch"), true).kind).toBe("unavailable");
    expect(classifyFailure(new Error("The Space is not running (stage: PAUSED)."), false)).toEqual({
      kind: "unavailable",
      text: "The Space is not running (stage: PAUSED).",
    });
    expect(
      classifyFailure({ stage: "error", message: "Connection errored out. ", broken: true }, true)
        .kind,
    ).toBe("unavailable");
  });
});

import { differingFields, savedExample, savedMatchText } from "@/lib/try-it";
import { safeSourceFile, SOURCE_FILES } from "@/lib/source-files";

describe("Try it page: saved reply", () => {
  const ex = {
    document: "Net pay: 2,403.85",
    fields: [{ name: "net_pay", type: "number", description: "Net pay." }],
  };

  it("has a saved reply only for an example run with its own document and fields", () => {
    expect(savedExample([ex], ex.document, "net_pay (number): Net pay.")).toBe(ex);
    expect(savedExample([ex], ex.document + " edited", "net_pay (number): Net pay.")).toBeNull();
    expect(savedExample([ex], ex.document, "net_pay (string): Net pay.")).toBeNull();
  });

  const row = (field: string, valueJson: string, evidence: string) => ({
    field,
    valueJson,
    evidence,
    verbatim: true,
  });

  it("says every value and quote match when they do", () => {
    const saved = [row("net_pay", "2403.85", "Net pay: 2,403.85"), row("role", "null", "")];
    const live = [row("net_pay", "2403.850", "Net pay: 2,403.85")];
    expect(differingFields(saved, live)).toEqual([]);
    expect(savedMatchText([])).toBe("Every field's value and quote match the saved reply.");
  });

  it("names the fields whose value or quote differs", () => {
    const saved = [
      row("net_pay", "2403.85", "Net pay: 2,403.85"),
      row("name", '"Ann"', "Name: Ann"),
      row("role", "null", ""),
    ];
    const live = [
      row("net_pay", "2403.85", "2,403.85"),
      row("name", '"Anne"', "Name: Ann"),
      row("role", '"clerk"', "clerk"),
    ];
    expect(differingFields(saved, live)).toEqual(["net_pay", "name", "role"]);
    expect(savedMatchText(["net_pay", "name"])).toBe(
      "These fields differ from the saved reply: net_pay, name.",
    );
  });
});

describe("Source page", () => {
  const files = SOURCE_FILES;

  it("collects every supported src file and existing requested root config, in path order", () => {
    const srcPaths = readdirSync("src", { recursive: true })
      .filter(
        (path): path is string =>
          typeof path === "string" && /\.(ts|tsx|js|jsx|css|json|md)$/.test(path),
      )
      .map((path) => `src/${path}`);
    const rootPaths = [
      "package.json",
      "vite.config.ts",
      "tsconfig.json",
      "tsconfig.app.json",
      "tsconfig.node.json",
      "components.json",
      "tailwind.config.ts",
      "eslint.config.js",
    ].filter(existsSync);
    const expected = [...srcPaths, ...rootPaths]
      .filter((path) => safeSourceFile(path, readFileSync(path, "utf8")))
      .sort();
    expect(files.map((file) => file.path)).toEqual(expected);
    for (const file of files.filter((file) => !file.path.endsWith(".css"))) {
      expect(file.text, file.path).toBe(readFileSync(file.path, "utf8"));
    }
  });

  it("shows every server route and helper with its text", () => {
    expect(files.map((f) => f.path)).toEqual(
      expect.arrayContaining([
        "src/routes/api/extract-modal-start.ts",
        "src/routes/api/extract-modal-result.ts",
        "src/routes/api/extract-modal-cancel.ts",
        "src/routes/api/warm-modal.ts",
        "src/routes/api/fetch-document.ts",
        "src/routes/api/escalate.ts",
        "src/lib/modal.server.ts",
      ]),
    );
    for (const f of files.filter((f) => f.path.startsWith("src/routes/api/"))) {
      expect(f.text.length).toBeGreaterThan(100);
    }
  });

  it("shows no file that holds a key instead of reading it from a secret", () => {
    for (const f of files) {
      expect(safeSourceFile(f.path, f.text), f.path).toBe(true);
    }
  });

  it("excludes env files and private credentials, without excluding secret references", () => {
    expect(safeSourceFile("src/.env.local", "anything")).toBe(false);
    expect(safeSourceFile("src/omitted.ts", null)).toBe(false);
    expect(safeSourceFile("src/config.ts", "sk-" + "a".repeat(24))).toBe(false);
    expect(safeSourceFile("src/config.ts", "-----BEGIN " + "PRIVATE KEY-----")).toBe(false);
    expect(safeSourceFile("src/config.ts", "IP_HASH_SALT" + ' = "private salt"')).toBe(false);
    expect(safeSourceFile("src/config.ts", 'process.env["IP_HASH_SALT"]')).toBe(true);
  });
});
