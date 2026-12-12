import { Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";

import type { DataFile, Loaded } from "@/lib/explorer";
import { meanText } from "@/lib/stats";
import { cn } from "@/lib/utils";

interface Tile {
  title: string;
  base: string | null;
  groundex: string | null;
  /** The name of the row the numbers come from, when the tile shows a single row. */
  metric?: string;
  caption: string;
}

const SEEDS_1_TO_3 = ["Eval seed 1", "Eval seed 2", "Eval seed 3"];
const UNTOUCHED = "never used for a decision";

function buildTiles({ data, text }: Loaded<DataFile>): Tile[] {
  const generated = data.generated_documents.rows;
  const firstThree = SEEDS_1_TO_3.map((name) => generated.find((r) => r.name === name));

  const untouched = text.generated_documents.rows.filter((r) => r.name.includes(UNTOUCHED));
  const join = (values: string[]) => (values.length > 0 ? values.join(" / ") : null);

  const strictF1 = text.real_documents.rows.find((r) => r.name === "Strict field F1");
  const sroie = text.sroie.rows.find((r) => r.name === "Value F1, 712 images");

  return [
    {
      title: "Generated documents, seeds 1-3",
      base: meanText(
        firstThree.map((r) => r?.base),
        3,
      ),
      groundex: meanText(
        firstThree.map((r) => r?.groundex),
        3,
      ),
      caption: "document exact: every field right with a verbatim quote",
    },
    {
      title: "Untouched seeds 4-6",
      base: join(untouched.map((r) => r.base)),
      groundex: join(untouched.map((r) => r.groundex)),
      caption: "seeds never used for any decision",
    },
    {
      title: "22 real public documents",
      base: strictF1?.base ?? null,
      groundex: strictF1?.groundex ?? null,
      ...(strictF1 ? { metric: strictF1.name } : {}),
      caption: text.real_documents.metric,
    },
    {
      title: "SROIE scanned receipts",
      base: sroie?.base ?? null,
      groundex: sroie?.groundex ?? null,
      ...(sroie ? { metric: sroie.name } : {}),
      caption: "labels by the competition organisers",
    },
  ];
}

export function StatTiles({ loaded }: { loaded: Loaded<DataFile> }) {
  return (
    <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {buildTiles(loaded).map((tile) => {
        const long = (tile.base?.length ?? 0) > 8;
        return (
          <li key={tile.title} className="flex">
            <Link
              to="/results"
              className="group flex w-full flex-col rounded-lg border border-border bg-card p-5 transition-colors hover:border-primary"
            >
              <h3 className="text-sm font-medium text-foreground">{tile.title}</h3>
              {tile.base !== null && tile.groundex !== null ? (
                <p
                  className={cn(
                    "mt-4 flex flex-wrap items-center gap-x-2 gap-y-1 font-mono font-medium tabular-nums",
                    long ? "text-[15px]" : "text-2xl",
                  )}
                >
                  <span className="text-basemodel">{tile.base}</span>
                  <ArrowRight
                    className={cn("shrink-0 text-muted-foreground", long ? "size-4" : "size-5")}
                    aria-hidden
                  />
                  <span className="sr-only">to</span>
                  <span className="text-groundex">{tile.groundex}</span>
                </p>
              ) : (
                <p className="mt-4 text-sm text-muted-foreground">
                  These rows are not in data.json.
                </p>
              )}
              <p className="mt-1.5 text-xs text-muted-foreground">
                <span className="text-basemodel">base</span> →{" "}
                <span className="text-groundex">groundex</span>
              </p>
              <div className="mt-4 border-t border-border pt-3 text-sm leading-relaxed">
                {tile.metric ? <p className="font-medium text-foreground">{tile.metric}</p> : null}
                <p className="text-muted-foreground">{tile.caption}</p>
              </div>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
