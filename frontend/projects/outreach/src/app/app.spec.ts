import en from '../i18n/en.json';
import { Box } from './store/cards';
import { boxWords, pinProblem, whereItDiffers } from './words';
import { Formats } from 'ui';

const lookup = (key: string, values: Record<string, unknown> = {}): string => {
  const found = key.split('.').reduce<unknown>((at, part) => (at as never)?.[part], en);
  if (typeof found !== 'string') throw new Error(`No words for ${key}`);
  return found.replace(/{{(\w+)}}/g, (_, name: string) => String(values[name]));
};
const words = (box: Box) =>
  boxWords(lookup, new Formats('en', 'UTC'), box, ['hot_drink', 'blanket']);

describe('What a state box says', () => {
  const at = '2026-12-25T18:40:00Z';
  const bed = { site: 'Harbour Street', label: '1-03', until: at };
  const others: Box[] = [
    { kind: 'bed-unsent' },
    { kind: 'gifts-unsent' },
    { kind: 'change-unsent' },
    { kind: 'conflict' },
    { kind: 'rejected', problem: 'place_missing' },
    { kind: 'gifts-sent' },
    { kind: 'declined' },
    { kind: 'closed' },
    { kind: 'sent', at, ride: null },
    { kind: 'was-held', ...bed },
    { kind: 'lapsed', until: at },
  ];

  it.each(others)('$kind never looks confirmed', (box) => {
    const { look, title, text } = words(box);
    expect(look).not.toBe('yes');
    expect(`${title} ${text}`.replace('No bed is confirmed yet', '')).not.toMatch(/confirmed/i);
  });

  it.each(others.slice(0, 5))('$kind is dashed, because it is only on this phone', (box) => {
    expect(words(box).look).toBe('wait');
  });

  it('is yellow only for a bed that the server confirmed', () => {
    const { look, title, text } = words({ kind: 'confirmed', ...bed });
    expect([look, title]).toEqual(['yes', 'Bed confirmed']);
    expect(text).toBe('Harbour Street, bed 1-03, held until 18:40');
  });

  it('names what was given', () => {
    expect(words({ kind: 'gifts-unsent' }).title).toBe('Tea and blanket, not sent yet');
  });
});

it('shows which part of a place differs', () => {
  const [mine, theirs] = ['Bus station, north door', 'Bus station, ticket hall'];
  expect(whereItDiffers(mine, theirs)).toEqual({ same: 'Bus station, ', other: 'north door' });
  expect(whereItDiffers(mine, mine)).toEqual({ same: mine, other: '' });
});

it.each([
  ['482915', '482915', null],
  ['48291', '48291', 'six'],
  ['48291a', '48291a', 'six'],
  ['111111', '111111', 'easy'],
  ['123456', '123456', 'easy'],
  ['482915', '482916', 'different'],
])('checks a new PIN %s', (pin, again, problem) => {
  expect(pinProblem(pin, again)).toBe(problem);
});
