import { BoardBed, BoardRoom, Waiting, Who } from 'api';
import { Formats } from '../formats';

export type Translate = (key: string, values?: Record<string, unknown>) => string;

/** "The Haddad family", but "for the Haddad family" inside a sentence. */
export function insideSentence(who: Who): string {
  return who.type === 'household' ? who.name.replace(/^The /, 'the ') : who.name;
}

export function tileLabel(t: Translate, { status, allocation }: BoardBed): string {
  if (!allocation) return t(`beds.tile.${status}`);
  if (status === 'occupied') return allocation.who.name;
  const isFamily = allocation.who.type === 'household';
  return t(isFamily ? 'beds.tile.heldFamily' : 'beds.tile.held', { name: allocation.who.name });
}

export function roomLine(t: Translate, room: BoardRoom): string {
  return t(`beds.kindInRoom.${room.kind}`, { room: room.name });
}

function people(t: Translate, adults: number, children: number): string {
  const grown = t(
    adults === 1
      ? 'beds.people.adult'
      : adults === 2
        ? 'beds.people.adults2'
        : 'beds.people.adults',
    { n: adults },
  );
  if (!children) return grown;
  const key = children === 1 ? 'withChild' : children === 2 ? 'withChildren2' : 'withChildren';
  return t(`beds.people.${key}`, { adults: grown, n: children });
}

/** Why someone needs a bed: "Waiting at the door since 18:25". */
export function whyLine(t: Translate, formats: Formats, entry: Waiting): string {
  let why: string;
  if (entry.source === 'outreach') why = t('beds.why.outreach');
  else if (entry.source && entry.since)
    why = t(`beds.why.${entry.source}`, { time: formats.time(entry.since) });
  else if (entry.adults) why = people(t, entry.adults, entry.children ?? 0);
  else why = t('beds.why.waiting');
  if (entry.coming_by_van) why = t('beds.why.byVan', { why });
  return entry.fits.length ? why : t('beds.why.roomNotAsked', { why });
}
