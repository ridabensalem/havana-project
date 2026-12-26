import { CasePlan, GoalShown, StepShown } from 'api';
import en from '../../i18n/en.json';
import { Formats } from '../formats';
import { aboutText, dayText, openedAt, stageNote, stepDate, summary } from './case-words';
import { toForm, toSave, withoutGoal } from './plan-form';
import { grouped } from './reminders';

const t = (key: string, values: Record<string, unknown> = {}): string => {
  const text = key
    .split('.')
    .reduce<unknown>((at, part) => (at as Record<string, unknown>)[part], en);
  return String(text).replace(/{{(\w+)}}/g, (_, name: string) => String(values[name]));
};
const formats = new Formats('en', 'UTC');
const step = (text: string, more: Partial<StepShown> = {}): StepShown => ({
  id: text,
  text,
  due: null,
  done_on: null,
  ...more,
});
const goal = (area: GoalShown['area'], ...steps: StepShown[]): GoalShown => ({
  area,
  text: 'A goal',
  steps,
});
const plan = (more: Partial<CasePlan> = {}): CasePlan => ({
  id: 'case',
  guest: 'Rosa',
  speaks: 'Spanish',
  site: { name: 'Here', timezone: 'UTC' },
  now: '2026-12-25T18:40:00Z',
  stay: { bed: '2-02', since: '2026-12-21T18:00:00Z', until: null },
  day: 5,
  stage: 'plan_made',
  version: 1,
  goals: [],
  team: [],
  colleagues: [],
  notes: [],
  opened_by: [],
  reading_until: null,
  ...more,
});

describe('Words about a case', () => {
  const due = '2026-12-30';
  const done = '2026-12-22';

  it('sums up a goal', () => {
    expect(summary(t, goal('papers', step('a', { done_on: done }), step('b')), 'Rosa')).toBe(
      '1 of 2 done',
    );
    expect(summary(t, goal('health', step('a', { due })), 'Rosa')).toBe('Not started');
    expect(summary(t, goal('family', step('a')), 'Rosa')).toBe('Rosa’s choice');
    expect(summary(t, goal('income'), 'Rosa')).toBe('No steps yet');
  });

  it('counts only real visits as visits', () => {
    const steps = [step('Visit Mill Lane 4', { due }), step('Call the landlord', { due })];
    expect(summary(t, goal('housing', ...steps), 'Rosa')).toBe('1 visit planned');
    const goals = [goal('housing', ...steps)];
    expect(stageNote(t, plan({ goals }), 'home_found')).toBe('One flat to visit');
    expect(stageNote(t, plan(), 'home_found')).toBe('No visits yet');
  });

  it('does not say that someone who left is still here', () => {
    const stay = { bed: '2-02', since: '2026-12-21T18:00:00Z', until: '2026-12-24T09:00:00Z' };
    expect(aboutText(t, formats, plan({ stay, speaks: '' }))).toBe(
      'Here. Arrived 21 December. Left 24 December.',
    );
    expect(dayText(t, 9)).toBe('Day 9');
  });

  it('writes dates as in the design', () => {
    expect(stepDate(t, formats, step('a', { due: '2026-12-28' }))).toBe('Mon 28 Dec');
    expect(stepDate(t, formats, step('a', { done_on: done }))).toBe('Done 22 Dec');
    const now = '2026-12-25T18:40:00Z';
    expect(openedAt(t, formats, '2026-12-25T17:12:00Z', now)).toBe('Today 17:12');
    expect(openedAt(t, formats, '2026-12-24T17:12:00Z', now)).toBe('24 Dec 17:12');
  });
});

describe('The plan form', () => {
  it('leaves done steps out and empty areas alone', () => {
    const goals = [goal('papers', step('Old', { done_on: '2026-12-22' }), step('Open'))];
    const form = toForm(plan({ goals }));
    expect(form).toHaveLength(5);
    expect(form[0]?.steps.map(({ text }) => text)).toEqual(['Open']);
    expect(toSave(form)).toEqual([
      { area: 'papers', text: 'A goal', steps: [{ id: 'Open', text: 'Open', due: null }] },
    ]);
  });

  it('finds steps that would be lost because their goal is empty', () => {
    const steps = [{ key: 'a', text: 'Go', due: '' }];
    expect(withoutGoal([{ area: 'health', text: ' ', steps }])).toBe('health');
    expect(withoutGoal([{ area: 'health', text: '', steps: [] }])).toBeNull();
  });
});

it('Reminders: today is not late, and seven days from now is this week', () => {
  const reminder = (due: string) => ({
    kind: 'step' as const,
    id: due,
    text: 'Go',
    area: 'papers' as const,
    due,
    case: 'case',
    guest: 'Rosa',
  });
  const items = ['2026-12-24', '2026-12-25', '2027-01-01', '2027-01-02'].map(reminder);
  expect(grouped('2026-12-25', items).map((g) => [g.name, g.items.length])).toEqual([
    ['late', 1],
    ['week', 2],
    ['later', 1],
  ]);
});
