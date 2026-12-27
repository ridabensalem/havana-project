import { Api, AtHome, AtHomeResult, home, HomeApplication, HomePage, Homes, homes } from 'api';
import { Fetched } from '../fetched';

/** Invented, for the design check. Homes and Rosa come from the demo, Samuel exists only here. */
export async function homesPage(api: Api, page: Fetched<Homes>): Promise<void> {
  const data = await api.invoke(homes);
  const samuel = {
    ...{ id: 'example', guest: 'Samuel', address: 'Quay Street 2', starts_on: '2026-10-01' },
    ...{ help_until: '2027-03-31', next_visit: '2026-12-29' },
  };
  page.pose({ ...data, lived_in: [samuel] });
}

export async function homePage(
  api: Api,
  page: Fetched<HomePage>,
  ref: string,
  state: string | null,
): Promise<{ case: string; day: string; answering: string }> {
  const data = await api.invoke(home, { home_ref: ref });
  const posed = { case: '', day: '', answering: '' };
  const [first] = data.applications;
  if (state === 'applied') data.others = [{ sent_on: '2026-12-22' }];
  if (state === 'visit') {
    posed.case = data.guests[0]?.case ?? '';
    posed.day = '2027-01-04';
  }
  if (state === 'answer' && first) {
    data.applications = [{ ...first, visited_on: '2026-12-30', sent_on: '2027-01-02' }];
    posed.answering = first.id;
  }
  page.pose(data);
  return posed;
}

export async function moveInPage(api: Api, page: Fetched<HomePage>): Promise<void> {
  const data = await api.invoke(home, { home_ref: 'mill-lane-4' });
  const yes = { id: 'demo', answer: 'yes', answered_on: '2027-01-04' } as const;
  const first = data.applications[0] as HomeApplication;
  page.pose({ ...data, applications: [{ ...first, ...yes }] });
}

export function atHomePage(page: Fetched<AtHome>): void {
  const visit = (
    after: AtHome['visits'][number]['after'],
    planned_on: string,
    visited_on: string | null = null,
    result: AtHomeResult | null = null,
    note = '',
  ) => ({
    ...{ id: after, after, planned_on, visited_on, result, note },
    by: visited_on ? 'Amira S.' : '',
  });
  page.pose({
    ...{ id: 'example', case: 'example', guest: 'Samuel', address: 'Quay Street 2' },
    site: { name: 'Harbour Street', timezone: 'UTC' },
    ...{ now: '2026-12-25T18:40:00Z', today: '2026-12-25' },
    ...{ starts_on: '2026-10-01', ended_on: null, rent_cents: 48_000 },
    help: { cents: 18_000, until: '2027-03-31' },
    ...{ paid_cents: 54_000, paid_months: 3 },
    team: ['Amira S.', 'Jonas B.'],
    visits: [
      visit('week', '2026-10-08', '2026-10-08', 'home'),
      visit('month1', '2026-11-01', '2026-11-02', 'needs_help', 'the heating was broken'),
      visit('month3', '2026-12-29'),
      visit('month6', '2027-04-01'),
    ],
  });
}
