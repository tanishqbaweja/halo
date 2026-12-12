import type { ReactNode } from "react";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

export interface PillTab {
  key: string;
  label: ReactNode;
  content: ReactNode;
}

/** A tab bar in the site's look; arrow keys move between tabs. */
export function PillTabs({ label, tabs }: { label: string; tabs: PillTab[] }) {
  const first = tabs[0];
  if (!first) return null;
  return (
    <Tabs defaultValue={first.key}>
      <TabsList
        aria-label={label}
        className="h-auto max-w-full flex-wrap justify-start gap-1 rounded-md border border-border bg-card p-1"
      >
        {tabs.map((t) => (
          <TabsTrigger
            key={t.key}
            value={t.key}
            className="rounded-sm px-3 py-1.5 font-mono text-xs font-normal whitespace-normal text-muted-foreground hover:text-foreground data-[state=active]:bg-primary data-[state=active]:text-primary-foreground data-[state=active]:shadow-none"
          >
            {t.label}
          </TabsTrigger>
        ))}
      </TabsList>
      {tabs.map((t) => (
        <TabsContent key={t.key} value={t.key} className="mt-5">
          {t.content}
        </TabsContent>
      ))}
    </Tabs>
  );
}
