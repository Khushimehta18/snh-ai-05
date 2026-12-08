/**
 * Content security policy for the built page (Issue #211). Not applied in the dev server, which injects inline scripts.
 * `frame-ancestors` is left out on purpose: browsers ignore it in a meta tag. Send it as an HTTP header from the
 * server that hosts the built files.
 */
export function contentSecurityPolicy(apiBase: string = ""): string {
  const connect = ["'self'"];
  if (apiBase) {
    const origin = new URL(apiBase).origin; // throws on a malformed value, so a bad VITE_API_BASE fails the build
    connect.push(origin);
  }
  return [
    "default-src 'none'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    `connect-src ${connect.join(" ")}`,
    "base-uri 'none'",
    "form-action 'self'",
  ].join("; ");
}
