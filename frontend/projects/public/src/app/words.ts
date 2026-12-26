import { DOCUMENT, inject, Signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslocoService } from '@jsverse/transloco';
import { PublicNeed, PublicShift, Unit } from 'api';
import { Formats } from 'ui';

export type Translate = (key: string, values?: object) => string;
type When = Pick<PublicShift, 'starts_at' | 'ends_at' | 'timezone'>;

/** The dates are in the shelter's time zone, because that is where people come. */
function formatsOf(timezone: string): Formats {
  return new Formats('en', timezone);
}

function hours(t: Translate, shift: When): object {
  const formats = formatsOf(shift.timezone);
  return { from: formats.time(shift.starts_at), to: formats.time(shift.ends_at) };
}

/** Sat 26 Dec, 17:00 to 20:00 */
export function shortWhen(t: Translate, shift: When): string {
  const formats = formatsOf(shift.timezone);
  const day = formats.shortDate(formats.isoDay(shift.starts_at));
  return t('when', { day, ...hours(t, shift) });
}

/** Sat 26 Dec */
export function shortDay(shift: When): string {
  const formats = formatsOf(shift.timezone);
  return formats.shortDate(formats.isoDay(shift.starts_at));
}

/** Saturday 26 December, 17:00 to 20:00 */
export function longWhen(t: Translate, shift: When): string {
  const day = formatsOf(shift.timezone).day(shift.starts_at);
  return t('when', { day, ...hours(t, shift) });
}

export function placesLeft(t: Translate, n: number): string {
  return t(n === 1 ? 'shift.place' : 'shift.places', { n });
}

/** "20 kg", "25" or "1 pair" */
export function amount(t: Translate, n: number, unit: Unit): string {
  if (unit === 'pieces') return String(n);
  return `${n} ${t(`unit.${n === 1 ? 'one' : 'many'}.${unit}`)}`;
}

export function neededText(t: Translate, need: PublicNeed): string {
  const needed = amount(t, need.needed, need.unit);
  return t('needs.text', { needed, promised: need.promised });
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

export function language(): Signal<string> {
  const transloco = inject(TranslocoService);
  return toSignal(transloco.langChanges$, { initialValue: transloco.getActiveLang() });
}

/**
 * The web server writes the number into the page, so it is there without JavaScript and when
 * our API does not answer. Someone may need a bed.
 */
export function shelterPhone(): string {
  const meta = inject(DOCUMENT).querySelector('meta[name="shelter-phone"]');
  return meta?.getAttribute('content') ?? '';
}
