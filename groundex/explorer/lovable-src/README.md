# The showcase's whole source, as deployed

Every file of the showcase app ([groundex-results-atlas.lovable.app](https://groundex-results-atlas.lovable.app)), as
its own Source page collects them (`/source`, with every file on one server-rendered page at `/source/all`), copied
on 2026-12-12 (last at 06:14 IST): 167 files, everything under `src/` (routes, server routes, components, helpers, tests) and the root
config files (`package.json`, `vite.config.ts`, `tsconfig.json`, `components.json`, `eslint.config.js`). The app was
built by prompting Lovable and lives in Lovable; its project is not synced to a repository, so this copy is here for
reading and checking. Building it needs Lovable Cloud's environment (database, server secrets), which is not copied.

- `src/routes/api/`: the server routes (Lovable Cloud): start, poll and cancel a groundex call on our Modal endpoint,
  warm the endpoint, fetch a public page or PDF with Firecrawl, and ask DeepSeek-V4.1-Flash on OpenRouter about a
  document the quote check flags. The request limits are counted in these files.
- `src/lib/`: helpers, and the quote check that runs in the browser (`quote-check.ts`, `pyodide-checker.ts`, which
  runs groundex's own Python checker in the page).
- `src/routes/`: the pages; `src/components/`: their parts; `src/test/`: the app's tests.

API keys and the hash salt are read from the app's server secrets; no `.env` file is included, and no secret is in
these files (the copy script stops on any key-shaped string). It is made from the saved `/source/all` page, without
running anything:

    curl -s https://groundex-results-atlas.lovable.app/source/all -o <saved page>
    python -I scripts/lovable_source_all.py <saved page> groundex/explorer/lovable-src

The first copy (2026-12-11, 13 files) was taken from the app's JavaScript bundle by `scripts/lovable_source_copy.py`.
