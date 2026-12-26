import { EMPTY, mistakes } from './record-delivery';

const TODAY = '2026-12-25';
const good = { ...EMPTY, item: 'milk', amount: '20', useBy: '2027-01-04' };

describe('A delivery', () => {
  it('needs an item, an amount and a date, in the order of the page', () => {
    expect(Object.keys(mistakes(EMPTY, TODAY))).toEqual(['item', 'amount', 'useBy']);
    expect(mistakes(good, TODAY)).toEqual({});
  });

  it('may have no date if someone says so, but not a date that has passed', () => {
    expect(mistakes({ ...good, useBy: '', noDate: true }, TODAY)).toEqual({});
    expect(mistakes({ ...good, useBy: '2026-12-24' }, TODAY)).toEqual({
      useBy: 'kitchen.missing.passed',
    });
    expect(mistakes({ ...good, useBy: TODAY }, TODAY)).toEqual({});
  });

  it('asks more about something new', () => {
    const wrong = mistakes({ ...good, item: 'new', daily: '0' }, TODAY);
    expect(Object.keys(wrong)).toEqual(['name', 'daily']);
  });
});
