import { money } from '../homes/home-words';
import { CopiedPerson, GuestCopy } from 'api';
import { Formats, isRightToLeft } from 'ui';
import { Translate } from '../beds/sentences';

const SPECIAL: Record<string, string> = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

/** Guests and staff typed these texts. In a file they must stay text. */
export const escaped = (text: string) => text.replace(/[&<>"']/g, (sign) => SPECIAL[sign] ?? '');

/** One page that opens in any browser and can be printed. It loads nothing from anywhere. */
export function copyFile(
  copy: GuestCopy,
  t: Translate,
  formats: Formats,
  language: string,
): string {
  const line = (label: string, value: string) =>
    value ? `<p><strong>${escaped(label)}:</strong> ${escaped(value)}</p>` : '';
  const list = (rows: readonly string[]) =>
    rows.length ? `<ul>${rows.map((row) => `<li>${escaped(row)}</li>`).join('')}</ul>` : '';
  const part = (heading: string, inside: string) =>
    `<h2>${escaped(heading)}</h2>${inside || `<p>${escaped(t('guestData.file.nothing'))}</p>`}`;
  const day = (moment: string) =>
    formats.date(formats.isoDay(moment)) + ' ' + year(formats, moment);
  const date = (iso: string) => `${formats.date(iso)} ${iso.slice(0, 4)}`;

  const person = (one: CopiedPerson) =>
    part(
      one.nickname,
      line(t('guestData.file.legalName'), one.legal_name) +
        line(t('guestData.file.earlierNames'), one.earlier_names.join(t('comma'))) +
        line(
          t('guestData.file.born'),
          one.birth_year
            ? t(one.birth_year_about ? 'guestData.file.about' : 'guestData.file.exactly', {
                year: one.birth_year,
              })
            : '',
        ) +
        line(t('guestData.file.speaks'), one.speaks) +
        line(
          t('newGuest.needs'),
          one.needs.map((need) => t('newGuest.need.' + need)).join(t('comma')),
        ) +
        line(
          t('guestData.file.food'),
          one.food_needs.map((need) => t('foodNeed.' + need)).join(t('comma')),
        ) +
        line(t('guestData.file.since'), day(one.written_down_at)) +
        `<h3>${escaped(t('guestData.file.consent'))}</h3>` +
        (list(
          one.consents.map((answer) =>
            t(answer.agreed ? 'guestData.file.yes' : 'guestData.file.no', {
              what: t('newGuest.consent.what.' + PURPOSES[answer.purpose]),
              who: t('guestData.file.who.' + answer.recipient),
              day: day(answer.answered_at),
              until: answer.ends_on ? t('guestData.file.until', { day: date(answer.ends_on) }) : '',
            }).trim(),
          ),
        ) || `<p>${escaped(t('guestData.file.nothing'))}</p>`),
    );

  const stays = copy.stays.map((stay) => {
    const going = stay.going_to ? t('arrivals.destination.' + stay.going_to) : '';
    const values = { site: stay.site, bed: stay.bed, from: day(stay.since) };
    const text = stay.until
      ? t('guestData.file.stay', { ...values, until: day(stay.until) })
      : t('guestData.file.stayNow', values);
    return going ? `${text} ${t('guestData.file.going', { where: going })}` : text;
  });

  const met = copy.met.map((one) => {
    const gifts = formats.list(one.gave.map((gift) => t('guestData.file.gift.' + gift)));
    const values = { day: day(one.met_at), place: one.place, name: one.name };
    const text = t('guestData.file.metAt', values);
    return gifts ? `${text} ${t('guestData.file.metGave', { gifts })}` : text;
  });

  const plans = copy.plans.map((plan) => {
    const goals = plan.goals.map((goal) => {
      const steps = goal.steps.map((step) => {
        if (step.done_on)
          return t('guestData.file.done', { text: step.text, day: date(step.done_on) });
        return step.due
          ? t('guestData.file.due', { text: step.text, day: date(step.due) })
          : step.text;
      });
      return `<h3>${escaped(t('cases.area.' + goal.area))}: ${escaped(goal.text)}</h3>${list(steps)}`;
    });
    const values = {
      site: plan.site,
      day: day(plan.started_at),
      stage: t('cases.stage.' + plan.stage),
    };
    const homes = plan.homes.map((home) => {
      const rent = money(t, formats, home.rent_cents);
      const lived = { address: home.address, from: date(home.starts_on), rent };
      const text = home.ended_on
        ? t('guestData.file.homeUntil', { ...lived, until: date(home.ended_on) })
        : t('guestData.file.home', lived);
      const helped = home.help.map((part) =>
        t('guestData.file.homeHelp', {
          part: money(t, formats, part.cents),
          day: date(part.until),
        }),
      );
      return [text, ...helped].join(' ');
    });
    const livedIn = homes.length
      ? `<h3>${escaped(t('guestData.file.homes'))}</h3>${list(homes)}`
      : '';
    return `<p>${escaped(t('guestData.file.plan', values))}</p>${goals.join('')}${livedIn}`;
  });

  const heading = t('guestData.file.heading', { name: copy.name });
  return `<!doctype html>
<html lang="${escaped(language)}" dir="${isRightToLeft(language) ? 'rtl' : 'ltr'}"><head><meta charset="utf-8"><title>${escaped(heading)}</title>
<meta name="viewport" content="width=device-width">
<style>body{font:17px/1.5 sans-serif;max-width:700px;margin:32px auto;padding:0 20px}h3{margin-bottom:0}</style>
</head><body><h1>${escaped(heading)}</h1>
<p>${escaped(t('guestData.file.made', { day: day(copy.made_at) }))}</p>
${copy.people.map(person).join('\n')}
${met.length ? part(t('guestData.file.met'), list(met)) : ''}
${part(t('guestData.file.stays'), list(stays))}
${part(t('cases.plan'), plans.join(''))}
<p>${escaped(t('guestData.file.notHere'))}</p>
</body></html>`;
}

const PURPOSES: Record<string, string> = {
  bed_and_stay_dates: 'bed_and_stay_dates',
  food_needs: 'food_needs_without_name',
  food_needs_without_name: 'food_needs_without_name',
  health_details: 'health_details',
};

const year = (formats: Formats, moment: string) => formats.isoDay(moment).slice(0, 4);
