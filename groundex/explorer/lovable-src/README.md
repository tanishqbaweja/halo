# The showcase's server routes and quote check, as deployed

A copy of the 13 files that the showcase ([groundex-results-atlas.lovable.app](https://groundex-results-atlas.lovable.app))
shows on its own Source page (`/source`), taken from the deployed app on 2026-12-11. The app was built by prompting
Lovable and lives in Lovable; its project is not synced to a repository, so this copy is here for reading and
checking, not for building.

- `src/routes/api/`: the six server routes (Lovable Cloud): start, poll and cancel a groundex call on our Modal
  endpoint, warm the endpoint, fetch a public page or PDF with Firecrawl, and ask DeepSeek-V4.1-Flash on OpenRouter
  about a document the quote check flags. The limits (20 Modal requests a day and 100 in all, 10 a day per visitor;
  warm-ups; Firecrawl credits a day; OpenRouter requests) are counted in these files.
- `src/lib/`: the helpers they use, and the quote check that runs in the browser (`quote-check.ts`,
  `pyodide-checker.ts`, which runs groundex's own Python checker in the page).
- `src/integrations/supabase/client.server.ts`: the generated database client the routes use for their counters.

API keys and the hash salt are read from the app's server secrets; no secret is in these files. The page embeds each
file with Vite's `?raw` import; `scripts/lovable_source_copy.py` extracts them from a saved copy of the app's main
JavaScript bundle without running it:

    python -I scripts/lovable_source_copy.py <saved index-*.js> groundex/explorer/lovable-src
