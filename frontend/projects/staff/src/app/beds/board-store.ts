import { HttpErrorResponse } from '@angular/common/http';
import { computed, DestroyRef, inject, Injectable, signal } from '@angular/core';
import {
  Api,
  background,
  Board,
  board as getBoard,
  BoardBed,
  BoardRoom,
  ColdPlan,
  currentColdPlan,
  holdBed,
  LiveEvents,
  markBedReady,
  releaseBed,
  Who,
} from 'api';

export type Filter = 'all' | BoardBed['status'];
export type Connection = 'live' | 'checking' | 'lost';
export type Problem = 'guest_has_bed' | 'bed_not_ready' | 'no_answer' | 'changed';

export interface Place {
  bed: BoardBed;
  room: BoardRoom;
}

interface Asked {
  bed: string;
  who: Who;
  /** The same for every try, so that trying again can never hold a second time. */
  key: string;
  unanswered: boolean;
}

/** How often to look again by itself, in milliseconds. */
const LOOK_AGAIN: Record<Connection, number> = { live: 60_000, checking: 15_000, lost: 5_000 };
const NO_ANSWER_AFTER = 10_000;
const PROBLEMS: readonly string[] = ['guest_has_bed', 'bed_not_ready'];

/** What the bed board knows. A bed changes on screen only after the server says so. */
@Injectable()
export class BoardStore {
  private readonly api = inject(Api);
  private readonly events = inject(LiveEvents);

  readonly phase = signal<'loading' | 'ready' | 'failed'>('loading');
  readonly board = signal<Board | null>(null);
  readonly coldPlan = signal<ColdPlan | null>(null);
  readonly filter = signal<Filter>('all');
  readonly problem = signal<Problem | null>(null);
  readonly busy = signal(false);

  private readonly reachable = signal(true);
  private readonly followed = signal(true);
  readonly connection = computed<Connection>(() =>
    this.reachable() ? (this.followed() ? 'live' : 'checking') : 'lost',
  );

  private readonly selectedId = signal<string | null>(null);
  private readonly chosenId = signal<string | null>(null);
  private readonly asked = signal<Asked | null>(null);
  private readonly lost = signal<{ bed: string; who: Who } | null>(null);

  readonly places = computed<Place[]>(
    () => this.board()?.rooms.flatMap((room) => room.beds.map((bed) => ({ bed, room }))) ?? [],
  );
  readonly selected = computed<Place | undefined>(() => {
    const places = this.places();
    return (
      places.find((place) => place.bed.id === this.selectedId()) ??
      places.find((place) => place.bed.status === 'free') ??
      places[0]
    );
  });
  /** Who is waiting and suits the room of the selected bed. */
  readonly people = computed(() => {
    const kind = this.selected()?.room.kind;
    return this.board()?.waiting.filter((entry) => kind && entry.fits.includes(kind)) ?? [];
  });
  readonly chosen = computed(
    () => this.people().find((entry) => entry.who.id === this.chosenId()) ?? this.people()[0],
  );

  /** The person for whom the selected bed is not confirmed. */
  readonly unanswered = computed(() => {
    const asked = this.asked();
    return asked?.unanswered && asked.bed === this.selected()?.bed.id ? asked.who : null;
  });
  /** The person who needs another bed, because someone else took the selected one. */
  readonly taken = computed(() => {
    const [lost, bed] = [this.lost(), this.selected()?.bed];
    const isTaken = bed?.status === 'held' || bed?.status === 'occupied';
    return isTaken && lost?.bed === bed.id && this.waits(this.board(), lost.who) ? lost.who : null;
  });
  readonly suggestions = computed<Place[]>(() => {
    const [who, here] = [this.taken(), this.selected()];
    const fits = this.board()?.waiting.find((entry) => entry.who.id === who?.id)?.fits ?? [];
    const free = this.places().filter(
      ({ bed, room }) => bed.status === 'free' && fits.includes(room.kind),
    );
    const other = (place: Place) => Number(place.room.kind !== here?.room.kind);
    return free.sort((a, b) => other(a) - other(b)).slice(0, 3);
  });

  private site = '';
  private closed = false;
  private inUse = false;
  private refreshing: Promise<void> | null = null;
  private again = false;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private stop: (() => void) | undefined;

  constructor() {
    const online = () => void this.refresh();
    const offline = () => this.reachable.set(false);
    globalThis.addEventListener('online', online);
    globalThis.addEventListener('offline', offline);
    inject(DestroyRef).onDestroy(() => {
      this.closed = true;
      this.stop?.();
      clearTimeout(this.timer);
      globalThis.removeEventListener('online', online);
      globalThis.removeEventListener('offline', offline);
    });
  }

  open(site: string): void {
    this.site = site;
    void this.refresh();
    this.stop = this.events.follow(
      site,
      () => void this.refresh(),
      (ok) => {
        this.followed.set(ok);
        if (!ok) this.lookAgainLater();
      },
    );
  }

  /** One look, without following. */
  async read(site: string): Promise<{ board: Board; coldPlan: ColdPlan | null }> {
    const [board, cold] = await Promise.all([
      this.api.invoke(getBoard, { slug: site }),
      this.api.invoke(currentColdPlan),
    ]);
    return { board, coldPlan: cold.plan };
  }

  /** For the design check: a state that is hard to reach on purpose. */
  pose(state: {
    board?: Board;
    coldPlan?: ColdPlan | null;
    failed?: boolean;
    offline?: boolean;
    selected?: string;
    taken?: Who;
    unanswered?: Who;
  }): void {
    this.board.set(state.board ?? null);
    this.coldPlan.set(state.coldPlan ?? null);
    this.phase.set(state.failed ? 'failed' : state.board ? 'ready' : 'loading');
    this.reachable.set(!state.offline);
    this.selectedId.set(state.selected ?? null);
    const bed = this.selected()?.bed.id ?? '';
    if (state.taken) this.lost.set({ bed, who: state.taken });
    if (state.unanswered) {
      this.asked.set({ bed, who: state.unanswered, key: '', unanswered: true });
    }
  }

  select(id: string): void {
    this.inUse = true;
    // A suggested bed is for the person who lost the first one.
    const who = this.taken();
    if (who) this.chosenId.set(who.id);
    this.selectedId.set(id);
    this.lost.set(null);
    this.problem.set(null);
  }

  choose(who: string): void {
    this.inUse = true;
    // Stay on this bed, also if it is no longer the first free one.
    this.selectedId.set(this.selected()?.bed.id ?? null);
    this.chosenId.set(who);
    this.problem.set(null);
  }

  tryAgain(): void {
    this.phase.set('loading');
    void this.refresh();
  }

  async hold(): Promise<void> {
    const [bed, who] = [this.selected()?.bed, this.chosen()?.who];
    if (!bed || !who || !this.mayAct()) return;
    this.select(bed.id);
    this.chosenId.set(who.id);
    this.asked.set({ bed: bed.id, who, key: crypto.randomUUID(), unanswered: false });
    await this.ask();
  }

  async release(): Promise<void> {
    const hold = this.selected()?.bed.allocation;
    if (hold) await this.act(() => this.api.invoke(releaseBed, { allocation_id: hold.id }));
  }

  async markReady(): Promise<void> {
    const bed = this.selected()?.bed;
    if (bed) await this.act(() => this.api.invoke(markBedReady, { bed_id: bed.id }));
  }

  /** Fetches the board. A call during another one runs once more afterwards. */
  refresh(): Promise<void> {
    if (this.refreshing) {
      this.again = true;
      return this.refreshing;
    }
    this.refreshing = this.fetch().finally(() => {
      this.refreshing = null;
      const again = this.again;
      this.again = false;
      if (this.closed) return;
      if (again) void this.refresh();
      else this.lookAgainLater();
    });
    return this.refreshing;
  }

  private lookAgainLater(): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.refresh(), LOOK_AGAIN[this.connection()]);
  }

  private async fetch(): Promise<void> {
    const context = background();
    const plan = this.api.invoke(currentColdPlan, undefined, context).then(
      (answer) => answer.plan,
      () => this.coldPlan(), // The beds matter more. Keep what we had.
    );
    let board: Board;
    try {
      board = await inTime(this.api.invoke(getBoard, { slug: this.site }, context));
    } catch (error) {
      if (this.closed) return;
      const refused = error instanceof HttpErrorResponse && [403, 404].includes(error.status);
      if (refused) this.board.set(null);
      if (refused || !this.board()) this.phase.set('failed');
      this.reachable.set(refused);
      return;
    }
    const cold = await Promise.race([plan, after(2_000, this.coldPlan())]);
    if (this.closed) return;
    this.accept(board);
    this.coldPlan.set(cold);
    this.reachable.set(true);
    this.phase.set('ready');
    if (this.asked()?.unanswered && !this.busy()) void this.ask();
  }

  private accept(board: Board): void {
    const [before, who] = [this.selected()?.bed, this.chosen()?.who];
    const asking = this.asked()?.bed === before?.id;
    this.board.set(board);
    if (!before || !this.inUse) return;
    // Do not jump to another bed while someone is reading about this one.
    this.selectedId.set(before.id);
    const now = this.selected()?.bed;
    if (before.status !== 'free' || !who || asking || now?.id !== before.id) return;
    if (now.status === 'held' || now.status === 'occupied') this.lost.set({ bed: now.id, who });
  }

  private waits(board: Board | null, who: Who): boolean {
    return !!board?.waiting.some((entry) => entry.who.id === who.id);
  }

  private mayAct(): boolean {
    return !this.busy() && !this.asked() && this.connection() !== 'lost';
  }

  private async ask(): Promise<void> {
    const asked = this.asked();
    if (!asked) return;
    this.busy.set(true);
    try {
      const body = { bed: asked.bed, [asked.who.type]: asked.who.id };
      await inTime(this.api.invoke(holdBed, { 'Idempotency-Key': asked.key, body }));
      this.asked.set(null);
    } catch (error) {
      if (this.closed) return;
      if (isNoAnswer(error)) {
        this.asked.set({ ...asked, unanswered: true });
        this.reachable.set(false);
        this.lookAgainLater();
        return;
      }
      this.asked.set(null);
      if (codeOf(error) === 'bed_taken') this.lost.set({ bed: asked.bed, who: asked.who });
      else this.explain(error);
    } finally {
      this.busy.set(false);
    }
    await this.refresh();
  }

  private async act(work: () => Promise<unknown>): Promise<void> {
    if (!this.mayAct()) return;
    this.inUse = true;
    this.selectedId.set(this.selected()?.bed.id ?? null);
    this.problem.set(null);
    this.busy.set(true);
    try {
      await inTime(work());
    } catch (error) {
      if (this.closed) return;
      if (isNoAnswer(error)) {
        this.problem.set('no_answer');
        this.reachable.set(false);
        this.lookAgainLater();
        return;
      }
      this.explain(error);
    } finally {
      this.busy.set(false);
    }
    await this.refresh();
  }

  private explain(error: unknown): void {
    const code = codeOf(error);
    this.problem.set(PROBLEMS.includes(code) ? (code as Problem) : 'changed');
  }
}

function codeOf(error: unknown): string {
  const body =
    error instanceof HttpErrorResponse ? (error.error as { code?: string } | null) : null;
  return body?.code ?? '';
}

/** The request may or may not have arrived. */
function isNoAnswer(error: unknown): boolean {
  return !(error instanceof HttpErrorResponse) || [0, 502, 503, 504].includes(error.status);
}

const after = <T>(time: number, value: T) =>
  new Promise<T>((resolve) => setTimeout(resolve, time, value));

function inTime<T>(work: Promise<T>): Promise<T> {
  const late = new Promise<never>((_, reject) => {
    const timer = setTimeout(() => reject(new Error('No answer in time')), NO_ANSWER_AFTER);
    const stop = () => clearTimeout(timer);
    work.then(stop, stop);
  });
  return Promise.race([work, late]);
}
