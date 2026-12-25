/*
 * Compares the running app with the approved design, screen by screen.
 *
 *   npm run check                          every screen and state
 *   npm run check -- bed-board             one screen
 *   npm run check -- bed-board/held        one state
 *   npm run shots                          redraw ../shots from the reference screens
 *
 * APP_URL      where the app runs (default http://localhost:8080)
 * CHROME_PATH  use an installed Chrome instead of Playwright's own
 *
 * The reference and the app are opened in the same browser at the same size, so font
 * rendering is identical and any difference comes from the page itself.
 */
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import pixelmatch from 'pixelmatch';
import { chromium } from 'playwright';
import { PNG } from 'pngjs';

const here = dirname(fileURLToPath(import.meta.url));
const { viewports, screens } = JSON.parse(readFileSync(join(here, 'screens.json'), 'utf8'));
const APP_URL = process.env.APP_URL ?? 'http://localhost:8080';
const LIMIT = 0.5; // percent of pixels that may differ

const args = process.argv.slice(2);
const shotsOnly = args.includes('--shots');
const wanted = args.filter((arg) => !arg.startsWith('--'));
const outDir = join(here, shotsOnly ? '../shots' : 'results');

const jobs = screens.flatMap((screen) =>
  Object.entries(screen.states).flatMap(([state, steps]) =>
    screen.at
      .filter((size) => state === 'start' || size === screen.at[0])
      .map((size) => ({ screen, state, steps, size, name: [screen.id, state, size].join('.') })),
  ),
).filter(({ screen, state }) =>
  !wanted.length || wanted.includes(screen.id) || wanted.includes(`${screen.id}/${state}`));

if (!jobs.length) {
  console.error(`No screen matches "${wanted.join(' ')}". Known: ${screens.map((s) => s.id).join(', ')}`);
  process.exit(2);
}

async function capture(page, url, steps, beforeSteps) {
  await page.goto(url, { waitUntil: 'load' });
  // The app sets <html data-ready="true"> once the first data of a page is on screen.
  await page.waitForSelector('html[data-ready="true"]', { state: 'attached', timeout: 10000 });
  await beforeSteps?.();
  for (const step of steps) {
    await page.getByRole('button', { name: new RegExp(step.button) }).first().click({ timeout: 5000 });
  }
  await page.evaluate(() => document.fonts.ready);
  await page.mouse.move(0, 0);
  await page.evaluate(() => document.activeElement?.blur());
  await page.waitForTimeout(250);
  const text = await page.evaluate(() => document.body.innerText);
  const png = await page.screenshot({ fullPage: true, animations: 'disabled', caret: 'hide' });
  return { png: PNG.sync.read(png), text: text.split('\n').map((t) => t.trim()).filter(Boolean) };
}

const pad = (png, width, height) => {
  if (png.width === width && png.height === height) return png;
  const out = new PNG({ width, height, fill: true });
  out.data.fill(255);
  PNG.bitblt(png, out, 0, 0, png.width, png.height, 0, 0);
  return out;
};

const missing = (from, other) => {
  const left = [...other];
  return from.filter((line) => {
    const i = left.indexOf(line);
    if (i >= 0) left.splice(i, 1);
    return i < 0;
  });
};

async function post(context, path, data) {
  const response = await context.request.post(APP_URL + path, { data });
  if (!response.ok()) throw new Error(`POST ${path} answered ${response.status()}`);
}

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
if (!wanted.length) rmSync(outDir, { recursive: true, force: true });
mkdirSync(outDir, { recursive: true });
let failed = 0;

for (const { screen, state, steps, size, name } of jobs) {
  const [width, height] = viewports[size];
  const options = { viewport: { width, height }, locale: 'en-GB', reducedMotion: 'reduce' };
  const save = (suffix, png) => writeFileSync(join(outDir, `${name}${suffix}.png`), PNG.sync.write(png));

  const designContext = await browser.newContext(options);
  const file = pathToFileURL(join(here, '../screens', `${screen.id}.html`)).href;
  const design = await capture(await designContext.newPage(), file, steps);
  await designContext.close();
  if (shotsOnly) {
    save('', design.png);
    console.log(`saved ${name}.png`);
    continue;
  }

  const appContext = await browser.newContext(options);
  try {
    await post(appContext, '/api/v1/demo/reset', {});
    if (screen.persona) await post(appContext, '/api/v1/demo/login', { persona: screen.persona });
    const page = await appContext.newPage();
    const goOffline = screen.offline ? () => appContext.setOffline(true) : undefined;
    const app = await capture(page, APP_URL + screen.route, steps, goOffline);

    const w = Math.max(design.png.width, app.png.width);
    const h = Math.max(design.png.height, app.png.height);
    const diff = new PNG({ width: w, height: h });
    const count = pixelmatch(pad(design.png, w, h).data, pad(app.png, w, h).data, diff.data, w, h, { threshold: 0.1 });
    const percent = (100 * count) / (w * h);
    const lost = missing(design.text, app.text);
    const extra = missing(app.text, design.text);
    const sameSize = design.png.width === app.png.width && design.png.height === app.png.height;
    const ok = percent <= LIMIT && sameSize && !lost.length && !extra.length;

    console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}  ${percent.toFixed(2)}% differs`);
    if (!ok) {
      failed += 1;
      save('.design', design.png);
      save('.app', app.png);
      save('.diff', diff);
      if (!sameSize) console.log(`      size: design ${design.png.width}x${design.png.height}, app ${app.png.width}x${app.png.height}`);
      if (lost.length) console.log(`      missing text: ${JSON.stringify(lost.slice(0, 8))}`);
      if (extra.length) console.log(`      extra text: ${JSON.stringify(extra.slice(0, 8))}`);
    }
  } catch (error) {
    failed += 1;
    console.log(`FAIL  ${name}  ${error.message.split('\n')[0]}`);
  }
  await appContext.close();
}

await browser.close();
if (!shotsOnly) console.log(failed ? `\n${failed} of ${jobs.length} failed. Pictures are in design/check/results.` : `\nAll ${jobs.length} match the design.`);
process.exit(failed ? 1 : 0);
