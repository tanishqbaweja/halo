import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { LoadError } from "@/components/site/LoadError";
import { Skeleton } from "@/components/ui/skeleton";

/** Skeleton while pending, error with retry on failure, otherwise the content. */
export function QueryBlock<T>({
  query,
  file,
  skeleton,
  children,
}: {
  query: UseQueryResult<T>;
  file: string;
  skeleton: ReactNode;
  children: (data: T) => ReactNode;
}) {
  if (query.isPending) return <div aria-busy="true">{skeleton}</div>;
  if (query.isError)
    return (
      <LoadError
        file={file}
        error={query.error}
        onRetry={() => void query.refetch()}
        retrying={query.isFetching}
        className="max-w-xl"
      />
    );
  return <>{children(query.data)}</>;
}

export function Section({
  id,
  title,
  subtitle,
  children,
}: {
  id: string;
  title: string;
  subtitle?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={id} className="border-t border-border py-12">
      <h2 id={id} className="font-serif text-3xl tracking-tight text-foreground">
        {title}
      </h2>
      {subtitle ? (
        <div className="mt-2 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          {subtitle}
        </div>
      ) : null}
      <div className="mt-8">{children}</div>
    </section>
  );
}

export const SUBTITLE_SKELETON = <Skeleton className="h-4 w-full max-w-xl" />;
