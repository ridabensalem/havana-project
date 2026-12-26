import { Api, deliveries, Deliveries, kitchen, Kitchen, StockRow } from 'api';
import { Fetched } from '../fetched';
import { Counted } from './count-stock';
import { DeliveryForm, EMPTY } from './record-delivery';

/**
 * `?draft=demo&state=...`: states that are hard to reach on purpose, for the design check.
 * They start from the real demo evening and work only in demo mode.
 */
export async function kitchenPage(
  api: Api,
  slug: string,
  page: Fetched<Kitchen>,
  state: string | null,
  tell: (news: { key: string; values: Record<string, number> }) => void,
): Promise<void> {
  if (state === 'load-failed') {
    page.pose(null);
    return;
  }
  const data = await api.invoke(kitchen, { slug });
  switch (state) {
    case 'few-guests':
      page.pose({
        ...data,
        dinner: { ...data.dinner, guests_in: 5, expected: 1, spare: 3, cold_night: false },
        food_needs: { few_guests: true, counts: null },
      });
      break;
    case 'no-needs':
      page.pose({ ...data, food_needs: { few_guests: false, counts: [] } });
      break;
    case 'no-stock':
      page.pose({ ...data, stock: [] });
      break;
    case 'count-saved': {
      const now: Record<string, number> = { Milk: 4, Blankets: 9 };
      const stock = data.stock.map((row) => ({ ...row, amount: now[row.item] ?? row.amount }));
      page.pose({ ...data, stock });
      tell({ key: 'kitchen.countSaved', values: { n: 3, changed: 2 } });
      break;
    }
    default:
      page.pose(data, state === 'no-connection');
  }
}

export function counted(rows: readonly StockRow[]): Partial<Record<string, Counted>> {
  const example: Record<string, Counted> = {
    Milk: { text: '4', reason: 'used' },
    Bread: { text: '18', reason: null },
    Blankets: { text: '9', reason: 'counted_wrong' },
  };
  return Object.fromEntries(
    rows.flatMap((row) => {
      const entry = example[row.item];
      return entry ? [[row.batch, entry]] : [];
    }),
  );
}

export async function delivery(
  api: Api,
  slug: string,
  page: Fetched<Kitchen>,
  state: string | null,
): Promise<{ form: DeliveryForm; offline: boolean }> {
  const data = await api.invoke(kitchen, { slug });
  page.pose(data);
  if (state === 'not-saved') {
    const item = data.items.find(({ name }) => name === 'Milk')?.id ?? '';
    const form = { ...EMPTY, item, amount: '20', code: 'M-121', useBy: '2027-01-04' };
    return { form, offline: true };
  }
  const more = {
    name: 'Oats',
    daily: '1',
    amount: '10',
    useBy: '2027-02-20',
    from: 'Corner bakery',
  };
  return { form: { ...EMPTY, item: 'new', ...more }, offline: false };
}

export async function noDeliveries(api: Api, slug: string, page: Fetched<Deliveries>) {
  const data = await api.invoke(deliveries, { slug });
  page.pose({ ...data, deliveries: [], older: false });
}
