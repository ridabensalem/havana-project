import { insideSentence, Translate } from '../beds/sentences';
import { Formats } from '../formats';
import { Person } from './arrivals-store';

const MINUTE = 60_000;

/** The second line under a name: "At the desk" or "Moving to a new flat". */
export function noteText(t: Translate, formats: Formats, { arrival, departure }: Person): string {
  if (arrival) return t(arrival.by_van ? 'arrivals.byVan' : 'arrivals.atDesk');
  if (!departure) return '';
  if (departure.leaves_on && departure.going_to) {
    return t(`arrivals.plan.${departure.going_to}`);
  }
  return t('arrivals.stayingSince', { day: formats.dayOfMonth(departure.since) });
}

/** The second line under a bed: "Hold ends in 9 min" or "Leaves today". */
export function whenText(t: Translate, formats: Formats, person: Person, now: string): string {
  const { arrival, departure } = person;
  if (departure) {
    if (!departure.leaves_on) return t('arrivals.noPlan');
    const [planned, today] = [formats.date(departure.leaves_on), formats.dayOfMonth(now)];
    return planned === today ? t('arrivals.leavesToday') : t('arrivals.planned', { day: planned });
  }
  if (!arrival) return '';
  if (arrival.hold_ended) return t('arrivals.holdEnded');
  if (arrival.ends_at) {
    const left = Math.ceil((Date.parse(arrival.ends_at) - Date.parse(now)) / MINUTE);
    return t('arrivals.holdEnds', { n: Math.max(left, 0) });
  }
  return arrival.expected_at
    ? t('arrivals.expected', { time: formats.time(arrival.expected_at) })
    : '';
}

export const nameOf = (person: Person) => insideSentence(person.who);
