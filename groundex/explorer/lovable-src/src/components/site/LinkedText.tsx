import { markdownLinkParts } from "@/lib/platforms";

/** Text from a file, with its markdown links rendered as links. */
export function LinkedText({ text }: { text: string }) {
  return (
    <>
      {markdownLinkParts(text).map((part, i) =>
        part.href ? (
          <a
            key={i}
            href={part.href}
            target="_blank"
            rel="noopener noreferrer"
            className="text-foreground underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
          >
            {part.text}
          </a>
        ) : (
          <span key={i}>{part.text}</span>
        ),
      )}
    </>
  );
}
