import { DestroyRef, inject, signal } from '@angular/core';
import { codeOf, inTime, isNoAnswer } from './answers';

const TRY_AGAIN_AFTER = 5_000;

/**
 * Sends one change and tries again until there is an answer. Nothing counts as saved before
 * that. Give `run` a request that may arrive twice: with an Idempotency-Key, or harmless.
 */
export class Sending {
  readonly busy = signal(false);
  /** Sent without an answer. The page must say that it is not saved yet. */
  readonly unanswered = signal(false);
  /** The API's name for what went wrong, or empty. */
  readonly problem = signal('');
  private closed = false;
  private wake: () => void = () => undefined;

  constructor() {
    const online = () => {
      this.wake();
    };
    globalThis.addEventListener('online', online);
    inject(DestroyRef).onDestroy(() => {
      this.closed = true;
      this.wake();
      globalThis.removeEventListener('online', online);
    });
  }

  /** The answer, or null if it was refused, the page is gone or something else is on its way. */
  async run<T>(send: () => Promise<T>, within?: number): Promise<{ answer: T } | null> {
    if (this.busy()) return null;
    this.busy.set(true);
    this.problem.set('');
    try {
      while (!this.closed) {
        try {
          const answer = await inTime(send(), within);
          return this.closed ? null : { answer };
        } catch (error) {
          if (!isNoAnswer(error)) {
            this.problem.set(codeOf(error) || 'refused');
            return null;
          }
          this.unanswered.set(true);
          await this.pause();
        }
      }
      return null;
    } finally {
      this.busy.set(false);
      this.unanswered.set(false);
    }
  }

  private pause(): Promise<void> {
    return new Promise((resolve) => {
      const timer = setTimeout(resolve, TRY_AGAIN_AFTER);
      this.wake = () => {
        clearTimeout(timer);
        resolve();
      };
    });
  }
}
