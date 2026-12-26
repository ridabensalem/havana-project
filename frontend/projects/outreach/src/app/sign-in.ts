import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { SignInApi } from 'api';
import {
  Button,
  Field,
  Language,
  LanguageCode,
  Languages,
  markReadyAfterRender,
  Message,
  SectionHeading,
  TextInput,
} from 'ui';
import { Entrance } from './entrance';
import { Night } from './parts';

@Component({
  selector: 'hh-sign-in',
  imports: [
    Button,
    Field,
    Languages,
    Message,
    Night,
    SectionHeading,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      <hh-night><hh-languages [label]="t('language')" (chosen)="speak($event)" /></hh-night>
      <main class="body night">
        <div>
          <h1>{{ t('signIn.heading') }}</h1>
          <p class="muted">{{ t('signIn.next') }}</p>
        </div>
        @if (problem(); as key) {
          <hh-message kind="problem" icon="warning">{{ t('signIn.problem.' + key) }}</hh-message>
        }
        <form (submit)="$event.preventDefault(); submit()">
          <label hhField
            >{{ t('signIn.email')
            }}<input
              hhInput
              type="email"
              name="email"
              autocomplete="username"
              [placeholder]="t('signIn.emailHint')"
              [value]="email()"
              (typed)="email.set($event)"
          /></label>
          <label hhField
            >{{ t('signIn.password')
            }}<input
              hhInput
              type="password"
              name="password"
              autocomplete="current-password"
              [value]="password()"
              (typed)="password.set($event)"
          /></label>
          <button hhButton="primary" type="submit">{{ t('signIn.continue') }}</button>
        </form>
        @if (demo) {
          <section>
            <h2 hhSectionHeading>{{ t('signIn.demo') }}</h2>
            <button type="button" hhButton="secondary" (click)="tryDemo()">
              {{ t('signIn.demoWorker') }}
            </button>
            <p class="note">{{ t('signIn.demoNote') }}</p>
          </section>
        }
      </main>
    </ng-container>
  `,
  styleUrl: './page.css',
  styles: `
    section {
      display: flex;
      flex-direction: column;
      gap: 10px;
      padding-top: 18px;
      border-top: 1px solid var(--line);
    }
    h2 {
      line-height: 1.4;
    }
    .note {
      color: var(--text-muted);
      font-size: 14px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SignIn {
  private readonly api = inject(SignInApi);
  private readonly entrance = inject(Entrance);
  private readonly router = inject(Router);
  private readonly language = inject(Language);
  protected readonly demo = inject(ActivatedRoute).snapshot.data['demo'] === true;

  protected readonly email = signal('');
  protected readonly password = signal('');
  protected readonly problem = signal<string | null>(this.entrance.problem);
  private busy = false;

  constructor() {
    this.entrance.problem = null;
    markReadyAfterRender();
  }

  protected async speak(code: LanguageCode): Promise<void> {
    if (!(await this.language.choose(code, 'title.signIn'))) this.problem.set('offline');
  }

  protected async submit(): Promise<void> {
    await this.once(async () => {
      const answer = await this.api.password(this.email().trim(), this.password());
      this.password.set('');
      if (answer === 'needs_code') await this.router.navigateByUrl('/sign-in/code');
      else if (answer === 'signed_in') await this.go();
      else this.problem.set(answer);
    });
  }

  protected async tryDemo(): Promise<void> {
    await this.once(async () => {
      await this.entrance.enterDemo();
      this.problem.set(this.entrance.problem);
    });
  }

  private async go(): Promise<void> {
    await this.entrance.enter();
    // Still here: the page stays and says why.
    this.problem.set(this.entrance.problem);
  }

  private async once(work: () => Promise<void>): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.problem.set(null);
    try {
      await work();
    } catch {
      this.problem.set('offline');
    } finally {
      this.busy = false;
    }
  }
}
