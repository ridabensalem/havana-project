import { HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import {
  ActivatedRouteSnapshot,
  CanActivateFn,
  Router,
  RouterStateSnapshot,
  UrlTree,
} from '@angular/router';
import {
  Api,
  codeOf,
  demoLogin,
  inTime,
  isDraftInDemo,
  OutreachTonight,
  outreachTonight,
  SignInApi,
} from 'api';
import { Shift } from './store/shift';

export type EntranceProblem = 'offline' | 'other_role' | 'set_up' | 'someone_else' | 'start_again';

/** From signing in to an open shift. */
@Injectable({ providedIn: 'root' })
export class Entrance {
  private readonly api = inject(Api);
  private readonly signInApi = inject(SignInApi);
  private readonly shift = inject(Shift);
  private readonly router = inject(Router);

  /** Why the sign-in page is open again. */
  problem: EntranceProblem | null = null;
  /** Kept from signing in until the PIN is chosen. */
  fresh: OutreachTonight | null = null;

  /** Someone has just signed in. Goes on to the PIN, or back to the records of this phone. */
  async enter(): Promise<void> {
    await this.router.navigateByUrl(await this.after());
  }

  async enterDemo(): Promise<void> {
    await this.api.invoke(demoLogin, { body: { persona: 'samir' } });
    await this.enter();
  }

  /** Where the app opens. True: the page that someone asked for. */
  async mayOpen(): Promise<true | UrlTree> {
    await this.shift.look();
    if (this.shift.state() === 'open') return true;
    if (this.shift.state() === 'locked') return this.router.parseUrl('/pin');
    const next = await this.after();
    return next === '/' ? true : this.router.parseUrl(next);
  }

  private async after(): Promise<string> {
    this.problem = null;
    let tonight: OutreachTonight;
    try {
      tonight = await inTime(this.api.invoke(outreachTonight));
    } catch (error) {
      return this.refuse(error);
    }
    await this.shift.look();
    if (this.shift.state() === 'none') {
      if (tonight.demo_worker) {
        await this.shift.beginDemo(tonight);
        return '/';
      }
      this.fresh = tonight;
      return '/pin';
    }
    if (this.shift.note()?.staff !== tonight.staff) {
      await this.signInApi.signOut().catch(() => undefined);
      this.problem = 'someone_else';
      return '/sign-in';
    }
    if (this.shift.state() === 'locked') {
      return '/pin';
    }
    await this.shift.resume(tonight);
    return '/';
  }

  private async refuse(error: unknown): Promise<string> {
    const code = codeOf(error);
    const status = error instanceof HttpErrorResponse ? error.status : 0;
    if (code === 'not_authenticated') return '/sign-in';
    if (code === 'two_steps_needed' || code === 'new_password_needed') this.problem = 'set_up';
    else if (status === 403) this.problem = 'other_role';
    else this.problem = 'offline';
    return '/sign-in';
  }
}

/** Which approved example the address asks for. Only in the demo. Guards run before data. */
export async function exampleState(
  route: ActivatedRouteSnapshot,
  state: RouterStateSnapshot,
): Promise<string | null> {
  const demo = await isDraftInDemo(route, state);
  return demo === true ? route.queryParamMap.get('state') : null;
}

export const shiftIsOpen: CanActivateFn = async (route, state) => {
  const [entrance, shift, example] = [inject(Entrance), inject(Shift), exampleState(route, state)];
  const answer = await entrance.mayOpen();
  const wanted = await example;
  if (answer === true && wanted) (await import('./example')).pose(shift, wanted);
  return answer;
};
