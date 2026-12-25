import { ChangeDetectionStrategy, Component, inject, input, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { RedirectCommand, ResolveFn, Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { SignInApi } from 'api';
import { Button, Checkbox, markReadyAfterRender, Message } from 'ui';
import { Session } from '../session';
import { draftOf } from '../settings';
import { SignInFrame } from './frame';

export const newRecoveryCodes: ResolveFn<readonly string[]> = async (route) => {
  const [api, router] = [inject(SignInApi), inject(Router)];
  if (route.parent && draftOf(route.parent)) return (await import('./example')).EXAMPLE_CODES;
  const codes = await api.recoveryCodes().catch(() => []);
  // The server shows them once. After that there is nothing to see here.
  return codes.length ? codes : new RedirectCommand(router.parseUrl('/'));
};

@Component({
  selector: 'hh-save-codes',
  imports: [Button, Checkbox, Message, ReactiveFormsModule, SignInFrame, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-sign-in-frame [heading]="t('saveCodes.heading')" [next]="t('saveCodes.next')">
        <ul class="codes" [attr.aria-label]="t('saveCodes.list')">
          @for (code of codes(); track code) {
            <li>{{ code.slice(0, 4) }} {{ code.slice(4) }}</li>
          }
        </ul>
        <div class="screen-only">{{ t('saveCodes.keep') }}</div>
        <button class="screen-only" hhButton="secondary" type="button" (click)="print()">
          {{ t('saveCodes.print') }}
        </button>
        @if (tickFirst()) {
          <hh-message kind="problem" icon="warning">{{ t('saveCodes.tickFirst') }}</hh-message>
        }
        <form class="screen-only" [formGroup]="form" (ngSubmit)="submit()">
          <label class="shared"
            ><input hhCheckbox type="checkbox" formControlName="saved" />{{
              t('saveCodes.saved')
            }}</label
          >
          <button hhButton="primary" type="submit">{{ t('saveCodes.continue') }}</button>
        </form>
      </hh-sign-in-frame>
    </ng-container>
  `,
  styleUrl: './sign-in.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SaveCodes {
  readonly codes = input.required<readonly string[]>();

  private readonly session = inject(Session);
  protected readonly tickFirst = signal(false);
  protected readonly form = new FormGroup({ saved: new FormControl(false, { nonNullable: true }) });

  constructor() {
    markReadyAfterRender();
  }

  protected print(): void {
    window.print();
  }

  protected async submit(): Promise<void> {
    this.tickFirst.set(!this.form.getRawValue().saved);
    if (!this.tickFirst()) await this.session.begin();
  }
}
