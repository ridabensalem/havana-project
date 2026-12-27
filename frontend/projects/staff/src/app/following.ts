import { computed, DestroyRef, inject, signal } from '@angular/core';
import { LiveEvents } from 'api';

export type Connection = 'live' | 'checking' | 'lost';

/** How often to look again by itself, in milliseconds. */
const LOOK_AGAIN: Record<Connection, number> = { live: 60_000, checking: 15_000, lost: 5_000 };

/**
 * Keeps one screen up to date: after live events, when the connection is back, and now and then.
 * `look` fetches once and says with `reachable` if the server answered. Create it in a store.
 */
export class Following {
  private readonly events = inject(LiveEvents);

  readonly reachable = signal(true);
  private readonly followed = signal(true);
  readonly connection = computed<Connection>(() =>
    this.reachable() ? (this.followed() ? 'live' : 'checking') : 'lost',
  );
  /** The screen is gone. Answers that come now must change nothing. */
  closed = false;

  private refreshing: Promise<void> | null = null;
  private next: Promise<void> | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private stop: (() => void) | undefined;

  constructor(private readonly look: () => Promise<void>) {
    const online = () => void this.refresh();
    const offline = () => this.reachable.set(false);
    globalThis.addEventListener('online', online);
    globalThis.addEventListener('offline', offline);
    inject(DestroyRef).onDestroy(() => {
      this.closed = true;
      this.stop?.();
      clearTimeout(this.timer);
      globalThis.removeEventListener('online', online);
      globalThis.removeEventListener('offline', offline);
    });
  }

  start(site: string): void {
    void this.refresh();
    this.stop = this.events.follow(
      site,
      () => void this.refresh(),
      (ok) => {
        this.followed.set(ok);
        if (!ok) this.later();
      },
    );
  }

  /** The server did not answer an action. */
  lose(): void {
    this.reachable.set(false);
    this.later();
  }

  /**
   * Looks once. An answer that is already on its way may be older than the call, so such a
   * call waits for one more look.
   */
  refresh(): Promise<void> {
    if (this.refreshing) {
      this.next ??= this.refreshing.then(() => {
        this.next = null;
        return this.closed ? undefined : this.refresh();
      });
      return this.next;
    }
    this.refreshing = this.look().finally(() => {
      this.refreshing = null;
      if (!this.closed && !this.next) this.later();
    });
    return this.refreshing;
  }

  private later(): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.refresh(), LOOK_AGAIN[this.connection()]);
  }
}
