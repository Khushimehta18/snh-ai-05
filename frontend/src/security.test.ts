import { describe, expect, it } from "vitest";
import { contentSecurityPolicy } from "./csp";

// Every source file except tests, read as text.
const sources = import.meta.glob(["./**/*.ts", "./**/*.tsx", "!./**/*.test.ts", "!./**/*.test.tsx"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

const FORBIDDEN = [
  "dangerouslySetInnerHTML",
  "innerHTML",
  "outerHTML",
  "insertAdjacentHTML",
  "document.write",
  "eval(",
  "new Function",
  "srcdoc",
  "createContextualFragment",
];

describe("frontend security", () => {
  it("reads the source files it is meant to check", () => {
    expect(Object.keys(sources).length).toBeGreaterThan(10);
    expect(Object.keys(sources).some((f) => f.endsWith("EvidenceGraph.tsx"))).toBe(true);
  });

  it("uses no raw HTML or dynamic code anywhere in src", () => {
    for (const [file, text] of Object.entries(sources)) {
      // csp.ts names none of these; the list lives in this test file, which is excluded from the scan.
      for (const word of FORBIDDEN) {
        expect(text.includes(word), `${file} contains ${word}`).toBe(false);
      }
    }
  });

  it("builds a policy that allows only same-origin scripts and styles", () => {
    const policy = contentSecurityPolicy();
    expect(policy).toContain("default-src 'none'");
    expect(policy).toContain("script-src 'self'");
    expect(policy).toContain("font-src 'self';");
    expect(policy).not.toMatch(/unsafe-inline|unsafe-eval|\*/);
    expect(policy).not.toContain("frame-ancestors"); // meta tags cannot carry it; documented as a header
    expect(policy).toContain("connect-src 'self'");
  });

  it("allows the API origin, and only the origin, when VITE_API_BASE is set", () => {
    expect(contentSecurityPolicy("http://127.0.0.1:8769/some/path")).toContain("connect-src 'self' http://127.0.0.1:8769;");
    expect(() => contentSecurityPolicy("not a url")).toThrow();
  });
});
