import { ColdNight, ShelterTonight, TeamTonight } from 'api';
import { Formats } from 'ui';
import { Translate } from '../beds/sentences';

type Plan = NonNullable<ColdNight['plan']>;

/** Who opened or closed the plan, when and why. */
export function planText(night: ColdNight, t: Translate, formats: Formats): string {
  const { plan } = night;
  if (!plan) {
    if (!night.readings.length) return t('tonight.plan.noForecast');
    const isCold = night.readings.some((hour) => hour.temperature <= night.opens_at);
    const degrees = formats.temperature(night.opens_at, 1);
    return t(isCold ? 'tonight.plan.soon' : 'tonight.plan.mild', { degrees });
  }
  const [name, by, at, reason] = facts(plan);
  const when = { time: formats.time(at), day: formats.dayName(at) };
  return by
    ? t(`tonight.plan.${name}By`, { ...when, name: by, reason })
    : t(`tonight.plan.${name}`, when);
}

function facts(plan: Plan): ['opened' | 'closed', string | null, string, string] {
  return plan.closed_at
    ? ['closed', plan.closed_by, plan.closed_at, plan.close_reason]
    : ['opened', plan.opened_by, plan.opened_at, plan.open_reason];
}

/** What a team does now, and if its phone has a connection. */
export function teamText(team: TeamTonight, t: Translate, formats: Formats): string {
  const { ride } = team;
  let text = t('tonight.team.outside');
  if (ride) {
    const words = { name: ride.first, count: ride.more, site: ride.site ?? '' };
    text = t(ride.more ? 'tonight.team.bringsMore' : 'tonight.team.brings', words);
  } else if (team.hands_out.length) {
    const things = team.hands_out.map((gift) => t('tonight.gift.' + gift));
    text = t('tonight.team.handsOut', { things: formats.list(things) });
  }
  if (!team.offline) return text;
  const phone = team.seen_at
    ? t('tonight.team.offline', { time: formats.time(team.seen_at) })
    : t('tonight.team.neverSeen');
  return `${text}. ${phone}`;
}

export function teamTime(team: TeamTonight, t: Translate, formats: Formats): string {
  if (team.ride) return t('tonight.team.arrives', { time: formats.time(team.ride.arrives_at) });
  return team.back_at ? t('tonight.team.back', { time: formats.time(team.back_at) }) : '';
}

/** Under the name of a shelter, and under its free beds. */
export function shelterText(shelter: ShelterTonight, t: Translate): [string, string] {
  const { extra } = shelter;
  const isOpen = !!extra?.ready;
  const rooms = shelter.protected
    ? t('tonight.shelter.protected')
    : isOpen
      ? t('tonight.shelter.opened', { place: extra.place, count: extra.ready })
      : t('tonight.shelter.regular');
  if (!extra) return [rooms, t('tonight.shelter.noSpace')];
  return isOpen
    ? [rooms, t('tonight.shelter.plus', { count: Math.max(extra.ready - extra.taken, 0) })]
    : [rooms, t('tonight.shelter.canOpen', { count: extra.at_most })];
}
