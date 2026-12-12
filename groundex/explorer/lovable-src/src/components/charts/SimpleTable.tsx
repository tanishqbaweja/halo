import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface Column<T> {
  header: string;
  numeric?: boolean;
  cell: (row: T) => ReactNode;
}

export function SimpleTable<T>({
  caption,
  rows,
  columns,
  rowKey,
  className,
  rowClassName,
}: {
  caption: string;
  rows: readonly T[];
  columns: Column<T>[];
  rowKey: (row: T, index: number) => string;
  className?: string;
  rowClassName?: (row: T, index: number) => string | undefined;
}) {
  return (
    <div
      className={cn("relative overflow-auto rounded-lg border border-border bg-card", className)}
    >
      <table className="w-full border-collapse text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-border">
            {columns.map((c) => (
              <th
                key={c.header}
                scope="col"
                className={cn(
                  "sticky top-0 bg-card px-4 py-2.5 text-xs font-medium whitespace-nowrap text-muted-foreground",
                  c.numeric ? "text-right" : "text-left",
                )}
              >
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr
              key={rowKey(row, i)}
              className={cn("border-b border-border last:border-b-0", rowClassName?.(row, i))}
            >
              {columns.map((c, j) => (
                <td
                  key={c.header}
                  className={cn(
                    "px-4 py-2.5 align-top",
                    c.numeric
                      ? "text-right font-mono text-[13px] whitespace-nowrap tabular-nums"
                      : j === 0
                        ? "min-w-[9rem] text-foreground"
                        : "text-muted-foreground",
                  )}
                >
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
