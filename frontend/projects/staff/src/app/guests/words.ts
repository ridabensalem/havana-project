import { Formats } from 'ui';
import { ConsentOption, Match, Reason, Suggestion } from 'api';
import { Translate, whyLine } from '../beds/sentences';
import type { Relative } from './new-guest-store';

/** Reasons that read better as a sentence of their own. */
const OWN_SENTENCE: readonly string[] = ['stayed_before', 'family_together'];

const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1) + '.';

/** “Samy”, born about 1984, speaks Arabic. Last stayed at ... The name sounds the same ... */
export function matchText(t: Translate, formats: Formats, match: Match): string {
  const about = [t('newGuest.match.name', { name: match.nickname })];
  if (match.birth_year) {
    const key = match.birth_year_about ? 'bornAbout' : 'born';
    about.push(t(`newGuest.match.${key}`, { year: match.birth_year }));
  }
  if (match.speaks) about.push(t('newGuest.match.speaks', { language: match.speaks }));
  const parts = [about.join(t('comma')) + '.'];
  if (match.here) parts.push(t(`newGuest.match.${match.here}`));
  if (match.last_stay) {
    const { site, on } = match.last_stay;
    parts.push(t('newGuest.match.lastStay', { site, day: formats.date(on) }));
  }
  const reasons = match.reasons.map((code) => t(`newGuest.match.reason.${code}`));
  if (reasons.length) parts.push(sentence(formats.list(reasons)));
  return parts.join(' ');
}

export const keyOf = (suggestion: Suggestion) => suggestion.beds.map((bed) => bed.bed).join();

const labels = (suggestion: Suggestion) => suggestion.beds.map((bed) => bed.label);

/** Bed 1-07, Linden House 04, or Room 4, 3 beds */
export function bedName(t: Translate, suggestion: Suggestion): string {
  const { beds, elsewhere, room, site } = suggestion;
  if (beds.length > 1) {
    const where = elsewhere ? `${site}, ${room}` : room;
    return t('newGuest.beds.several', { room: where, n: beds.length });
  }
  const bed = labels(suggestion)[0];
  return elsewhere ? `${site} ${bed ?? ''}` : t('beds.bed', { bed });
}

export function goodText(t: Translate, formats: Formats, suggestion: Suggestion): string {
  const say = ({ code, value }: Reason) =>
    t(`newGuest.good.${code}`, { value, beds: formats.list(labels(suggestion)) });
  const together = suggestion.good.filter(({ code }) => !OWN_SENTENCE.includes(code)).map(say);
  const alone = suggestion.good.filter(({ code }) => OWN_SENTENCE.includes(code)).map(say);
  const all = [...(together.length ? [together.join(t('comma'))] : []), ...alone];
  if (!all.length) return t('newGuest.good.nothing', { room: suggestion.room });
  return all.map(sentence).join(' ');
}

export function badText(t: Translate, { bad }: Suggestion): string {
  if (!bad.length) return t('newGuest.bad.nothing');
  return sentence(
    bad.map(({ code, value }) => t(`newGuest.bad.${code}`, { value })).join(t('comma')),
  );
}

export function consentUntil(
  t: Translate,
  formats: Formats,
  option: ConsentOption,
  agreed: boolean,
): string {
  if (!agreed) return t('newGuest.consent.notShared');
  if (!option.ends_on) return t('newGuest.consent.whileStaying');
  return t('newGuest.consent.until', { day: formats.date(option.ends_on) });
}

export function relativeText(t: Translate, formats: Formats, person: Relative): string {
  if (person.waiting) return whyLine(t, formats, person.waiting);
  if (person.bed) return t('newGuest.family.hasBed', { bed: person.bed });
  return t(person.isChild ? 'newGuest.family.newChild' : 'newGuest.family.newAdult');
}
