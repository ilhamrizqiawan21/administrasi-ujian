import { describe, expect, it } from "vitest";

// Every className used in components must be defined in the shared CSS.
// Guards against pages styled with classes from another system (e.g. Tailwind)
// or leftover names, which render unstyled in the app.
const css = Object.values(
  import.meta.glob("./styles/*.css", { query: "?raw", import: "default", eager: true }),
).join("\n") as string;
const sources = import.meta.glob(["./**/*.tsx", "!./**/*.test.tsx"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

const defined = new Set(
  Array.from(css.matchAll(/\.(-?[_a-zA-Z][\w-]*)/g), (m) => m[1]),
);

function usedClasses(src: string): string[] {
  const out: string[] = [];
  for (const m of src.matchAll(/className=(?:"([^"]+)"|\{`([^`]+)`\}|\{"([^"]+)"\})/g)) {
    const text = (m[1] ?? m[2] ?? m[3] ?? "").replace(/\$\{[^}]*\}/g, " ");
    for (const tok of text.split(/\s+/)) {
      // Tokens ending in "-" are prefixes completed at runtime (uc-td-${align}).
      if (/^[_a-zA-Z][\w-]*[\w]$/.test(tok) && !tok.endsWith("-")) out.push(tok);
    }
  }
  return out;
}

describe("design system guard", () => {
  it("uses only CSS classes defined in the shared stylesheets", () => {
    const missing: string[] = [];
    for (const [file, src] of Object.entries(sources)) {
      for (const cls of usedClasses(src)) {
        if (!defined.has(cls)) missing.push(`${file}: ${cls}`);
      }
    }
    expect(missing).toEqual([]);
  });

  it("never uses the browser's native confirm/alert dialogs", () => {
    const offenders = Object.entries(sources)
      .filter(([, src]) => /\bwindow\.(confirm|alert|prompt)\(/.test(src))
      .map(([file]) => file);
    expect(offenders).toEqual([]);
  });
});
