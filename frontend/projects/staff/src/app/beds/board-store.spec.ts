import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
  TestRequest,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Board, BoardBed, LiveEvents, markBackground, Waiting } from 'api';
import { BoardStore } from './board-store';

const who = (name: string, type: 'guest' | 'household' = 'guest') => ({ id: name, name, type });
const bed = (label: string, status: BoardBed['status'] = 'free', name = 'Kofi'): BoardBed => ({
  id: label,
  label,
  status,
  closed_reason: '',
  allocation: ['held', 'occupied'].includes(status)
    ? { id: `a-${label}`, who: who(name), since: '', ends_at: null }
    : null,
});
const waits = (name: string, fits: Waiting['fits'] = ['men']): Waiting => ({
  who: who(name),
  fits,
  source: 'at_door',
  since: null,
  coming_by_van: false,
  needs_no_stairs: false,
  adults: null,
  children: null,
});

function board(men: BoardBed[], waiting = [waits('Sami'), waits('Joel')]): Board {
  const offer = (kind: 'men' | 'women') =>
    waiting.filter(({ fits }) => !fits.length || fits.includes(kind)).map((entry) => entry.who.id);
  return {
    site: { slug: 'here', name: 'Here', timezone: 'UTC' },
    now: '2026-12-25T18:40:00Z',
    counts: { all: 0, free: 0, held: 0, occupied: 0, cleaning: 0, closed: 0 },
    rooms: [
      { name: 'Room 1', kind: 'men', beds: men, offer: offer('men') },
      { name: 'Room 2', kind: 'women', beds: [bed('2-01')], offer: offer('women') },
    ],
    waiting,
    other_shelters: [],
  };
}

describe('Bed board store', () => {
  let store: BoardStore;
  let http: HttpTestingController;
  let changed: () => void;
  let alive: (ok: boolean) => void;
  const stop = vi.fn();

  const next = (path: string) =>
    vi.waitFor(() => http.expectOne((request) => request.url.endsWith(path)));
  const settle = () => new Promise((done) => setTimeout(done));
  async function answerBoard(body: Board): Promise<TestRequest> {
    const request = await next('/board');
    request.flush(body);
    (await next('/current')).flush({ plan: null });
    await settle();
    return request;
  }
  const refuse = (request: TestRequest, code: string, status = 409) =>
    request.flush({ code, message: '', fields: {}, details: {} }, { status, statusText: 'x' });
  const drop = (request: TestRequest) => request.error(new ProgressEvent('error'));

  beforeEach(async () => {
    vi.clearAllMocks();
    TestBed.configureTestingModule({
      providers: [
        BoardStore,
        provideHttpClient(withInterceptors([markBackground])),
        provideHttpClientTesting(),
        {
          provide: LiveEvents,
          useValue: {
            follow: (_: string, onChange: () => void, onAlive: (ok: boolean) => void) => {
              changed = onChange;
              alive = onAlive;
              return stop;
            },
          },
        },
      ],
    });
    store = TestBed.inject(BoardStore);
    http = TestBed.inject(HttpTestingController);
    store.open('here');
    await answerBoard(board([bed('1-01', 'occupied'), bed('1-02'), bed('1-03')]));
    alive(true);
  });

  it('shows someone who was not asked about rooms for every free bed', async () => {
    store.open('here');
    await answerBoard(board([bed('1-01')], [waits('Sami', []), waits('Joel')]));
    const names = () => store.people().map((entry) => entry.who.name);
    expect(names()).toEqual(['Sami', 'Joel']);
    store.select('2-01');
    expect(names()).toEqual(['Sami']);
  });

  it('offers a bed in the order of the server, not of the waiting list', async () => {
    const answer = board([bed('1-02')]);
    const [room] = answer.rooms;
    if (room) room.offer = ['Joel', 'Sami'];
    changed();
    await answerBoard(answer);
    expect(store.people().map((entry) => entry.who.name)).toEqual(['Joel', 'Sami']);
    expect(store.chosen()?.who.name).toBe('Joel');
  });

  it('selects the first free bed and the first person it suits', () => {
    expect(store.selected()?.bed.label).toBe('1-02');
    expect(store.chosen()?.who.name).toBe('Sami');
    expect(store.connection()).toBe('live');
    store.select('2-01');
    expect(store.people()).toEqual([]);
    expect(store.chosen()).toBeUndefined();
  });

  it('refreshes after a change elsewhere, without counting as activity', async () => {
    changed();
    const request = await answerBoard(board([bed('1-02', 'occupied')]));
    expect(request.request.headers.get('X-Background')).toBe('1');
    expect(store.places()[0]?.bed.status).toBe('occupied');
    expect(store.selected()?.bed.label).toBe('2-01'); // Nobody is choosing, so show a free bed.
  });

  it('shows a hold only after the server confirmed it', async () => {
    void store.hold();
    const request = await next('/bed-holds');
    expect(request.request.body).toEqual({ bed: '1-02', guest: 'Sami' });
    expect(store.selected()?.bed.status).toBe('free');
    request.flush({});
    await answerBoard(board([bed('1-02', 'held', 'Sami'), bed('1-03')], [waits('Joel')]));
    expect(store.selected()?.bed.status).toBe('held');
    expect(store.taken()).toBeNull();
  });

  it('sends a household as a household', async () => {
    changed();
    const family = { ...waits('The Haddad family'), who: who('The Haddad family', 'household') };
    await answerBoard(board([bed('1-02')], [family]));
    void store.hold();
    expect((await next('/bed-holds')).request.body).toEqual({
      bed: '1-02',
      household: 'The Haddad family',
    });
  });

  it('explains a lost race and offers beds that suit the same person', async () => {
    void store.hold();
    refuse(await next('/bed-holds'), 'bed_taken');
    await answerBoard(board([bed('1-02', 'held', 'Joel'), bed('1-03')], [waits('Sami')]));
    expect(store.taken()?.name).toBe('Sami');
    expect(store.suggestions().map((option) => option.bed.label)).toEqual(['1-03']);
    store.select('1-03');
    expect(store.taken()).toBeNull();
    expect(store.chosen()?.who.name).toBe('Sami');
  });

  it('explains it too when the bed goes while someone is choosing', async () => {
    store.choose('Joel');
    changed();
    await answerBoard(board([bed('1-02', 'held', 'Sami')], [waits('Joel')]));
    expect(store.taken()?.name).toBe('Joel');
  });

  it('does not explain anything to a screen that nobody is using', async () => {
    changed();
    await answerBoard(board([bed('1-02', 'held', 'Joel'), bed('1-03')], [waits('Sami')]));
    expect(store.taken()).toBeNull();
  });

  it('never explains its own hold as taken by someone else', async () => {
    store.choose('Sami');
    void store.hold();
    const request = await next('/bed-holds');
    changed(); // The announcement can be faster than the answer.
    await answerBoard(board([bed('1-02', 'held', 'Sami')], [waits('Joel')]));
    expect(store.taken()).toBeNull();
    request.flush({});
    await answerBoard(board([bed('1-02', 'held', 'Sami')], [waits('Joel')]));
    expect(store.taken()).toBeNull();
  });

  describe('without a connection', () => {
    it('says that a hold is not confirmed, then asks again with the same key', async () => {
      void store.hold();
      const first = await next('/bed-holds');
      drop(first);
      await settle();
      expect(store.unanswered()?.name).toBe('Sami');
      expect(store.connection()).toBe('lost');
      expect(store.selected()?.bed.status).toBe('free');

      changed();
      await answerBoard(board([bed('1-02')]));
      const second = await next('/bed-holds');
      expect(second.request.headers.get('Idempotency-Key')).toBe(
        first.request.headers.get('Idempotency-Key'),
      );
      second.flush({});
      await answerBoard(board([bed('1-02', 'held', 'Sami')]));
      expect(store.unanswered()).toBeNull();
      expect(store.connection()).toBe('live');
    });

    it('keeps the old beds on screen and sends nothing', async () => {
      changed();
      drop(await next('/board'));
      (await next('/current')).flush({ plan: null });
      await settle();
      expect(store.connection()).toBe('lost');
      expect(store.board()).not.toBeNull();
      void store.hold();
      void store.release();
      await settle();
      http.expectNone((request) => request.method !== 'GET');
    });

    it('says when only the live updates stopped', () => {
      alive(false);
      expect(store.connection()).toBe('checking');
    });
  });

  it('explains other refusals and looks again', async () => {
    void store.hold();
    refuse(await next('/bed-holds'), 'guest_has_bed');
    await answerBoard(board([bed('1-02')]));
    expect(store.problem()).toBe('guest_has_bed');
    store.select('1-03');
    expect(store.problem()).toBeNull();
  });

  it('forgets the guests when the role is gone', async () => {
    changed();
    refuse(await next('/board'), 'permission_denied', 403);
    (await next('/current')).flush({ plan: null });
    await settle();
    expect(store.board()).toBeNull();
    expect(store.phase()).toBe('failed');
  });

  it('stops following when the page closes', () => {
    TestBed.resetTestingModule();
    expect(stop).toHaveBeenCalled();
  });
});
