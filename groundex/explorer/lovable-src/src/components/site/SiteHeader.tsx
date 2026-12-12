import { Link } from "@tanstack/react-router";

export const NAV = [
  { to: "/", label: "Overview" },
  { to: "/compare", label: "Compare" },
  { to: "/try", label: "Try it" },
  { to: "/quote-check", label: "Quote check" },
  { to: "/results", label: "Results" },
  { to: "/training", label: "Training" },
  { to: "/white-circle", label: "White Circle study" },
  { to: "/data", label: "Data" },
  { to: "/how", label: "How it was made" },
] as const;

export function SiteHeader() {
  return (
    <header className="border-b border-border bg-background">
      <div className="mx-auto flex w-full max-w-[1200px] flex-col px-4 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:gap-8">
        <Link
          to="/"
          className="flex items-center gap-2 self-start py-3 font-mono text-[15px] font-medium tracking-tight text-foreground lg:self-auto"
        >
          <span className="size-2 rounded-full bg-primary" aria-hidden />
          groundex
        </Link>
        <nav
          aria-label="Main"
          className="-mx-4 overflow-x-auto px-4 sm:-mx-6 sm:px-6 lg:mx-0 lg:min-w-0 lg:overflow-visible lg:px-0"
        >
          <ul className="flex gap-x-5 text-sm whitespace-nowrap lg:flex-wrap lg:justify-end">
            {NAV.map((item) => (
              <li key={item.to}>
                <Link
                  to={item.to}
                  activeOptions={{ exact: item.to === "/" }}
                  className="-mb-px inline-block border-b-2 border-transparent py-3 text-muted-foreground transition-colors hover:text-foreground data-[status=active]:border-primary data-[status=active]:text-foreground"
                >
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </header>
  );
}
