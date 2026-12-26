import { describe, expect, it } from 'vitest';
import { fill } from './fill';
import { Formats } from './formats';

const BEDS =
  '{n, plural, zero {لا أسرّة} one {سرير واحد} two {سريران} few {{{n}} أسرّة} many {{{n}} سريرًا} other {{{n}} سرير}}';
const visible = (text: string) => text.replace(/[\u2066-\u2069]/g, '');

describe('fill', () => {
  it('puts values into a sentence, and nothing for a missing one', () => {
    expect(fill('Bed {{bed}}, {{ site }}.', { bed: '1-07', site: 'Harbour Street' }, 'en')).toBe(
      'Bed 1-07, Harbour Street.',
    );
    expect(fill('Hello {{name}}.', {}, 'en')).toBe('Hello .');
  });

  it('does not read what someone typed as a pattern', () => {
    expect(fill('{{name}} is here', { name: '{{site}} $& {n, plural, other {x}}' }, 'en')).toBe(
      '{{site}} $& {n, plural, other {x}} is here',
    );
  });

  it('knows one and many, and an exact number first', () => {
    const text = '{n, plural, =0 {No beds} one {1 bed} other {{{n}} beds}} here';
    expect([0, 1, 2].map((n) => fill(text, { n }, 'en'))).toEqual([
      'No beds here',
      '1 bed here',
      '2 beds here',
    ]);
  });

  it('counts two things in one sentence', () => {
    const text =
      '{a, plural, one {1 guest} other {{{a}} guests}}, {b, plural, one {1 case} other {{{b}} cases}}';
    expect(fill(text, { a: 1, b: 2 }, 'en')).toBe('1 guest, 2 cases');
  });

  it('knows the six forms of Arabic', () => {
    const said = [0, 1, 2, 3, 11, 100].map((n) => visible(fill(BEDS, { n }, 'ar')));
    expect(said).toEqual(['لا أسرّة', 'سرير واحد', 'سريران', '3 أسرّة', '11 سريرًا', '100 سرير']);
  });

  it('uses the singular for zero in French', () => {
    expect(fill('{n, plural, one {{{n}} lit} other {{{n}} lits}}', { n: 0 }, 'fr')).toBe('0 lit');
  });

  // Without this, a browser shows "سرير 1-07" as "سرير 07-1", which is another bed.
  it('keeps a bed number in its order inside an Arabic sentence', () => {
    expect(fill('سرير {{bed}}', { bed: '1-07' }, 'ar')).toBe('سرير \u20681-07\u2069');
    expect(fill('Bed {{bed}}', { bed: '1-07' }, 'en')).toBe('Bed 1-07');
  });
});

describe('Formats in Arabic and French', () => {
  const arabic = new Formats('ar', 'UTC');
  const french = new Formats('fr', 'UTC');
  const evening = '2026-12-25T18:40:00Z';

  it('writes the digits that are on the doors', () => {
    expect(arabic.time(evening)).toBe('18:40');
    expect(arabic.number(1234.5)).toBe('1,234.5');
    expect(arabic.day(evening)).toContain('25');
    expect(arabic.day(evening)).toContain('ديسمبر');
  });

  it('keeps the minus sign on the left of a temperature', () => {
    expect(arabic.temperature(-7)).toBe('\u2066−7°\u2069');
    expect(french.temperature(-7)).toBe('−7°');
  });

  it('writes French dates and lists', () => {
    expect(french.day(evening)).toBe('vendredi 25 décembre');
    expect(french.list(['thé', 'manteau', 'chaussettes'])).toBe('thé, manteau et chaussettes');
  });

  it('keeps each bed of an Arabic list together', () => {
    expect(arabic.list(['4-01', '4-02'])).toBe('\u20684-01\u2069 و\u20684-02\u2069');
  });
});
