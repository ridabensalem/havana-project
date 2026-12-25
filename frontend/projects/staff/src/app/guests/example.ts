import { Board } from 'api';
import { NewGuestStore, relative } from './new-guest-store';

/** The example of the design. Sami is the first on the waiting list of the demo evening. */
function fill(store: NewGuestStore, board: Board): void {
  const sami = board.waiting.find((entry) => entry.who.name === 'Sami');
  if (sami) store.complete(sami.who.id);
  store.fits.set(sami?.fits ?? ['men']);
  store.nickname.set('Sami');
  store.birthYear.set('About 1985');
  store.speaks.set('Arabic, some English');
  store.needs.set(['lower_bunk']);
  store.agreed.set(['bed_and_stay_dates', 'food_needs_without_name']);
}

/**
 * `?draft=demo` opens the example, and `&state=...` the states that are hard to reach on
 * purpose, for the design check. It works only in demo mode.
 */
export async function show(
  store: NewGuestStore,
  site: string,
  state: string | null,
  openFamily: (name: string) => void,
): Promise<void> {
  if (state === 'empty' || state === 'no-nickname') {
    await store.open(site);
    if (state === 'no-nickname') await store.save(false);
    return;
  }
  await store.open(site, (board) => {
    fill(store, board);
    if (state !== 'family-linked') return;
    const mina = store.peopleHere().find((person) => person.nickname === 'Mina');
    if (mina) store.link(mina);
    store.link(relative(null, 'Nour', { isChild: true }));
  });
  if (!state) return;
  store.decide(false);
  const all = store.suggestions() ?? [];
  const [first, , third] = all;
  if (state === 'family-open') openFamily('Mina');
  if (state === 'bed-cleaning' && third) store.choose(third);
  if (state === 'bed-taken' && first) store.pose({ suggestions: all.slice(1), lost: first });
  if (state === 'no-bed-fits') store.pose({ suggestions: [] });
  if (state === 'not-saved') store.pose({ unanswered: true });
}
