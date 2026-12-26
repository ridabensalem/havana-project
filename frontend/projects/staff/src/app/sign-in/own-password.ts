import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { SignInApi } from 'api';
import { Button, Field, markReadyAfterRender, Message, TextInput } from 'ui';
import { Session } from '../session';
import { SignInFrame } from './frame';

const text = () => new FormControl('', { nonNullable: true });

/** For someone who came with the first password from an admin. */
@Component({
  selector: 'hh-own-password',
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
      <hh-sign-in-frame [heading]="t('ownPassword.heading')" [next]="t('ownPassword.next')">
        @if (problem(); as key) {
          <hh-message id="password-problem" kind="problem" icon="warning">{{
            t('ownPassword.problem.' + key)
          }}</hh-message>
        }
        <form [formGroup]="form" (ngSubmit)="submit()">
          <label hhField
            >{{ t('ownPassword.new')
            }}<input
              #field
              hhInput
              type="password"
              autocomplete="new-password"
              formControlName="first"
              aria-describedby="password-hint"
              [attr.aria-invalid]="problem() ? true : null"
          /></label>
          <p id="password-hint">{{ t('ownPassword.hint') }}</p>
          <label hhField
            >{{ t('ownPassword.again')
            }}<input
              hhInput
              type="password"
              autocomplete="new-password"
              formControlName="again"
              [attr.aria-invalid]="problem() === 'different' ? true : null"
          /></label>
          <button hhButton="primary" type="submit">{{ t('setUp.continue') }}</button>
        </form>
      </hh-sign-in-frame>
    </ng-container>
  `,
  styleUrl: './sign-in.css',
  styles: `
    p {
      margin: 0;
      color: var(--text-muted);
      font-size: 15px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OwnPassword {
  private readonly api = inject(SignInApi);
  private readonly session = inject(Session);
  private readonly router = inject(Router);
  private readonly field = viewChild.required<unknown, ElementRef<HTMLInputElement>>('field', {
    read: ElementRef,
  });
  private busy = false;
  protected readonly problem = signal('');
  protected readonly form = new FormGroup({ first: text(), again: text() });

  constructor() {
    markReadyAfterRender();
  }

  protected async submit(): Promise<void> {
    if (this.busy) return;
    const { first, again } = this.form.getRawValue();
    if (first.length < 8) return this.say('weak');
    if (first !== again) return this.say('different');
    this.busy = true;
    this.problem.set('');
    const answer = await this.api.chooseOwnPassword(first);
    this.busy = false;
    if (answer === 'done') {
      await this.router.navigateByUrl('/sign-in/set-up');
    } else if (answer === 'start_again') {
      await this.session.forget('start-again');
    } else this.say(answer);
  }

  private say(problem: string): void {
    this.problem.set(problem);
    this.field().nativeElement.focus();
  }
}
