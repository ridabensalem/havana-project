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
    return this.format(moment, { weekday: 'long', day: 'numeric', month: 'long' }).replace(',', '');
  }

  /** −7°, with a real minus sign */
  temperature(degrees: number): string {
    const round = new Intl.NumberFormat(this.locale(), { maximumFractionDigits: 0 });
    return round.format(degrees).replace('-', '−') + '°';
  }

  private format(moment: string, options: Intl.DateTimeFormatOptions): string {
    return new Intl.DateTimeFormat(this.locale(), { ...options, timeZone: this.timeZone }).format(
      new Date(moment),
    );
  }

  private locale(): string {
    return this.language === 'en' ? 'en-GB' : this.language;
  }
}
