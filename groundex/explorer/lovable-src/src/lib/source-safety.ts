/** Reject private credentials before raw text is bundled or displayed. */
export function safeSourceFile(path: string, text: unknown): text is string {
  return (
    typeof text === "string" &&
    !path.split("/").some((part) => part.startsWith(".env")) &&
    !/\b(?:sk-or-|sk-|fc-|sb_secret_)[A-Za-z0-9_-]{16,}|-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----/.test(
      text,
    ) &&
    !/\b(?:IP_HASH_SALT|GROUNDEX_SERVE_KEY|GROUNDEX_SERVE_URL|FIRECRAWL_API_KEY|OPENROUTER_API_KEY|SUPABASE_SERVICE_ROLE_KEY)\b\s*[:=]\s*["'`][^"'`]+["'`]/.test(
      text,
    )
  );
}
