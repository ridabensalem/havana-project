import { FreeHome, HomeApplication, HomePage } from 'api';
import { Formats } from 'ui';
import { Translate } from '../beds/sentences';

type Facts = Pick<
  FreeHome,
  'people' | 'floor' | 'step_free' | 'heating' | 'rent_cents' | 'free_from'
>;

const PROBLEMS = [
  'home_taken',
  'applies_already',
  'not_accepted',
  'changed_meanwhile',
  'not_yet',
  'other',
];

export function homeProblem(code: string): string {
  return 'homes.problem.' + (PROBLEMS.includes(code) ? code : 'other');
}

/** "480 euros" */
export function money(t: Translate, formats: Formats, cents: number): string {
  return t('money.text', { n: cents / 100, amount: formats.money(cents) });
}

export function floorText(t: Translate, floor: number): string {
  return t('homes.floor.' + (floor <= 3 ? String(floor) : 'more'), { floor });
}

export function freeText(t: Translate, formats: Formats, home: Facts, today: string): string {
  if (home.free_from <= today) return t('homes.freeNow');
  return t('homes.freeFrom', { day: formats.date(home.free_from) });
}

/** "Flat for 1, ground floor. 480 euros a month. Free from 4 January" */
export function homeLine(t: Translate, formats: Formats, home: Facts, today: string): string {
  const floor = floorText(t, home.floor);
  const place = !home.step_free ? '' : home.floor ? t('homes.withLift', { floor }) : floor;
  const flat = t('homes.flat', { n: home.people });
  return [
    place ? flat + t('comma') + place : flat,
    t('homes.month', { rent: money(t, formats, home.rent_cents) }),
    freeText(t, formats, home, today),
  ].join('. ');
}

/** The lines of the card about a home. */
export function homeFacts(t: Translate, formats: Formats, home: HomePage): string[] {
  const stairs = !home.step_free ? 'homes.stairs' : home.floor ? 'homes.lift' : 'homes.noStairs';
  const place = t('homes.flatFor', { n: home.people }) + t('comma') + floorText(t, home.floor);
  const rent = money(t, formats, home.rent_cents);
  return [
    `${place}. ${t(stairs)}`,
    t(home.heating ? 'homes.withHeating' : 'homes.withoutHeating', { rent }),
    `${freeText(t, formats, home, home.today)}.`,
    t('homes.landlord', { name: home.landlord }),
  ];
}

/** "Rosa visits on Wed 30 Dec", for the list of homes. */
export function whoApplies(t: Translate, formats: Formats, one: HomeApplication): string {
  const name = one.guest;
  if (one.answer === 'yes') return t('homes.accepted', { name });
  if (one.sent_on) return t('homes.applied', { name, day: formats.shortDate(one.sent_on) });
  if (one.visited_on) return t('homes.visited', { name, day: formats.shortDate(one.visited_on) });
  if (one.visit_on) return t('homes.visits', { name, day: formats.shortDate(one.visit_on) });
  return t('homes.interested', { name });
}

/** How far one application is, for the page of the home. */
export function howFar(t: Translate, formats: Formats, one: HomeApplication): string {
  if (one.answer === 'yes' && one.answered_on)
    return t('homes.line.yes', { day: formats.shortDate(one.answered_on) });
  if (one.sent_on) return t('homes.line.sent', { day: formats.shortDate(one.sent_on) });
  if (one.visited_on) return t('homes.line.visited', { day: formats.shortDate(one.visited_on) });
  if (one.visit_on) return t('homes.line.visits', { day: formats.shortDate(one.visit_on) });
  return t('homes.line.none');
}
