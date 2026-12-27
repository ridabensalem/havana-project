import { MyShift, MyShifts, Receipt } from 'api';

const DINNER: MyShift = {
  code: 'serve-dinner',
  name: 'Serve dinner',
  starts_at: '2026-12-26T17:00:00Z',
  ends_at: '2026-12-26T20:00:00Z',
  timezone: 'UTC',
  site: 'Harbour Street',
  on_arrival: 'Ring the bell and ask for the kitchen',
  bring: null,
  cancelled: false,
};
const COOK: MyShift = {
  ...DINNER,
  code: 'cook',
  name: 'Cook for the shared table',
  starts_at: '2026-12-27T16:00:00Z',
  ends_at: '2026-12-27T21:00:00Z',
  bring: 'food_hygiene',
};
const CLOTHES: MyShift = {
  ...DINNER,
  code: 'clothes',
  name: 'Sort the clothes room',
  starts_at: '2026-12-28T18:00:00Z',
  ends_at: '2026-12-28T20:00:00Z',
  site: 'Linden House',
  on_arrival: 'Ring the bell at the front door',
};

/** `?draft=demo&state=...`: for the design check. Works only in demo mode. */
export function shifts(state: string | null): MyShifts {
  if (state === 'clash') {
    const news = { shift: 'Drive with an outreach team', outcome: 'clash' } as const;
    return { first_name: 'Mina', news, shifts: [DINNER, CLOTHES] };
  }
  const news = state === 'taken' ? ({ shift: COOK.name, outcome: 'taken' } as const) : null;
  return { first_name: 'Mina', news, shifts: [DINNER, COOK] };
}

/** Another gift paid the rest of the milk. */
export function partlyUsed(gift: Receipt): Receipt {
  return {
    ...gift,
    paid_for: [
      { what: '12 kg of rice', cents: 2_400, whole: true },
      { what: '20 litres of milk', cents: 1_200, whole: false },
    ],
  };
}
