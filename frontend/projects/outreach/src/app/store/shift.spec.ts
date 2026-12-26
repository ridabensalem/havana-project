import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Api, OutreachTonight, SentAction, SyncResult, TonightContact } from 'api';
import { cardsOf } from './cards';
import { ContactWords, Shift } from './shift';
import { Vault } from './vault';

const PIN = '482915';
const WORDS: ContactWords = { name: 'Secretname', place: 'Secretplace', gave: [], wants_bed: true };
const NOBODY: OutreachTonight = {
  staff: 'worker-1',
  demo_worker: false,
  now: '2026-12-25T18:40:00Z',
  timezone: 'UTC',
  team: 'Team Station',
  plan: null,
  contacts: [],
};
const offline = () => new HttpErrorResponse({ status: 0 });

/** A small server that applies everything, unless a test says something else. */
class Server {
  tonight = structuredClone(NOBODY);
  received: SentAction[][] = [];
  answer: (action: SentAction) => Partial<SyncResult> = () => ({});
  /** Runs after the work is done and before the answer leaves. */
  onTheWay: () => Promise<void> | void = () => undefined;
  before: () => void = () => undefined;

  invoke = async (_: unknown, params: { body?: { actions?: SentAction[] } } = {}) => {
    this.before();
    if (!params.body?.actions) return this.tonight;
    const { actions } = params.body;
    this.received.push(actions);
    const results = actions.map((action) => {
      const result = { id: action.id, result: 'applied', problem: null, current: null };
      const said = { ...result, ...this.answer(action) } as SyncResult;
      if (said.result === 'applied') this.keep(action);
      return said;
    });
    await this.onTheWay();
    return structuredClone({ results, tonight: this.tonight });
  };

  private keep(action: SentAction): void {
    const others = this.tonight.contacts.filter((item) => item.id !== action.contact);
    this.tonight.contacts = [...others, stored(action)];
  }
}

function stored(action: SentAction, bed: Partial<TonightContact['bed']> = {}): TonightContact {
  const none = { site: null, label: null, until: null, asked_at: NOBODY.now };
  return {
    id: action.contact,
    version: action.id,
    name: action.name ?? '',
    place: action.place ?? '',
    gave: action.gave ?? [],
    wants_bed: !!action.wants_bed,
    met_at: action.met_at ?? NOBODY.now,
    changed_at: NOBODY.now,
    ride: null,
    bed: { ...none, status: action.wants_bed ? 'sent' : 'not_wanted', ...bed },
  };
}

describe('A shift on a phone', () => {
  let server: Server;

  /** The app after it was closed and opened again. Only the database is left. */
  function restart(): Shift {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [{ provide: Api, useValue: { invoke: server.invoke } }],
    });
    return TestBed.inject(Shift);
  }
  async function started(): Promise<Shift> {
    const shift = restart();
    await shift.look();
    await shift.begin(PIN, server.tonight);
    return shift;
  }
  const noConnection = () => {
    server.before = () => {
      throw offline();
    };
  };
  const connection = () => (server.before = () => undefined);
  const cards = (shift: Shift) => cardsOf(shift.tonight(), shift.entries(), shift.now());

  beforeEach(async () => {
    vi.useRealTimers();
    server = new Server();
    await new Vault().empty();
  });

  it('opens after a restart without a connection, with every record', async () => {
    const first = await started();
    noConnection();
    await first.write(WORDS);
    await first.write({ ...WORDS, name: 'Another' });

    const again = restart();
    await again.look();
    expect(again.state()).toBe('locked');
    expect(again.unsent()).toBe(2);
    expect(again.entries()).toEqual([]);
    expect(await again.open('000000')).toBe('wrong');
    expect(await again.open(PIN)).toBe('open');
    expect(cards(again).map((card) => card.name)).toEqual(['Another', 'Secretname']);
    connection();
    await again.sync();
    expect(server.received[0].map((action) => action.name)).toEqual(['Secretname', 'Another']);
    expect(again.unsent()).toBe(0);
  });

  it('stores nothing that can be read without the PIN', async () => {
    const shift = await started();
    await shift.write(WORDS);
    await shift.sync();
    noConnection();
    await shift.write(WORDS);
    const readable = JSON.stringify(await new Vault().everything(), (_, value: unknown) =>
      value instanceof Uint8Array ? new TextDecoder('latin1').decode(value) : value,
    );
    expect(readable).toContain('Team Station');
    for (const secret of ['Secret', PIN, 'wants_bed']) expect(readable).not.toContain(secret);
  });

  it('never shows an unsent request as confirmed', async () => {
    const shift = await started();
    noConnection();
    await shift.write(WORDS);
    expect(cards(shift)[0].boxes).toEqual([{ kind: 'bed-unsent' }]);
  });

  it('shows a bed as confirmed only from the answer of the server', async () => {
    const shift = await started();
    await shift.write(WORDS);
    await shift.sync();
    expect(cards(shift)[0].boxes[0].kind).toBe('sent');
    const [contact] = server.tonight.contacts;
    contact.bed = { ...contact.bed, status: 'confirmed', site: 'Here', label: '1-01' };
    await shift.sync();
    expect(cards(shift)[0].boxes[0].kind).toBe('confirmed');
  });

  it('does not call a bed confirmed after its hold has ended', async () => {
    const shift = await started();
    await shift.write(WORDS);
    await shift.sync();
    const [contact] = server.tonight.contacts;
    const until = '2026-12-25T18:41:00Z';
    contact.bed = { ...contact.bed, status: 'confirmed', site: 'Here', label: '1-01', until };
    await shift.sync();
    const later = Date.parse('2026-12-25T18:42:00Z');
    expect(cardsOf(shift.tonight(), [], later)[0].boxes[0].kind).toBe('was-held');
  });

  it('keeps a record until the server has answered, and sends the same one again', async () => {
    const shift = await started();
    await shift.write(WORDS);
    server.onTheWay = () => {
      throw offline();
    };
    await shift.sync();
    expect([shift.unsent(), shift.online()]).toEqual([1, false]);
    server.onTheWay = () => undefined;
    server.answer = () => ({ result: 'already_applied' });
    await shift.sync();
    expect([shift.unsent(), shift.online()]).toEqual([0, true]);
    const [first, second] = server.received;
    expect(second).toEqual(first);
  });

  it('loses nothing when the app is open twice', async () => {
    const one = await started();
    noConnection();
    const two = TestBed.runInInjectionContext(() => new Shift());
    await two.look();
    await two.open(PIN);
    await Promise.all([one.write(WORDS), two.write({ ...WORDS, name: 'Another' })]);
    for (const shift of [one, two]) await vi.waitFor(() => expect(shift.unsent()).toBe(2));
    expect(await new Vault().count()).toBe(2);
    await one.end();
    await vi.waitFor(() => expect(two.state()).toBe('none'));
  });

  it('tries again soon when the phone is online but the connection does not work yet', async () => {
    const shift = await started();
    noConnection();
    await shift.write(WORDS);
    let tries = 0;
    server.before = () => {
      if (++tries < 2) throw offline();
    };
    globalThis.dispatchEvent(new Event('online'));
    await vi.waitFor(() => expect(shift.unsent()).toBe(0), 3_000);
    expect(shift.online()).toBe(true);
  });

  it('does not lose what someone writes while records are on their way', async () => {
    const shift = await started();
    const contact = await shift.write(WORDS);
    let second = Promise.resolve('');
    server.onTheWay = () => {
      server.onTheWay = () => undefined;
      second = shift.write({ ...WORDS, place: 'Later' }, contact);
    };
    await shift.sync();
    await second;
    await shift.sync();
    const [first, later] = server.received.flat();
    expect(later).toMatchObject({ place: 'Later', base: null, before: [first.id] });
    expect(shift.unsent()).toBe(0);
  });

  it('names the version it changed and the unsent actions before it', async () => {
    const shift = await started();
    const contact = await shift.write(WORDS);
    await shift.sync();
    const version = server.tonight.contacts[0].version;
    noConnection();
    await shift.write({ ...WORDS, gave: ['socks'] }, contact);
    await shift.write({ ...WORDS, gave: ['coat'] }, contact);
    const [one, two] = shift.entries();
    expect([one.base, one.before]).toEqual([version, []]);
    expect([two.base, two.before]).toEqual([version, [one.id]]);
    expect(two.number).toBeGreaterThan(one.number);
    expect(cards(shift)).toHaveLength(1);
  });

  describe('when someone else changed the same record', () => {
    const current = {
      version: 'theirs',
      name: 'Secretname',
      place: 'Ticket hall',
      gave: [],
      wants_bed: true,
      changed_at: NOBODY.now,
      changed_by: 'Invented',
      changed_by_team: 'Team North',
    };
    async function conflict() {
      const shift = await started();
      const contact = await shift.write(WORDS);
      server.answer = () => ({ result: 'conflict', current });
      await shift.sync();
      server.answer = () => ({});
      return { shift, contact };
    }

    it('keeps both versions until a person has chosen', async () => {
      const { shift, contact } = await conflict();
      await shift.sync();
      expect(server.received[1], 'nothing is sent by itself').toEqual([]);
      expect(cards(shift)[0].boxes).toEqual([{ kind: 'conflict' }]);
      expect(shift.conflictOf(contact)).toMatchObject({ mine: WORDS, theirs: current });
      expect(shift.needsPerson()).toBe(1);
    });

    it.each(['mine', 'theirs'] as const)('sends the choice "%s" as a new action', async (side) => {
      const { shift, contact } = await conflict();
      const [lost] = shift.entries();
      await shift.choose(contact, side);
      await shift.sync();
      const sent = server.received.flat().at(-1);
      expect(sent).toMatchObject({ base: 'theirs', before: [lost.id] });
      expect(sent?.place).toBe(side === 'mine' ? 'Secretplace' : 'Ticket hall');
      expect(shift.entries()).toEqual([]);
    });
  });

  it('keeps a refused record on the phone until someone corrects it', async () => {
    const shift = await started();
    const contact = await shift.write(WORDS);
    server.answer = () => ({ result: 'rejected', problem: 'place_missing' });
    await shift.sync();
    expect(cards(shift)[0].boxes).toEqual([{ kind: 'rejected', problem: 'place_missing' }]);
    server.answer = () => ({});
    await shift.write(WORDS, contact);
    await shift.sync();
    expect(server.received.at(-1)?.[0].before).toEqual([]);
    expect(shift.entries()).toEqual([]);
  });

  it('waits one minute after five wrong PINs, also after a restart', async () => {
    vi.useFakeTimers({ toFake: ['Date'], now: Date.now() });
    await started();
    const thief = restart();
    await thief.look();
    for (let i = 0; i < 4; i++) expect(await thief.open('111111')).toBe('wrong');
    expect(await thief.open('111111')).toBe('wait');
    const again = restart();
    await again.look();
    expect(await again.open(PIN), 'also the right one').toBe('wait');
    vi.setSystemTime(Date.now() + 61_000);
    expect(await again.open(PIN)).toBe('open');
  });

  it('deletes sent records after a day, and never unsent ones', async () => {
    vi.useFakeTimers({ toFake: ['Date'], now: Date.now() });
    const shift = await started();
    await shift.write(WORDS);
    await shift.sync();
    noConnection();
    await shift.write({ ...WORDS, name: 'Unsent' });
    vi.setSystemTime(Date.now() + 25 * 60 * 60_000);
    const again = restart();
    await again.look(); // Before anyone typed the PIN.
    expect((await new Vault().everything()).kept).toEqual([]);
    await again.open(PIN);
    expect(cards(again).map((card) => card.name)).toEqual(['Unsent']);
  });

  it('leaves nothing on the phone after signing out', async () => {
    const shift = await started();
    await shift.write(WORDS);
    await shift.end();
    expect(await new Vault().everything()).toEqual({ notes: [], kept: [], queue: [] });
    expect([shift.state(), shift.entries(), shift.tonight()]).toEqual(['none', [], null]);
  });

  it('keeps the records when the sign-in is over, and sends nothing for someone else', async () => {
    const shift = await started();
    await shift.write(WORDS);
    server.before = () => {
      throw new HttpErrorResponse({ status: 401, error: { code: 'not_authenticated' } });
    };
    await shift.sync();
    expect([shift.signedOut(), shift.unsent()]).toEqual([true, 1]);
    connection();
    expect(await shift.resume({ ...NOBODY, staff: 'worker-2' })).toBe(false);
    expect(server.received).toEqual([]);
    expect(await shift.resume(NOBODY)).toBe(true);
    expect([shift.signedOut(), shift.unsent()]).toEqual([false, 0]);
  });

  it('puts two examples on the phone of a demo worker, and never sends them', async () => {
    server.tonight.demo_worker = true;
    const shift = restart();
    await shift.look();
    await shift.beginDemo(server.tonight);
    expect(cards(shift).map((card) => card.name)).toEqual(['Woman, red scarf', 'Tariq']);
    await shift.write(WORDS);
    await shift.sync();
    expect(server.received.flat().map((action) => action.name)).toEqual(['Secretname']);
    expect([shift.unsent(), shift.realUnsent()]).toEqual([2, 0]);
    const again = restart();
    await again.look();
    expect(again.state(), 'the demo needs no PIN').toBe('open');
  });
});
