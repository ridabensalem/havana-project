import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  ElementRef,
  inject,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, openWithReason } from 'api';
import { Button, Card, Field, markReadyWhen, Message, TextArea, TextInput, Uncertain } from 'ui';
import { Sending } from '../sending';
import { casePage } from './page';
import { CaseHeading, Nothing } from './parts';

const SHORTEST_REASON = 10;
type Wrong = 'who' | 'reason' | 'notFound' | 'several' | 'refused';

/** For a case worker outside the team: read a case for one hour, with a written reason. */
@Component({
  selector: 'hh-open-another',
  imports: [
    Button,
    Card,
    CaseHeading,
    Field,
    Message,
    Nothing,
    RouterLink,
    TextArea,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      <hh-case-heading
        [back]="{ to: '/cases', label: t('cases.all') }"
        [heading]="t('cases.openAnother')"
        [text]="t('cases.onlyIfUrgent')"
      />
      @if (over()) {
        <hh-nothing [heading]="t('cases.hourOver')" [text]="t('cases.hourOverHint')">
          <button type="button" hhButton="secondary" (click)="over.set(false)">
            {{ t('cases.newReason') }}
          </button>
        </hh-nothing>
      } @else {
        <div class="narrow">
          <section hhCard>
            @if (wrong(); as what) {
              <hh-message kind="problem" icon="warning">{{
                t('cases.emergency.' + what)
              }}</hh-message>
            }
            <label hhField
              >{{ t('cases.nicknameOrBed')
              }}<input
                data-field="who"
                hhInput
                type="text"
                autocomplete="off"
                maxlength="80"
                [readonly]="sending.busy()"
                [value]="who()"
                (typed)="who.set($event)"
            /></label>
            <label hhField
              >{{ t('cases.whyNow')
              }}<textarea
                data-field="reason"
                hhTextArea
                rows="4"
                maxlength="500"
                [readonly]="sending.busy()"
                [value]="reason()"
                (typed)="reason.set($event)"
              ></textarea>
            </label>
            <p class="small">{{ t('cases.noHealthDetails') }}</p>
            @if (sending.unanswered()) {
              <hh-uncertain [heading]="t('cases.notOpenYet')">{{
                t('cases.notSavedHint')
              }}</hh-uncertain>
            } @else {
              <hh-uncertain [heading]="t('cases.recorded')">{{
                t('cases.recordedHint')
              }}</hh-uncertain>
            }
            <div class="actions">
              <button
                type="button"
                hhButton="primary"
                [attr.aria-disabled]="sending.busy() || null"
                (click)="open()"
              >
                {{ t('cases.openForHour') }}
              </button>
              <a hhButton="secondary" routerLink="/cases">{{ t('cases.cancel') }}</a>
            </div>
          </section>
        </div>
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OpenAnother {
  private readonly api = inject(Api);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly router = inject(Router);
  protected readonly sending = new Sending();
  protected readonly who = signal('');
  protected readonly reason = signal('');
  protected readonly wrong = signal<Wrong | null>(null);
  /** Someone who was reading a case when the hour ended comes here. */
  protected readonly over = signal(false);

  constructor() {
    const { draft } = casePage(() => undefined);
    const ready = signal(!draft);
    const state = inject(DOCUMENT).defaultView?.history.state as { hourIsOver?: boolean } | null;
    this.over.set(!!state?.hourIsOver || draft?.state === 'over');
    if (draft) {
      void import('./example').then((m) => {
        if (draft.state === 'not-found') {
          this.who.set('Adda');
          this.reason.set(m.REASON);
          this.wrong.set('notFound');
        }
        ready.set(true);
      });
    }
    markReadyWhen(ready);
  }

  protected async open(): Promise<void> {
    if (this.sending.busy()) return;
    const [who, reason] = [this.who().trim(), this.reason().trim()];
    this.wrong.set(!who ? 'who' : reason.length < SHORTEST_REASON ? 'reason' : null);
    if (this.wrong()) {
      this.focus(who ? 'reason' : 'who');
      return;
    }
    const params = { 'Idempotency-Key': crypto.randomUUID(), body: { who, reason } };
    const opened = await this.sending.run(() => this.api.invoke(openWithReason, params));
    if (opened?.answer.case) {
      void this.router.navigate(['/cases', opened.answer.case]);
      return;
    }
    if (opened) this.wrong.set(opened.answer.found > 1 ? 'several' : 'notFound');
    else if (this.sending.problem()) this.wrong.set('refused');
    this.focus('who');
  }

  private focus(field: string): void {
    this.element.querySelector<HTMLElement>(`[data-field="${field}"]`)?.focus();
  }
}
