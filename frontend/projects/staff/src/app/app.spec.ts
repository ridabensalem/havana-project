import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ApplicationInitStatus } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { Me, Role } from 'api';
import { App } from './app';
import { appConfig } from './app.config';

const person = (role: Role, shared = true): Me => ({
  name: 'Invented Person',
  roles: [{ role, organisation_wide: false, sites: [] }],
  shared_computer: shared,
});

describe('Staff app', () => {
  let fixture: ComponentFixture<App>;
  let http: HttpTestingController;
  const page = () => fixture.nativeElement as HTMLElement;
  const url = () => TestBed.inject(Router).url;
  const menu = () => [...page().querySelectorAll('nav .items a')].map((a) => a.textContent?.trim());

  /** Answers the next request for this address, once the app has sent it. */
  async function answer(address: string, body: object, status = 200): Promise<void> {
    const request = await vi.waitFor(() => http.expectOne((r) => r.url.endsWith(address)));
    request.flush(body, { status, statusText: 'x' });
  }

  async function open(address: string, me: Me | null): Promise<void> {
    const opened = TestBed.inject(Router).navigateByUrl(address);
    if (me) await answer('/me', me);
    else {
      await answer('/me', { code: 'not_authenticated' }, 401);
      await answer('/settings', { demo: true });
    }
    await opened;
    await fixture.whenStable();
  }

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [...appConfig.providers, provideHttpClientTesting()],
    });
    // The browser waits for this before it shows anything. TestBed does not.
    await TestBed.inject(ApplicationInitStatus).donePromise;
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(App);
  });

  it('sends a visitor to sign in, with real sentences and not translation keys', async () => {
    await open('/beds', null);
    expect(url()).toBe('/sign-in');
    expect(page().querySelector('h1')?.textContent).toBe('Staff sign in');
    expect(page().textContent).not.toMatch(/signIn\.|emoRole\./);
    expect(document.title).toBe('Staff sign in');
  });

  it.each<[Role, string, string[]]>([
    ['intake_worker', '/beds', ['Beds', 'New guest', 'Arrivals']],
    ['case_worker', '/cases', ['My cases', 'Homes', 'Reminders']],
    ['kitchen_lead', '/kitchen', ['Kitchen', 'Deliveries']],
    [
      'shelter_manager',
      '/tonight',
      [
        'Tonight',
        'Beds',
        'Arrivals',
        'Kitchen',
        'Volunteers',
        'Donations',
        'Reports',
        'Guest’s data',
      ],
    ],
    ['organisation_admin', '/reports', ['Reports', 'Staff', 'Shelters', 'Keeping records']],
    ['auditor', '/audit', ['Audit trail', 'Reports']],
  ])('shows %s only their own pages and opens the first', async (role, first, pages) => {
    await open('/', person(role));
    expect(url()).toBe(first);
    expect(menu()).toEqual(pages);
  });

  it('sends someone who opens a page of another role to their own first page', async () => {
    await open('/cases/rosa', person('kitchen_lead'));
    expect(url()).toBe('/kitchen');
  });

  describe('after ten minutes without activity', () => {
    const wait = async (minutes: number) => {
      vi.setSystemTime(Date.now() + minutes * 60_000);
      await vi.advanceTimersByTimeAsync(5_000);
    };
    afterEach(() => vi.useRealTimers());

    async function openAndFreeze(me: Me) {
      vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval', 'Date'] });
      // The timer must start on the false clock, so make the app again.
      TestBed.resetTestingModule();
      TestBed.configureTestingModule({
        providers: [...appConfig.providers, provideHttpClientTesting()],
      });
      await TestBed.inject(ApplicationInitStatus).donePromise;
      http = TestBed.inject(HttpTestingController);
      fixture = TestBed.createComponent(App);
      await open('/', me);
    }

    it('leaves the page on a shared computer and says why', async () => {
      await openAndFreeze(person('intake_worker'));
      await wait(9);
      expect(url()).toBe('/beds');
      await wait(1);
      await answer('/settings', { demo: false });
      await vi.waitFor(() => expect(url()).toBe('/sign-in'));
      await fixture.whenStable();
      expect(page().textContent).toContain('You were signed out after 10 minutes');
      expect(page().textContent).not.toContain('Invented Person');
      await answer('/auth/session', {}, 401);
    });

    it('starts again when someone presses a key', async () => {
      await openAndFreeze(person('intake_worker'));
      await wait(9);
      window.dispatchEvent(new KeyboardEvent('keydown'));
      await answer('/me', person('intake_worker'));
      await wait(9);
      expect(url()).toBe('/beds');
    });

    it('stays on a computer that nobody shares', async () => {
      await openAndFreeze(person('intake_worker', false));
      await wait(60);
      expect(url()).toBe('/beds');
    });
  });
});
