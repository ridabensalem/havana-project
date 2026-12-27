/*
 * Writes the content security policy for the built pages. Angular puts a few short scripts into
 * them. Each is allowed by its fingerprint, so any other script in a page does not run.
 */
import { createHash } from 'node:crypto';
import { globSync, readFileSync, writeFileSync } from 'node:fs';

const pages = globSync('dist/{public,staff,outreach}/browser/**/index*.html');
if (!pages.length) throw new Error('Build the apps first.');
const allowed = new Set();
for (const page of pages) {
  const html = readFileSync(page, 'utf8');
  if (/<[^>]+\son\w+=/i.test(html)) throw new Error(`${page} has a script in an attribute.`);
  for (const [, attributes, script] of html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)) {
    // Data and files need no fingerprint.
    if (/type="application\/json"|\ssrc=/.test(attributes)) continue;
    allowed.add(`'sha256-${createHash('sha256').update(script).digest('base64')}'`);
  }
}
const policy = [
  "default-src 'none'",
  `script-src 'self' ${[...allowed].sort().join(' ')}`,
  // Angular adds the styles of a component when it is shown.
  "style-src 'self' 'unsafe-inline'",
  "font-src 'self'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "manifest-src 'self'",
  "worker-src 'self'",
  "form-action 'self'",
  "base-uri 'self'",
  "frame-ancestors 'none'",
].join('; ');
writeFileSync('dist/content-policy.caddy', `header Content-Security-Policy "${policy}"\n`);
console.log(`Policy with ${allowed.size} fingerprints from ${pages.length} pages.`);
