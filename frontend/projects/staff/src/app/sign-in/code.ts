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
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { SignInApi } from 'api';
import { Button, Field, markReadyAfterRender, Message, TextInput } from 'ui';
import { Session } from '../session';
import { draftOf } from '../settings';
import { SignInFrame } from './frame';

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
      <hh-sign-in-frame [heading]="t(words() + '.heading')" [next]="t(words() + '.next')">
        @if (problem(); as key) {
          <hh-message id="code-problem" kind="problem" icon="warning">{{ t(key) }}</hh-message>
        }
        <form [formGroup]="form" (ngSubmit)="submit()">
          <label hhField
            >{{ t(words() + '.label')
            }}<input
              #field
              hhInput
              type="text"
              autocomplete="one-time-code"
              formControlName="code"
              [attr.inputmode]="recovery() ? 'text' : 'numeric'"
              [attr.aria-invalid]="problem() ? true : null"
              [attr.aria-describedby]="problem() ? 'code-problem' : null"
          /></label>
          <div class="actions">
            <button hhButton="primary" type="submit">{{ t('code.signIn') }}</button>
            <button hhButton="secondary" type="button" (click)="switchKind()">
              {{ t(recovery() ? 'recovery.useApp' : 'code.useRecovery') }}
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
  private readonly api = inject(SignInApi);
  private readonly session = inject(Session);
  private readonly draft = draftOf(inject(ActivatedRoute).snapshot);
  private readonly field = viewChild.required<unknown, ElementRef<HTMLInputElement>>('field', {
    read: ElementRef,
  });
  private busy = false;

  protected readonly recovery = signal(this.draft?.state === 'recovery');
  protected readonly problem = signal<string | null>(
    this.draft?.state === 'wrong' ? 'code.problem.wrong' : null,
  );
  protected readonly words = computed(() => (this.recovery() ? 'recovery' : 'code'));
  protected readonly form = new FormGroup({ code: new FormControl('', { nonNullable: true }) });

  constructor() {
    markReadyAfterRender();
    afterNextRender(() => this.field().nativeElement.focus());
  }

  protected switchKind(): void {
    this.recovery.update((on) => !on);
    this.problem.set(null);
    this.form.reset();
    this.field().nativeElement.focus();
  }

  protected async submit(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.problem.set(null);
    const answer = await this.api.code(this.form.getRawValue().code);
    this.busy = false;
    if (answer === 'signed_in') return this.session.begin();
    if (answer === 'start_again') return this.session.forget('start-again');
    this.form.reset();
    this.problem.set(
      answer === 'wrong' ? `${this.words()}.problem.wrong` : `code.problem.${answer}`,
    );
    this.field().nativeElement.focus();
  }
}
