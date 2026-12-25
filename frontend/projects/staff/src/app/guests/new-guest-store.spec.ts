import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Board, Match, Registered, Registration, Suggestion } from 'api';
import { NewGuestStore, readBirthYear } from './new-guest-store';

const BOARD: Board = {
  site: { slug: 'here', name: 'Here', timezone: 'UTC' },
  now: '2026-12-25T18:40:00Z',
  counts: { all: 0, free: 0, held: 0, occupied: 0, cleaning: 0, closed: 0 },
  rooms: [],
  waiting: [],
  other_shelters: [],
};
const OPTIONS = {
  shelters: 3,
  options: [{ purpose: 'health_details', recipient: 'partner_clinic', ends_on: '2027-01-25' }],
};
const suggestion = (label: string, ready = true): Suggestion => ({
  beds: [{ bed: label, label }],
  room: 'Room 1',
  site: 'Here',
  elsewhere: false,
  ready,
  good: [],
  bad: [],
});
const SAMY: Match = {
  guest: 'samy',
  nickname: 'Samy',
  birth_year: null,
  birth_year_about: false,
  speaks: '',
  here: null,
  last_stay: null,
  reasons: ['name_sounds_the_same'],
};
const SAVED: Registered = { guest: 'new', merge: null, beds: [], ends_at: null };

describe('readBirthYear', () => {
  it.each([
    ['1985', { year: 1985, about: false }],
    ['About 1985', { year: 1985, about: true }],
    ['1985?', { year: 1985, about: true }],
    ['85', null],
    ['3000', null],
    ['1985 or 1986', null],
    ['12345', null],
  ])('%s', (text, answer) => {
    expect(readBirthYear(text)).toEqual(answer);
  });
});

describe('New guest store', () => {
  let store: NewGuestStore;
  let http: HttpTestingController;
  const done = vi.fn();

  const next = (path: string) =>
    vi.waitFor(() => http.expectOne((request) => request.url.endsWith(path)), { timeout: 2_000 });
  const settle = () => new Promise((resolve) => setTimeout(resolve));
  const bodyOf = (request: { request: { body: unknown } }) => request.request.body as Registration;

  /** The form with Sami in it, one possible duplicate and these beds. */
  async function filled(...beds: Suggestion[]): Promise<void> {
    store.nickname.set('Sami');
    store.fits.set(['men']);
    (await next('/duplicate-check')).flush({ matches: [SAMY] });
    (await next('/bed-suggestions')).flush({ suggestions: beds });
    await settle();
  }
  async function lookedAgain(...beds: Suggestion[]): Promise<void> {
    (await next('/duplicate-check')).flush({ matches: [SAMY] });
    (await next('/bed-suggestions')).flush({ suggestions: beds });
    await settle();
  }

  beforeEach(async () => {
    done.mockReset();
    TestBed.configureTestingModule({
      providers: [NewGuestStore, provideHttpClient(), provideHttpClientTesting()],
    });
    store = TestBed.inject(NewGuestStore);
    http = TestBed.inject(HttpTestingController);
    store.whenSaved(done);
    const opened = store.open('here');
    (await next('/board')).flush(BOARD);
    (await next('/consent-options')).flush(OPTIONS);
    await opened;
  });

  it('needs only a nickname, and starts with every consent empty', async () => {
    expect(store.agreed()).toEqual([]);
    expect(await store.save(false)).toBe('nickname');
    http.expectNone((request) => request.url.endsWith('/guests'));
    store.nickname.set('Sami');
    void store.save(false);
    const request = await next('/guests');
    expect(bodyOf(request)).toMatchObject({
      nickname: 'Sami',
      fits: [],
      consents: [{ purpose: 'health_details', agreed: false }],
    });
    expect(bodyOf(request).beds).toBeUndefined();
    request.flush(SAVED);
    await settle();
    expect(done).toHaveBeenCalledExactlyOnceWith(SAVED, null);
  });

  it('links two records only after someone said so, and lets them take it back', async () => {
    await filled(suggestion('1'));
    expect(store.question()?.guest).toBe('samy');
    store.decide(true);
    expect([store.question(), store.same()?.guest]).toEqual([null, 'samy']);
    store.undoDecision();
    expect([store.question()?.guest, store.same()]).toEqual(['samy', null]);
    store.decide(false);
    expect(store.allDifferent()).toBe(true);
    void store.save(true);
    const request = await next('/guests');
    expect(bodyOf(request).same_as).toBeUndefined();
    request.flush(SAVED);
  });

  it('asks why for another bed, but not for the first one', async () => {
    const [first, second] = [suggestion('1'), suggestion('2')];
    await filled(first, second);
    expect(store.chosen()).toBe(first);
    store.choose(second);
    expect(await store.save(true)).toBe('why');
    store.why.set('Wants to be near the door');
    void store.save(true);
    const request = await next('/guests');
    expect(bodyOf(request)).toMatchObject({
      beds: ['2'],
      first_suggestion: '1',
      why_not_first: 'Wants to be near the door',
    });
    request.flush(SAVED);
  });

  it('cannot hold a bed that is being cleaned', async () => {
    await filled(suggestion('1', false));
    await store.save(true);
    await settle();
    http.expectNone((request) => request.url.endsWith('/guests'));
  });

  it('keeps everything when someone else took the bed', async () => {
    const [first, second] = [suggestion('1'), suggestion('2')];
    await filled(first, second);
    store.decide(true);
    void store.save(true);
    const refused = { status: 409, statusText: 'Conflict' };
    (await next('/guests')).flush({ code: 'bed_taken' }, refused);
    await lookedAgain(second);
    expect(store.lost()?.suggestion).toBe(first);
    expect(store.chosen()).toBe(second);
    expect(store.nickname()).toBe('Sami');
    expect(store.same()?.guest).toBe('samy');
    expect(store.stopped()).toBe(false);
    expect(done).not.toHaveBeenCalled();
  });

  it('without an answer it is not saved, and it asks again with the same key and form', async () => {
    await filled(suggestion('1'));
    void store.save(true);
    const first = await next('/guests');
    first.error(new ProgressEvent('error'));
    await vi.waitFor(() => {
      expect(store.unanswered()).toBe(true);
    });
    expect(done).not.toHaveBeenCalled();
    void store.save(false);
    globalThis.dispatchEvent(new Event('online'));
    const second = await next('/guests');
    const key = 'Idempotency-Key';
    expect(second.request.headers.get(key)).toBe(first.request.headers.get(key));
    expect(second.request.body).toEqual(first.request.body);
    second.flush(SAVED);
    await settle();
    expect(done).toHaveBeenCalledTimes(1);
  });

  it('sends a step-free need as a kind of room', async () => {
    store.nickname.set('Sami');
    store.needs.set(['step_free']);
    void store.save(false);
    const request = await next('/guests');
    expect(bodyOf(request).fits).toEqual(['step_free']);
    request.flush(SAVED);
  });
});
