import type { Entry } from './shift';

/** The two records in design/demo-data.json that wait on the phone of the demo worker. */
export function examples(): Entry[] {
  const make = (number: number, at: string, words: Pick<Entry, 'name' | 'place' | 'gave'>) => ({
    ...words,
    id: crypto.randomUUID(),
    kind: 'contact' as const,
    number,
    at,
    contact: crypto.randomUUID(),
    base: null,
    before: [],
    met_at: at,
    wants_bed: false,
    state: 'waiting' as const,
    example: true,
  });
  return [
    make(1, '2026-12-25T18:26:00Z', {
      name: 'Tariq',
      place: 'Mill bridge',
      gave: ['hot_drink', 'blanket'],
    }),
    {
      ...make(2, '2026-12-25T18:34:00Z', {
        name: 'Woman, red scarf',
        place: 'Bus station',
        gave: [],
      }),
      wants_bed: true,
    },
  ];
}
