import { computed, DestroyRef, effect, inject, Injectable, signal } from '@angular/core';
import {
  Api,
  background,
  Board,
  board as getBoard,
  checkDuplicates,
  ConsentOption,
  consentOptions,
  ConsentPurpose,
  Draft,
  Match,
  Need,
  registerGuest,
  Registered,
  Registration,
  RoomKind,
  suggestBeds,
  Suggestion,
  Waiting,
} from 'api';
import { codeOf, inTime, isNoAnswer } from '../answers';

export interface Relative {
  /** Someone who is already here, or null for a new guest. */
  guest: string | null;
  nickname: string;
  isChild: boolean;
  waiting: Waiting | null;
  bed: string | null;
}

export type Field = 'nickname' | 'birthYear' | 'why';
export type Problem = 'guest_has_bed' | 'two_families' | 'merged_again' | 'changed';

interface Asked {
  body: Registration;
  chosen: Suggestion | null;
  /** The same for every try, so that trying again can never save a second time. */
  key: string;
  unanswered: boolean;
}

const WAIT_WHILE_TYPING = 400;
const ASK_AGAIN = 5_000;
const EARLIEST_YEAR = 1900;
const PROBLEMS: readonly string[] = ['guest_has_bed', 'two_families', 'merged_again'];

/** "About 1985" is 1985, and only roughly. Null if there is no year in it. */
export function readBirthYear(text: string): { year: number; about: boolean } | null {
  const year = Number(/^\D*(\d{4})\D*$/.exec(text)?.[1] ?? 0);
  if (year < EARLIEST_YEAR || year > new Date().getFullYear()) return null;
  return { year, about: text.trim() !== String(year) };
}

export const keyOf = (suggestion: Suggestion) => suggestion.beds.map((bed) => bed.bed).join();

/** What the form for a new guest knows. It is saved only after the server says so. */
@Injectable()
export class NewGuestStore {
  private readonly api = inject(Api);

  readonly nickname = signal('');
  readonly legalName = signal('');
  readonly birthYear = signal('');
  readonly speaks = signal('');
  readonly needs = signal<readonly Need[]>([]);
  readonly fits = signal<readonly RoomKind[]>([]);
  readonly family = signal<readonly Relative[]>([]);
  /** Empty for every new guest. */
  readonly agreed = signal<readonly ConsentPurpose[]>([]);
  readonly why = signal('');

  readonly board = signal<Board | null>(null);
  readonly options = signal<{ shelters: number; options: ConsentOption[] } | null>(null);
  readonly suggestions = signal<readonly Suggestion[] | null>(null);
  readonly suggestionsFailed = signal(false);
  readonly invalid = signal<Field | null>(null);
  readonly problem = signal<Problem | null>(null);
  /** The beds that someone else took while this form was open. */
  readonly lost = signal<{ suggestion: Suggestion; code: string } | null>(null);
  readonly busy = signal(false);
  readonly loadFailed = signal(false);

  private readonly asked = signal<Asked | null>(null);
  readonly unanswered = computed(() => !!this.asked()?.unanswered);

  private readonly matches = signal<readonly Match[] | null>(null);
  private readonly decisions = signal<readonly { match: Match; same: boolean }[]>([]);
  private readonly chosenKey = signal<string | null>(null);

  /** Decisions about records that the check still finds. */
  private readonly decided = computed(() =>
    this.decisions().filter(({ match }) => this.matches()?.some((m) => m.guest === match.guest)),
  );
  readonly same = computed(() => this.decided().find((decision) => decision.same)?.match ?? null);
  /** The possible duplicate to ask about now. */
  readonly question = computed(() => {
    if (this.same()) return null;
    const answered = this.decided().map(({ match }) => match.guest);
    return this.matches()?.find((match) => !answered.includes(match.guest)) ?? null;
  });
  readonly allDifferent = computed(
    () => this.decided().length > 0 && !this.same() && !this.question(),
  );

  /** Nothing more can be sent until the last answer is here. */
  readonly stopped = computed(() => this.busy() || this.unanswered());

  /** Not for someone on the waiting list, because they were asked before. */
  readonly askRooms = computed(() => !this.completes() && !this.family().length);
  readonly roomsAsked = computed(() => this.fits().length > 0 || this.family().length > 0);
  readonly chosen = computed(() => {
    const all = this.suggestions();
    return all?.find((item) => keyOf(item) === this.chosenKey()) ?? all?.[0] ?? null;
  });
  readonly notFirst = computed(() => {
    const [chosen, first] = [this.chosen(), this.suggestions()?.[0]];
    return !!chosen && chosen !== first;
  });

  /** People at this shelter now who could be family. */
  readonly peopleHere = computed<readonly Relative[]>(() => {
    const board = this.board();
    if (!board) return [];
    const waiting = board.waiting
      .filter((entry) => entry.who.type === 'guest')
      .map((entry) => relative(entry.who.id, entry.who.name, { waiting: entry }));
    const inBeds = board.rooms.flatMap((room) =>
      room.beds.flatMap(({ label, allocation }) =>
        allocation?.who.type === 'guest'
          ? [relative(allocation.who.id, allocation.who.name, { bed: label })]
          : [],
      ),
    );
    const linked = this.family().map((person) => person.guest);
    return [...waiting, ...inBeds].filter(
      ({ guest }) => guest !== this.completes() && !linked.includes(guest),
    );
  });

  private readonly site = signal('');
  /** The guest on the waiting list whose record this form completes. */
  private readonly completes = signal<string | null>(null);
  /** From then on the form looks again after each change. */
  private readonly live = signal(false);
  private closed = false;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private readonly turns = { matches: 0, suggestions: 0 };
  private done: (result: Registered, chosen: Suggestion | null) => void = () => undefined;

  private readonly draft = computed<Draft>(() => {
    const born = readBirthYear(this.birthYear());
    const completes = this.completes();
    return {
      site: this.site(),
      ...(completes ? { guest: completes } : {}),
      nickname: this.nickname().trim(),
      legal_name: this.legalName().trim(),
      birth_year: born?.year ?? null,
      birth_year_about: born?.about ?? false,
      speaks: this.speaks().trim(),
      needs: [...this.needs()],
      fits: this.needs().includes('step_free')
        ? [...new Set([...this.fits(), 'step_free' as const])]
        : [...this.fits()],
      family: this.family().map(({ guest, nickname, isChild }) =>
        guest ? { guest } : { nickname, is_child: isChild },
      ),
    };
  });
  private readonly whoIsIt = computed(() => {
    const { nickname, legal_name, birth_year } = this.draft();
    return JSON.stringify([nickname, legal_name, birth_year]);
  });

  constructor() {
    const online = () => {
      if (this.unanswered()) void this.ask();
    };
    globalThis.addEventListener('online', online);
    inject(DestroyRef).onDestroy(() => {
      this.closed = true;
      clearTimeout(this.timer);
      globalThis.removeEventListener('online', online);
    });
    effect((onCleanup) => {
      this.whoIsIt();
      this.later(onCleanup, () => this.findMatches());
    });
    effect((onCleanup) => {
      this.draft();
      this.later(onCleanup, () => this.findBeds());
    });
  }

  whenSaved(done: (result: Registered, chosen: Suggestion | null) => void): void {
    this.done = done;
  }

  /** Who is here, and what a guest can agree to. `fill` sets the example of the demo. */
  async open(site: string, fill?: (board: Board) => void): Promise<void> {
    this.site.set(site);
    this.loadFailed.set(false);
    try {
      const [board, options] = await Promise.all([
        inTime(this.api.invoke(getBoard, { slug: site })),
        inTime(this.api.invoke(consentOptions)),
      ]);
      this.board.set(board);
      this.options.set(options);
    } catch {
      if (!this.closed) this.loadFailed.set(true);
      return;
    }
    const board = this.board();
    if (fill && board) {
      fill(board);
      await Promise.all([this.findMatches(), this.findBeds()]);
    }
    this.live.set(true);
  }

  complete(guest: string): void {
    this.completes.set(guest);
  }

  /** For the design check: a state that is hard to reach on purpose. */
  pose(state: { suggestions?: Suggestion[]; lost?: Suggestion; unanswered?: boolean }): void {
    this.live.set(false);
    if (state.suggestions) this.suggestions.set(state.suggestions);
    if (state.lost) this.lost.set({ suggestion: state.lost, code: 'bed_taken' });
    if (state.unanswered) {
      this.asked.set({
        body: this.registration(true),
        chosen: this.chosen(),
        key: '',
        unanswered: true,
      });
      clearTimeout(this.timer);
    }
  }

  decide(same: boolean): void {
    const match = this.question();
    if (match) this.decisions.update((before) => [...before, { match, same }]);
  }

  undoDecision(): void {
    this.decisions.set(this.decided().slice(0, -1));
  }

  choose(suggestion: Suggestion): void {
    this.chosenKey.set(keyOf(suggestion));
    if (this.invalid() === 'why') this.invalid.set(null);
    this.problem.set(null);
  }

  link(person: Relative): void {
    this.family.update((before) => [...before, person]);
  }

  unlink(person: Relative): void {
    this.family.update((before) => before.filter((item) => item !== person));
  }

  /** Returns the first field that needs attention, or null if it was sent. */
  async save(withBed: boolean): Promise<Field | null> {
    if (this.busy() || this.asked()) return null;
    if (withBed && !this.chosen()?.ready) return null;
    this.invalid.set(this.firstInvalid(withBed));
    if (this.invalid()) return this.invalid();
    this.problem.set(null);
    this.lost.set(null);
    const body = this.registration(withBed);
    const chosen = withBed ? this.chosen() : null;
    this.asked.set({ body, chosen, key: crypto.randomUUID(), unanswered: false });
    await this.ask();
    return null;
  }

  private firstInvalid(withBed: boolean): Field | null {
    if (!this.nickname().trim()) return 'nickname';
    if (this.birthYear().trim() && !readBirthYear(this.birthYear())) return 'birthYear';
    return withBed && this.notFirst() && !this.why().trim() ? 'why' : null;
  }

  private registration(withBed: boolean): Registration {
    const [first, chosen] = [this.suggestions()?.[0], this.chosen()];
    const same = this.same();
    return {
      ...this.draft(),
      nickname: this.nickname().trim(),
      consents: (this.options()?.options ?? []).map(({ purpose }) => ({
        purpose,
        agreed: this.agreed().includes(purpose),
      })),
      ...(same ? { same_as: same.guest } : {}),
      ...(withBed && first && chosen
        ? {
            beds: chosen.beds.map((bed) => bed.bed),
            ...(this.notFirst()
              ? { first_suggestion: first.beds[0]?.bed, why_not_first: this.why().trim() }
              : {}),
          }
        : {}),
    };
  }

  private async ask(): Promise<void> {
    const asked = this.asked();
    if (!asked || this.busy()) return;
    clearTimeout(this.timer);
    this.busy.set(true);
    const { chosen } = asked;
    try {
      const request = { 'Idempotency-Key': asked.key, body: asked.body };
      const result = await inTime(this.api.invoke(registerGuest, request));
      if (!this.closed) this.done(result, chosen);
    } catch (error) {
      if (this.closed) return;
      if (isNoAnswer(error)) {
        this.asked.set({ ...asked, unanswered: true });
        this.timer = setTimeout(() => void this.ask(), ASK_AGAIN);
        return;
      }
      this.asked.set(null);
      const code = codeOf(error);
      if (chosen && ['bed_taken', 'bed_not_ready'].includes(code)) {
        this.lost.set({ suggestion: chosen, code });
        this.chosenKey.set(null);
      } else {
        this.problem.set(PROBLEMS.includes(code) ? (code as Problem) : 'changed');
      }
      await Promise.all([this.findMatches(), this.findBeds()]);
    } finally {
      this.busy.set(false);
    }
  }

  private later(onCleanup: (stop: () => void) => void, look: () => Promise<void>): void {
    if (!this.live()) return;
    const timer = setTimeout(() => void look(), WAIT_WHILE_TYPING);
    onCleanup(() => {
      clearTimeout(timer);
    });
  }

  private async findMatches(): Promise<void> {
    const turn = ++this.turns.matches;
    const body = this.draft();
    if (!body.nickname && !body.legal_name) {
      this.matches.set([]);
      return;
    }
    try {
      const { matches } = await inTime(this.api.invoke(checkDuplicates, { body }, background()));
      if (turn === this.turns.matches) this.matches.set(matches);
    } catch {
      // Without an answer nobody is asked about a duplicate. Both records stay separate.
    }
  }

  private async findBeds(): Promise<void> {
    const turn = ++this.turns.suggestions;
    if (!this.roomsAsked()) {
      this.suggestions.set(null);
      return;
    }
    try {
      const { suggestions } = await inTime(
        this.api.invoke(suggestBeds, { body: this.draft() }, background()),
      );
      if (turn !== this.turns.suggestions) return;
      this.suggestions.set(suggestions);
      this.suggestionsFailed.set(false);
    } catch {
      if (turn === this.turns.suggestions) this.suggestionsFailed.set(true);
    }
  }
}

export function relative(
  guest: string | null,
  nickname: string,
  more: Partial<Relative> = {},
): Relative {
  return { guest, nickname, isChild: false, waiting: null, bed: null, ...more };
}
