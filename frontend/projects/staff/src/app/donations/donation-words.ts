import { Goods, Unit } from 'api';
import { Formats } from 'ui';
import { Translate } from '../beds/sentences';
import { money } from '../homes/home-words';

const PROBLEMS = ['not_enough', 'no_promise', 'brought_already'];

export function giftProblem(code: string): string {
  return 'donations.problem.' + (PROBLEMS.includes(code) ? code : 'other');
}

/** "5 blankets" or "5 kg of red lentils" */
export function goodsText(
  t: Translate,
  formats: Formats,
  goods: { what: string; amount: number; unit: Unit },
): string {
  const what = goods.what.charAt(0).toLowerCase() + goods.what.slice(1);
  const number = formats.number(goods.amount);
  if (goods.unit === 'pieces') return t('donations.pieces', { amount: number, what });
  const values = { amount: number, n: goods.amount };
  return t('donations.of', { amount: t('kitchen.unit.amount.' + goods.unit, values), what });
}

/** "25 euros" or "5 blankets" */
export function giftText(
  t: Translate,
  formats: Formats,
  gift: { cents: number | null; goods: Goods | null },
): string {
  return gift.goods ? goodsText(t, formats, gift.goods) : money(t, formats, gift.cents ?? 0);
}
