import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
  TestRequest,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Arrival, Arrivals, Departure, LiveEvents, markBackground, Suggestion } from 'api';
import { ArrivalsStore } from './arrivals-store';

const arrival = (name: string, label: string | null, more: Partial<Arrival> = {}): Arrival => ({
  who: { id: name, name, type: 'guest' },
  hold: label && `hold-${name}`,
  bed: label ? { id: `bed-${label}`, label } : null,
  ends_at: null,
  hold_ended: false,
  hold_minutes: 15,
  by_van: false,
  expected_at: null,
  steps: [],
  food: { needs: [], agreed: false },
  ...more,
});
const departure = (name: string, label: string, more: Partial<Departure> = {}): Departure => ({
  who: { id: name, name, type: 'guest' },
  stay: `stay-${name}`,
  bed: { id: `bed-${label}`, label },
  since: '2026-12-24T18:00:00Z',
  leaves_on: null,
  going_to: null,
  steps: [],
  ...more,
});
const lists = (check_in: Arrival[], check_out: Departure[] = []): Arrivals => ({
  site: { slug: 'here', name: 'Here', timezone: 'UTC' },
  now: '2026-12-25T18:40:00Z',
  check_in,
  check_out,
});
const suggestion = (label: string, ready = true): Suggestion => ({
  beds: [{ bed: `bed-${label}`, label, site: 'here' }] as unknown as Suggestion['beds'],
  room: 'Room 1',
  site: 'Here',
  elsewhere: false,
  ready,
  good: [],
  bad: [],
});

describe('Arrivals store', () => {
  let store: ArrivalsStore;
  let http: HttpTestingController;
  let changed: () => void;

  const next = (path: string) =>
    vi.waitFor(() => http.expectOne((request) => request.url.endsWith(path)));
  const settle = () => new Promise((done) => setTimeout(done));
  async function answer(path: string, body: object): Promise<TestRequest> {
    const request = await next(path);
    request.flush(body);
    await settle();
    return request;
  }
  const look = (body: Arrivals) => answer('/arrivals', body);
  const refuse = (request: TestRequest, code: string) =>
    request.flush({ code, message: '', fields: {}, details: {} }, { status: 409, statusText: 'x' });
  const drop = (request: TestRequest) => request.error(new ProgressEvent('error'));
  const names = () => store.people().map((person) => person.who.name);

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        ArrivalsStore,
        provideHttpClient(withInterceptors([markBackground])),
        provideHttpClientTesting(),
        {
          provide: LiveEvents,
          useValue: {
            follow: (_: string, onChange: () => void) => {
              changed = onChange;
              return () => undefined;
            },
          },
        },
      ],
    });
    store = TestBed.inject(ArrivalsStore);
    http = TestBed.inject(HttpTestingController);
  });

  const start = async (body: Arrivals, first = {}) => {
    store.open('here', first);
    await look(body);
  };

  it('opens the bed or the stay that was chosen on the bed board', async () => {
    await start(lists([arrival('Emil', '1'), arrival('Wren', '2')]), { bed: 'bed-2' });
    expect(store.selected()?.who.name).toBe('Wren');
  });

  it('says so if the guest chosen on the bed board is gone already', async () => {
    await start(lists([], [departure('Jory', '1')]), { stay: 'stay-Kofi' });
    expect(store.selected()?.who.name).toBe('Jory');
    expect(store.problem()?.code).toBe('not_here');
  });

  it('asks for a stay without a plan and opens it', async () => {
    store.open('here', { stay: 'stay-Kofi' });
    const request = await look(lists([], [departure('Jory', '1'), departure('Kofi', '2')]));
    expect(request.request.params.get('stay')).toBe('stay-Kofi');
    expect([store.direction(), store.selected()?.who.name]).toEqual(['out', 'Kofi']);
  });

  describe('steps', () => {
    it('are saved as they are ticked', async () => {
      await start(lists([arrival('Emil', '1')]));
      void store.tick('bed_shown');
      expect(store.steps()[0]).toMatchObject({ done: true, saved: false });
      const request = await answer('/steps', { steps: ['bed_shown'] });
      expect(request.request.body).toEqual({
        site: 'here',
        direction: 'in',
        step: 'bed_shown',
        done: true,
      });
      expect(store.steps()[0]).toMatchObject({ done: true, saved: true });
    });

    it('without a connection say that they are not saved, and are sent again', async () => {
      await start(lists([arrival('Emil', '1')]));
      void store.tick('bed_shown');
      drop(await next('/steps'));
      await settle();
      expect(store.steps()[0]).toMatchObject({ done: true, saved: false, unanswered: true });
      expect(store.connection()).toBe('lost');
      changed();
      await look(lists([arrival('Emil', '1')]));
      await answer('/steps', { steps: ['bed_shown'] });
      expect(store.steps()[0]).toMatchObject({ saved: true, unanswered: false });
    });

    it('ticked by another worker appear by themselves', async () => {
      await start(lists([arrival('Emil', '1')]));
      changed();
      await look(lists([arrival('Emil', '1', { steps: ['food_needs_asked'] })]));
      expect(store.steps().filter((item) => item.done)).toHaveLength(1);
    });

    it('clicked twice quickly end as they were', async () => {
      await start(lists([arrival('Emil', '1')]));
      void store.tick('bed_shown');
      void store.tick('bed_shown');
      await answer('/steps', { steps: ['bed_shown'] });
      const second = await answer('/steps', { steps: [] });
      expect((second.request.body as { done: boolean }).done).toBe(false);
      expect(store.steps()[0]).toMatchObject({ done: false, saved: false });
    });
  });

  describe('checking in', () => {
    it('is done only after the answer, and the guest keeps their place', async () => {
      await start(lists([arrival('Emil', '1'), arrival('Wren', '2')]));
      void store.checkIn();
      const request = await next('/stays');
      expect(store.isDone(store.people()[0])).toBe(false);
      request.flush({});
      await look(lists([arrival('Wren', '2')]));
      expect(names()).toEqual(['Emil', 'Wren']);
      expect(store.isDone(store.people()[0])).toBe(true);
      expect(store.selected()?.who.name).toBe('Emil');
    });

    it('without an answer is not done, and asks again with the same key', async () => {
      await start(lists([arrival('Emil', '1')]));
      void store.checkIn();
      const first = await next('/stays');
      drop(first);
      await settle();
      expect(store.unanswered()?.action).toBe('check-in');
      expect(store.isDone(store.people()[0])).toBe(false);
      changed();
      await look(lists([])); // The first try worked, only its answer was lost.
      const second = await next('/stays');
      expect(second.request.headers.get('Idempotency-Key')).toBe(
        first.request.headers.get('Idempotency-Key'),
      );
      second.flush({});
      await look(lists([]));
      expect(store.unanswered()).toBeNull();
      expect(store.isDone(store.people()[0])).toBe(true);
    });

    it('waits until the last ticks are saved', async () => {
      await start(lists([arrival('Emil', '1')]));
      void store.tick('bed_shown');
      const saving = await next('/steps');
      void store.checkIn();
      await settle();
      http.expectNone((request) => request.url.endsWith('/stays'));
      saving.flush({ steps: ['bed_shown'] });
      await next('/stays');
    });

    it('offers other beds if someone took the bed', async () => {
      await start(lists([arrival('Emil', '1', { hold_ended: true })]));
      void store.checkIn();
      refuse(await next('/stays'), 'bed_taken');
      await answer('/bed-suggestions/Emil', { suggestions: [suggestion('7')] });
      expect(store.otherBed()).toMatchObject({
        lost: { bed: '1', code: 'bed_taken' },
        checkingIn: true,
      });
      expect(store.chosenBed()?.beds[0]?.label).toBe('7');
      expect(store.isDone(store.people()[0])).toBe(false);
    });

    it('first asks for a bed if there is none', async () => {
      await start(lists([arrival('Emre', null)]));
      void store.checkIn();
      await answer('/bed-suggestions/Emre', { suggestions: [suggestion('7')] });
      void store.takeOtherBed();
      const request = await next('/bed-holds');
      expect(request.request.body).toEqual({ bed: 'bed-7', guest: 'Emre' });
    });
  });

  describe('another bed', () => {
    it('moves the hold, and asks why if it is not the first one', async () => {
      await start(lists([arrival('Emil', '1')]));
      void store.openOtherBed();
      const [first, second] = [suggestion('7'), suggestion('8')];
      await answer('/bed-suggestions/Emil', { suggestions: [first, second] });
      store.chooseBed(second);
      expect(await store.takeOtherBed()).toBe(false);
      expect(store.otherBed()?.whyMissing).toBe(true);
      store.why.set('Near a friend');
      void store.takeOtherBed();
      const request = await next('/bed-holds/hold-Emil/move');
      expect(request.request.body).toEqual({
        bed: 'bed-8',
        first_suggestion: 'bed-7',
        why_not_first: 'Near a friend',
      });
    });

    it('that is still being cleaned cannot be taken', async () => {
      await start(lists([arrival('Emil', '1')]));
      void store.openOtherBed();
      await answer('/bed-suggestions/Emil', { suggestions: [suggestion('7', false)] });
      await store.takeOtherBed();
      http.expectNone((request) => request.method === 'POST');
    });

    it('for a guest who stays moves the stay, and keeps showing them', async () => {
      await start(lists([], [departure('Kofi', '2')]), { stay: 'stay-Kofi' });
      void store.openOtherBed();
      await answer('/bed-suggestions/Kofi', { suggestions: [suggestion('7')] });
      void store.takeOtherBed();
      (await next('/stays/stay-Kofi/move')).flush({ id: 'new-stay' });
      const request = await look(lists([], [departure('Kofi', '7', { stay: 'new-stay' })]));
      expect(request.request.params.get('stay')).toBe('new-stay');
      expect(store.selected()?.bed?.label).toBe('7');
    });
  });

  describe('checking out', () => {
    it('needs an answer about where they are going', async () => {
      await start(lists([], [departure('Kofi', '2')]), { stay: 'stay-Kofi' });
      expect(await store.checkOut()).toBe(false);
      expect(store.destinationMissing()).toBe(true);
      http.expectNone((request) => request.method === 'POST');
      store.chooseDestination('not_said');
      void store.checkOut();
      const request = await next('/stays/stay-Kofi/check-out');
      expect(request.request.body).toEqual({ destination: 'not_said' });
    });

    it('uses the plan if there is one', async () => {
      await start(lists([], [departure('Jory', '1', { going_to: 'own_home' })]));
      store.show('out');
      void store.checkOut();
      const request = await next('/check-out');
      expect(request.request.body).toEqual({ destination: 'own_home' });
    });
  });

  it('says so when the chosen guest is gone from the list', async () => {
    await start(lists([arrival('Emil', '1'), arrival('Wren', '2')]));
    changed();
    await look(lists([arrival('Wren', '2')]));
    expect(store.problem()).toEqual({ code: 'gone', name: 'Emil' });
    expect(store.selected()?.who.name).toBe('Wren');
  });

  it('keeps the old lists on screen without a connection', async () => {
    await start(lists([arrival('Emil', '1')]));
    changed();
    drop(await next('/arrivals'));
    await settle();
    expect([store.connection(), store.phase(), names()]).toEqual(['lost', 'ready', ['Emil']]);
    expect(store.blocked()).toBe(true);
  });

  it('saves food needs before checking in, and keeps them on the page', async () => {
    await start(lists([arrival('Emil', '1')]));
    const food = { needs: ['no_nuts' as const], agreed: true };
    void store.answerFood(food);
    void store.checkIn();
    http.expectNone((request) => request.url.endsWith('/stays'));
    const saved = await answer('/food-needs', food);
    expect(saved.request.body).toEqual({ site: 'here', ...food });
    await answer('/stays', { id: 'a' });
    await look(lists([]));
    expect(store.food()?.answers).toEqual(food);
  });

  it('says that food needs are not saved, and sends the newest answer later', async () => {
    await start(lists([arrival('Emil', '1')]));
    void store.answerFood({ needs: ['no_pork'], agreed: false });
    drop(await next('/food-needs'));
    await settle();
    expect(store.food()).toEqual({
      answers: { needs: ['no_pork'], agreed: false },
      unanswered: true,
    });
    changed();
    await look(lists([arrival('Emil', '1')]));
    await answer('/food-needs', { needs: ['no_pork'], agreed: false });
    expect(store.food()?.unanswered).toBe(false);
  });

  it('asks a family with one booking nothing about food', async () => {
    await start(lists([arrival('Haddad', '1', { food: null })]));
    expect(store.food()).toBeNull();
  });
});
