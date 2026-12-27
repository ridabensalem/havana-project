import { GuestCopy, People, PersonRow, ReportShelter } from 'api';
import { fill, Formats } from 'ui';
import en from '../../i18n/en.json';
import { copyFile } from '../guest-data/copy-file';
import { homeNumbers, topOf, waited } from '../reports/reports';
import { mistakes } from './add-person';
import { actionText, KNOWN_ACTIONS } from './audit-words';
import { nextCleanUp } from './keeping';
import { grouped, lastDay } from './people';
import { jobBody, NO_JOB } from './role-fields';
import { size } from './shelters';

const t = (key: string, values: Record<string, unknown> = {}): string => {
  const text = key
    .split('.')
    .reduce<unknown>((at, part) => (at as Record<string, unknown> | undefined)?.[part], en);
  if (typeof text !== 'string') throw new Error(`No words for ${key}`);
  return fill(text, values, 'en');
};
const TODAY = '2026-12-25';
const good = { ...NO_JOB, name: 'New', email: 'new@example.org', role: 'auditor' } as const;

describe('A new account', () => {
  it('names what is missing, in the order of the page', () => {
    const empty = { ...NO_JOB, name: ' ', email: 'no' };
    expect(Object.keys(mistakes(empty, TODAY))).toEqual(['name', 'email', 'role']);
    expect(mistakes(good, TODAY)).toEqual({});
  });

  it('needs a shelter only for work in one shelter', () => {
    expect(mistakes({ ...good, role: 'kitchen_lead' }, TODAY)).toHaveProperty('site');
    expect(mistakes({ ...good, role: 'kitchen_lead', site: 'here' }, TODAY)).toEqual({});
    // Someone chose a shelter first and then a role for all of them.
    expect(jobBody({ ...good, site: 'here' })).toEqual({
      role: 'auditor',
      site: null,
      until: null,
    });
  });

  it('cannot end before today', () => {
    expect(mistakes({ ...good, until: '2026-12-24' }, TODAY)).toHaveProperty('until');
    expect(mistakes({ ...good, until: TODAY }, TODAY)).toEqual({});
  });
});

describe('The list of staff', () => {
  const person = (name: string, site: string | null, more: Partial<PersonRow> = {}): PersonRow => ({
    id: name,
    name,
    email: `${name}@example.org`,
    ended_at: null,
    roles: [{ id: name, role: 'auditor', site, starts_at: '', ends_at: null }],
    ...more,
  });

  it('shows everyone who works once for each shelter, also those without a role', () => {
    const both = person('Two', 'a');
    const data: People = {
      now: '',
      timezone: 'UTC',
      sites: [
        { slug: 'a', name: 'A' },
        { slug: 'b', name: 'B' },
        { slug: 'c', name: 'C' },
      ],
      people: [
        { ...both, roles: [...both.roles, ...person('Two', 'b').roles] },
        person('Wide', null),
        person('Idle', null, { roles: [] }),
        person('Gone', 'a', { ended_at: '2026-12-01T00:00:00Z' }),
      ],
    };
    const shown = grouped(data, 'All', 'None').map((group) => [
      group.name,
      ...group.people.map((entry) => entry.person.name),
    ]);
    expect(shown).toEqual([
      ['A', 'Two'],
      ['B', 'Two'],
      ['All', 'Wide'],
      ['None', 'Idle'],
    ]);
  });

  it('names the last day of a role, not the moment after it', () => {
    expect(lastDay('2027-01-01T00:00:00Z')).toBe('2026-12-31T23:59:59.999Z');
  });
});

describe('Words', () => {
  it('exist for every action that the audit trail knows', () => {
    for (const action of KNOWN_ACTIONS) expect(actionText(t, action)).not.toBe('Something else');
    expect(actionText(t, 'role_given:case_worker')).toBe('Role given: case worker');
    expect(actionText(t, 'something_newer')).toBe('Something else');
  });

  it('count one thing and many things', () => {
    expect(size(t, 1, 1)).toBe('1 room, 1 bed');
    expect(size(t, 5, 30)).toBe('5 rooms, 30 beds');
    expect(nextCleanUp(t, 2, 1)).toBe('It deletes 2 guests and 1 case.');
    expect(nextCleanUp(t, 0, 0)).toBe('There is nothing to delete.');
  });
});

describe('Reports', () => {
  it.each([
    [42, 42, 'minutes'],
    [180, 3, 'hours'],
    [4 * 24 * 60, 4, 'days'],
  ])('say %i minutes in a unit that people use', (minutes, n, unit) => {
    expect(waited(minutes)).toEqual({ n, unit });
  });

  it('draw the dinners of all shelters on one scale, hidden ones too', () => {
    const shelter = (...dinners: (number | null)[]) =>
      ({
        columns: dinners.map((n) => ({ first: '', last: '', beds: n, dinners: n })),
      }) as unknown as ReportShelter;
    expect(topOf([shelter(31, null), shelter(12)])).toBe(35);
    expect(topOf([shelter(null)])).toBe(5);
    expect(topOf([])).toBe(5);
  });
});

describe('The copy for a guest', () => {
  const copy: GuestCopy = {
    name: '<img src=x>',
    made_at: '2026-12-25T18:40:00Z',
    timezone: 'UTC',
    people: [
      {
        nickname: '<img src=x>',
        legal_name: '',
        earlier_names: [],
        birth_year: 1980,
        birth_year_about: true,
        speaks: 'Spanish',
        is_child: false,
        needs: ['quiet_spot'],
        food_needs: ['vegetarian'],
        written_down_at: '2026-12-21T18:00:00Z',
        consents: [
          {
            purpose: 'food_needs_without_name',
            recipient: 'kitchen',
            agreed: true,
            answered_at: '2026-12-21T18:00:00Z',
            ends_on: null,
          },
        ],
      },
    ],
    stays: [
      { site: 'Here', bed: '1-01', since: '2026-12-21T18:00:00Z', until: null, going_to: '' },
    ],
    met: [
      { name: 'Red <b>', place: 'Here', met_at: '2026-12-21T17:00:00Z', gave: ['socks', 'coat'] },
    ],
    plans: [],
  };
  const file = copyFile(copy, t, new Formats('en', 'UTC'), 'en');

  it('keeps what people typed as text, and loads nothing', () => {
    expect(file).not.toContain('<img');
    expect(file).toContain('&lt;img src=x&gt;');
    expect(file).not.toMatch(/https?:|<script/);
  });

  it('says what it holds and what is not in it', () => {
    for (const words of ['about 1980', 'Quiet spot', 'Vegetarian', 'bed 1-01', 'yes to Food needs'])
      expect(file).toContain(words);
    expect(file).toContain('Red &lt;b&gt;. We gave: socks and a coat.');
    expect(file).toContain('A stay at a shelter with a secret address is not on this page.');
  });
});

describe('homes in the reports', () => {
  it('keeps a hidden number apart from zero', () => {
    const homes = { few_guests: false, moved_in: 9, still_home: null, days: 74 };
    expect(homeNumbers(homes).map((one) => one.n)).toEqual([9, null, 74]);
  });
});
