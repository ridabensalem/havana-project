import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, CanActivateFn, Router, RouterLink } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { draftOf, SignInApi } from 'api';
import { Button, Field, Formats, markReadyAfterRender, Message, TextInput } from 'ui';
import { Entrance, exampleState } from './entrance';
import { Night } from './parts';
import { Shift } from './store/shift';
import { pinProblem } from './words';

/** Someone chooses a PIN right after signing in, or types it to open the records again. */
export const pinIsNeeded: CanActivateFn = async (route, state) => {
  const [shift, entrance, router] = [inject(Shift), inject(Entrance), inject(Router)];
  const example = exampleState(route, state);
  await shift.look();
  const wanted = await example;
  if (wanted) {
    (await import('./example')).pose(shift, wanted);
    return true;
  }
  if (shift.state() === 'locked' || (shift.state() === 'none' && entrance.fresh)) return true;
  return router.parseUrl('/');
};

@Component({
  selector: 'hh-pin',
  imports: [Button, Field, Message, Night, RouterLink, TextInput, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-night />
      <main class="body night">
        <form (submit)="$event.preventDefault(); submit()">
          <div>
            <h1>{{ t(isNew ? 'pin.choose' : 'pin.enter') }}</h1>
            <p class="muted">
              {{ isNew ? t('pin.chooseText') : t(waiting().key, waiting().values) }}
            </p>
          </div>
          @if (problem(); as key) {
            <hh-message id="pin-problem" kind="problem" icon="warning">{{
              t('pin.' + key)
            }}</hh-message>
          }
          <label hhField
            >{{ t('pin.label')
            }}<input
              #first
              hhInput
              type="password"
              inputmode="numeric"
              maxlength="6"
              [attr.autocomplete]="isNew ? 'new-password' : 'off'"
              [value]="pin()"
              [attr.aria-invalid]="problem() ? true : null"
              [attr.aria-describedby]="problem() ? 'pin-problem' : null"
              (typed)="pin.set($event)"
          /></label>
          @if (isNew) {
            <label hhField
              >{{ t('pin.again')
              }}<input
                hhInput
                type="password"
                inputmode="numeric"
                maxlength="6"
                autocomplete="new-password"
                [value]="again()"
                (typed)="again.set($event)"
            /></label>
            <p>{{ t('pin.forgetting') }}</p>
          }
          <div class="bottom">
            <button hhButton="primary" type="submit" [attr.aria-disabled]="busy() || null">
              {{ t(isNew ? 'pin.start' : 'pin.open') }}
            </button>
            @if (!isNew) {
              <div class="center">
                <a class="link" routerLink="/pin/forgot">{{ t('pin.forgot') }}</a>
              </div>
            }
          </div>
        </form>
      </main>
    </ng-container>
  `,
  styleUrl: './page.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PinPage {
  private readonly shift = inject(Shift);
  private readonly entrance = inject(Entrance);
  private readonly router = inject(Router);
  private readonly language = inject(TranslocoService);
  private readonly draft = draftOf(inject(ActivatedRoute).snapshot);
  private readonly first = viewChild.required<unknown, ElementRef<HTMLInputElement>>('first', {
    read: ElementRef,
  });

  protected readonly isNew = this.shift.state() === 'none' || this.draft?.state === 'choose';
  protected readonly pin = signal('');
  protected readonly again = signal('');
  protected readonly busy = signal(false);
  protected readonly problem = signal<string | null>(
    this.draft?.state === 'wrong' ? 'wrong' : null,
  );

  protected readonly waiting = computed(() => {
    const note = this.shift.note();
    const n = this.shift.unsent();
    const formats = new Formats(this.language.getActiveLang(), note?.timezone ?? 'UTC');
    return {
      key: n > 1 ? 'pin.waiting' : `pin.waiting${n}`,
      values: {
        n,
        team: note?.team ?? this.language.translate('pin.noTeam'),
        time: note ? formats.time(note.since) : '',
      },
    };
  });

  constructor() {
    markReadyAfterRender();
    afterNextRender(() => this.first().nativeElement.focus());
  }

  protected async submit(): Promise<void> {
    if (this.busy()) return;
    this.busy.set(true);
    this.problem.set(null);
    const problem = this.isNew ? await this.start() : await this.open();
    this.busy.set(false);
    if (!problem) {
      await this.router.navigateByUrl('/');
      return;
    }
    this.problem.set(problem);
    this.pin.set('');
    this.again.set('');
    this.first().nativeElement.focus();
  }

  private async start(): Promise<string | null> {
    const problem = pinProblem(this.pin(), this.again());
    if (problem || !this.entrance.fresh) return problem;
    await this.shift.begin(this.pin(), this.entrance.fresh);
    this.entrance.fresh = null;
    return null;
  }

  private async open(): Promise<string | null> {
    const answer = await this.shift.open(this.pin());
    return answer === 'open' ? null : answer;
  }
}

/** Nobody can open the records without the PIN, so the only way on is to delete them. */
@Component({
  selector: 'hh-forgot-pin',
  imports: [Button, Message, Night, RouterLink, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-night />
      <main class="body night">
        <h1>{{ t('pin.forgotHeading') }}</h1>
        @if (shift.unsent(); as n) {
          <hh-message kind="problem" icon="warning">{{
            t(n > 1 ? 'pin.lost' : 'pin.lost1', { n })
          }}</hh-message>
          <p>{{ t('pin.tryFirst') }}</p>
        }
        <p>{{ t('pin.startAgain') }}</p>
        @if (offline()) {
          <hh-message kind="problem" icon="warning">{{ t('signIn.problem.offline') }}</hh-message>
        }
        <div class="bottom">
          <a hhButton="primary" routerLink="/pin">{{ t('pin.tryAgain') }}</a>
          <button type="button" hhButton="secondary" (click)="startAgain()">
            {{ t('pin.delete') }}
          </button>
        </div>
      </main>
    </ng-container>
  `,
  styleUrl: './page.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ForgotPin {
  protected readonly shift = inject(Shift);
  protected readonly offline = signal(false);
  private readonly api = inject(SignInApi);
  private readonly router = inject(Router);

  constructor() {
    markReadyAfterRender();
  }

  protected async startAgain(): Promise<void> {
    try {
      // First on the server. Otherwise whoever holds the phone could go on without a password.
      await this.api.signOut();
    } catch {
      this.offline.set(true);
      return;
    }
    await this.shift.end();
    await this.router.navigateByUrl('/sign-in');
  }
}
