import { DOCUMENT, inject } from '@angular/core';
import { TranslocoService } from '@jsverse/transloco';
import { Goods, PublicNeed, PublicShift, Unit } from 'api';
import { Formats } from 'ui';

export type Translate = (key: string, values?: object) => string;
type When = Pick<PublicShift, 'starts_at' | 'ends_at' | 'timezone'>;

/** The dates are in the shelter's time zone, because that is where people come. */
function formatsOf(t: Translate, timezone: string): Formats {
  return new Formats(t('code'), timezone);
}

function hours(t: Translate, shift: When): object {
  const formats = formatsOf(t, shift.timezone);
  return { from: formats.time(shift.starts_at), to: formats.time(shift.ends_at) };
}

/** Sat 26 Dec, 17:00 to 20:00 */
export function shortWhen(t: Translate, shift: When): string {
  const formats = formatsOf(t, shift.timezone);
  const day = formats.shortDate(formats.isoDay(shift.starts_at));
  return t('when', { day, ...hours(t, shift) });
}

/** Sat 26 Dec */
export function shortDay(t: Translate, shift: When): string {
  const formats = formatsOf(t, shift.timezone);
  return formats.shortDate(formats.isoDay(shift.starts_at));
}

/** Saturday 26 December, 17:00 to 20:00 */
export function longWhen(t: Translate, shift: When): string {
  const day = formatsOf(t, shift.timezone).day(shift.starts_at);
  return t('when', { day, ...hours(t, shift) });
}

export function placesLeft(t: Translate, n: number): string {
  return t('shift.places', { n });
}

/** "20 kg", "25" or "1 pair" */
export function amount(t: Translate, n: number, unit: Unit): string {
  if (unit === 'pieces') return String(n);
  return t(`unit.amount.${unit}`, { n });
}

export function neededText(t: Translate, need: PublicNeed): string {
  const needed = amount(t, need.needed, need.unit);
  return t('needs.text', { needed, promised: need.promised });
}

/** "25 euros" */
export function euros(t: Translate, cents: number): string {
  const amount = new Formats(t('code'), 'UTC').money(cents);
  return t('money.text', { n: cents / 100, amount });
}

/** "5 blankets" or "5 kg of red lentils" */
export function goodsText(t: Translate, goods: Goods): string {
  const key = goods.unit === 'pieces' ? 'promise.counted' : 'promise.measured';
  return t(key, { amount: amount(t, goods.amount, goods.unit), name: inSentence(goods.what) });
}

/** "blankets", for the middle of a sentence. */
export function inSentence(name: string): string {
  return name.charAt(0).toLowerCase() + name.slice(1);
}

/** Translations for code outside a template. */
export function translator(): Translate {
  const transloco = inject(TranslocoService);
  return (key, values) => transloco.translate(key, values as Record<string, unknown>);
}

/**
 * The web server writes the number into the page, so it is there without JavaScript and when
 * our API does not answer. Someone may need a bed.
 */
export function shelterPhone(): string {
  const meta = inject(DOCUMENT).querySelector('meta[name="shelter-phone"]');
  return meta?.getAttribute('content') ?? '';
}
