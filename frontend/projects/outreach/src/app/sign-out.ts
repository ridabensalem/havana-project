import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { SignInApi } from 'api';
import { Button, markReadyWhen, Message } from 'ui';
import { Connection } from './parts';
import { Shift } from './store/shift';

/** Deletes everything from this phone. It warns first about what nobody else has. */
@Component({
  selector: 'hh-sign-out',
  imports: [Button, Connection, Message, RouterLink, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-connection />
      <main class="body">
        <div>
          <a class="link" routerLink="/">{{ t('contact.back') }}</a>
          <h1>
            @if (!shift.online()) {
              {{ t('signOut.offline') }}
            } @else if (unsent().length; as n) {
              {{ t(n > 1 ? 'signOut.unsent' : 'signOut.unsent1', { n }) }}
            } @else {
              {{ t('signOut.heading') }}
            }
          </h1>
        </div>
        @if (failed()) {
          <hh-message kind="problem" icon="warning">{{ t('signOut.failed') }}</hh-message>
        }
        @if (!shift.online()) {
          <p>{{ t('signOut.offlineText') }}</p>
          <div class="bottom">
            <a hhButton="primary" routerLink="/">{{ t('contact.back') }}</a>
          </div>
        } @else if (unsent().length; as n) {
          <hh-message kind="problem" icon="warning">{{
            t(n > 1 ? 'signOut.lost' : 'signOut.lost1')
          }}</hh-message>
          <ul>
            @for (entry of unsent(); track entry.contact) {
              <li>
                <strong>{{ entry.name }}</strong>,
                {{ t(entry.wants_bed ? 'signOut.wantsBed' : 'signOut.noBed') }}
              </li>
            }
          </ul>
          <p>{{ t(shift.needsPerson() ? 'signOut.lookFirst' : 'signOut.waitFirst') }}</p>
          <div class="bottom">
            <a hhButton="primary" routerLink="/">{{ t('signOut.stay') }}</a>
            <button type="button" hhButton="secondary" (click)="leave()">
              {{ t(n > 1 ? 'signOut.delete' : 'signOut.delete1') }}
            </button>
          </div>
        } @else {
          <p>{{ t('signOut.text') }}</p>
          <div class="bottom">
            <button type="button" hhButton="primary" (click)="leave()">
              {{ t('signOut.go') }}
            </button>
            <a hhButton="secondary" routerLink="/">{{ t('signOut.stay') }}</a>
          </div>
        }
      </main>
    </ng-container>
  `,
  styleUrl: './page.css',
  styles: `
    ul {
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin: 0;
      padding: 0;
      list-style: none;
      overflow-wrap: anywhere;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SignOut {
  protected readonly shift = inject(Shift);
  private readonly api = inject(SignInApi);
  private readonly router = inject(Router);
  protected readonly failed = signal(false);
  private busy = false;

  /** One line for each person. The examples of the demo are not a loss. */
  protected readonly unsent = computed(() => {
    const last = new Map(
      this.shift
        .entries()
        .filter((entry) => !entry.example)
        .map((entry) => [entry.contact, entry]),
    );
    return [...last.values()].reverse();
  });

  constructor() {
    markReadyWhen(() => this.shift.state() === 'open');
    void this.shift.sync();
  }

  protected async leave(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.failed.set(false);
    try {
      await this.api.signOut();
      await this.shift.end();
      await this.router.navigateByUrl('/sign-in');
    } catch {
      this.failed.set(true);
    } finally {
      this.busy = false;
    }
  }
}
