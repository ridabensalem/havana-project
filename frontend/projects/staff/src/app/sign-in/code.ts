import { ChangeDetectionStrategy, Component } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, Field, markReadyAfterRender, Message, TextInput } from 'ui';
import { SignInFrame } from './frame';
import { previewState } from './preview-state';

@Component({
  selector: 'hh-code',
  imports: [
    Button,
    Field,
    Message,
    ReactiveFormsModule,
    RouterLink,
    SignInFrame,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      <hh-sign-in-frame [heading]="t(words + '.heading')" [next]="t(words + '.next')">
        @if (wrong) {
          <hh-message id="code-problem" kind="problem" icon="warning">{{
            t('code.wrong')
          }}</hh-message>
        }
        <form [formGroup]="form">
          <label hhField
            >{{ t(words + '.label')
            }}<input
              hhInput
              type="text"
              autocomplete="one-time-code"
              formControlName="code"
              [attr.inputmode]="recovery ? 'text' : 'numeric'"
              [attr.aria-invalid]="wrong || null"
              [attr.aria-describedby]="wrong ? 'code-problem' : null"
          /></label>
          <div class="actions">
            <button hhButton="primary" type="submit">{{ t('code.signIn') }}</button>
            <button hhButton="secondary" type="button">
              {{ t(recovery ? 'recovery.useApp' : 'code.useRecovery') }}
            </button>
          </div>
        </form>
        <a class="back" routerLink="/sign-in">{{ t('signIn.back') }}</a>
      </hh-sign-in-frame>
    </ng-container>
  `,
  styleUrl: './sign-in.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Code {
  private readonly state = previewState();
  protected readonly wrong = this.state === 'wrong';
  protected readonly recovery = this.state === 'recovery';
  protected readonly words = this.recovery ? 'recovery' : 'code';
  protected readonly form = new FormGroup({ code: new FormControl('', { nonNullable: true }) });

  constructor() {
    markReadyAfterRender();
  }
}
