import { ForecastNight, ForecastShelter } from 'api';
import { fill } from 'ui';
import en from '../../i18n/en.json';
import { rangeBar, rangeText } from './next-nights';

const t = (key: string, values: Record<string, unknown> = {}): string =>
  fill(en.forecast[key.split('.')[1] as keyof typeof en.forecast], values, 'en');
const night = (low: number, high: number): ForecastNight => ({
  ...{ night: '2026-12-25', low, high, likely: low },
});
const shelter = (beds: number, ...nights: ForecastNight[]): ForecastShelter => ({
  ...{ slug: 'here', name: 'Here', beds, few_guests: false, nights },
  ...{ uses_model: true, model_error: 1, same_night_error: 2 },
});

describe('the forecast in words and bars', () => {
  it('is a range, or one number when both ends are the same', () => {
    expect(rangeText(t, night(18, 21))).toBe('18 to 21 people');
    expect(rangeText(t, night(24, 24))).toBe('24 people');
  });

  it('fits on the line, also with more people than beds', () => {
    const here = shelter(30, night(15, 30), night(30, 60));
    expect(rangeBar(night(15, 30), here)).toEqual({ from: 25, width: 25, beds: 50 });
    const last = rangeBar(night(60, 60), here);
    expect(last.from + last.width).toBeLessThanOrEqual(100);
    expect(last.width).toBe(2);
  });
});
