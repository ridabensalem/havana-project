import { DOCUMENT, inject, Injectable, isDevMode, signal } from '@angular/core';

const TRIES = 10;
const PAUSE = 2_000;

/**
 * Can this phone open the app without a connection? Angular's service worker stores the files
 * only after some quiet seconds, and someone may walk out before that. So the app asks for every
 * file at once, and then looks whether they are really there.
 */
@Injectable({ providedIn: 'root' })
export class StoredApp {
  private readonly base = inject(DOCUMENT).baseURI;
  readonly state = signal<'checking' | 'stored' | 'missing'>(isDevMode() ? 'stored' : 'checking');
  private busy = false;

  async check(): Promise<void> {
    if (this.busy || this.state() === 'stored') return;
    this.busy = true;
    for (let i = 0; i < TRIES; i++) {
      if (await this.store().catch(() => false)) {
        this.state.set('stored');
        break;
      }
      await new Promise((done) => setTimeout(done, PAUSE));
    }
    if (this.state() !== 'stored') this.state.set('missing');
    this.busy = false;
  }

  private async store(): Promise<boolean> {
    if (!navigator.serviceWorker?.controller) return false;
    const answer = await fetch(new URL('ngsw.json', this.base));
    const { assetGroups } = (await answer.json()) as { assetGroups: { urls: string[] }[] };
    const files = assetGroups.flatMap((group) => group.urls);
    await Promise.all(files.map((file) => fetch(file)));
    const found = await Promise.all(files.map((file) => caches.match(file)));
    return found.every(Boolean);
  }
}
