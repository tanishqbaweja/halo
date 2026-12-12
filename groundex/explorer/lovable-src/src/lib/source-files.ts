// Eager raw imports show the files in this deployment, without executing their code.
import ownSource from "./source-files.ts?raw&app-source";
import { safeSourceFile } from "./source-safety";
export { safeSourceFile } from "./source-safety";
export interface SourceFile {
  path: string;
  text: string;
}

export const SOURCE_NOTE =
  "The code of this app's server routes and of the quote check, as deployed. API keys and the hash salt are read from server secrets; none is in this code.";
export const WHOLE_SOURCE_NOTE = "This page shows every file of the app's source as deployed.";

const collected = import.meta.glob<string>(
  [
    "/src/**/*.{ts,tsx,js,jsx,css,json,md}",
    "/package.json",
    "/vite.config.ts",
    "/tsconfig.json",
    "/tsconfig.app.json",
    "/tsconfig.node.json",
    "/components.json",
    "/tailwind.config.ts",
    "/eslint.config.js",
    "!/**/.env*",
  ],
  { query: "?raw&app-source", import: "default", eager: true },
);

// Vite deliberately omits the importing file from a glob; include its raw text explicitly.
export const SOURCE_FILES: SourceFile[] = Object.entries({
  ...collected,
  "/src/lib/source-files.ts": ownSource,
})
  .map(([path, text]) => ({ path: path.replace(/^\//, ""), text }))
  .filter((file) => safeSourceFile(file.path, file.text))
  .sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0));
