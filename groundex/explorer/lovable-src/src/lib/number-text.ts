// JSON.parse turns 1.0 into 1 and 0.920 into 0.92. The site prints numbers as the
// repository files write them, so each file is also parsed into a "text" tree where
// every number is kept as its original characters.

export type AsText<T> = T extends number
  ? string
  : T extends readonly (infer U)[]
    ? AsText<U>[]
    : T extends object
      ? { [K in keyof T]: AsText<T[K]> }
      : T;

const TOKEN = /"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g;

/** Parses JSON, keeping each number as the string it was written as. */
export function parseKeepingNumberText(json: string): unknown {
  return JSON.parse(json.replace(TOKEN, (m) => (m.startsWith('"') ? m : `"${m}"`)));
}
