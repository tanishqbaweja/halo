// @lovable.dev/vite-tanstack-config already includes the following — do NOT add them manually
// or the app will break with duplicate plugins:
//   - TanStack devtools (dev-only, first), tanstackStart, viteReact, tailwindcss, tsConfigPaths,
//     nitro (build-only using cloudflare as a default target), VITE_* env injection, @ path alias,
//     React/TanStack dedupe, error logger plugins, and sandbox detection (port/host/strictPort).
// Never set ssr.external or resolve.external: the Worker has no runtime module resolution, so
// the build fails. Never add compression (compressPublicAssets, vite-plugin-compression):
// hosting already compresses at the edge.
// You can pass additional config via defineConfig({ vite: { ... }, etc... }) if needed.
import { defineConfig } from "@lovable.dev/vite-tanstack-config";
import { readFile } from "node:fs/promises";
import { resolve, dirname } from "node:path";
import { safeSourceFile } from "./src/lib/source-safety";

export default defineConfig({
  vite: {
    plugins: [
      {
        name: "exact-app-source",
        enforce: "pre",
        resolveId(id, importer) {
          if (!id.includes("app-source")) return;
          const path = id.split("?")[0];
          if (!path) return;
          const absolute =
            path.startsWith("/src/") || (path.startsWith("/") && !path.startsWith(process.cwd()))
              ? resolve(process.cwd(), path.slice(1))
              : resolve(
                  importer ? dirname(importer.split("?")[0] ?? importer) : process.cwd(),
                  path,
                );
          return `\0exact-app-source:${Buffer.from(absolute).toString("base64")}`;
        },
        async load(id) {
          if (!id.startsWith("\0exact-app-source:")) return;
          const path = Buffer.from(id.slice("\0exact-app-source:".length), "base64").toString(
            "utf8",
          );
          const text = await readFile(path, "utf8");
          if (!safeSourceFile(path, text)) return "export default null;";
          // Keep preview env substitution from rewriting import.meta.env inside quoted source.
          const literal = JSON.stringify(text).replace(/import/g, "\\u0069mport");
          return `export default ${literal};`;
        },
      },
    ],
  },
  tanstackStart: {
    // Redirect TanStack Start's bundled server entry to src/server.ts (our SSR error wrapper).
    // nitro/vite builds from this
    server: { entry: "server" },
  },
});
