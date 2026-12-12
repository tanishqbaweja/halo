// Rules of the "How it was made" page: links inside table cells, a run's top resource,
// and the search and order of the Modal runs table.

export interface LinkPart {
  text: string;
  href?: string;
}

const MARKDOWN_LINK = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g;

/** Splits a cell into plain text and its markdown links, [label](https://…). */
export function markdownLinkParts(text: string): LinkPart[] {
  const parts: LinkPart[] = [];
  let last = 0;
  for (const m of text.matchAll(MARKDOWN_LINK)) {
    const at = m.index;
    if (at > last) parts.push({ text: text.slice(last, at) });
    parts.push({ text: m[1] ?? "", href: m[2] ?? "" });
    last = at + m[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last) });
  return parts;
}

/** The resource a run spent the most on. */
export function topResource(resources: Record<string, number>): string | undefined {
  let top: string | undefined;
  let most = -Infinity;
  for (const [name, usd] of Object.entries(resources)) {
    if (usd > most) {
      most = usd;
      top = name;
    }
  }
  return top;
}

export type RunSort = "folder" | "days" | "cost";
export type SortDir = "asc" | "desc";
export interface RunLike {
  folder: string;
  apps: readonly string[];
  days: readonly string[];
  cost: number;
}

/** Keeps the runs whose folder, apps or days contain the query, in the asked order. */
export function filterAndSortRuns<T extends RunLike>(
  runs: readonly T[],
  query: string,
  sort: RunSort,
  dir: SortDir,
): T[] {
  const q = query.trim().toLowerCase();
  const kept = q
    ? runs.filter((r) => [r.folder, ...r.apps, ...r.days].some((s) => s.toLowerCase().includes(q)))
    : [...runs];
  const sign = dir === "desc" ? -1 : 1;
  return kept.sort((a, b) => {
    const order =
      sort === "cost"
        ? a.cost - b.cost
        : sort === "days"
          ? (a.days[0] ?? "").localeCompare(b.days[0] ?? "")
          : a.folder.localeCompare(b.folder);
    return order !== 0 ? sign * order : a.folder.localeCompare(b.folder);
  });
}
