import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import {
  Api,
  background,
  codeOf,
  CurrentVersion,
  Gift,
  inTime,
  isNoAnswer,
  OutreachTonight,
  SentAction,
  setSharedComputer,
  syncActions,
  SyncProblem,
  SyncResult,
} from 'api';
import { examples } from './examples';
import { StoredApp } from './stored-app';
import { ShiftNote, Vault } from './vault';

const TRY_EVERY = 30_000;
/** A phone often says "online" a moment before the connection works. */
const TRY_SOON = [1_000, 2_000, 4_000, 8_000];
const AT_ONCE = 50;
const KEEP_FOR = 24 * 60 * 60_000;
const TRIES = 5;
const WAIT = 60_000;
/** The demo has invented guests only, and must open by itself. */
const DEMO_PIN = '000000';

export interface ContactWords {
  name: string;
  place: string;
  gave: Gift[];
  wants_bed: boolean;
}

/** One action in the queue. `waiting` is the only state that is sent. */
export interface Entry extends ContactWords {
  id: string;
  kind: 'contact' | 'ask_again';
  number: number;
  at: string;
  contact: string;
  base: string | null;
  before: string[];
  met_at: string;
  state: 'waiting' | 'conflict' | 'rejected';
  problem?: SyncProblem | null;
  current?: CurrentVersion | null;
  /** One of the two examples of the demo. Never sent. */
  example?: boolean;
}

type TabNews = 'changed' | 'ended';
export type OpenAnswer = 'open' | 'wrong' | 'wait';

/** One shift on this phone: its records, its queue and its connection. */
@Injectable({ providedIn: 'root' })
export class Shift {
  private readonly api = inject(Api);
  private readonly vault = new Vault();
  private readonly app = inject(StoredApp);

  readonly state = signal<'starting' | 'none' | 'locked' | 'open'>('starting');
  readonly note = signal<ShiftNote | null>(null);
  readonly tonight = signal<OutreachTonight | null>(null);
  readonly entries = signal<readonly Entry[]>([]);
  /** The server answered the last time. Only then the page says "Connected". */
  readonly online = signal(navigator.onLine);
  /** The server does not know this person any more. The records stay on the phone. */
  readonly signedOut = signal(false);
  private readonly counted = signal(0);

  private readonly posed = signal(false);

  /** Every record that is only on this phone. Known before the PIN too. */
  readonly unsent = computed(() =>
    this.state() === 'open' ? this.entries().length : this.counted(),
  );
  readonly realUnsent = computed(() => this.entries().filter((entry) => !entry.example).length);
  /** Null once this phone can open the app without a connection. */
  readonly notStored = computed(() => {
    const state = this.app.state();
    return this.posed() || state === 'stored' ? null : state;
  });
  readonly needsPerson = computed(
    () =>
      new Set(
        this.entries()
          .filter((entry) => entry.state !== 'waiting')
          .map((entry) => entry.contact),
      ).size,
  );

  /** `now()` for the screen. It moves, because a held bed must stop looking confirmed. */
  readonly clock = computed(() => {
    this.ticks();
    return this.now();
  });
  private readonly ticks = signal(0);

  private busy: Promise<void> | null = null;
  private again = false;
  private soon: number[] = [];
  private sooner: ReturnType<typeof setTimeout> | undefined;
  private readonly tabs = 'BroadcastChannel' in globalThis ? new BroadcastChannel('shift') : null;

  constructor() {
    const back = () => void this.sync();
    const gone = () => {
      if (!this.posed()) this.online.set(false);
    };
    const shown = () => {
      if (document.visibilityState === 'visible') back();
    };
    const online = () => {
      this.soon = [...TRY_SOON];
      back();
    };
    globalThis.addEventListener('online', online);
    globalThis.addEventListener('offline', gone);
    document.addEventListener('visibilitychange', shown);
    const timer = setInterval(() => {
      this.ticks.update((n) => n + 1);
      back();
    }, TRY_EVERY);
    if (this.tabs) this.tabs.onmessage = ({ data }) => void this.hear(data as TabNews);
    inject(DestroyRef).onDestroy(() => {
      globalThis.removeEventListener('online', online);
      globalThis.removeEventListener('offline', gone);
      document.removeEventListener('visibilitychange', shown);
      clearInterval(timer);
      clearTimeout(this.sooner);
      this.tabs?.close();
    });
  }

  /** The app is open twice on this phone. Both must know the same records. */
  private async hear(news: TabNews): Promise<void> {
    if (news === 'ended') this.clear();
    else if (this.state() === 'open' && !this.posed()) {
      this.tonight.set(await this.vault.kept<OutreachTonight>());
      this.entries.set(await this.vault.queued<Entry>());
    }
  }

  /** The time of the server, as well as this phone knows it. */
  now(): number {
    return Date.now() + (this.note()?.ahead ?? 0);
  }

  /** What is on this phone? Deletes what is too old, also when nobody types the PIN. */
  async look(): Promise<void> {
    if (this.state() !== 'starting') return;
    await this.vault.forgetKeptBefore(Date.now() - KEEP_FOR);
    const note = await this.vault.note();
    if (!note) {
      this.state.set('none');
      return;
    }
    this.note.set(note);
    this.counted.set(await this.vault.count());
    this.state.set('locked');
    if (note.demo) await this.open(DEMO_PIN);
  }

  async begin(pin: string, tonight: OutreachTonight): Promise<void> {
    await this.start(pin, tonight, []);
  }

  async beginDemo(tonight: OutreachTonight): Promise<void> {
    await this.start(DEMO_PIN, tonight, examples());
  }

  private async start(
    pin: string,
    tonight: OutreachTonight,
    entries: readonly Entry[],
  ): Promise<void> {
    const note = await this.vault.create(pin, {
      staff: tonight.staff,
      team: tonight.team,
      timezone: tonight.timezone,
      since: tonight.now,
      demo: tonight.demo_worker,
      ahead: Date.parse(tonight.now) - Date.now(),
      wrongTries: 0,
      waitUntil: 0,
    });
    await this.vault.settle({
      remove: [],
      update: entries,
      kept: tonight,
      savedAt: Date.now(),
    });
    this.note.set(note);
    this.tonight.set(tonight);
    this.entries.set(entries);
    this.online.set(true);
    this.signedOut.set(false);
    this.state.set('open');
    void this.app.check();
    // This phone belongs to the team, so ten quiet minutes may not end the sign-in.
    const body = { shared_computer: false };
    this.api.invoke(setSharedComputer, { body }).catch(() => undefined);
    // Without this, a phone that is low on space may throw the records away.
    navigator.storage?.persist?.().catch(() => undefined);
  }

  async open(pin: string): Promise<OpenAnswer> {
    const note = this.note();
    if (!note) return 'wrong';
    if (note.waitUntil > Date.now()) return 'wait';
    if (!(await this.vault.open(pin, note))) {
      const wrongTries = note.wrongTries + 1;
      const change =
        wrongTries < TRIES
          ? { wrongTries, waitUntil: 0 }
          : { wrongTries: 0, waitUntil: Date.now() + WAIT };
      await this.vault.changeNote(change);
      this.note.set({ ...note, ...change });
      return change.waitUntil ? 'wait' : 'wrong';
    }
    await this.vault.changeNote({ wrongTries: 0, waitUntil: 0 });
    this.tonight.set(await this.vault.kept<OutreachTonight>());
    this.entries.set(await this.vault.queued<Entry>());
    this.state.set('open');
    void this.sync();
    return 'open';
  }

  /** The newest words for a record, from this phone or from the server. */
  wordsOf(contact: string): ContactWords | null {
    const found =
      this.entries()
        .filter((entry) => entry.contact === contact && entry.kind === 'contact')
        .at(-1) ?? this.tonight()?.contacts.find((item) => item.id === contact);
    if (!found) return null;
    const { name, place, gave, wants_bed } = found;
    return { name, place, gave: [...gave], wants_bed };
  }

  conflictOf(contact: string): { mine: Entry; theirs: CurrentVersion } | null {
    const mine = this.entries().filter((entry) => entry.contact === contact);
    const theirs = mine.filter((entry) => entry.state === 'conflict').at(-1)?.current;
    const last = mine.at(-1);
    return theirs && last ? { mine: last, theirs } : null;
  }

  /** Saves on this phone first, always. Gives the id of the record. */
  async write(words: ContactWords, contact: string = crypto.randomUUID()): Promise<string> {
    const mine = this.entries().filter((entry) => entry.contact === contact);
    const refused = mine.filter((entry) => entry.state === 'rejected');
    const before = mine.filter((entry) => entry.state !== 'rejected');
    const known = this.tonight()?.contacts.find((item) => item.id === contact);
    await this.add(
      words,
      contact,
      {
        // The version that the first unsent change started from, not one that came later.
        base: mine.length ? mine[0].base : (known?.version ?? null),
        before: before.map((entry) => entry.id),
      },
      refused,
    );
    return contact;
  }

  /** A person decides between two versions. The server keeps the other one in the history. */
  async choose(contact: string, side: 'mine' | 'theirs'): Promise<void> {
    const found = this.conflictOf(contact);
    if (!found) return;
    const { name, place, gave, wants_bed } = found[side];
    const mine = this.entries().filter((entry) => entry.contact === contact);
    await this.add(
      { name, place, gave: [...gave], wants_bed },
      contact,
      { base: found.theirs.version, before: mine.map((entry) => entry.id) },
      mine.filter((entry) => entry.state !== 'waiting'),
    );
    void this.sync();
  }

  async askAgain(contact: string): Promise<void> {
    const words = this.wordsOf(contact);
    if (!words || this.entries().some((entry) => entry.contact === contact)) return;
    await this.add(words, contact, { base: null, before: [] }, [], 'ask_again');
    void this.sync();
  }

  private async add(
    words: ContactWords,
    contact: string,
    after: Pick<Entry, 'base' | 'before'>,
    instead: readonly Entry[],
    kind: Entry['kind'] = 'contact',
  ): Promise<void> {
    const at = new Date(this.now()).toISOString();
    const met =
      this.entries().find((entry) => entry.contact === contact)?.met_at ??
      this.tonight()?.contacts.find((item) => item.id === contact)?.met_at;
    const note = this.note();
    const entry: Entry = {
      ...words,
      ...after,
      id: crypto.randomUUID(),
      kind,
      number: Math.max(0, ...this.entries().map((item) => item.number)) + 1,
      at,
      contact,
      met_at: met ?? at,
      state: 'waiting',
      ...(note?.demo && this.entries().some((item) => item.contact === contact && item.example)
        ? { example: true }
        : {}),
    };
    const remove = instead.map((item) => item.id);
    // On the screen at once, so that a second change right after it knows the first.
    this.entries.update((all) => [...all.filter((item) => !remove.includes(item.id)), entry]);
    await this.vault.settle({ remove, update: [entry] });
    this.tabs?.postMessage('changed' satisfies TabNews);
  }

  /** Sends what waits and fetches the answers. Calling it often is harmless. */
  sync(): Promise<void> {
    if (this.posed() || this.state() !== 'open' || this.signedOut()) return Promise.resolve();
    this.again = true;
    this.busy ??= this.sendUntilDone().finally(() => (this.busy = null));
    return this.busy;
  }

  /** Someone who asks while it is sending gets a second round, with what they just wrote. */
  private async sendUntilDone(): Promise<void> {
    while (this.again) {
      this.again = false;
      await this.send();
    }
  }

  private async send(): Promise<void> {
    const staff = this.note()?.staff ?? '';
    let more = true;
    while (more) {
      const waiting = this.entries().filter((entry) => entry.state === 'waiting' && !entry.example);
      const actions = waiting.slice(0, AT_ONCE).map(toSend);
      try {
        const answer = await inTime(
          this.api.invoke(syncActions, { body: { staff, actions } }, background()),
        );
        if (this.posed() || this.state() !== 'open') return;
        await this.settle(answer.results, answer.tonight);
        this.online.set(true);
        this.soon = [];
        void this.app.check();
      } catch (error) {
        this.explain(error);
        return;
      }
      more = waiting.length > AT_ONCE;
    }
  }

  private async settle(results: readonly SyncResult[], tonight: OutreachTonight): Promise<void> {
    const said = new Map(results.map((result) => [result.id, result]));
    const remove: string[] = [];
    const update: Entry[] = [];
    for (const entry of this.entries()) {
      const result = said.get(entry.id);
      if (!result) continue;
      if (result.result === 'applied' || result.result === 'already_applied') {
        remove.push(entry.id);
      } else {
        const { result: state, current, problem } = result;
        update.push({ ...entry, state, current, problem });
      }
    }
    // On the phone first. If that fails, the records stay and are sent again.
    await this.vault.settle({ remove, update, kept: tonight, savedAt: Date.now() });
    const ahead = Date.parse(tonight.now) - Date.now();
    await this.vault.changeNote({ ahead, team: tonight.team, timezone: tonight.timezone });
    this.note.update(
      (note) => note && { ...note, ahead, team: tonight.team, timezone: tonight.timezone },
    );
    const changed = new Map(update.map((entry) => [entry.id, entry]));
    this.entries.update((all) =>
      all
        .filter((entry) => !remove.includes(entry.id))
        .map((entry) => changed.get(entry.id) ?? entry),
    );
    this.tonight.set(tonight);
    if (remove.length || update.length) this.tabs?.postMessage('changed' satisfies TabNews);
  }

  private explain(error: unknown): void {
    const code = codeOf(error);
    if (isNoAnswer(error)) {
      this.online.set(false);
      const wait = this.soon.shift();
      clearTimeout(this.sooner);
      if (wait) this.sooner = setTimeout(() => void this.sync(), wait);
    } else if (code === 'not_authenticated' || code === 'someone_else' || code === 'no_role') {
      this.signedOut.set(true);
    } else this.online.set(false); // The server is not well. The records wait here.
  }

  /** After signing in again. False if the records on this phone belong to someone else. */
  async resume(tonight: OutreachTonight): Promise<boolean> {
    if (this.note()?.staff !== tonight.staff) return false;
    this.signedOut.set(false);
    await this.sync();
    return true;
  }

  /** Deletes everything from this phone. The caller has warned about unsent records. */
  async end(): Promise<void> {
    await this.vault.empty();
    this.clear();
    this.tabs?.postMessage('ended' satisfies TabNews);
  }

  private clear(): void {
    this.note.set(null);
    this.tonight.set(null);
    this.entries.set([]);
    this.counted.set(0);
    this.signedOut.set(false);
    this.state.set('none');
  }

  /** Shows an approved page with example data. Nothing is sent or stored. */
  pose(example: {
    note: ShiftNote;
    tonight: OutreachTonight;
    entries: readonly Entry[];
    counted?: number;
    state?: 'locked' | 'open';
  }): void {
    this.posed.set(true);
    this.note.set(example.note);
    this.tonight.set(example.tonight);
    this.entries.set(example.entries);
    this.counted.set(example.counted ?? 0);
    this.online.set(true);
    this.state.set(example.state ?? 'open');
  }
}

function toSend(entry: Entry): SentAction {
  const { id, kind, number, at, contact, base, before } = entry;
  const { name, place, gave, wants_bed, met_at } = entry;
  const action = { id, kind, number, at, contact };
  if (kind === 'ask_again') return action;
  return { ...action, base, before, name, place, gave, wants_bed, met_at };
}
