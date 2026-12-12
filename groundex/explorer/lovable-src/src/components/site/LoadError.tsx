import { RotateCw, TriangleAlert } from "lucide-react";

import { cn } from "@/lib/utils";

export function LoadError({
  file,
  error,
  onRetry,
  retrying = false,
  className,
}: {
  file: string;
  error: unknown;
  onRetry: () => void;
  retrying?: boolean;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn("rounded-lg border border-bad bg-card p-4 text-sm text-foreground", className)}
    >
      <p className="flex items-start gap-2 font-medium">
        <TriangleAlert className="mt-0.5 size-4 shrink-0 text-bad" aria-hidden />
        Could not load {file} from the repository.
      </p>
      {error instanceof Error && error.message ? (
        <p className="mt-1 pl-6 text-muted-foreground">{error.message}</p>
      ) : null}
      <button
        type="button"
        onClick={onRetry}
        disabled={retrying}
        className="mt-3 ml-6 inline-flex items-center gap-2 rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium transition-colors hover:border-primary hover:text-primary disabled:opacity-60"
      >
        <RotateCw className={cn("size-3.5", retrying && "animate-spin")} aria-hidden />
        {retrying ? "Retrying" : "Retry"}
      </button>
    </div>
  );
}
