import { LiveEvents } from './live-events';

class FakeSource extends EventTarget {
  static readonly CLOSED = 2;
  static all: FakeSource[] = [];
  readyState = 1;
  constructor(readonly url: string) {
    super();
    FakeSource.all.push(this);
  }
  close(): void {
    this.readyState = 2;
  }
  hear(type: string): void {
    this.dispatchEvent(new Event(type));
  }
}

describe('Live events', () => {
  const changed = vi.fn();
  const alive = vi.fn();
  let stop: () => void;
  const newest = () => FakeSource.all.at(-1) as FakeSource;

  beforeEach(() => {
    vi.useFakeTimers();
    vi.stubGlobal('EventSource', FakeSource);
    vi.clearAllMocks();
    FakeSource.all = [];
    stop = new LiveEvents().follow('harbour-street', changed, alive);
  });
  afterEach(() => {
    stop();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('fetches after every connection and every change, not after a heartbeat', () => {
    expect(newest().url).toBe('/api/v1/live?site=harbour-street');
    newest().hear('ready');
    newest().hear('message');
    newest().hear('heartbeat');
    expect(changed).toHaveBeenCalledTimes(2);
  });

  it('says nothing about the short pause when the server ends a stream', () => {
    newest().hear('ready');
    newest().hear('error');
    vi.advanceTimersByTime(3_000);
    newest().hear('ready');
    vi.advanceTimersByTime(30_000);
    expect(alive).not.toHaveBeenCalledWith(false);
  });

  it('says so when the connection stays away', () => {
    newest().hear('ready');
    newest().hear('error');
    vi.advanceTimersByTime(8_000);
    expect(alive).toHaveBeenLastCalledWith(false);
  });

  it('notices a connection that is silently gone, and opens a new one', () => {
    newest().hear('ready');
    vi.advanceTimersByTime(45_000);
    expect(FakeSource.all).toHaveLength(2);
    vi.advanceTimersByTime(8_000);
    expect(alive).toHaveBeenLastCalledWith(false);
  });

  it('tries again after an error answer', () => {
    newest().close();
    newest().hear('error');
    vi.advanceTimersByTime(5_000);
    expect(FakeSource.all).toHaveLength(2);
  });

  it('closes the connection when the page closes', () => {
    newest().hear('ready');
    stop();
    vi.advanceTimersByTime(120_000);
    expect(FakeSource.all).toHaveLength(1);
    expect(newest().readyState).toBe(2);
  });
});
