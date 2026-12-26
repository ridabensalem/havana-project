import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { SignInApi } from 'api';
import { Button, Field, markReadyAfterRender, Message, TextInput } from 'ui';
import { Entrance } from './entrance';
import { Night } from './parts';

@Component({
  selector: 'hh-code',
  imports: [Button, Field, Message, Night, TextInput, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-night />
      <main class="body night">
        <form (submit)="$event.preventDefault(); submit()">
          <div>
            <h1>{{ t('code.heading') }}</h1>
            <p class="muted">{{ t('code.next') }}</p>
          </div>
          @if (problem(); as key) {
            <hh-message id="code-problem" kind="problem" icon="warning">{{ t(key) }}</hh-message>
          }
          <label hhField
            >{{ t('code.label')
            }}<input
              #field
              hhInput
              type="text"
              inputmode="numeric"
              autocomplete="one-time-code"
              [value]="code()"
              [attr.aria-invalid]="problem() ? true : null"
              [attr.aria-describedby]="problem() ? 'code-problem' : null"
              (typed)="code.set($event)"
          /></label>
          <div class="bottom">
            <button hhButton="primary" type="submit">{{ t('signIn.continue') }}</button>
          </div>
        </form>
      </main>
    </ng-container>
  `,
  styleUrl: './page.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Code {
  private readonly api = inject(SignInApi);
  private readonly entrance = inject(Entrance);
  private readonly router = inject(Router);
  private readonly field = viewChild.required<unknown, ElementRef<HTMLInputElement>>('field', {
    read: ElementRef,
  });
  protected readonly code = signal('');
  protected readonly problem = signal<string | null>(null);
  private busy = false;

  constructor() {
    markReadyAfterRender();
    afterNextRender(() => this.field().nativeElement.focus());
  }

  protected async submit(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.problem.set(null);
    const answer = await this.api.code(this.code());
    this.busy = false;
    if (answer === 'signed_in') {
      await this.entrance.enter();
    } else if (answer === 'start_again') {
      this.entrance.problem = 'start_again';
      await this.router.navigateByUrl('/sign-in');
    } else {
      this.code.set('');
      this.problem.set(answer === 'wrong' ? 'code.wrong' : `signIn.problem.${answer}`);
      this.field().nativeElement.focus();
    }
  }
}
