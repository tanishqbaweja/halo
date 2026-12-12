// The one visual language for outcomes: always an icon plus a text label, never colour alone.
import {
  Check,
  CircleDashed,
  CircleHelp,
  CircleMinus,
  TriangleAlert,
  Unlink,
  X,
  type LucideIcon,
} from "lucide-react";

import { cn } from "@/lib/utils";

interface OutcomeStyle {
  icon: LucideIcon;
  badge: string;
  /** Marker-pen class for a quote with this outcome inside a document. */
  mark: string;
  /** Fill of this outcome's segment in a tiny stacked bar. */
  bar: string;
}

const STYLES: Record<string, OutcomeStyle> = {
  correct: {
    icon: Check,
    badge: "border-transparent bg-ok-soft text-ok",
    mark: "mark-ok",
    bar: "bg-ok",
  },
  correct_null: {
    icon: CircleDashed,
    badge: "border-ok bg-transparent text-ok",
    mark: "mark-ok",
    bar: "border border-ok bg-card",
  },
  bad_evidence: {
    icon: Unlink,
    badge: "border-transparent bg-warn-soft text-warn",
    mark: "mark-warn",
    bar: "bg-warn",
  },
  wrong_value: {
    icon: X,
    badge: "border-transparent bg-bad-soft text-bad",
    mark: "mark-bad",
    bar: "bg-bad",
  },
  missed: {
    icon: CircleMinus,
    badge: "border-bad bg-transparent text-bad",
    mark: "mark-bad",
    bar: "border border-bad bg-card",
  },
  hallucinated: {
    icon: TriangleAlert,
    badge: "border-severe bg-severe-soft font-semibold text-severe",
    mark: "mark-severe",
    bar: "bg-severe",
  },
};
const UNKNOWN: OutcomeStyle = {
  icon: CircleHelp,
  badge: "border-border bg-transparent text-muted-foreground",
  mark: "mark-gold",
  bar: "border border-border bg-secondary",
};

export function outcomeStyle(outcome: string): OutcomeStyle {
  return STYLES[outcome] ?? UNKNOWN;
}

export function OutcomeBadge({
  outcome,
  labels,
  className,
}: {
  outcome: string;
  /** The "outcomes" map of examples.json. */
  labels: Record<string, string>;
  className?: string;
}) {
  const style = outcomeStyle(outcome);
  const Icon = style.icon;
  return (
    <span
      className={cn(
        "inline-flex items-start gap-1 rounded-sm border px-1.5 py-0.5 text-left text-xs leading-snug",
        style.badge,
        className,
      )}
    >
      <Icon className="mt-[2px] size-3 shrink-0" strokeWidth={2.5} aria-hidden />
      <span>{labels[outcome] ?? outcome}</span>
    </span>
  );
}
