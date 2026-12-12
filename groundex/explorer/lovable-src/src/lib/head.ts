// The head of every page: its own title, and the same share card everywhere.

export const SITE_URL = "https://groundex-results-atlas.lovable.app";
export const SHARE_TITLE = "groundex: every value comes with its proof";
export const WHAT_GROUNDEX_IS =
  "groundex is Ministral 3 8B fine-tuned with Halo to fill a list of fields from a document. Every value comes with a verbatim quote showing where the document states it, or null when the document does not state it, so a value can be checked at a glance instead of re-reading the document.";

/** Title "<Page> · groundex", a description, and the Open Graph and Twitter card tags. */
export function pageHead(page: string, path: string, description: string = WHAT_GROUNDEX_IS) {
  const url = SITE_URL + path;
  return {
    meta: [
      { title: `${page} · groundex` },
      { name: "description", content: description },
      { property: "og:title", content: SHARE_TITLE },
      { property: "og:description", content: WHAT_GROUNDEX_IS },
      { property: "og:type", content: "website" },
      { property: "og:url", content: url },
      { name: "twitter:card", content: "summary" },
      { name: "twitter:title", content: SHARE_TITLE },
      { name: "twitter:description", content: WHAT_GROUNDEX_IS },
    ],
    links: [{ rel: "canonical", href: url }],
  };
}
