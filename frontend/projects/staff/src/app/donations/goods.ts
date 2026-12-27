import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, Donations, donations, goodsBrought, Sending } from 'api';
import {
  Button,
  Card,
  Field,
  markReadyWhen,
  Message,
  SectionHeading,
  TextInput,
  Uncertain,
} from 'ui';
import { focusLater } from '../admin/find-focus';
import { casePage } from '../cases/page';
import { CaseHeading, NotLoaded } from '../cases/parts';
import { Fetched } from '../fetched';
import { giftProblem } from './donation-words';

/** Someone stands at the door with a gift. */
@Component({
  selector: 'hh-goods',
  imports: [
    Button,
    Card,
    CaseHeading,
    Field,
    Message,
    NotLoaded,
    RouterLink,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [back]="{ to: '/donations', label: t('donations.heading') }"
          [heading]="t('donations.brought')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        />
        <div class="columns">
          <div class="wide">
            @if (number()) {
              <section hhCard role="status">
                <h2 hhSectionHeading tabindex="-1" id="receipt">{{ t('donations.receiptIs') }}</h2>
                <div class="sum">{{ number() }}</div>
                <p class="small">{{ t('donations.giveNumber') }}</p>
                <div class="actions">
                  <a hhButton="primary" routerLink="/donations">{{ t('donations.back') }}</a>
                </div>
              </section>
            } @else {
              <section hhCard>
                <h2 hhSectionHeading>{{ t('donations.theyBrought') }}</h2>
                <label hhField class="day"
                  >{{ t('donations.number')
                  }}<input
                    hhInput
                    type="text"
                    autocomplete="off"
                    maxlength="10"
                    [readonly]="sending.busy()"
                    [value]="promise()"
                    (typed)="promise.set($event)"
                /></label>
                <div class="fields">
                  <label hhField
                    >{{ t('donations.item')
                    }}<input
                      hhInput
                      id="what"
                      type="text"
                      autocomplete="off"
                      maxlength="80"
                      [readonly]="sending.busy()"
                      [attr.aria-invalid]="wrong() === 'what' || null"
                      [value]="what()"
                      (typed)="what.set($event)"
                    />
                    @if (wrong() === 'what') {
                      <span class="wrong">{{ t('donations.wrong.what') }}</span>
                    }
                  </label>
                  <label hhField
                    >{{ t('donations.howMany')
                    }}<input
                      hhInput
                      id="amount"
                      type="text"
                      inputmode="numeric"
                      autocomplete="off"
                      maxlength="4"
                      [readonly]="sending.busy()"
                      [attr.aria-invalid]="wrong() === 'amount' || null"
                      [value]="amount()"
                      (typed)="amount.set($event)"
                    />
                    @if (wrong() === 'amount') {
                      <span class="wrong">{{ t('donations.wrong.amount') }}</span>
                    }
                  </label>
                </div>
                @if (sending.unanswered()) {
                  <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                    t('cases.notSavedHint')
                  }}</hh-uncertain>
                }
                @if (sending.problem(); as code) {
                  <hh-message kind="problem" icon="warning">{{ t(giftProblem(code)) }}</hh-message>
                }
                <div class="actions">
                  <button
                    type="button"
                    hhButton="primary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="save()"
                  >
                    {{ t('donations.saveGoods') }}
                  </button>
                  <button
                    type="button"
                    hhButton="secondary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="leave()"
                  >
                    {{ t('cases.cancel') }}
                  </button>
                </div>
              </section>
            }
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('donations.before') }}</h2>
              <p class="small">{{ t('donations.newOrClean') }}</p>
              <p class="small">{{ t('donations.food') }}</p>
              <p class="small">{{ t('donations.giveNumber') }}</p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          what="page"
          [back]="false"
          [heading]="t('donations.brought')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', '../homes/homes.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GoodsPage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly focus = focusLater();
  protected readonly page = new Fetched<Donations>((context) =>
    this.api.invoke(donations, undefined, context),
  );
  private readonly tools = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly giftProblem = giftProblem;
  protected readonly promise = signal('');
  protected readonly what = signal('');
  protected readonly amount = signal('');
  protected readonly wrong = signal<'' | 'what' | 'amount'>('');
  protected readonly number = signal('');

  constructor() {
    if (this.tools.draft) {
      this.promise.set('P-7K4M');
      this.what.set('Blankets');
      this.amount.set('5');
    }
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected leave(): void {
    if (!this.sending.busy()) void this.router.navigate(['/donations']);
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    const [what, text] = [this.what().trim(), this.amount().trim()];
    const amount = /^[1-9]\d{0,3}$/.test(text) ? Number(text) : 0;
    this.wrong.set(!what ? 'what' : !amount ? 'amount' : '');
    if (this.wrong()) {
      this.focus('#' + this.wrong());
      return;
    }
    const params = {
      'Idempotency-Key': crypto.randomUUID(),
      body: { promise: this.promise().trim(), what, amount },
    };
    const done = await this.sending.run(() => this.api.invoke(goodsBrought, params));
    if (!done) return;
    this.number.set(done.answer.number);
    this.focus('#receipt');
  }
}
