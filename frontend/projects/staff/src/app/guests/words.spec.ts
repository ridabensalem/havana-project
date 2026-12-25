import { Match, Suggestion } from 'api';
import english from '../../i18n/en.json';
import { Translate } from '../beds/sentences';
import { Formats } from '../formats';
import { badText, bedName, consentUntil, goodText, matchText } from './words';

const t: Translate = (key, values = {}) => {
  const text = key
    .split('.')
    .reduce<unknown>((part, name) => (part as Record<string, unknown>)[name], english);
  if (typeof text !== 'string') throw new Error(`No sentence for ${key}`);
  return text.replace(/{{(\w+)}}/g, (_, name: string) => String(values[name]));
};
const formats = new Formats('en', 'UTC');
const codes = (...all: string[]) => all.map((code) => ({ code, value: null }));
const bed = (more: Partial<Suggestion> = {}): Suggestion => ({
  beds: [{ bed: 'a', label: '1-07' }],
  room: 'Room 1',
  site: 'Harbour Street',
  elsewhere: false,
  ready: true,
  good: [],
  bad: [],
  ...more,
});

describe('Sentences for a new guest', () => {
  it('says who a match is and why', () => {
    const match: Match = {
      guest: '',
      nickname: 'Samy',
      birth_year: 1984,
      birth_year_about: true,
      speaks: 'Arabic',
      here: null,
      last_stay: { site: 'Linden House', on: '2026-12-02' },
      reasons: ['name_sounds_the_same', 'birth_year_close'],
    };
    expect(matchText(t, formats, match)).toBe(
      '“Samy”, born about 1984, speaks Arabic. Last stayed at Linden House on 2 December. ' +
        'The name sounds the same and the birth year is close.',
    );
    const unknown = { birth_year: null, speaks: '', last_stay: null, reasons: ['name_same'] };
    expect(matchText(t, formats, { ...match, ...unknown, here: 'waiting' })).toBe(
      '“Samy”. Waiting for a bed here now. The name is the same.',
    );
  });

  it('gives reasons for and against', () => {
    const near = bed({ good: codes('lower_bunk', 'near_toilets', 'quiet_spot') });
    expect(goodText(t, formats, near)).toBe('Lower bunk, close to the toilets, quiet corner.');
    expect(badText(t, near)).toBe('No drawbacks found.');
    const far = bed({
      elsewhere: true,
      site: 'Linden House',
      good: codes('lower_bunk', 'stayed_before'),
      bad: [{ code: 'minutes_away', value: '25' }],
    });
    expect(bedName(t, far)).toBe('Linden House 1-07');
    expect(goodText(t, formats, far)).toBe('Lower bunk. Possibly stayed there before.');
    expect(badText(t, far)).toBe('25 minutes away by van.');
    expect(goodText(t, formats, bed())).toBe('A bed in Room 1.');
  });

  it('names several beds in one room', () => {
    const beds = ['4-01', '4-02', '4-03'].map((label) => ({ bed: label, label }));
    const room = bed({ beds, room: 'Room 4', good: codes('family_together') });
    expect(bedName(t, room)).toBe('Room 4, 3 beds');
    expect(goodText(t, formats, room)).toBe(
      'Beds 4-01, 4-02 and 4-03. Room for families, everyone together.',
    );
  });

  it('has a sentence for every reason that the server can give', () => {
    const { reason } = english.newGuest.match;
    expect(Object.keys(reason)).toHaveLength(5);
    for (const code of ['cleaning', 'upper_bunk', 'another_shelter', 'not_family_room']) {
      expect(badText(t, bed({ bad: codes(code) }))).toMatch(/^[A-Z].*\.$/);
    }
  });

  it('says until when something is shared', () => {
    const option = {
      purpose: 'health_details',
      recipient: 'partner_clinic',
      ends_on: '2027-01-25',
    } as const;
    expect(consentUntil(t, formats, option, false)).toBe('Not shared');
    expect(consentUntil(t, formats, option, true)).toBe('Until 25 January');
    expect(consentUntil(t, formats, { ...option, ends_on: null }, true)).toBe('While staying');
  });
});
