import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { RedirectCommand, ResolveFn, Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { PhoneSetUp, SignInApi } from 'api';
import { Button, Field, markReadyAfterRender, Message, TextInput } from 'ui';
import { Session } from '../session';
import { draftOf } from '../settings';
import { SignInFrame } from './frame';

/** Fetches the key before the page opens, so the page never shows an empty picture. */
export const phoneToSetUp: ResolveFn<PhoneSetUp> = async (route) => {
  const [api, router, session] = [inject(SignInApi), inject(Router), inject(Session)];
  if (route.parent && draftOf(route.parent)) return (await import('./example')).EXAMPLE_PHONE;
  try {
    const phone = await api.startPhoneSetUp();
    if (phone) return phone;
    return new RedirectCommand(router.parseUrl('/'));
  } catch {
    session.notice = 'start-again';
    return new RedirectCommand(router.parseUrl('/sign-in'));
  }
};

@Component({
  selector: 'hh-set-up',
  imports: [
    Button,
    Field,
    Message,
    ReactiveFormsModule,
    SignInFrame,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      <hh-sign-in-frame [heading]="t('setUp.heading')" [next]="t('setUp.next')">
        <ol>
          <li>{{ t('setUp.install') }}</li>
          <li>
            {{ t('setUp.scan') }}
            <div class="scan">
              <svg
                class="qr"
                role="img"
                [attr.aria-label]="t('setUp.picture')"
                [attr.viewBox]="'0 0 ' + phone().qr.size + ' ' + phone().qr.size"
                shape-rendering="crispEdges"
              >
                <path [attr.d]="phone().qr.path" />
              </svg>
              <div class="key">
                {{ t('setUp.cannotScan') }}
                <strong>{{ key() }}</strong>
              </div>
            </div>
          </li>
          <li>{{ t('setUp.type') }}</li>
        </ol>
        @if (problem(); as key) {
          <hh-message id="code-problem" kind="problem" icon="warning">{{ t(key) }}</hh-message>
        }
        <form [formGroup]="form" (ngSubmit)="submit()">
          <label hhField
            >{{ t('code.label')
            }}<input
              #field
              hhInput
              type="text"
              inputmode="numeric"
              autocomplete="one-time-code"
              formControlName="code"
              [attr.aria-invalid]="problem() ? true : null"
              [attr.aria-describedby]="problem() ? 'code-problem' : null"
          /></label>
          <button hhButton="primary" type="submit">{{ t('setUp.continue') }}</button>
        </form>
      </hh-sign-in-frame>
    </ng-container>
  `,
  styleUrl: './sign-in.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetUp {
  readonly phone = input.required<PhoneSetUp>();

  private readonly api = inject(SignInApi);
  private readonly session = inject(Session);
  private readonly router = inject(Router);
  private readonly field = viewChild.required<unknown, ElementRef<HTMLInputElement>>('field', {
    read: ElementRef,
  });
  private busy = false;

  /** In groups of four, which are easier to type. */
  protected readonly key = computed(
    () =>
      this.phone()
        .secret.match(/.{1,4}/g)
        ?.join(' ') ?? '',
  );
  protected readonly problem = signal<string | null>(null);
  protected readonly form = new FormGroup({ code: new FormControl('', { nonNullable: true }) });

  constructor() {
    markReadyAfterRender();
  }

  protected async submit(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.problem.set(null);
    const answer = await this.api.finishPhoneSetUp(this.form.getRawValue().code);
    this.busy = false;
    if (answer === 'signed_in') {
      await this.router.navigateByUrl('/sign-in/recovery-codes');
      return;
    }
    if (answer === 'start_again') return this.session.forget('start-again');
    this.form.reset();
    this.problem.set(`code.problem.${answer}`);
    this.field().nativeElement.focus();
  }
}
