import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import {
  computed,
  DestroyRef,
  DOCUMENT,
  inject,
  Injectable,
  Injector,
  signal,
} from '@angular/core';
import { CanActivateFn, Router, UrlTree } from '@angular/router';
import { Api, demoLogin, Me, me, Role, setSharedComputer, SignInApi } from 'api';
import { tap } from 'rxjs';
import { firstPageFor, Page, pagesFor } from './pages';

export const MINUTES_WITHOUT_ACTIVITY = 10;
const TELL_SERVER_EVERY = 60_000;
const OUTREACH = '/outreach/';

/** What the sign-in page explains when someone comes back to it. */
export type Notice = 'signed-out' | 'no-role' | 'start-again';

/** Who is signed in, and when that ends. The server decides both. This keeps the screen honest. */
@Injectable({ providedIn: 'root' })
export class Session {
  private readonly api = inject(Api);
  private readonly signInApi = inject(SignInApi);
  private readonly router = inject(Router);
  private readonly window = inject(DOCUMENT).defaultView;

  private readonly person = signal<Me | null>(null);
  readonly me = this.person.asReadonly();
  readonly roles = computed(() => this.me()?.roles.map((held) => held.role) ?? []);
  readonly pages = computed(() => pagesFor(this.roles()));
  readonly firstPage = computed(() => firstPageFor(this.roles()));

  /** Kept from the password step until the code is right. */
  sharedComputer = true;
  notice: Notice | null = null;

  private lastActivity = Date.now();
  private lastTold = Date.now();
  /** Other tabs of the same browser share the session, so they share activity too. */
  private readonly tabs =
    'BroadcastChannel' in globalThis ? new BroadcastChannel('havana-activity') : null;

  constructor() {
    const active = () => this.noteActivity();
    const events = ['pointerdown', 'keydown', 'wheel'] as const;
    for (const name of events) this.window?.addEventListener(name, active, { passive: true });
    const timer = setInterval(() => void this.endWhenIdle(), 5_000);
    if (this.tabs) this.tabs.onmessage = ({ data }) => this.hear(data as 'active' | 'changed');
    inject(DestroyRef).onDestroy(() => {
      for (const name of events) this.window?.removeEventListener(name, active);
      clearInterval(timer);
      this.tabs?.close();
    });
  }

  /** Ask the server who is signed in. Gives the page to go to instead, or true to go on. */
  async check(): Promise<true | UrlTree> {
    if (this.me()) return true;
    try {
      this.person.set(await this.api.invoke(me));
      this.lastActivity = this.lastTold = Date.now();
      return true;
    } catch (error) {
      const code = error instanceof HttpErrorResponse ? codeOf(error) : '';
      if (code === 'new_password_needed') return this.router.parseUrl('/sign-in/new-password');
      if (code === 'two_steps_needed') return this.router.parseUrl('/sign-in/set-up');
      if (code === 'no_role') this.notice = 'no-role';
      return this.router.parseUrl('/sign-in');
    }
  }

  /** After the last sign-in step: remember the kind of computer and open the first page. */
  async begin(): Promise<void> {
    this.person.set(null);
    this.notice = null;
    const next = await this.check();
    if (next !== true) {
      await this.router.navigateByUrl(next);
      return;
    }
    this.tabs?.postMessage('changed');
    if (!this.sharedComputer) {
      try {
        await this.api.invoke(setSharedComputer, { body: { shared_computer: false } });
        this.person.update((person) => person && { ...person, shared_computer: false });
      } catch {
        // The computer still counts as shared, which is the safe choice.
      }
    }
    if (!this.goesOutside()) await this.router.navigateByUrl(this.firstPage());
  }

  /** An outreach worker has no page here. The outreach app is a separate app. */
  goesOutside(): boolean {
    const outside = !this.pages().length && this.roles().includes('outreach_worker');
    if (outside) this.window?.location.assign(OUTREACH);
    return outside;
  }

  async beginDemo(persona: string): Promise<void> {
    const { lands_on: address } = await this.api.invoke(demoLogin, { body: { persona } });
    this.person.set(null);
    this.notice = null;
    this.tabs?.postMessage('changed');
    if (address.startsWith('/staff/')) {
      await this.router.navigateByUrl(address.slice('/staff'.length));
    } else {
      this.window?.location.assign(address); // The outreach app is a separate app.
    }
  }

  async signOut(): Promise<void> {
    await this.signInApi.signOut();
    this.tabs?.postMessage('changed');
    await this.forget(null);
  }

  /** Clears the screen at once, whatever the server says. */
  async forget(notice: Notice | null): Promise<void> {
    this.person.set(null);
    this.notice = notice;
    await this.router.navigateByUrl('/sign-in');
  }

  /** The design has no way to choose, so someone with several shelters uses the first. */
  firstSite(roles: readonly Role[]): string {
    const held = this.me()?.roles.filter((item) => roles.includes(item.role)) ?? [];
    return held.flatMap((item) => item.sites)[0]?.slug ?? '';
  }

  mayOpen(page: Page): boolean {
    return page.roles.some((role) => this.roles().includes(role));
  }

  /** Another tab was used, or someone signed in or out there. */
  private hear(news: 'active' | 'changed'): void {
    if (news === 'active') {
      this.lastActivity = Date.now();
    } else if (this.me()) {
      this.person.set(null);
      void this.router.navigateByUrl('/', { onSameUrlNavigation: 'reload' });
    }
  }

  private noteActivity(): void {
    const now = Date.now();
    if (this.isIdle(now)) return; // Too late. The timer is about to sign out.
    this.lastActivity = now;
    this.tabs?.postMessage('active');
    if (this.me() && now - this.lastTold > TELL_SERVER_EVERY) {
      this.lastTold = now;
      // Reading or typing without saving is activity too, so tell the server.
      void this.api.invoke(me).catch(() => undefined);
    }
  }

  private isIdle(now: number): boolean {
    const limit = MINUTES_WITHOUT_ACTIVITY * 60_000;
    return !!this.me()?.shared_computer && now - this.lastActivity >= limit;
  }

  private async endWhenIdle(): Promise<void> {
    if (!this.isIdle(Date.now())) return;
    await this.forget('signed-out');
    await this.signInApi.signOut().catch(() => undefined);
  }
}

function codeOf(error: HttpErrorResponse): string {
  return (error.error as { code?: string } | null)?.code ?? '';
}

/** When the server has ended the session, leave the page. Its guest details must not stay. */
export const leaveWhenSignedOut: HttpInterceptorFn = (request, next) => {
  const injector = inject(Injector); // Session itself uses HttpClient, so ask for it late.
  return next(request).pipe(
    tap({
      error: (error: unknown) => {
        const ended = error instanceof HttpErrorResponse && codeOf(error) === 'not_authenticated';
        if (!ended) return;
        const session = injector.get(Session);
        if (session.me()) void session.forget('signed-out');
      },
    }),
  );
};

export const signedIn: CanActivateFn = () => inject(Session).check();

/** Someone who opens a page of another role goes to their own first page. */
export const mayOpen =
  (page: Page): CanActivateFn =>
  () => {
    const session = inject(Session);
    return session.mayOpen(page) || inject(Router).parseUrl(session.firstPage());
  };

export const toFirstPage: CanActivateFn = () => {
  const session = inject(Session);
  return !session.goesOutside() && inject(Router).parseUrl(session.firstPage());
};
