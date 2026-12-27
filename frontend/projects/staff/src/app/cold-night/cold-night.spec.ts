import { Rider } from 'api';
import { draw, nextHour } from './hours';
import { bedsNeeded, timeOf } from './ride';

const night = (...degrees: number[]) =>
  degrees.map((temperature, hour) => ({ at: `hour ${hour}`, temperature }));

describe('The temperature chart', () => {
  it('goes from 0 to -8 on the night of the design', () => {
    const { lines, hours, coldest } = draw(night(-3, -7, -1.8), false);
    expect(lines.map((line) => line.degrees)).toEqual([0, -2, -4, -6, -8]);
    expect(hours.map((hour) => hour.x)).toEqual([50, 365, 680]);
    expect(coldest).toBe(1);
  });

  it('makes room for a night that is colder or warmer', () => {
    for (const degrees of [
      [-3, -19],
      [6, -7],
      [12, 9],
    ]) {
      const { lines, hours } = draw(night(...degrees), false);
      expect(lines[0]?.degrees).toBeGreaterThanOrEqual(Math.max(...degrees));
      expect(lines.at(-1)?.degrees).toBeLessThanOrEqual(Math.min(...degrees));
      for (const { y } of hours) {
        expect(y).toBeGreaterThanOrEqual(20);
        expect(y).toBeLessThanOrEqual(212);
      }
    }
  });

  it('runs from right to left in Arabic, and so do the arrow keys', () => {
    expect(draw(night(-3, -7), true).hours.map((hour) => hour.x)).toEqual([810, 180]);
    expect(nextHour('ArrowRight', 3, 16, false)).toBe(4);
    expect(nextHour('ArrowRight', 3, 16, true)).toBe(2);
    expect(nextHour('ArrowUp', 3, 16, true)).toBe(4);
  });

  it('stops at both ends', () => {
    expect(nextHour('ArrowLeft', 0, 16, false)).toBe(0);
    expect(nextHour('End', 0, 16, false)).toBe(15);
    expect(nextHour('ArrowRight', 15, 16, false)).toBe(15);
    expect(nextHour('Tab', 3, 16, false)).toBeNull();
  });
});

describe('A ride', () => {
  it('reads a time the way people type it', () => {
    expect(['19:10', '1910', '7.05', ' 0:30 '].map(timeOf)).toEqual([
      ...['19:10', '19:10', '07:05', '00:30'],
    ]);
    expect(['', '25:00', '19:75', 'soon'].map(timeOf)).toEqual(['', '', '', '']);
  });

  it('needs no free bed for someone who has one held there', () => {
    const person = (held_at: string | null) => ({ bed_held: !!held_at, held_at }) as Rider;
    const people = [person(null), person('Linden House')];
    expect(bedsNeeded(people, 'Linden House')).toBe(1);
    expect(bedsNeeded(people, 'Harbour Street')).toBe(2);
  });
});
