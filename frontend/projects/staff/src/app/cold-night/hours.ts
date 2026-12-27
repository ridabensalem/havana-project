import { Reading } from 'api';

export interface Hour {
  at: string;
  temperature: number;
  x: number;
  y: number;
}

export interface Drawing {
  hours: readonly Hour[];
  /** Lines across, from warm to cold. */
  lines: readonly { degrees: number; y: number }[];
  coldest: number;
  yOf: (degrees: number) => number;
}

export const WIDTH = 860;
const LEFT = 50;
const RIGHT = 680;
const TOP = 20;
const BOTTOM = 212;
const GAPS = 4;

/** Where everything is on the chart. In Arabic the night runs from right to left. */
export function draw(readings: readonly Reading[], isRightToLeft: boolean): Drawing {
  const degrees = readings.map((reading) => reading.temperature);
  // From 0 to −8, unless the night is warmer or colder than that.
  let step = 2;
  const top = () => Math.max(0, Math.ceil(Math.max(0, ...degrees) / step) * step);
  while (Math.min(0, ...degrees) < top() - step * GAPS) step += 1;
  const warmest = top();
  const yOf = (value: number) => TOP + ((warmest - value) * (BOTTOM - TOP)) / (step * GAPS);
  const apart = readings.length > 1 ? (RIGHT - LEFT) / (readings.length - 1) : 0;
  return {
    hours: readings.map((reading, place) => {
      const x = LEFT + place * apart;
      return {
        ...reading,
        x: isRightToLeft ? WIDTH - x : x,
        y: Math.round(yOf(reading.temperature)),
      };
    }),
    lines: Array.from({ length: GAPS + 1 }, (_, place) => {
      const value = warmest - place * step;
      return { degrees: value, y: yOf(value) };
    }),
    coldest: degrees.indexOf(Math.min(...degrees)),
    yOf,
  };
}

/** Which hour the keyboard goes to, or null for another key. Left is earlier, in Arabic later. */
export function nextHour(
  key: string,
  now: number,
  count: number,
  isRightToLeft: boolean,
): number | null {
  const later = isRightToLeft ? 'ArrowLeft' : 'ArrowRight';
  const earlier = isRightToLeft ? 'ArrowRight' : 'ArrowLeft';
  switch (key) {
    case later:
    case 'ArrowUp':
      return Math.min(now + 1, count - 1);
    case earlier:
    case 'ArrowDown':
      return Math.max(now - 1, 0);
    case 'Home':
      return 0;
    case 'End':
      return count - 1;
    default:
      return null;
  }
}
