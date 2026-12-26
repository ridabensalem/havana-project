import { mistakes, ShiftForm } from './publish-shift';

const TODAY = '2026-12-25';
const good: ShiftForm = {
  name: 'Serve dinner',
  day: '2026-12-26',
  starts: '17:00',
  until: '20:00',
  places: '5',
  skill: '',
  onArrival: '',
};

describe('A new shift', () => {
  it('names what is missing, in the order of the page', () => {
    const empty = { ...good, name: ' ', day: '', starts: '', until: '', places: '' };
    expect(Object.keys(mistakes(empty, TODAY))).toEqual([
      'name',
      'day',
      'starts',
      'until',
      'places',
    ]);
    expect(mistakes(good, TODAY)).toEqual({});
  });

  it('is not in the past, but may end after midnight', () => {
    expect(mistakes({ ...good, day: '2026-12-24' }, TODAY)).toEqual({
      day: 'volunteers.missing.passed',
    });
    expect(mistakes({ ...good, starts: '22:00', until: '02:00' }, TODAY)).toEqual({});
  });

  it.each(['0', '101', '2.5', 'two'])('does not take %j people', (places) => {
    expect(mistakes({ ...good, places }, TODAY)).toHaveProperty('places');
  });
});
