import AxeBuilder from '@axe-core/playwright';
import { APIRequestContext, Browser, expect, Page, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/*
 * Every drawn screen in Arabic and French: longer words fit, Arabic is mirrored, and
 * the accessibility check still passes. A new screen in screens.json is included by itself.
 */
interface Screen {
  id: string;
  route: string;
  persona?: string;
  offline?: boolean;
  at: ('console' | 'phone')[];
}
const { viewports, screens } = JSON.parse(
  readFileSync(join(__dirname, '../../design/check/screens.json'), 'utf8'),
) as { viewports: Record<'console' | 'phone', [number, number]>; screens: Screen[] };
/** Built, but not drawn yet. */
screens.push({
  id: 'next-nights',
  route: '/staff/reports/next-nights',
  persona: 'helena',
  at: ['console', 'phone'],
});

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
/** Drawn in Arabic, so it has its own check. */
const LATER = ['outreach-contact-ar'];
const GROUPS = 4;

const isPublic = (screen: Screen) => !/^\/(staff|outreach)/.test(screen.route);

type Session = Awaited<ReturnType<APIRequestContext['storageState']>>;

/** One sign-in for each role, because the demo limits how often someone signs in. */
function sessions(browser: Browser) {
  const known = new Map<string, Promise<Session>>();
  const signIn = async (persona: string) => {
    const context = await browser.newContext();
    const answer = await context.request.post('/api/v1/demo/login', { data: { persona } });
    expect(answer.status()).toBeLessThan(300);
    const state = await context.storageState();
    await context.close();
    return state;
  };
  return (persona: string) => {
    const state = known.get(persona) ?? signIn(persona);
    known.set(persona, state);
    return state;
  };
}

/** What sticks out, and typed English whose full stop lands on the wrong side in Arabic. */
const problemsOn = (page: Page) =>
  page.evaluate(() => {
    const found: string[] = [];
    const root = document.documentElement;
    if (root.scrollWidth > innerWidth) found.push('the page scrolls sideways');
    for (const element of document.querySelectorAll<HTMLElement>('body *')) {
      const box = element.getBoundingClientRect();
      const text = element.innerText?.trim().slice(0, 40);
      if (!box.width || !text) continue;
      const style = getComputedStyle(element);
      const cut = /hidden|clip/.test(style.overflowX) && element.scrollWidth > box.width + 1;
      if (cut && box.width > 2) found.push(`cut off: ${text}`);
      const parent = element.parentElement;
      if (!parent || style.position !== 'static') continue;
      if (/auto|scroll|hidden/.test(getComputedStyle(parent).overflowX)) continue;
      const around = parent.getBoundingClientRect();
      if (!around.width) continue;
      if (box.left < around.left - 1.5 || box.right > around.right + 1.5)
        found.push(`too wide: ${text}`);
    }
    const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (texts.nextNode()) {
      const text = texts.currentNode.nodeValue?.trim() ?? '';
      const element = texts.currentNode.parentElement;
      if (!element || element.closest('script, style, bdi, [dir=auto]')) continue;
      if (getComputedStyle(element).direction !== 'rtl') continue;
      if (/^[A-Za-z][^\u0600-\u06ff]*[.!?)]$/.test(text)) found.push(`turned: ${text}`);
    }
    return [...new Set(found)];
  });

for (const language of ['ar', 'fr']) {
  for (let group = 0; group < GROUPS; group++) {
    test(`every screen fits in ${language}, part ${group + 1}`, async ({ browser }) => {
      test.setTimeout(180_000);
      const session = sessions(browser);
      const mine = screens
        .filter(({ id }) => !LATER.some((later) => id.startsWith(later)))
        .filter((_, index) => index % GROUPS === group);
      for (const screen of mine) {
        for (const size of screen.at) {
          const [width, height] = viewports[size];
          const context = await browser.newContext({
            viewport: { width, height },
            reducedMotion: 'reduce',
            storageState: screen.persona ? await session(screen.persona) : undefined,
          });
          await context.addInitScript(
            (code) => localStorage.setItem('havana-language', code),
            language,
          );
          const page = await context.newPage();
          // The content security policy must allow everything that our own pages need.
          const refused: string[] = [];
          page.on('console', (message) => {
            if (/content security policy/i.test(message.text())) refused.push(message.text());
          });
          await page.goto((isPublic(screen) ? `/${language}` : '') + screen.route);
          await page.locator('html[data-ready="true"]').waitFor({ state: 'attached' });
          if (screen.offline) await context.setOffline(true);
          await page.evaluate(() => document.fonts.ready);
          const name = `${screen.id} at ${size}`;
          if (screen.persona) expect(page.url(), name).not.toContain('sign-in');
          const html = page.locator('html');
          await expect(html, name).toHaveAttribute('lang', language);
          await expect(html, name).toHaveAttribute('dir', language === 'ar' ? 'rtl' : 'ltr');
          expect.soft(await problemsOn(page), name).toEqual([]);
          expect.soft(refused, name).toEqual([]);
          // The narrow size has every part of the wide one.
          if (size === 'phone' || screen.at.length === 1) {
            const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
            const wrong = violations.map(({ id, nodes }) => [id, nodes[0]?.html]);
            expect.soft(wrong, name).toEqual([]);
          }
          await context.close();
        }
      }
    });
  }
}

test('someone chooses a language with the keyboard, and it stays', async ({ page }) => {
  await page.goto('/staff/sign-in');
  const arabic = page.getByRole('button', { name: 'العربية' });
  await arabic.focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(arabic).toBeFocused();
  await expect(arabic).toHaveAttribute('aria-current', 'true');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar');
});

test('staff change the language behind their own name', async ({ page }) => {
  await page.request.post('/api/v1/demo/login', { data: { persona: 'dana' } });
  await page.goto('/staff/beds');
  await page.getByRole('link', { name: /Dana K\./ }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: 'Language' })).toBeVisible();
  await page.getByRole('radio', { name: 'English' }).focus();
  // English, Arabic, French.
  await page.keyboard.press('ArrowDown');
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar');
  await page.keyboard.press('ArrowDown');
  await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
  await expect(page.getByRole('radio', { name: 'Français' })).toBeFocused();
});

test('the Arabic page has its number for a bed without JavaScript', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  await page.goto('/ar/');
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.getByText('هل تحتاج إلى سرير الليلة؟')).toBeVisible();
  await expect(page.getByText(/^اتصل بـ/)).toBeVisible();
  await context.close();
});

test('a public visitor moves through the site in their language', async ({ page }) => {
  await page.goto('/ar/');
  await page.getByRole('link', { name: 'Français' }).click();
  await expect(page).toHaveURL(/\/fr\/?$/);
  await expect(page.locator('html')).toHaveAttribute('lang', 'fr');
  await page.locator('a[href*="/shifts/"]').first().click();
  await expect(page).toHaveURL(/\/fr\/shifts\//);
});

for (const address of ['/', '/staff/sign-in', '/outreach/']) {
  test(`a script that someone else puts into ${address} does not run`, async ({ page }) => {
    await page.goto(address);
    await page.locator('html[data-ready="true"]').waitFor({ state: 'attached' });
    const ran = await page.evaluate(async () => {
      const script = document.createElement('script');
      script.textContent = 'window.harm = true';
      const image = document.createElement('div');
      image.innerHTML = '<img src="/missing.png" onerror="window.harm = true">';
      document.body.append(script, image);
      await new Promise((done) => setTimeout(done, 500));
      return 'harm' in window;
    });
    expect(ran).toBe(false);
  });
}
