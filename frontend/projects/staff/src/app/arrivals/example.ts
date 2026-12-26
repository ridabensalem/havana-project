import { Api, Arrival, Arrivals, board as getBoard, suggestOtherBeds } from 'api';
import { LastRegistration } from '../guests/just-registered';
import { ArrivalsStore } from './arrivals-store';

/**
 * `?draft=demo&state=...`: states that are hard to reach on purpose, for the design check.
 * It starts from the real demo evening and works only in demo mode.
 */
export async function show(
  store: ArrivalsStore,
  last: LastRegistration,
  api: Api,
  site: string,
  state: string | null,
): Promise<void> {
  if (state === 'load-failed') {
    store.pose({ failed: true });
    return;
  }
  const lists = await store.read(site);
  const emil = lists.check_in.find((entry) => entry.who.name === 'Emil');
  if (!emil) {
    store.pose({ lists });
    return;
  }
  const changed = (more: Partial<Arrival>): Arrivals => ({
    ...lists,
    check_in: lists.check_in.map((entry) => (entry === emil ? { ...entry, ...more } : entry)),
  });
  const find = async () =>
    (await api.invoke(suggestOtherBeds, { slug: site, who_id: emil.who.id })).suggestions;
  switch (state) {
    case 'choose-bed':
      store.pose({ lists, other: { suggestions: await find() } });
      break;
    case 'no-other-bed':
      store.pose({ lists, other: { suggestions: [] } });
      break;
    case 'hold-ended':
      store.pose({ lists: changed({ hold_ended: true }) });
      break;
    case 'bed-taken':
      store.pose({
        lists: changed({ hold_ended: true, bed: null }),
        other: {
          suggestions: await find(),
          lost: { bed: emil.bed?.label ?? '', code: 'bed_taken' },
          checkingIn: true,
        },
      });
      break;
    case 'food-needs':
      store.pose({
        lists: changed({
          steps: [...emil.steps, 'food_needs_asked'],
          food: { needs: ['no_pork', 'no_nuts'], agreed: false },
        }),
      });
      break;
    case 'no-connection':
      store.pose({ lists, offline: true, tick: 'warm_clothes_offered' });
      break;
    case 'not-confirmed':
      store.pose({ lists, offline: true, unanswered: 'check-in' });
      break;
    case 'check-out-no-plan': {
      const { rooms } = await api.invoke(getBoard, { slug: site });
      const beds = rooms.flatMap((room) => room.beds);
      const kofi = beds.find((bed) => bed.allocation?.who.name === 'Kofi')?.allocation?.id;
      store.pose({ lists: await store.read(site, kofi), direction: 'out', selected: 'Kofi' });
      break;
    }
    case 'nobody-arriving':
      store.pose({ lists: { ...lists, check_in: [] } });
      break;
    case 'nobody-leaving':
      store.pose({ lists: { ...lists, check_out: [] }, direction: 'out' });
      break;
    case 'saved': {
      const minutes = (n: number) => new Date(Date.parse(lists.now) + n * 60_000).toISOString();
      const sami: Arrival = {
        ...emil,
        who: { type: 'guest', id: 'example', name: 'Sami' },
        bed: { id: 'example', label: '1-07' },
        ends_at: minutes(15),
        steps: [],
      };
      last.tell({
        name: 'Sami',
        held: { what: 'Bed 1-07', many: false, until: '18:55', bed: '', elsewhere: false },
        linkedTo: 'Samy',
        merge: 'example',
      });
      const held = lists.check_in.filter((entry) => entry.bed);
      const others = lists.check_in.filter((entry) => !entry.bed);
      store.pose({ lists: { ...lists, check_in: [...held, sami, ...others] }, selected: 'Sami' });
      break;
    }
    default:
      store.pose({ lists });
  }
}
