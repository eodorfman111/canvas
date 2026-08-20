const DANGEROUS_TAGS = /<\s*(script|iframe|object|embed|style|link|form)\b[\s\S]*?<\/\s*\1\s*>/gi;
const DANGEROUS_SELF_CLOSING = /<\s*(script|iframe|object|embed|style|link|form)\b[^>]*\/?>/gi;
const EVENT_HANDLERS = /\son\w+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi;
const JS_URLS = /\s(href|src)\s*=\s*(?:"|')?\s*javascript:[^"'>\s]*/gi;

/** Minimal allowlist-free scrub of Canvas-authored HTML before rendering it. */
export function sanitizeHtml(html: string): string {
  return html
    .replace(DANGEROUS_TAGS, "")
    .replace(DANGEROUS_SELF_CLOSING, "")
    .replace(EVENT_HANDLERS, "")
    .replace(JS_URLS, "");
}
