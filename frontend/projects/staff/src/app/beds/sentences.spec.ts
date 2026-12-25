import { Waiting } from 'api';
import english from '../../i18n/en.json';
import { Formats } from '../formats';
import { insideSentence, Translate, whyLine } from './sentences';

const t: Translate = (key, values = {}) => {
  const text = key
    .split('.')
    .reduce<unknown>((part, name) => (part as Record<string, unknown>)[name], english);
  if (typeof text !== 'string') throw new Error(`No sentence for ${key}`);
  return text.replace(/{{(\w+)}}/g, (_, name: string) => String(values[name]));
};
const formats = new Formats('en', 'UTC');
const entry = (facts: Partial<Waiting>): Waiting => ({
  who: { id: '', name: '', type: 'guest' },
  fits: ['men'],
  source: null,
  since: null,
  coming_by_van: false,
  adults: null,
  children: null,
  ...facts,
});

describe('Sentences on the bed board', () => {
  const since = '2026-12-25T18:25:00Z';
  it.each<[Partial<Waiting>, string]>([
    [{ source: 'at_door', since }, 'Waiting at the door since 18:25'],
    [{ source: 'waiting_list', since }, 'Waiting list since 18:25'],
    [{ source: 'outreach', coming_by_van: true }, 'Outreach request, coming by van'],
    [{ adults: 2, children: 1, coming_by_van: true }, 'Two adults and a child, coming by van'],
    [{ adults: 1, children: 0 }, 'One adult'],
    [{ adults: 3, children: 4 }, '3 adults and 4 children'],
    [{}, 'Waiting for a bed'],
    [{ fits: [], source: 'at_door', since }, 'Waiting at the door since 18:25. Room not asked yet'],
  ])('%o is "%s"', (facts, sentence) => {
    expect(whyLine(t, formats, entry(facts))).toBe(sentence);
  });

  it('writes a family name inside a sentence', () => {
    expect(insideSentence({ id: '', type: 'household', name: 'The Haddad family' })).toBe(
      'the Haddad family',
    );
    expect(insideSentence({ id: '', type: 'guest', name: 'The Duke' })).toBe('The Duke');
  });

  it('uses the time zone of the shelter, not of the computer', () => {
    const late = '2026-12-25T23:30:00Z';
    expect(formats.day(late)).toBe('Friday 25 December');
    const berlin = new Formats('en', 'Europe/Berlin');
    expect([berlin.day(late), berlin.time(late)]).toEqual(['Saturday 26 December', '00:30']);
    expect(formats.temperature(-7)).toBe('−7°');
  });
});
