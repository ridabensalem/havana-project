import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { codeOf, isNoAnswer } from './answers';

const BASE = '/_allauth/browser/v1';

export type SignInProblem = 'wrong' | 'too_many' | 'offline' | 'start_again';
export type PasswordAnswer = 'signed_in' | 'needs_code' | SignInProblem;
export type CodeAnswer = 'signed_in' | SignInProblem;

export type OwnPasswordAnswer = 'done' | 'weak' | 'same' | 'over' | 'offline' | 'start_again';

export interface PhoneSetUp {
  secret: string;
  qr: { size: number; path: string };
}

interface AllauthError {
  data?: { flows?: { id: string; is_pending?: boolean }[] };
  errors?: { code: string }[];
}

/** The few django-allauth addresses that the sign-in pages use. They are not in our own API. */
@Injectable({ providedIn: 'root' })
export class SignInApi {
  private readonly http = inject(HttpClient);

  async password(email: string, password: string): Promise<PasswordAnswer> {
    const attempt = () => firstValueFrom(this.http.post(`${BASE}/auth/login`, { email, password }));
    try {
      await attempt();
      return 'signed_in';
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 409) {
        // Someone is still signed in here. The newest person wins.
        await this.signOut();
        return attempt().then(
          () => 'signed_in' as const,
          (again: unknown) => this.explain(again),
        );
      }
      return this.explain(error);
    }
  }

  async code(code: string): Promise<CodeAnswer> {
    return this.send(`${BASE}/auth/2fa/authenticate`, code);
  }

  /** Null when this account already has a phone. */
  async startPhoneSetUp(): Promise<PhoneSetUp | null> {
    const answer = await firstValueFrom(
      this.http.get<{ data: PhoneSetUp | { type: string } }>(`${BASE}/account/authenticators/totp`),
    );
    return 'secret' in answer.data ? answer.data : null;
  }

  async finishPhoneSetUp(code: string): Promise<CodeAnswer> {
    return this.send(`${BASE}/account/authenticators/totp`, code);
  }

  /** The server shows them once. After that the list is empty. */
  async recoveryCodes(): Promise<readonly string[]> {
    const answer = await firstValueFrom(
      this.http.get<{ data: { unused_codes?: string[] } }>(
        `${BASE}/account/authenticators/recovery-codes`,
      ),
    );
    return answer.data.unused_codes ?? [];
  }

  /** Instead of the first password that an admin gave. */
  async chooseOwnPassword(password: string): Promise<OwnPasswordAnswer> {
    try {
      await firstValueFrom(this.http.post(`${BASE}/account/own-password`, { password }));
      return 'done';
    } catch (error) {
      if (isNoAnswer(error)) return 'offline';
      const code = codeOf(error);
      if (code === 'weak_password') return 'weak';
      if (code === 'same_password') return 'same';
      return code === 'first_password_over' ? 'over' : 'start_again';
    }
  }

  async signOut(): Promise<void> {
    try {
      await firstValueFrom(this.http.delete(`${BASE}/auth/session`));
    } catch (error) {
      // 401 is how django-allauth says that nobody is signed in any more.
      if (!(error instanceof HttpErrorResponse && error.status === 401)) throw error;
    }
  }

  private async send(url: string, code: string): Promise<CodeAnswer> {
    try {
      await firstValueFrom(this.http.post(url, { code: code.replace(/\s/g, '') }));
      return 'signed_in';
    } catch (error) {
      const answer = this.explain(error);
      return answer === 'needs_code' ? 'wrong' : answer;
    }
  }

  private explain(error: unknown): Exclude<PasswordAnswer, 'signed_in'> {
    if (!(error instanceof HttpErrorResponse)) throw error;
    const body = error.error as AllauthError | null;
    if (error.status === 429) return 'too_many';
    if (error.status === 400) {
      const tooMany = body?.errors?.some((item) => item.code === 'too_many_login_attempts');
      return tooMany ? 'too_many' : 'wrong';
    }
    if (error.status === 401) {
      const pending = body?.data?.flows?.find((flow) => flow.is_pending);
      return pending?.id === 'mfa_authenticate' ? 'needs_code' : 'start_again';
    }
    return error.status === 409 || error.status === 403 ? 'start_again' : 'offline';
  }
}
