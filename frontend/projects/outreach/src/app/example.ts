import { CurrentVersion, OutreachTonight, TonightContact } from 'api';
import type { Entry, Shift } from './store/shift';
import type { ShiftNote } from './store/vault';

/** The approved pages that need a certain moment. Loaded only in the demo. */
const on = (time: string) => `2026-12-25T${time}:00Z`;

const NOTE: ShiftNote = {
  id: 'shift',
  staff: 'example',
  team: 'Team Station',
  timezone: 'UTC',
  since: on('18:00'),
  demo: true,
  ahead: 0,
  salt: new Uint8Array(),
  proof: { iv: new Uint8Array(), data: new Uint8Array() },
  wrongTries: 0,
  waitUntil: 0,
};

type Words = Partial<Omit<TonightContact, 'bed'>> & { bed?: Partial<TonightContact['bed']> };
function contact(name: string, place: string, time: string, { bed, ...more }: Words) {
  const none = { status: 'sent' as const, site: null, label: null, until: null, asked_at: null };
  return {
    id: name,
    version: name,
    name,
    place,
    gave: [],
    wants_bed: true,
    met_at: on(time),
    changed_at: on(time),
    ride: null,
    ...more,
    bed: { ...none, ...bed },
  } satisfies TonightContact;
}

const scarf = (bed: Words['bed']) => contact('Woman, red scarf', 'Bus station', '18:34', { bed });
const TARIQ = contact('Tariq', 'Mill bridge', '18:26', {
  gave: ['hot_drink', 'blanket'],
  wants_bed: false,
  bed: { status: 'not_wanted' },
});
const EMRE = contact('Emre', 'Market hall', '18:02', {
  ride: { team: 'Team North', at: on('19:10') },
});
const PAVEL = contact('Pavel', 'Market hall', '17:40', {
  bed: { status: 'confirmed', site: 'Harbour Street', label: '1-03' },
});

function entry(
  number: number,
  words: Pick<Entry, 'name' | 'place' | 'state'> & Partial<Entry>,
): Entry {
  return {
    id: words.name,
    contact: words.name,
    kind: 'contact',
    number,
    at: on('18:51'),
    met_at: on('18:34'),
    base: null,
    before: [],
    gave: ['hot_drink', 'blanket'],
    wants_bed: true,
    ...words,
  };
}
const THEIRS: CurrentVersion = {
  version: 'theirs',
  name: 'Woman, red scarf',
  place: 'Bus station, ticket hall',
  gave: ['hot_drink'],
  wants_bed: true,
  changed_at: on('18:47'),
  changed_by: 'Lina P.',
  changed_by_team: 'Team North',
};
const TWO_PROBLEMS = [
  entry(1, {
    name: 'Tariq',
    place: 'Mill bridge',
    state: 'rejected',
    problem: 'place_missing',
    met_at: on('18:26'),
    wants_bed: false,
  }),
  entry(2, {
    name: 'Woman, red scarf',
    place: 'Bus station',
    state: 'conflict',
    current: THEIRS,
  }),
];

export function pose(shift: Shift, state: string): void {
  const evening: OutreachTonight = {
    staff: 'example',
    demo_worker: true,
    now: on('18:40'),
    timezone: 'UTC',
    team: 'Team Station',
    plan: { opened_at: on('16:00'), lowest_temperature: -7, lowest_at: '2026-12-26T02:00:00Z' },
    contacts: [],
  };
  const show = (
    contacts: TonightContact[],
    entries: readonly Entry[] = [],
    more: { state?: 'locked' | 'open'; counted?: number } = {},
  ) => {
    // The times of these pages lie after 18:40, and the clock of the phone goes on.
    const note = { ...NOTE, ahead: Date.parse(on('18:55')) - Date.now() };
    shift.pose({ note, tonight: { ...evening, contacts }, entries, ...more });
  };
  switch (state) {
    case 'answers':
      return show([
        scarf({
          status: 'confirmed',
          site: 'Harbour Street',
          label: '2-04',
          until: on('19:45'),
        }),
        contact('Lou', 'Mill bridge', '18:20', { bed: { status: 'declined' } }),
        contact('Idris', 'Old harbour', '17:10', {
          bed: { status: 'lapsed', until: on('18:30') },
        }),
        PAVEL,
      ]);
    case 'problems':
      return show([PAVEL], TWO_PROBLEMS);
    case 'unsent':
      return show([], TWO_PROBLEMS, { counted: 2, state: 'open' });
    case 'conflict':
      return show(
        [],
        [
          entry(1, {
            contact: 'example',
            name: 'Woman, red scarf',
            place: 'Bus station, north door',
            state: 'conflict',
            current: THEIRS,
          }),
        ],
      );
    case 'change':
      return show([
        {
          ...scarf({ asked_at: on('18:40') }),
          id: 'example',
          place: 'Bus station, north door',
          gave: ['hot_drink', 'blanket'],
        },
      ]);
    case 'open':
    case 'wrong':
      return show([], [], { state: 'locked', counted: 2 });
    case 'sent':
      return show([{ ...scarf({}), id: 'example' }]);
    case 'none':
    case 'empty':
    case 'choose':
      return show([]);
    default:
      return show([scarf({ asked_at: on('18:40') }), TARIQ, EMRE, PAVEL]);
  }
}
