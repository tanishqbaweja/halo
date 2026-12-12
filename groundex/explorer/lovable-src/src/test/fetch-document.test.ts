import { describe, expect, it } from "vitest";

import {
  creditLimitReached,
  creditsOf,
  cutMarkdown,
  fetchedText,
  httpUrl,
  LIMIT_REACHED,
} from "@/lib/fetch-document";

describe("fetch a document from a URL", () => {
  it("accepts only full http or https addresses", () => {
    expect(httpUrl("https://example.com/a.pdf")?.host).toBe("example.com");
    expect(httpUrl(" http://example.com ")?.host).toBe("example.com");
    expect(httpUrl("example.com")).toBeNull();
    expect(httpUrl("ftp://example.com/a")).toBeNull();
    expect(httpUrl("file:///etc/passwd")).toBeNull();
    expect(httpUrl("javascript:alert(1)")).toBeNull();
    expect(httpUrl(undefined)).toBeNull();
  });

  it("cuts the text to the first 30,000 characters and reports the length before cutting", () => {
    const long = cutMarkdown("a".repeat(30_001));
    expect(long.markdown.length).toBe(30_000);
    expect(long.chars).toBe(30_001);
    expect(long.truncated).toBe(true);
    expect(cutMarkdown("a".repeat(30_000))).toEqual({
      markdown: "a".repeat(30_000),
      chars: 30_000,
      truncated: false,
    });
  });

  it("stops fetching once 100 Firecrawl credits are spent in 24 hours", () => {
    expect(creditLimitReached([])).toBe(false);
    expect(creditLimitReached(Array<number>(99).fill(1))).toBe(false);
    expect(creditLimitReached(Array<number>(100).fill(1))).toBe(true);
    expect(creditLimitReached([10, 10, 10, 10, 10, 10, 10, 10, 10, 9])).toBe(false);
    expect(creditLimitReached([10, 10, 10, 10, 10, 10, 10, 10, 10, 10])).toBe(true);
    expect(LIMIT_REACHED).toBe(
      "Today's limit for fetching is reached. Paste the document text instead.",
    );
  });

  it("stores the credits Firecrawl reports, or 1 when it reports none", () => {
    expect(creditsOf(7)).toBe(7);
    expect(creditsOf(undefined)).toBe(1);
    expect(creditsOf("3")).toBe(1);
    expect(creditsOf(0)).toBe(1);
  });

  it("writes the line shown after a fetch", () => {
    expect(fetchedText(1234, "example.com", false)).toBe(
      "Fetched 1,234 characters from example.com with Firecrawl. Check the text and the fields, then extract.",
    );
    expect(fetchedText(81234, "example.com", true)).toBe(
      "Fetched 81,234 characters from example.com with Firecrawl, cut to the first 30,000. Check the text and the fields, then extract.",
    );
  });
});
