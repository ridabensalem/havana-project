import { HttpErrorResponse } from '@angular/common/http';
import { computed, inject, Injectable, signal } from '@angular/core';
import {
  Allocation,
  Api,
  Arrival,
  Arrivals,
  arrivals as getArrivals,
  background,
  checkIn,
  checkOut,
  Departure,
  Destination,
  FoodAnswers,
  holdBed,
  moveHold,
  moveStay,
  Place,
  saveFoodNeeds,
  saveStep,
  suggestOtherBeds,
  Suggestion,
  Who,
} from 'api';
import { codeOf, inTime, isNoAnswer } from '../answers';
import { Following } from '../following';
import { keyOf } from '../guests/words';

export type Direction = 'in' | 'out';
export type Action = 'check-in' | 'check-out' | 'hold' | 'move';
export type Problem =
  'already_checked_in' | 'hold_released' | 'gone' | 'not_here' | 'no_answer' | 'changed';

export const STEPS: Record<Direction, readonly string[]> = {
  in: [
    'bed_shown',
    'locker_key_given',
    'warm_clothes_offered',
    'food_needs_asked',
    'house_rules_explained',
  ],
  out: [
    'belongings_collected',
    'locker_key_returned',
    'welcome_home_kit_given',
    'follow_up_visit_agreed',
  ],
};

/** One guest or household on one of the two lists. */
export interface Person {
  direction: Direction;
  who: Who;
  bed: Place | null;
  steps: readonly string[];
  arrival: Arrival | null;
  departure: Departure | null;
}

interface Asked {
  action: Action;
  person: Person;
  bed: Suggestion | null;
  send: () => Promise<Allocation>;
  unanswered: boolean;
}

interface OtherBed {
  person: Person;
  suggestions: readonly Suggestion[] | null;
  failed: boolean;
  chosen: string | null;
  whyMissing: boolean;
  /** The bed that they cannot have any more, and why. */
  lost: { bed: string; code: string } | null;
  /** It was lost while checking in, so the guest is not checked in. */
  checkingIn: boolean;
}

interface Tick {
  person: Person;
  step: string;
  done: boolean;
  unanswered: boolean;
}

interface FoodChange {
  person: Person;
  food: FoodAnswers;
  unanswered: boolean;
}

const PROBLEMS: readonly string[] = ['already_checked_in', 'hold_released'];
const idOf = (person: Person) => `${person.direction} ${person.who.id}`;
const tickId = (person: Person, step: string) => `${idOf(person)} ${step}`;

/** What the arrivals page knows. Nobody has arrived or left before the server says so. */
@Injectable()
export class ArrivalsStore {
  private readonly api = inject(Api);
  private readonly following = new Following(() => this.fetch());
  readonly connection = this.following.connection;

  readonly phase = signal<'loading' | 'ready' | 'failed'>('loading');
  readonly lists = signal<Arrivals | null>(null);
  readonly direction = signal<Direction>('in');
  readonly problem = signal<{ code: Problem; name: string } | null>(null);
  readonly busy = signal(false);
  readonly why = signal('');
  /** The person who chose nothing for "Where are they going?". */
  readonly destinationMissing = signal(false);

  private readonly selectedIds = signal<Partial<Record<Direction, string>>>({});
  private readonly ticks = signal<readonly Tick[]>([]);
  private readonly foodChanges = signal<readonly FoodChange[]>([]);
  private readonly asked = signal<Asked | null>(null);
  private readonly finished = signal<readonly { person: Person; place: number }[]>([]);
  private readonly destinations = signal<Readonly<Record<string, Destination>>>({});
  readonly otherBed = signal<OtherBed | null>(null);

  readonly people = computed<readonly Person[]>(() => {
    const [lists, direction] = [this.lists(), this.direction()];
    if (!lists) return [];
    const done = this.finished().filter(({ person }) => person.direction === direction);
    const gone = done.map(({ person }) => idOf(person));
    const all = toPeople(lists, direction).filter((person) => !gone.includes(idOf(person)));
    // Someone who is done stays in their place, so the list does not jump.
    for (const { person, place } of done) all.splice(place, 0, person);
    return all;
  });
  readonly selected = computed<Person | null>(() => {
    const id = this.selectedIds()[this.direction()];
    return this.people().find((person) => idOf(person) === id) ?? this.people()[0] ?? null;
  });
  readonly isDone = (person: Person) =>
    this.finished().some((item) => idOf(item.person) === idOf(person));

  readonly steps = computed(() => {
    const person = this.selected();
    if (!person) return [];
    return STEPS[person.direction].map((step) => {
      const tick = this.ticks().find(
        (item) => tickId(item.person, item.step) === tickId(person, step),
      );
      return {
        step,
        done: tick?.done ?? person.steps.includes(step),
        saved: person.steps.includes(step),
        unanswered: !!tick?.unanswered,
      };
    });
  });
  /** Only for a single guest. The members of a family have their own needs. */
  readonly food = computed(() => {
    const person = this.selected();
    const saved = person?.arrival?.food;
    if (!person || !saved) return null;
    const change = this.foodChanges().find((item) => idOf(item.person) === idOf(person));
    return { answers: change?.food ?? saved, unanswered: !!change?.unanswered };
  });
  readonly destination = computed(() => {
    const person = this.selected();
    if (!person) return null;
    return this.destinations()[person.who.id] ?? person.departure?.going_to ?? null;
  });
  readonly chosenBed = computed(() => {
    const other = this.otherBed();
    const all = other?.suggestions;
    return all?.find((item) => keyOf(item) === other?.chosen) ?? all?.[0] ?? null;
  });
  /** What was asked for the selected person, without an answer so far. */
  readonly unanswered = computed(() => {
    const [asked, person] = [this.asked(), this.selected()];
    return asked?.unanswered && person && idOf(asked.person) === idOf(person) ? asked : null;
  });
  readonly blocked = computed(() => this.busy() || !!this.asked() || this.connection() === 'lost');

  private site = '';
  /** A stay chosen on the bed board, which may have no plan to leave. */
  private stay: string | undefined;
  /** A bed to open first. */
  private firstBed: string | null = null;
  private saving: Promise<void> | null = null;

  open(site: string, first: { stay?: string | null; bed?: string | null }): void {
    this.site = site;
    this.stay = first.stay ?? undefined;
    this.firstBed = first.bed ?? null;
    if (first.stay) this.direction.set('out');
    this.following.start(site);
  }

  /** One look, without following. */
  read(site: string, stay?: string): Promise<Arrivals> {
    return this.api.invoke(getArrivals, { slug: site, stay });
  }

  /** For the design check: a state that is hard to reach on purpose. */
  pose(state: {
    lists?: Arrivals;
    direction?: Direction;
    selected?: string;
    failed?: boolean;
    offline?: boolean;
    tick?: string;
    unanswered?: Action;
    other?: Partial<OtherBed>;
  }): void {
    this.lists.set(state.lists ?? null);
    this.direction.set(state.direction ?? 'in');
    this.phase.set(state.failed ? 'failed' : 'ready');
    this.following.reachable.set(!state.offline);
    const wanted = this.people().find((person) => person.who.name === state.selected);
    if (wanted) this.select(wanted);
    const person = this.selected();
    if (!person) return;
    if (state.tick) {
      this.ticks.set([{ person, step: state.tick, done: true, unanswered: true }]);
    }
    if (state.unanswered) {
      const send = () => Promise.reject(new Error('Example'));
      this.asked.set({ action: state.unanswered, person, bed: null, send, unanswered: true });
    }
    if (state.other) this.otherBed.set({ ...emptyOtherBed(person), ...state.other });
  }

  tryAgain(): void {
    this.phase.set('loading');
    void this.following.refresh();
  }

  show(direction: string): void {
    this.direction.set(direction === 'out' ? 'out' : 'in');
    this.clearNotes();
  }

  select(person: Person): void {
    this.selectedIds.update((before) => ({ ...before, [person.direction]: idOf(person) }));
    this.clearNotes();
  }

  chooseDestination(destination: Destination): void {
    const person = this.selected();
    if (!person) return;
    this.destinations.update((before) => ({ ...before, [person.who.id]: destination }));
    this.destinationMissing.set(false);
  }

  /** Saved at once. Without an answer it says so and tries again. */
  async tick(step: string): Promise<void> {
    const person = this.selected();
    const now = this.steps().find((item) => item.step === step);
    if (!person || !now || this.isDone(person)) return;
    this.ticks.update((before) => [
      ...before.filter((item) => tickId(item.person, item.step) !== tickId(person, step)),
      { person, step, done: !now.done, unanswered: false },
    ]);
    await this.saveSteps();
  }

  /** Saved at once, like a step. */
  async answerFood(food: FoodAnswers): Promise<void> {
    const person = this.selected();
    if (!person?.arrival?.food || this.isDone(person)) return;
    this.foodChanges.update((before) => [
      ...before.filter((item) => idOf(item.person) !== idOf(person)),
      { person, food, unanswered: false },
    ]);
    await this.saveSteps();
  }

  async openOtherBed(): Promise<void> {
    const person = this.selected();
    if (!person || this.blocked()) return;
    this.clearNotes();
    this.otherBed.set(emptyOtherBed(person));
    await this.findBeds();
  }

  closeOtherBed(): void {
    this.clearNotes();
  }

  chooseBed(suggestion: Suggestion): void {
    this.changeOtherBed({ chosen: keyOf(suggestion), whyMissing: false });
  }

  async checkIn(): Promise<void> {
    const person = this.selected();
    if (!person || this.blocked()) return;
    const hold = person.arrival?.hold;
    if (!hold || !person.bed) return this.openOtherBed();
    const key = crypto.randomUUID();
    await this.act('check-in', person, null, () =>
      this.api.invoke(checkIn, { 'Idempotency-Key': key, body: { hold } }),
    );
  }

  /** Returns false if staff must first say where the guest is going. */
  async checkOut(): Promise<boolean> {
    const [person, destination] = [this.selected(), this.destination()];
    const stay = person?.departure?.stay;
    if (!person || !stay || this.blocked()) return true;
    this.destinationMissing.set(!destination);
    if (!destination) return false;
    await this.act('check-out', person, null, () =>
      this.api.invoke(checkOut, { allocation_id: stay, body: { destination } }),
    );
    return true;
  }

  /** Returns false if staff must first say why they did not take the first suggestion. */
  async takeOtherBed(): Promise<boolean> {
    const [other, suggestion] = [this.otherBed(), this.chosenBed()];
    const bed = suggestion?.beds[0]?.bed;
    if (!other || !bed || !suggestion.ready || this.blocked()) return true;
    const first = other.suggestions?.[0];
    const [notFirst, why] = [suggestion !== first, this.why().trim()];
    this.changeOtherBed({ whyMissing: notFirst && !why });
    if (notFirst && !why) return false;
    const { who, arrival, departure } = other.person;
    const reason = notFirst ? { first_suggestion: first?.beds[0]?.bed, why_not_first: why } : {};
    const [key, body] = [crypto.randomUUID(), { bed, ...reason }];
    const request = { 'Idempotency-Key': key };
    if (departure) {
      const params = { ...request, allocation_id: departure.stay, body };
      await this.act('move', other.person, suggestion, () => this.api.invoke(moveStay, params));
    } else if (arrival?.hold) {
      const params = { ...request, allocation_id: arrival.hold, body };
      await this.act('hold', other.person, suggestion, () => this.api.invoke(moveHold, params));
    } else {
      const params = { ...request, body: { ...body, [who.type]: who.id } };
      await this.act('hold', other.person, suggestion, () => this.api.invoke(holdBed, params));
    }
    return true;
  }

  private async act(
    action: Action,
    person: Person,
    bed: Suggestion | null,
    send: () => Promise<Allocation>,
  ): Promise<void> {
    this.problem.set(null);
    this.asked.set({ action, person, bed, send, unanswered: false });
    // Checking in ends the list of steps, so the last ticks must be saved before it.
    await this.saveSteps();
    if (this.ticks().length || this.foodChanges().length) {
      this.asked.set(null);
      this.problem.set({ code: 'no_answer', name: person.who.name });
      return;
    }
    await this.ask();
  }

  private async ask(): Promise<void> {
    const asked = this.asked();
    if (!asked || this.busy()) return;
    this.busy.set(true);
    try {
      const result = await inTime(asked.send());
      if (this.following.closed) return;
      this.asked.set(null);
      this.succeed(asked, result);
    } catch (error) {
      if (this.following.closed) return;
      if (isNoAnswer(error)) {
        this.asked.set({ ...asked, unanswered: true });
        this.following.lose();
        return;
      }
      this.asked.set(null);
      await this.explain(asked, codeOf(error));
    } finally {
      this.busy.set(false);
    }
    await this.following.refresh();
  }

  private succeed({ action, person }: Asked, result: Allocation): void {
    if (action === 'check-in' || action === 'check-out') {
      const all = this.lists() ? toPeople(this.lists() as Arrivals, person.direction) : [];
      const place = Math.max(
        0,
        all.findIndex((item) => idOf(item) === idOf(person)),
      );
      // The newest copy, with the steps and food needs that were saved a moment ago.
      const now = all[place] && idOf(all[place]) === idOf(person) ? all[place] : person;
      this.finished.update((before) => [...before, { person: now, place }]);
      this.selectedIds.update((before) => ({ ...before, [person.direction]: idOf(person) }));
      return;
    }
    // A stay in another bed is a new one.
    if (person.departure && this.stay === person.departure.stay) this.stay = result.id;
    this.otherBed.set(null);
    this.why.set('');
  }

  private async explain({ action, person, bed }: Asked, code: string): Promise<void> {
    if (code !== 'bed_taken' && code !== 'bed_not_ready') {
      this.otherBed.set(null);
      const known = PROBLEMS.includes(code) ? (code as Problem) : 'changed';
      this.problem.set({ code: known, name: person.who.name });
      return;
    }
    const lost = { bed: bed?.beds[0]?.label ?? person.bed?.label ?? '', code };
    const checkingIn = action === 'check-in';
    this.otherBed.set({ ...emptyOtherBed(person), lost, checkingIn });
    await this.findBeds();
  }

  private async findBeds(): Promise<void> {
    const person = this.otherBed()?.person;
    if (!person) return;
    this.changeOtherBed({ suggestions: null, failed: false });
    try {
      const { suggestions } = await inTime(
        this.api.invoke(suggestOtherBeds, { slug: this.site, who_id: person.who.id }),
      );
      if (this.otherBed()?.person === person) this.changeOtherBed({ suggestions });
    } catch {
      if (this.otherBed()?.person === person) this.changeOtherBed({ failed: true });
    }
  }

  private changeOtherBed(change: Partial<OtherBed>): void {
    this.otherBed.update((before) => before && { ...before, ...change });
  }

  private clearNotes(): void {
    this.problem.set(null);
    this.destinationMissing.set(false);
    this.why.set('');
    if (!this.asked()) this.otherBed.set(null);
  }

  /** One after the other, so that the last change of a step is also the last one saved. */
  private saveSteps(): Promise<void> {
    this.saving ??= this.saveAll().finally(() => (this.saving = null));
    return this.saving;
  }

  private async saveAll(): Promise<void> {
    if (this.foodChanges().length && !(await this.saveFood())) return;
    for (let tick = this.ticks()[0]; tick; tick = this.ticks()[0]) {
      const { person, step, done } = tick;
      const body = { site: this.site, direction: person.direction, step, done };
      try {
        const { steps } = await inTime(this.api.invoke(saveStep, { who_id: person.who.id, body }));
        if (this.following.closed) return;
        this.setSteps(person, steps);
      } catch (error) {
        if (this.following.closed) return;
        if (isNoAnswer(error)) {
          this.ticks.update((all) => all.map((item) => ({ ...item, unanswered: true })));
          this.following.lose();
          return;
        }
        this.problem.set({ code: 'changed', name: person.who.name });
      }
      // It may have been changed again meanwhile. Then the new one is saved next.
      this.ticks.update((all) => all.filter((item) => item !== tick));
    }
    // A food need may have been chosen while the steps were on their way.
    if (this.foodChanges().length) await this.saveAll();
  }

  private async saveFood(): Promise<boolean> {
    for (let change = this.foodChanges()[0]; change; change = this.foodChanges()[0]) {
      const { person, food } = change;
      const params = { who_id: person.who.id, body: { site: this.site, ...food } };
      try {
        const saved = await inTime(this.api.invoke(saveFoodNeeds, params));
        if (this.following.closed) return false;
        this.lists.update(
          (before) =>
            before && {
              ...before,
              check_in: before.check_in.map((item) =>
                item.who.id === person.who.id ? { ...item, food: saved } : item,
              ),
            },
        );
      } catch (error) {
        if (this.following.closed) return false;
        if (isNoAnswer(error)) {
          this.foodChanges.update((all) => all.map((item) => ({ ...item, unanswered: true })));
          this.following.lose();
          return false;
        }
        this.problem.set({ code: 'changed', name: person.who.name });
      }
      this.foodChanges.update((all) => all.filter((item) => item !== change));
    }
    return true;
  }

  private setSteps({ direction, who }: Person, steps: string[]): void {
    const list = direction === 'in' ? 'check_in' : 'check_out';
    this.lists.update(
      (before) =>
        before && {
          ...before,
          [list]: before[list].map((item) => (item.who.id === who.id ? { ...item, steps } : item)),
        },
    );
  }

  private async fetch(): Promise<void> {
    let lists: Arrivals;
    try {
      const params = { slug: this.site, stay: this.stay };
      lists = await inTime(this.api.invoke(getArrivals, params, background()));
    } catch (error) {
      if (this.following.closed) return;
      const refused = error instanceof HttpErrorResponse && [400, 403, 404].includes(error.status);
      if (refused) this.lists.set(null);
      if (refused || !this.lists()) this.phase.set('failed');
      this.following.reachable.set(refused);
      return;
    }
    if (this.following.closed) return;
    this.accept(lists);
    this.following.reachable.set(true);
    this.phase.set('ready');
    if (this.ticks().length || this.foodChanges().length) void this.saveSteps();
    if (this.asked()?.unanswered && !this.busy()) void this.ask();
  }

  private accept(lists: Arrivals): void {
    const before = this.selected();
    this.lists.set(lists);
    // Someone who came again after checking in or out is not done any more.
    const listed = [...toPeople(lists, 'in'), ...toPeople(lists, 'out')];
    this.finished.update((all) =>
      all.filter(({ person }) => {
        const now = listed.find((item) => idOf(item) === idOf(person));
        const same = now && now.arrival?.hold === person.arrival?.hold;
        return !now || (same && now.departure?.stay === person.departure?.stay);
      }),
    );
    if (!before) {
      this.selectFirst();
      return;
    }
    // Stay with this person, also if someone else is now first.
    this.selectedIds.update((ids) => ({ ...ids, [before.direction]: idOf(before) }));
    if (this.people().some((person) => idOf(person) === idOf(before))) return;
    const waiting = this.asked();
    if (waiting && idOf(waiting.person) === idOf(before)) return;
    this.otherBed.set(null);
    this.problem.set({ code: 'gone', name: before.who.name });
  }

  private selectFirst(): void {
    const wanted = this.people().find((person) =>
      this.stay ? person.departure?.stay === this.stay : person.bed?.id === this.firstBed,
    );
    if (wanted) this.select(wanted);
    // Someone else is shown now, so say it. Nobody should check out the wrong guest.
    else if (this.stay ?? this.firstBed) this.problem.set({ code: 'not_here', name: '' });
  }
}

function emptyOtherBed(person: Person): OtherBed {
  return {
    person,
    suggestions: null,
    failed: false,
    chosen: null,
    whyMissing: false,
    lost: null,
    checkingIn: false,
  };
}

function toPeople(lists: Arrivals, direction: Direction): Person[] {
  if (direction === 'in') {
    return lists.check_in.map((arrival) => {
      const { who, bed, steps } = arrival;
      return { direction, who, bed, steps, arrival, departure: null };
    });
  }
  return lists.check_out.map((departure) => {
    const { who, bed, steps } = departure;
    return { direction, who, bed, steps, arrival: null, departure };
  });
}
