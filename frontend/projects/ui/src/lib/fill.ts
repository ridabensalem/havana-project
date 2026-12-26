type Values = Record<string, unknown>;

interface Plural {
  name: string;
  /** `one`, `few`, `other` and so on, or `=0` for one exact number. */
  forms: Record<string, string>;
  start: number;
  end: number;
}

const FIRST_STRONG_ISOLATE = '\u2068';
const LEFT_TO_RIGHT_ISOLATE = '\u2066';
const END_ISOLATE = '\u2069';

export const isRightToLeft = (language: string) => language === 'ar';

/**
 * Keeps a value in its own order inside an Arabic sentence. Without this, a browser shows
 * "سرير 1-07" as "سرير 07-1", and that is another bed.
 */
export function isolated(value: string, language: string): string {
  if (!value || !isRightToLeft(language)) return value;
  return FIRST_STRONG_ISOLATE + value + END_ISOLATE;
}

/** For something that always reads from left to right, like −7°. */
export function leftToRight(value: string, language: string): string {
  return isRightToLeft(language) ? LEFT_TO_RIGHT_ISOLATE + value + END_ISOLATE : value;
}

/** The place after the brace that closes the one at `start`. */
function closing(text: string, start: number): number {
  let depth = 0;
  for (let i = start; i < text.length; i++) {
    if (text[i] === '{') depth++;
    if (text[i] === '}' && --depth === 0) return i + 1;
  }
  throw new Error(`A brace is not closed: ${text}`);
}

/** Every `{n, plural, one {1 bed} other {{{n}} beds}}` in a text. */
export function pluralsIn(text: string): Plural[] {
  const found: Plural[] = [];
  const opening = /\{(\w+), plural,/g;
  for (let match = opening.exec(text); match; match = opening.exec(text)) {
    const start = match.index;
    const end = closing(text, start);
    const forms: Record<string, string> = {};
    const form = /\s*(=\d+|\w+)\s*(?=\{)/y;
    let at = start + match[0].length;
    for (;;) {
      form.lastIndex = at;
      const name = form.exec(text)?.[1];
      if (!name) break;
      const close = closing(text, form.lastIndex);
      forms[name] = text.slice(form.lastIndex + 1, close - 1);
      at = close;
    }
    found.push({ name: match[1] ?? '', forms, start, end });
    opening.lastIndex = end;
  }
  return found;
}

const rules = new Map<string, Intl.PluralRules>();
function formOf(count: number, language: string): string {
  let known = rules.get(language);
  if (!known) rules.set(language, (known = new Intl.PluralRules(language)));
  return known.select(count);
}

/** Puts values into a translated text. The plural pattern is a small part of ICU. */
export function fill(text: string, values: Values, language: string): string {
  let sentence = '';
  let from = 0;
  for (const { name, forms, start, end } of pluralsIn(text)) {
    const count = Number(values[name]);
    const form = forms[`=${count}`] ?? forms[formOf(count, language)] ?? forms['other'] ?? '';
    sentence += text.slice(from, start) + form;
    from = end;
  }
  sentence += text.slice(from);
  return sentence.replace(/\{\{\s*(\w+)\s*\}\}/g, (_, name: string) => {
    const value = values[name];
    return value === undefined || value === null ? '' : isolated(String(value), language);
  });
}
