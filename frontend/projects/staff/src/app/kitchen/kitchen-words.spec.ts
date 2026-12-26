import { Formats } from 'ui';
import { Delivery } from 'api';
import { amountText, deliveryText, lastsText, problemKey, toAmount } from './kitchen-words';

const t = (key: string, values?: object) => key + (values ? ' ' + JSON.stringify(values) : '');
const formats = new Formats('en', 'UTC');

describe('kitchen words', () => {
  it.each([
    ['12', 12],
    [' 2.5 ', 2.5],
    ['2,5', 2.5],
    ['0', 0],
    ['', null],
    ['-1', null],
    ['1.234', null],
    ['ten', null],
    ['1e3', null],
  ])('reads %j as an amount', (text, expected) => {
    expect(toAmount(text)).toBe(expected);
  });

  it('says how much and how long', () => {
    expect(amountText(t, formats, 6, 'litres')).toBe(
      'kitchen.unit.amount.litres {"amount":"6","n":6}',
    );
    expect(amountText(t, formats, 1, 'tins')).toBe('kitchen.unit.amount.tins {"amount":"1","n":1}');
    expect(amountText(t, formats, 6, 'pieces')).toBe('6');
    expect([null, 0, 1].map((days) => lastsText(t, days))).toEqual([
      'kitchen.lasts.none',
      'kitchen.lasts.tonight',
      'kitchen.lasts.days {"n":1}',
    ]);
  });

  it('says on which day a delivery was taken back, if it was another day', () => {
    const item: Delivery = {
      id: 'a',
      item: 'Rice',
      unit: 'kg',
      amount: 420,
      code: 'R-1',
      use_by: null,
      from: '',
      by: 'Tomas',
      at: '2026-12-23T09:05:00Z',
      taken_back_at: '2026-12-23T09:06:00Z',
    };
    expect(deliveryText(t, formats, item)).toContain('kitchen.takenBack {');
    const later = { ...item, taken_back_at: '2026-12-24T09:06:00Z' };
    expect(deliveryText(t, formats, later)).toContain('kitchen.takenBackOn');
  });

  it('has a plain sentence for a problem it does not know', () => {
    expect(problemKey('already_used')).toBe('kitchen.problem.already_used');
    expect(problemKey('refused')).toBe('kitchen.problem.other');
  });
});
