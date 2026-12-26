import { HttpErrorResponse, HttpContext } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { background, LiveEvents } from 'api';
import { Fetched } from './fetched';
import { Sending } from './sending';

const settle = () => vi.advanceTimersByTimeAsync(0);
const refusal = (status: number, code = '') =>
  new HttpErrorResponse({ status, error: { code, message: '' } });

describe('Fetched and Sending', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    TestBed.configureTestingModule({
      providers: [{ provide: LiveEvents, useValue: { follow: () => () => undefined } }],
    });
  });
  afterEach(() => {
    vi.useRealTimers();
  });
  const make = <T>(work: () => T): T => TestBed.runInInjectionContext(work);

  it('looks by itself without keeping a shared computer signed in', async () => {
    const ask = vi.fn((context: HttpContext) => Promise.resolve([...context.keys()].length));
    const page = make(() => new Fetched(ask));
    page.open();
    await settle();
    expect(page.data()).toBe([...background().keys()].length);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(ask).toHaveBeenCalledTimes(2);
    expect([...(ask.mock.calls[1]?.[0].keys() ?? [])]).toHaveLength(1);
  });

  it('keeps what it shows without a connection, and forgets it when access ends', async () => {
    let answer = () => Promise.resolve('private');
    const refused = vi.fn();
    const page = make(() => new Fetched(() => answer(), refused));
    page.open();
    await settle();
    answer = () => Promise.reject(refusal(0));
    await page.following.refresh();
    expect([page.data(), page.connection()]).toEqual(['private', 'lost']);
    answer = () => Promise.reject(refusal(404));
    await page.following.refresh();
    expect([page.data(), page.failed()]).toEqual([null, true]);
    expect(refused).toHaveBeenCalledWith('private');
  });

  it('sends again until there is an answer, and says so meanwhile', async () => {
    const sending = make(() => new Sending());
    const send = vi.fn().mockRejectedValueOnce(refusal(0)).mockResolvedValueOnce('saved');
    const result = sending.run<string>(send);
    await settle();
    expect(sending.unanswered()).toBe(true);
    expect(await sending.run(send)).toBeNull(); // A second press sends nothing.
    await vi.advanceTimersByTimeAsync(5_000);
    expect(await result).toEqual({ answer: 'saved' });
    expect([send.mock.calls.length, sending.busy()]).toEqual([2, false]);
  });

  it('does not repeat something that was refused', async () => {
    const sending = make(() => new Sending());
    const send = vi.fn().mockRejectedValue(refusal(409, 'changed_meanwhile'));
    expect(await sending.run(send)).toBeNull();
    expect([send.mock.calls.length, sending.problem()]).toEqual([1, 'changed_meanwhile']);
  });
});
