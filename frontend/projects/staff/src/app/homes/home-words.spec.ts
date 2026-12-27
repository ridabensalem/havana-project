import { centsOf, fill, Formats } from 'ui';
import { HomeApplication, HomePage } from 'api';
import en from '../../i18n/en.json';
import { giftText, giftProblem, goodsText } from '../donations/donation-words';
import { homeFacts, homeLine, homeProblem, howFar, money, whoApplies } from './home-words';

const t = (key: string, values: Record<string, unknown> = {}): string => {
  const text = key
    .split('.')
    .reduce<unknown>((at, part) => (at as Record<string, unknown>)[part], en);
  return fill(String(text), values, 'en');
};
const formats = new Formats('en', 'UTC');
const home = {
  people: 1,
  floor: 0,
  step_free: true,
  heating: true,
  rent_cents: 48_000,
  free_from: '2027-01-04',
  landlord: 'Invented Homes',
  today: '2026-12-25',
} as HomePage;
const application = (more: Partial<HomeApplication> = {}): HomeApplication => ({
  id: 'one',
  case: 'case',
  guest: 'Rosa',
  visit_on: null,
  visited_on: null,
  sent_on: null,
  answer: 'none',
  answered_on: null,
  ...more,
});

describe('money', () => {
  it('is read to the cent, with a point or a comma', () => {
    expect(centsOf(' 480 ')).toBe(48_000);
    expect(centsOf('22.50')).toBe(2_250);
    expect(centsOf('22,5')).toBe(2_250);
    expect(centsOf('0.07')).toBe(7);
  });

  it('is never guessed', () => {
    for (const text of ['', '-5', '1,200', '12.345', '5 euros', '1e3', '.5'])
      expect(centsOf(text)).toBeNull();
  });

  it('is written without empty cents', () => {
    expect(money(t, formats, 48_000)).toBe('480 euros');
    expect(money(t, formats, 2_250)).toBe('22.50 euros');
    expect(money(t, formats, 100)).toBe('1 euro');
  });
});

describe('a home in words', () => {
  it('says in one line what matters', () => {
    expect(homeLine(t, formats, home, home.today)).toBe(
      'Flat for 1, ground floor. 480 euros a month. Free from 4 January',
    );
    expect(homeLine(t, formats, { ...home, free_from: '2026-12-01' }, home.today)).toContain(
      'Free now',
    );
  });

  it('always says whether there are stairs', () => {
    const [first] = homeFacts(t, formats, { ...home, floor: 5, step_free: false });
    expect(first).toBe('Flat for 1 person, floor 5. There are stairs.');
  });

  it('never calls an application accepted before the yes', () => {
    const sent = application({ visited_on: '2026-12-30', sent_on: '2027-01-02' });
    expect(howFar(t, formats, sent)).toContain('No answer yet');
    expect(whoApplies(t, formats, sent)).not.toMatch(/accept|yes/i);
    expect(whoApplies(t, formats, application())).toBe(t('homes.interested', { name: 'Rosa' }));
  });

  it('knows a sentence for every problem', () => {
    expect(t(homeProblem('home_taken'))).toBe(en.homes.problem.home_taken);
    expect(t(homeProblem('something new'))).toBe(en.homes.problem.other);
    expect(t(giftProblem('something new'))).toBe(en.donations.problem.other);
  });
});

describe('gifts in words', () => {
  it('counts pieces and measures the rest', () => {
    const kilos = { what: 'Red lentils', amount: 5, unit: 'kg' as const };
    expect(goodsText(t, formats, kilos)).toBe('5 kg of red lentils');
    const goods = { what: 'Blankets', amount: 5, unit: 'pieces' as const };
    expect(giftText(t, formats, { cents: null, goods })).toBe('5 blankets');
    expect(giftText(t, formats, { cents: 2_500, goods: null })).toBe('25 euros');
  });
});
