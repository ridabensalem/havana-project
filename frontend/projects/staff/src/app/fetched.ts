import { HttpContext, HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { background } from 'api';
import { inTime } from './answers';
import { Following } from './following';

const REFUSED = [400, 403, 404];

/**
 * What one page shows from the server. It looks again now and then, and when the connection
 * is back. That alone does not keep a shared computer signed in. If the server says that this person may not see it, the page forgets it at once.
 */
export class Fetched<T> {
  readonly data = signal<T | null>(null);
  readonly failed = signal(false);
  readonly following = new Following(() => this.look());
  readonly connection = this.following.connection;

  constructor(
    private readonly ask: (context: HttpContext) => Promise<T>,
    private readonly refused: (before: T | null) => void = () => undefined,
  ) {}

  readonly open = () => {
    this.failed.set(false);
    void this.following.refresh();
  };

  /** For the design check: a state that is hard to reach on purpose. */
  pose(data: T | null, offline = false): void {
    this.data.set(data);
    this.failed.set(!data);
    this.following.reachable.set(!offline);
  }

  private async look(): Promise<void> {
    try {
      const data = await inTime(this.ask(background()));
      if (this.following.closed) return;
      this.data.set(data);
      this.failed.set(false);
      this.following.reachable.set(true);
    } catch (error) {
      if (this.following.closed) return;
      const refused = error instanceof HttpErrorResponse && REFUSED.includes(error.status);
      this.following.reachable.set(refused);
      if (refused) {
        const before = this.data();
        this.data.set(null);
        this.refused(before);
      }
      this.failed.set(!this.data());
    }
  }
}
