import { SimpleTable } from "@/components/charts/SimpleTable";
import { LinkedText } from "@/components/site/LinkedText";
import type { Loaded, PlatformsFile } from "@/lib/explorer";

/** The whole platforms table, as the file gives it. */
export function PlatformsTable({ loaded }: { loaded: Loaded<PlatformsFile> }) {
  const { columns, rows } = loaded.text;
  return (
    <SimpleTable
      caption="Platforms used"
      rows={rows}
      rowKey={(row, i) => row[columns[0] ?? ""] ?? String(i)}
      columns={columns.map((column) => ({
        header: column,
        cell: (row: Record<string, string>) => <LinkedText text={row[column] ?? ""} />,
      }))}
    />
  );
}
