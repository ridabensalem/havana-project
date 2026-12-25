import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SignInApi } from './sign-in-api';

const waiting = { data: { flows: [{ id: 'mfa_authenticate', is_pending: true }] } };

describe('SignInApi', () => {
  let http: HttpTestingController;
  let api: SignInApi;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    api = TestBed.inject(SignInApi);
  });

  it.each([
    [200, {}, 'signed_in'],
    [401, waiting, 'needs_code'],
    [400, { errors: [{ code: 'email_password_mismatch' }] }, 'wrong'],
    [400, { errors: [{ code: 'too_many_login_attempts' }] }, 'too_many'],
    [429, {}, 'too_many'],
    [502, null, 'offline'],
  ])('answers a password that gets %s %o with %s', async (status, body, expected) => {
    const answer = api.password('a@example.org', 'x');
    http.expectOne((r) => r.url.endsWith('/auth/login')).flush(body, { status, statusText: 'x' });
    expect(await answer).toBe(expected);
  });

  it.each([
    [200, {}, 'signed_in'],
    [400, {}, 'wrong'],
    [401, {}, 'start_again'],
    [409, {}, 'start_again'],
  ])('answers a code that gets %s %o with %s', async (status, body, expected) => {
    const answer = api.code('123 456');
    const request = http.expectOne((r) => r.url.endsWith('/auth/2fa/authenticate'));
    expect(request.request.body).toEqual({ code: '123456' });
    request.flush(body, { status, statusText: 'x' });
    expect(await answer).toBe(expected);
  });
});
