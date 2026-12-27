import { isolated, leftToRight } from './fill';

/** Dates, times and numbers, in the reader's language and the shelter's time zone. */
export class Formats {
  constructor(
    private readonly language: string,
    private readonly timeZone: string,
  ) {}

  /** 18:40 */
  time(moment: string): string {
    return this.format(moment, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  }

  /** Friday 25 December */
  day(moment: string): string {
    // Some browsers write "Friday, 25 December".
    return this.format(moment, { weekday: 'long', day: 'numeric', month: 'long' }).replace(
      /[,،]/,
      '',
    );
  }

  /** Friday */
  dayName(moment: string): string {
    return this.format(moment, { weekday: 'long' });
  }

  /** 25 March, from a date without a time */
  date(day: string): string {
    const options = { day: 'numeric', month: 'long', timeZone: 'UTC' } as const;
    return new Intl.DateTimeFormat(this.locale(), options).format(new Date(day));
  }

  /** Wednesday 30 December, from a date without a time */
  fullDate(day: string): string {
    const options = { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' } as const;
    const text = new Intl.DateTimeFormat(this.locale(), options).format(new Date(day));
    return text.replace(/[,،]/, '');
  }

  /** Fri 25, from a date without a time */
  weekday(day: string): string {
    const options = { weekday: 'short', day: 'numeric', timeZone: 'UTC' } as const;
    return new Intl.DateTimeFormat(this.locale(), options)
      .format(new Date(day))
      .replace(/[,،]/, '');
  }

  /** 17.5 */
  number(value: number): string {
    return new Intl.NumberFormat(this.locale(), { maximumFractionDigits: 2 }).format(value);
  }

  /** 480 or 22.50, from cents. The word for euros comes from the translated sentence. */
  money(cents: number): string {
    const digits = cents % 100 ? 2 : 0;
    const options = { minimumFractionDigits: digits, maximumFractionDigits: digits };
    return new Intl.NumberFormat(this.locale(), options).format(cents / 100);
  }

  /** 25 December, in the shelter's time zone */
  dayOfMonth(moment: string): string {
    return this.format(moment, { day: 'numeric', month: 'long' });
  }

  /** Mon 28 Dec, from a date without a time */
  shortDate(day: string): string {
    return this.short(day, { weekday: 'short' });
  }

  /** 22 Dec, from a date without a time */
  shorterDate(day: string): string {
    return this.short(day, {});
  }

  /** 2026-12-25, in the shelter's time zone */
  isoDay(moment: string): string {
    const options = { year: 'numeric', month: '2-digit', day: '2-digit' } as const;
    return new Intl.DateTimeFormat('en-CA', { ...options, timeZone: this.timeZone }).format(
      new Date(moment),
    );
  }

  private short(day: string, more: Intl.DateTimeFormatOptions): string {
    const options = { ...more, day: 'numeric', month: 'short', timeZone: 'UTC' } as const;
    return new Intl.DateTimeFormat(this.locale(), options)
      .format(new Date(day))
      .replace(/[,،]/, '');
  }

  /** a, b and c */
  list(items: readonly string[]): string {
    return new Intl.ListFormat(this.locale(), { type: 'conjunction' }).format(
      items.map((item) => isolated(item, this.language)),
    );
  }

  /** −7°, with a real minus sign. With one digit, −5.4° */
  temperature(degrees: number, digits: 0 | 1 = 0): string {
    const round = new Intl.NumberFormat(this.locale(), { maximumFractionDigits: digits });
    const number = round.format(Math.abs(degrees));
    const sign = Math.round(degrees * 10 ** digits) < 0 ? '−' : '';
    return leftToRight(`${sign}${number}°`, this.language);
  }

  private format(moment: string, options: Intl.DateTimeFormatOptions): string {
    return new Intl.DateTimeFormat(this.locale(), { ...options, timeZone: this.timeZone }).format(
      new Date(moment),
    );
  }

  private locale(): string {
    if (this.language === 'en') return 'en-GB';
    // The digits 0 to 9, because they are on the doors, the lockers and the clocks here.
    return this.language === 'ar' ? 'ar-u-nu-latn' : this.language;
  }
}

/** Cents from what someone typed, like 480, 22.50 or 22,50. Null if it is no amount of money. */
export function centsOf(text: string): number | null {
  const found = /^(\d{1,6})(?:[.,](\d{1,2}))?$/.exec(text.trim());
  if (!found) return null;
  return Number(found[1]) * 100 + Number((found[2] ?? '').padEnd(2, '0'));
}
