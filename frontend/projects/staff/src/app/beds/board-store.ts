import { HttpErrorResponse } from '@angular/common/http';
import { computed, inject, Injectable, signal } from '@angular/core';
import {
  after,
  Api,
  background,
  Board,
  BoardRoomKind,
  board as getBoard,
  BoardBed,
  BoardRoom,
  codeOf,
  ColdPlan,
  currentColdPlan,
  holdBed,
  inTime,
  isNoAnswer,
  markBedReady,
  releaseBed,
  Waiting,
  Who,
} from 'api';
import { Following } from '../following';
import { BoardNews } from './board-news';

export type Filter = 'all' | BoardBed['status'];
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

const PROBLEMS: readonly string[] = ['guest_has_bed', 'bed_not_ready'];

/** If nobody has asked yet which rooms suit someone, staff see them for every free bed. */
const suits = ({ fits, who }: Waiting, kind: BoardRoomKind) =>
  // The extra beds of a cold night are in one hall, so not for a family.
  kind === 'extra' ? who.type === 'guest' : !fits.length || fits.includes(kind);

/** What the bed board knows. A bed changes on screen only after the server says so. */
@Injectable()
export class BoardStore {
  private readonly api = inject(Api);
  private readonly news = inject(BoardNews);
  private readonly following = new Following(() => this.fetch());
  readonly connection = this.following.connection;

  readonly phase = signal<'loading' | 'ready' | 'failed'>('loading');
  readonly board = signal<Board | null>(null);
  readonly coldPlan = signal<ColdPlan | null>(null);
  readonly filter = signal<Filter>('all');
  readonly problem = signal<Problem | null>(null);
  readonly busy = signal(false);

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
  /** Who may get the selected bed. The server decides the order. */
  readonly people = computed(() => {
    const waiting = new Map(this.board()?.waiting.map((entry) => [entry.who.id, entry]));
    const offer = this.selected()?.room.offer ?? [];
    return offer.flatMap((id) => waiting.get(id) ?? []);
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
    const entry = this.board()?.waiting.find((waiting) => waiting.who.id === who?.id);
    const free = this.places().filter(
      ({ bed, room }) => bed.status === 'free' && !!entry && suits(entry, room.kind),
    );
    const other = (place: Place) => Number(place.room.kind !== here?.room.kind);
    return free.sort((a, b) => other(a) - other(b)).slice(0, 3);
  });

  private site = '';
  private inUse = false;

  /** `selected`: a bed that was just held on another page. */
  open(site: string, selected?: string): void {
    this.site = site;
    if (selected) this.selectedId.set(selected);
    this.following.start(site);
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
    this.following.reachable.set(!state.offline);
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
    void this.following.refresh();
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
      if (this.following.closed) return;
      const refused = error instanceof HttpErrorResponse && [403, 404].includes(error.status);
      if (refused) this.board.set(null);
      if (refused || !this.board()) this.phase.set('failed');
      this.following.reachable.set(refused);
      return;
    }
    const cold = await Promise.race([plan, after(2_000, this.coldPlan())]);
    if (this.following.closed) return;
    this.accept(board);
    this.news.changed.next();
    this.coldPlan.set(cold);
    this.following.reachable.set(true);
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
      if (this.following.closed) return;
      if (isNoAnswer(error)) {
        this.asked.set({ ...asked, unanswered: true });
        this.following.lose();
        return;
      }
      this.asked.set(null);
      if (codeOf(error) === 'bed_taken') this.lost.set({ bed: asked.bed, who: asked.who });
      else this.explain(error);
    } finally {
      this.busy.set(false);
    }
    await this.following.refresh();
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
      if (this.following.closed) return;
      if (isNoAnswer(error)) {
        this.problem.set('no_answer');
        this.following.lose();
        return;
      }
      this.explain(error);
    } finally {
      this.busy.set(false);
    }
    await this.following.refresh();
  }

  private explain(error: unknown): void {
    const code = codeOf(error);
    this.problem.set(PROBLEMS.includes(code) ? (code as Problem) : 'changed');
  }
}
