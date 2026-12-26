import { describe, expect, it } from 'vitest';
import outreachAr from '../../../outreach/src/i18n/ar.json';
import outreachEn from '../../../outreach/src/i18n/en.json';
import outreachFr from '../../../outreach/src/i18n/fr.json';
import publicAr from '../../../public/src/i18n/ar.json';
import publicEn from '../../../public/src/i18n/en.json';
import publicFr from '../../../public/src/i18n/fr.json';
import staffAr from '../../../staff/src/i18n/ar.json';
import staffEn from '../../../staff/src/i18n/en.json';
import staffFr from '../../../staff/src/i18n/fr.json';
import { fill, pluralsIn } from './fill';

type Texts = Map<string, string>;

function flat(value: object, path = '', all: Texts = new Map()): Texts {
  for (const [key, inner] of Object.entries(value) as [string, unknown][]) {
    if (key === '$draft') continue;
    if (typeof inner === 'string') all.set(path + key, inner);
    else flat(inner as object, `${path}${key}.`, all);
  }
  return all;
}

const namesIn = (text: string) =>
  [
    ...new Set([
      ...[...text.matchAll(/\{\{\s*(\w+)\s*\}\}/g)].map((match) => match[1]),
      ...pluralsIn(text).map((plural) => plural.name),
    ]),
  ].sort();

/** A number whose own form is missing would silently get the wrong one. */
function missingForms(text: string, language: string): string[] {
  const rules = new Intl.PluralRules(language);
  return pluralsIn(text).flatMap(({ name, forms }) => {
    const missing = new Set<string>();
    for (let n = 0; n <= 120; n++) {
      const form = rules.select(n);
      if (!(form in forms) && !(`=${n}` in forms)) missing.add(`${name}: ${form}`);
    }
    if (!('other' in forms)) missing.add(`${name}: other`);
    return [...missing];
  });
}

const OUTREACH = { en: flat(outreachEn), ar: flat(outreachAr), fr: flat(outreachFr) };
const APPS = [
  { app: 'outreach', ...OUTREACH },
  { app: 'public', en: flat(publicEn), ar: flat(publicAr), fr: flat(publicFr) },
  { app: 'staff', en: flat(staffEn), ar: flat(staffAr), fr: flat(staffFr) },
];
const TRANSLATED = APPS.flatMap(({ app, en, ar, fr }) => [
  { app, language: 'ar', en, texts: ar },
  { app, language: 'fr', en, texts: fr },
]);

/** Without the name of the house, the values and the words of the plural pattern. */
const wordsIn = (text: string) =>
  text
    .replaceAll('Havana Home Residence', '')
    .replace(/\{\{\w+\}\}|\w+, plural,|=\d+|\b(zero|one|two|few|many|other)(?= \{)/g, '')
    .match(/\p{L}+/gu)?.length ?? 0;

describe('the English texts', () => {
  it.each(APPS)('$app has every plural form', ({ en }) => {
    const wrong = [...en].filter(([, text]) => missingForms(text, 'en').length);
    expect(wrong).toEqual([]);
  });
});

describe.each(TRANSLATED)('$app in $language', ({ language, en, texts }) => {
  it('has every text, and none too many', () => {
    expect([...en.keys()].filter((key) => !texts.has(key))).toEqual([]);
    expect([...texts.keys()].filter((key) => !en.has(key))).toEqual([]);
    expect([...texts].filter(([, text]) => !text.trim())).toEqual([]);
  });

  it('keeps every value of a sentence', () => {
    const wrong = [...en].filter(
      ([key, text]) => `${namesIn(text)}` !== `${namesIn(texts.get(key) ?? '')}`,
    );
    expect(wrong.map(([key]) => key)).toEqual([]);
  });

  it('has every plural form', () => {
    const wrong = [...texts].map(([key, text]) => [key, missingForms(text, language)] as const);
    expect(wrong.filter(([, missing]) => missing.length)).toEqual([]);
  });

  it('leaves no English sentence', () => {
    const same = [...en].filter(([key, text]) => wordsIn(text) > 3 && texts.get(key) === text);
    expect(same.map(([key]) => key)).toEqual([]);
  });

  it('leaves no brace behind', () => {
    const values = new Proxy({}, { get: () => 3 });
    const wrong = [...texts].filter(([, text]) => /[{}]/.test(fill(text, values, language)));
    expect(wrong.map(([key]) => key)).toEqual([]);
  });
});

/** "9 دقيقة" and "1 lits" are wrong: a word that is counted needs its plural forms. The nights are always 7 or more. */
describe('a counted word changes with its number', () => {
  const COUNTED = {
    ar: /\{\{(?!(?:site|name|other|by|nights)\})\w+\}\} (دقيقة|دقائق|ساعة|ساعات|يوم|أيام|ليلة|ليالٍ|سرير|أسرّة|مكان|أماكن|ضيف|ضيوف|سجل|سجلات|وجبة|وجبات)/,
    fr: /\{\{(?!(?:site|name|other|by|nights)\})\w+\}\} (minutes?|heures?|jours?|nuits?|dernières|lits?|places?|personnes?|fiches?|repas|libres?|faits?|attendues?)(?!\p{L})/u,
  };
  const outsidePlurals = (text: string) =>
    pluralsIn(text).reduceRight((left, { start, end }) => {
      return left.slice(0, start) + left.slice(end);
    }, text);

  it.each(TRANSLATED)('$app in $language', ({ language, texts }) => {
    const counted = COUNTED[language as 'ar' | 'fr'];
    const wrong = [...texts].filter(([, text]) => counted.test(outsidePlurals(text)));
    expect(wrong).toEqual([]);
  });
});

/** In French, "sans papiers" is a word for people without a residence permit. */
it('never frightens someone away from a bed', () => {
  const texts = APPS.flatMap(({ fr }) => [...fr.values()]);
  expect(texts.filter((text) => /sans[- ]papiers/i.test(text))).toEqual([]);
});

/** Someone who trusts a false answer may stay outside in the cold. */
describe('a bed that is not certain never reads as confirmed', () => {
  const CONFIRMED = { en: /confirm/i, ar: /مؤك|تأك|أُك|أك[ّد]/, fr: /confirm/i };
  const NOT = { en: /\bno\b|\bnot\b/i, ar: /لم|لا |غير|ليس/, fr: /aucun|pas\b|\bnon\b/i };

  it.each(['en', 'ar', 'fr'] as const)('in %s', (language) => {
    const allowed = ['box.confirmed'];
    const saying = [...OUTREACH[language]].filter(([, text]) => CONFIRMED[language].test(text));
    expect(saying.map(([key]) => key)).toContain('box.confirmed');
    const wrong = saying.filter(
      ([key, text]) => !allowed.includes(key) && !NOT[language].test(text),
    );
    expect(wrong).toEqual([]);
    for (const key of ['saved.bed', 'saved.sentBed', 'box.sentText']) {
      expect(OUTREACH[language].get(key), key).toMatch(NOT[language]);
      expect(OUTREACH[language].get(key), key).toMatch(CONFIRMED[language]);
    }
  });
});
