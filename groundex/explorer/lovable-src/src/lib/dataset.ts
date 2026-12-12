// Rules of the Data page: which characters of a document are highlighted, and what a
// source link is called.

import { tokenOccurrences } from "./highlight";

export interface TextPart {
  text: string;
  marked: boolean;
}

/** Splits a text into runs, marking every whole-token occurrence of every one of the values. */
export function markOccurrences(text: string, values: readonly string[]): TextPart[] {
  const covered = new Uint8Array(text.length);
  for (const value of values) {
    for (const at of tokenOccurrences(text, value)) covered.fill(1, at, at + value.length);
  }
  const parts: TextPart[] = [];
  let start = 0;
  for (let i = 1; i <= text.length; i++) {
    if (i === text.length || covered[i] !== covered[start]) {
      parts.push({ text: text.slice(start, i), marked: covered[start] === 1 });
      start = i;
    }
  }
  return parts;
}

/** The host name of a URL, or the text itself when it is not a URL. */
export function hostName(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}
