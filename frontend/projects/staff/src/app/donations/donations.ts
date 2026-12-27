import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, Donations, donations, LastGift, OpenPromise, Sending, useGifts } from 'api';
import {
  Button,
  Card,
  centsOf,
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
import { money } from '../homes/home-words';
import { giftProblem, giftText, goodsText } from './donation-words';

/** Gifts of money and things. Nobody writes down who gave them. */
@Component({
  selector: 'hh-donations',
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
          [heading]="t('donations.heading')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        >
          <a hhButton="primary" routerLink="/donations/new">{{ t('donations.brought') }}</a>
        </hh-case-heading>
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <h2 hhSectionHeading tabindex="-1" id="use">{{ t('donations.whatFor') }}</h2>
              <p class="small">{{ t('donations.oldest') }}</p>
              @if (saved()) {
                <p role="status">{{ saved() }}</p>
              }
              <div class="fields">
                <label hhField
                  >{{ t('donations.what')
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
                    <span class="wrong">{{ t('donations.whatWrong') }}</span>
                  }
                </label>
                <label hhField
                  >{{ t('donations.cost')
                  }}<input
                    hhInput
                    id="cost"
                    type="text"
                    inputmode="decimal"
                    autocomplete="off"
                    maxlength="9"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="wrong() === 'cost' || null"
                    [value]="cost()"
                    (typed)="cost.set($event)"
                  />
                  @if (wrong() === 'cost') {
                    <span class="wrong">{{ t('money.wrong') }}</span>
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
                  {{ t('donations.save') }}
                </button>
              </div>
            </section>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('donations.last') }}</h2>
              @for (gift of data.gifts; track gift.number) {
                <div class="row">
                  <div>
                    <strong>{{
                      t('donations.gift', {
                        number: gift.number,
                        what: giftText(tools.t, formats(), gift),
                      })
                    }}</strong>
                    <div class="muted">{{ about(gift) }}</div>
                  </div>
                </div>
              } @empty {
                <p class="small">{{ t('donations.none') }}</p>
              }
            </section>
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('donations.money') }}</h2>
              <div class="sum">{{ euros(data.unused_cents) }}</div>
              <p class="small">
                {{
                  t(
                    data.unused_cents <= data.month_cents
                      ? 'donations.left'
                      : 'donations.leftBefore',
                    { money: euros(data.month_cents) }
                  )
                }}
              </p>
            </section>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('donations.promised') }}</h2>
              @for (one of data.promised; track one.code) {
                <p class="small">{{ promiseText(one) }}</p>
              } @empty {
                <p class="small">{{ t('donations.noPromise') }}</p>
              }
            </section>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('donations.who') }}</h2>
              <p class="small">{{ t('donations.whoHint') }}</p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          what="page"
          [back]="false"
          [heading]="t('donations.heading')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', '../homes/homes.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DonationsPage {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  protected readonly page = new Fetched<Donations>((context) =>
    this.api.invoke(donations, undefined, context),
  );
  protected readonly tools = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly giftProblem = giftProblem;
  protected readonly giftText = giftText;
  protected readonly what = signal('');
  protected readonly cost = signal('');
  protected readonly wrong = signal<'' | 'what' | 'cost'>('');
  protected readonly saved = signal('');

  constructor() {
    if (this.tools.draft) void this.pose();
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  /** For the design check. The demo has other promises, because the public site needs those. */
  private async pose(): Promise<void> {
    const data = await this.api.invoke(donations);
    const until = '2027-01-01';
    this.what.set('20 litres of milk');
    this.cost.set('22.00');
    this.page.pose({
      ...data,
      promised: [
        { code: 'P-3HQC', what: 'Blankets', unit: 'pieces', amount: 4, until },
        { code: 'P-9TKE', what: 'Red lentils', unit: 'kg', amount: 5, until },
      ],
    });
  }

  protected euros(cents: number): string {
    return money(this.tools.t, this.formats(), cents);
  }

  protected promiseText(one: OpenPromise): string {
    const what = goodsText(this.tools.t, this.formats(), one);
    const day = this.formats().date(one.until);
    return this.tools.t('donations.promise', { what, code: one.code, day });
  }

  protected about(gift: LastGift): string {
    const { t } = this.tools;
    const day = this.formats().date(gift.given_on);
    if (gift.goods)
      return t(gift.promise ? 'donations.broughtFor' : 'donations.broughtOn', {
        day,
        code: gift.promise,
      });
    const used = !gift.used_cents
      ? t('donations.usedNone')
      : gift.used_cents === gift.cents
        ? t('donations.usedAll')
        : t('donations.usedPart', { money: this.euros(gift.used_cents) });
    return t('donations.given', { day, used });
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    const [what, cents] = [this.what().trim(), centsOf(this.cost())];
    this.saved.set('');
    this.wrong.set(!what ? 'what' : !cents ? 'cost' : '');
    if (!what || !cents) {
      this.focus('#' + this.wrong());
      return;
    }
    const params = { 'Idempotency-Key': crypto.randomUUID(), body: { what, cents } };
    const done = await this.sending.run(() => this.api.invoke(useGifts, params));
    if (done) {
      this.saved.set(this.tools.t('donations.saved', { what, money: this.euros(cents) }));
      this.what.set('');
      this.cost.set('');
      this.focus('#use');
    }
    if (done || this.sending.problem()) await this.page.following.refresh();
  }
}
