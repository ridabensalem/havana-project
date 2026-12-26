import { Board, BoardBed, Who } from 'api';
import { JustRegistered } from '../guests/just-registered';
import { BoardStore } from './board-store';

/** Changes one bed of the demo evening, and counts again. */
function withHeld(board: Board, label: string, who: Who): Board {
  const allocation = { id: '', who, since: board.now, ends_at: board.now };
  const held = (bed: BoardBed): BoardBed =>
    bed.label === label ? { ...bed, status: 'held', allocation } : bed;
  return {
    ...board,
    rooms: board.rooms.map((room) => ({ ...room, beds: room.beds.map(held) })),
    counts: { ...board.counts, free: board.counts.free - 1, held: board.counts.held + 1 },
    waiting: board.waiting.filter((entry) => entry.who.id !== who.id),
  };
}

/**
 * `?draft=demo&state=taken`: states that are hard to reach on purpose, for the design check.
 * It starts from the real demo evening and works only in demo mode.
 */
export async function show(
  store: BoardStore,
  site: string,
  state: string | null,
  tell: (result: JustRegistered) => void,
): Promise<void> {
  if (state === 'loading') return;
  if (state === 'load-failed') {
    store.pose({ failed: true });
    return;
  }
  const { board, coldPlan } = await store.read(site);
  const id = (label: string) =>
    board.rooms.flatMap((room) => room.beds).find((bed) => bed.label === label)?.id;
  const waiting = (name: string) => board.waiting.find((entry) => entry.who.name === name)?.who;
  const [sami, joel, haddad] = [waiting('Sami'), waiting('Joel'), waiting('The Haddad family')];
  switch (state) {
    case 'taken': {
      const family: Who = { type: 'household', id: 'example', name: 'Another family' };
      const later = withHeld(board, '4-01', family);
      store.pose({ board: later, coldPlan, selected: id('4-01'), taken: haddad });
      break;
    }
    case 'taken-none':
      if (!joel) break;
      store.pose({
        board: withHeld(board, '1-07', joel),
        coldPlan,
        selected: id('1-07'),
        taken: sami,
      });
      break;
    case 'saved':
      if (!sami) break;
      tell({
        name: 'Sami',
        held: { what: 'Bed 1-07', many: false, until: '18:55', bed: '', elsewhere: false },
        linkedTo: 'Samy',
        merge: 'example',
      });
      store.pose({ board: withHeld(board, '1-07', sami), coldPlan, selected: id('1-07') });
      break;
    case 'nobody-waiting':
      store.pose({ board: { ...board, waiting: [] }, coldPlan });
      break;
    case 'no-beds':
      store.pose({ board: { ...board, rooms: [] }, coldPlan });
      break;
    case 'no-connection':
      store.pose({ board, coldPlan, offline: true });
      break;
    case 'not-confirmed':
      store.pose({ board, coldPlan, offline: true, unanswered: sami });
      break;
    default:
      store.pose({ board, coldPlan });
  }
}
