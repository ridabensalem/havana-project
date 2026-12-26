import { Gift, OutreachTonight, SyncProblem, TonightContact } from 'api';
import type { Entry } from './shift';

/** One state box on a card. Only `confirmed` may look confirmed, and only the server says it. */
export type Box =
  | { kind: 'bed-unsent' | 'gifts-unsent' | 'change-unsent' | 'conflict' }
  | { kind: 'rejected'; problem: SyncProblem | null }
  | { kind: 'gifts-sent' | 'declined' | 'closed' }
  | { kind: 'sent'; at: string | null; ride: TonightContact['ride'] }
  | { kind: 'confirmed' | 'was-held'; site: string; label: string; until: string | null }
  | { kind: 'lapsed'; until: string | null };

export interface Card {
  id: string;
  name: string;
  place: string;
  metAt: string;
  gave: readonly Gift[];
  boxes: readonly Box[];
}

/** Who already sleeps in a bed needs nothing more tonight, so they come last. */
const settled = ({ boxes: [box] }: Card) => Number(box?.kind === 'confirmed' && !box.until);

/** What the server knows, with what this phone has not sent yet on top. Newest first. */
export function cardsOf(
  tonight: OutreachTonight | null,
  entries: readonly Entry[],
  now: number,
): Card[] {
  const known = new Map((tonight?.contacts ?? []).map((contact) => [contact.id, contact]));
  const ids = new Set([...entries.map((entry) => entry.contact).reverse(), ...known.keys()]);
  const cards = [...ids].flatMap((id) => {
    const contact = known.get(id);
    const mine = entries.filter((entry) => entry.contact === id);
    const last = mine.filter((entry) => entry.kind === 'contact').at(-1);
    const words = last ?? contact;
    if (!words) return [];
    return {
      id,
      name: words.name,
      place: words.place,
      metAt: words.met_at,
      gave: words.gave,
      boxes: boxesOf(contact, mine, last, now),
    };
  });
  return cards.sort((a, b) => settled(a) - settled(b) || Date.parse(b.metAt) - Date.parse(a.metAt));
}

function boxesOf(
  contact: TonightContact | undefined,
  mine: readonly Entry[],
  last: Entry | undefined,
  now: number,
): Box[] {
  if (mine.some((entry) => entry.state === 'conflict')) return [{ kind: 'conflict' }];
  const refused = mine.find((entry) => entry.state === 'rejected');
  if (refused) return [{ kind: 'rejected', problem: refused.problem ?? null }];
  if (mine.some((entry) => entry.kind === 'ask_again')) return [{ kind: 'bed-unsent' }];
  if (last && (!contact || contact.wants_bed !== last.wants_bed)) {
    return [{ kind: last.wants_bed ? 'bed-unsent' : 'gifts-unsent' }];
  }
  if (!contact) return [];
  const answer = answerOf(contact, now);
  return last ? [answer, { kind: 'change-unsent' }] : [answer];
}

function answerOf({ bed, ride }: TonightContact, now: number): Box {
  const { status, until } = bed;
  const site = bed.site ?? '';
  const label = bed.label ?? '';
  switch (status) {
    case 'confirmed':
      // Without a connection this phone cannot know what happened after the hold ended.
      return until && Date.parse(until) <= now
        ? { kind: 'was-held', site, label, until }
        : { kind: 'confirmed', site, label, until };
    case 'sent':
      return { kind: 'sent', at: bed.asked_at, ride };
    case 'lapsed':
      return { kind: 'lapsed', until };
    case 'not_wanted':
      return { kind: 'gifts-sent' };
    default:
      return { kind: status };
  }
}
