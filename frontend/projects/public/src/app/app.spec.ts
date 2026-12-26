import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ApplicationInitStatus } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { PublicNeed, PublicShift } from 'api';
import { App } from './app';
import { appConfig } from './app.config';
import { amount, inSentence, longWhen, neededText, placesLeft, shortWhen } from './words';

const BLANKETS: PublicNeed = {
  code: 'blankets',
  name: 'Blankets',
  needed: 25,
  promised: 9,
  unit: 'pieces',
};
const LENTILS: PublicNeed = {
  code: 'red-lentils',
  name: 'Red lentils',
  needed: 20,
  promised: 5,
  unit: 'kg',
};
const DINNER: PublicShift = {
  code: 'serve-dinner-26-dec',
  name: 'Serve dinner',
  starts_at: '2026-12-26T17:00:00Z',
  ends_at: '2026-12-26T20:00:00Z',
  timezone: 'UTC',
  site: 'Harbour Street',
  skill: '',
  places_left: 3,
};

describe('Public site', () => {
  let fixture: ComponentFixture<App>;
  let http: HttpTestingController;
  const page = () => fixture.nativeElement as HTMLElement;
  const text = () => page().textContent.replace(/\s+/g, ' ');
  const t = (key: string, values?: object) =>
    TestBed.inject(TranslocoService).translate<string>(key, values as Record<string, unknown>);

  async function answer(address: string, body: object, status = 200): Promise<void> {
    const request = await vi.waitFor(() => http.expectOne((r) => r.url.endsWith(address)));
    request.flush(body, { status, statusText: 'x' });
    await fixture.whenStable();
  }

  async function open(address: string): Promise<void> {
    await TestBed.inject(Router).navigateByUrl(address);
    await fixture.whenStable();
  }

  /** The page changes a moment after the answer. */
  const sees = (words: string) => vi.waitFor(() => expect(text()).toContain(words));

  const input = (selector: string, value: string) => {
    const field = page().querySelector(selector) as HTMLInputElement;
    field.value = value;
    field.dispatchEvent(new Event('input'));
  };
  const submit = async () => {
    page().querySelector('form')?.dispatchEvent(new Event('submit'));
    await fixture.whenStable();
  };

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [...appConfig.providers, provideHttpClientTesting()],
    });
    await TestBed.inject(ApplicationInitStatus).donePromise;
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(App);
  });

  it('shows real sentences, and each list when it arrives', async () => {
    await open('/');
    await sees('A warm bed tonight. A home of your own next.');
    await sees('Do you need a bed tonight?');
    await answer('/public/needs', { needs: [BLANKETS] });
    await sees('25 needed, 9 promised');
    await answer('/public/shifts', {}, 500);
    await sees('We could not load the evenings.');
    expect(text()).not.toMatch(/(hero|needs|shifts|gift)\.\w/);
    expect(document.title).toContain('Havana Home Residence');
  });

  it('says that a shift is not taken yet after the form is sent', async () => {
    await open('/shifts/serve-dinner-26-dec');
    await answer('/public/shifts/serve-dinner-26-dec', DINNER);
    await sees('3 places left');
    expect(document.title).toBe('Serve dinner, Havana Home Residence');
    await submit();
    await sees('Write your name.');
    http.expectNone((r) => r.url.endsWith('/public/signups'));

    input('#shift-name', 'Invented Person');
    input('#shift-email', 'invented@example.org');
    await submit();
    await answer('/public/signups', { link: null });
    await sees('The shift is not yours yet.');
    expect(text()).not.toContain('This is a demo');
  });

  it('asks for the certificate before sending', async () => {
    await open('/shifts/cook');
    await answer('/public/shifts/cook', { ...DINNER, code: 'cook', skill: 'food_hygiene' });
    await sees('I have a food hygiene certificate');
    input('#shift-name', 'Invented Person');
    input('#shift-email', 'invented@example.org');
    await submit();
    await sees('Tick the box if you have it');
    http.expectNone((r) => r.url.endsWith('/public/signups'));
  });

  it('opens the shifts with the key, which is never in an address that is sent', async () => {
    await open('/my-shifts#secret-key');
    const request = await vi.waitFor(() => http.expectOne((r) => r.url.endsWith('/my-shifts')));
    expect(request.request.urlWithParams).not.toContain('secret-key');
    expect(request.request.body).toEqual({ key: 'secret-key' });
    const news = { shift: 'Serve dinner', outcome: 'clash' };
    request.flush({ first_name: 'Invented', news, shifts: [] });
    await fixture.whenStable();
    await sees('Serve dinner is not yours. You have another shift');
  });

  it('ignores a late answer for an earlier link', async () => {
    await open('/my-shifts#first');
    const first = await vi.waitFor(() => http.expectOne((r) => r.url.endsWith('/my-shifts')));
    await open('/my-shifts#second');
    await answer('/my-shifts', { code: 'old_link' }, 404);
    await sees('This link does not work any more');
    first.flush({ first_name: 'Invented', news: null, shifts: [] });
    await new Promise((resolve) => setTimeout(resolve, 20));
    await fixture.whenStable();
    expect(text()).not.toContain('Hello Invented');
  });

  it('shows what is still needed when others were faster', async () => {
    await open('/give/red-lentils');
    await answer('/public/needs', { needs: [LENTILS] });
    await sees('How much can you bring, in kg?');
    input('#amount', '15');
    await submit();
    await sees('Promise 15 kg of red lentils');
    await answer('/public/pledges', { code: 'too_many' }, 409);
    await answer('/public/needs', { needs: [{ ...LENTILS, promised: 14 }] });
    await sees('We still need 6 kg.');
  });

  it('writes amounts, dates and places as people say them', () => {
    expect(neededText(t, BLANKETS)).toBe('25 needed, 9 promised');
    expect(neededText(t, LENTILS)).toBe('20 kg needed, 5 promised');
    expect(amount(t, 1, 'pairs')).toBe('1 pair');
    expect(amount(t, 2, 'loaves')).toBe('2 loaves');
    expect(shortWhen(t, DINNER)).toBe('Sat 26 Dec, 17:00 to 20:00');
    expect(longWhen(t, DINNER)).toBe('Saturday 26 December, 17:00 to 20:00');
    expect(shortWhen(t, { ...DINNER, timezone: 'Asia/Tokyo' })).toBe('Sun 27 Dec, 02:00 to 05:00');
    expect(placesLeft(t, 1)).toBe('1 place left');
    expect(inSentence('Warm socks')).toBe('warm socks');
  });
});
