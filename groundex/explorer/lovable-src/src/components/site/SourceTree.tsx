import type { SourceFile } from "@/lib/source-files";

interface Props {
  files: SourceFile[];
  selectedPath: string;
  onSelect: (path: string) => void;
  prefix?: string;
}

/** Nested folders and file buttons, with native keyboard-accessible disclosure controls. */
export function SourceTree({ files, selectedPath, onSelect, prefix = "" }: Props) {
  const folders = new Map<string, SourceFile[]>();
  const leaves: SourceFile[] = [];
  for (const file of files) {
    const relative = file.path.slice(prefix.length);
    const slash = relative.indexOf("/");
    if (slash < 0) leaves.push(file);
    else {
      const folder = relative.slice(0, slash);
      const entries = folders.get(folder) ?? [];
      entries.push(file);
      folders.set(folder, entries);
    }
  }
  return (
    <ul className="space-y-1 font-mono text-xs">
      {[...folders].map(([folder, entries]) => (
        <li key={folder}>
          <details open>
            <summary className="cursor-pointer rounded px-1 py-1.5 text-foreground">
              {folder}/
            </summary>
            <div className="ml-3 border-l border-border pl-2">
              <SourceTree
                files={entries}
                selectedPath={selectedPath}
                onSelect={onSelect}
                prefix={`${prefix}${folder}/`}
              />
            </div>
          </details>
        </li>
      ))}
      {leaves.map((file) => (
        <li key={file.path}>
          <button
            type="button"
            aria-label={`View ${file.path}`}
            aria-current={selectedPath === file.path ? "true" : undefined}
            onClick={() => onSelect(file.path)}
            className={`w-full rounded px-1 py-1.5 text-left [overflow-wrap:anywhere] transition-colors hover:text-primary ${selectedPath === file.path ? "bg-secondary font-medium text-primary" : "text-muted-foreground"}`}
          >
            {file.path.slice(prefix.length)}
          </button>
        </li>
      ))}
    </ul>
  );
}
