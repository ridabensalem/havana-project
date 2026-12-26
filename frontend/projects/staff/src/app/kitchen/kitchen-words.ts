import { Delivery, MealDay, StockRow, StockStatus, Unit } from 'api';
import { IconName } from 'ui';
import { Translate } from '../beds/sentences';
import { Formats } from '../formats';

export const UNITS: readonly Unit[] = ['kg', 'litres', 'loaves', 'tins', 'pieces'];
/** Enough has no badge, so nothing pulls the eye there. */
export const BADGES: Partial<Record<StockStatus, IconName>> = {
  past_date: 'warning',
  running_low: 'warning',
  use_first: 'clock',
};
const PROBLEMS = [
  'already_used',
  'batch_has_other_date',
  'changed_meanwhile',
  'item_exists',
  'reason_needed',
];

export function problemKey(code: string): string {
  return 'kitchen.problem.' + (PROBLEMS.includes(code) ? code : 'other');
}

/** What someone typed, with a point or a comma. Null if it is not an amount. */
export function toAmount(text: string): number | null {
  const plain = text.trim().replace(',', '.');
  return /^\d{1,6}(\.\d{1,2})?$/.test(plain) ? Number(plain) : null;
}

/** "6 litres", "1 tin", or only "6" for things that we count one by one. */
export function amountText(t: Translate, formats: Formats, amount: number, unit: Unit): string {
  const n = formats.number(amount);
  if (unit === 'pieces') return n;
  return `${n} ${t(`kitchen.unit.${amount === 1 ? 'one' : 'many'}.${unit}`)}`;
}

export function lastsText(t: Translate, days: number | null): string {
  if (days === null) return t('kitchen.lasts.none');
  if (days === 0) return t('kitchen.lasts.tonight');
  return t(days === 1 ? 'kitchen.lasts.day' : 'kitchen.lasts.days', { n: days });
}

/** "Batch M-118. Use by 27 December. We expect 6 litres" */
export function expectText(t: Translate, formats: Formats, row: StockRow): string {
  const parts = [t('kitchen.batchIs', { code: row.code })];
  if (row.use_by) parts.push(t('kitchen.useByIs', { day: formats.date(row.use_by) }));
  parts.push(t('kitchen.weExpect', { amount: amountText(t, formats, row.amount, row.unit) }));
  return parts.join('. ');
}

/** "Batch B-301. Use by 26 December. From Corner bakery. Recorded by Tomas at 15:10" */
export function deliveryText(t: Translate, formats: Formats, item: Delivery): string {
  const parts = [t('kitchen.batchIs', { code: item.code })];
  const back = item.taken_back_at;
  if (item.use_by && !back) parts.push(t('kitchen.useByIs', { day: formats.date(item.use_by) }));
  if (item.from) parts.push(t('kitchen.from', { from: item.from }));
  parts.push(t('kitchen.recordedBy', { name: item.by, time: formats.time(item.at) }));
  if (back) {
    const sameDay = formats.isoDay(back) === formats.isoDay(item.at);
    const values = { time: formats.time(back), day: formats.dayOfMonth(back) };
    parts.push(t(sameDay ? 'kitchen.takenBack' : 'kitchen.takenBackOn', values));
  }
  return parts.join('. ');
}

export function cookText(t: Translate, day: MealDay): { cook: string; menu: string } {
  if (day.cook === 'nobody') {
    return { cook: t('kitchen.noSponsor'), menu: day.menu || t('kitchen.askOnSite') };
  }
  const cook = day.cook === 'sponsor' ? day.sponsor : t('kitchen.cook.our_kitchen');
  return { cook, menu: day.menu || t('kitchen.noMenu') };
}
