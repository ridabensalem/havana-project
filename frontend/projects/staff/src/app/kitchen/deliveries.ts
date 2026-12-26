import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  signal,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Deliveries, deliveries, Delivery, Sending, takeBackDelivery } from 'api';
import { Button, Card, markReadyWhen, Message, SectionHeading } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading, Nothing } from '../cases/parts';
import { Fetched } from '../fetched';
import { keepPlace } from '../focus';
import { KitchenNotLoaded } from './kitchen-not-loaded';
import { kitchenSite } from './kitchen-tools';
import { amountText, deliveryText, problemKey } from './kitchen-words';

/** What arrived, by day. A wrong one stays here, crossed out. */
@Component({
  selector: 'hh-deliveries',
  imports: [
    Button,
    Card,
    CaseHeading,
    KitchenNotLoaded,
    Message,
    Nothing,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        @if (page.connection() === 'lost') {
          <hh-message kind="connection" icon="offline">{{
            t('kitchen.deliveriesNoConnection', { time: formats().time(data.now) })
          }}</hh-message>
        }
        <hh-case-heading
          [heading]="t('kitchen.deliveries')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        >
          @if (data.deliveries.length) {
            <a hhButton="primary" routerLink="/kitchen/delivery">{{ t('kitchen.record') }}</a>
          }
        </hh-case-heading>
        @if (sending.unanswered()) {
          <hh-message kind="connection" icon="offline">{{ t('arrivals.notSavedYet') }}</hh-message>
        }
        @if (sending.problem(); as code) {
          <hh-message kind="problem" icon="warning">{{ t(problemKey(code)) }}</hh-message>
        }
        @for (day of days(); track day.date) {
          <section hhCard>
            <h2 hhSectionHeading #heading tabindex="-1">
              {{ day.today ? t('kitchen.today') : formats().day(day.items[0]?.at ?? '') }}
            </h2>
            @for (item of day.items; track item.id) {
              @let amount = amountText(t, formats(), item.amount, item.unit);
              @let what = t('kitchen.itemAmount', { item: item.item, amount });
              <div class="row">
                <div>
                  <strong [class.crossed]="item.taken_back_at">{{ what }}</strong>
                  <div class="muted">{{ deliveryText(t, formats(), item) }}</div>
                </div>
                @if (!item.taken_back_at) {
                  <button
                    type="button"
                    hhButton="secondary"
                    [attr.aria-label]="t('kitchen.wasWrongWhat', { what })"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="takeBack(item)"
                  >
                    {{ t('kitchen.wasWrong') }}
                  </button>
                }
              </div>
            }
          </section>
        } @empty {
          <hh-nothing [heading]="t('kitchen.noDeliveries')" [text]="t('kitchen.noDeliveriesHint')">
            <a hhButton="primary" routerLink="/kitchen/delivery">{{ t('kitchen.record') }}</a>
          </hh-nothing>
        }
        @if (data.older) {
          <div class="actions">
            <button type="button" hhButton="secondary" (click)="showOlder()">
              {{ t('kitchen.showOlder') }}
            </button>
          </div>
        }
      } @else {
        <hh-kitchen-not-loaded
          failedKey="kitchen.deliveriesFailed"
          [back]="false"
          [heading]="t('kitchen.deliveries')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './kitchen-forms.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DeliveriesPage {
  private readonly tools = kitchenSite();
  private readonly injector = inject(Injector);
  private readonly all = signal(false);
  protected readonly page = new Fetched<Deliveries>((context) =>
    this.tools.api.invoke(deliveries, { slug: this.tools.site, all: this.all() }, context),
  );
  private readonly own = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.own.formats;
  protected readonly sending = new Sending();
  private readonly heading = viewChild<unknown, ElementRef<HTMLElement>>('heading', {
    read: ElementRef,
  });
  protected readonly amountText = amountText;
  protected readonly deliveryText = deliveryText;
  protected readonly problemKey = problemKey;
  protected readonly days = computed(() => {
    const data = this.page.data();
    if (!data) return [];
    const formats = this.formats();
    const found = new Map<string, Delivery[]>();
    for (const item of data.deliveries) {
      const date = formats.isoDay(item.at);
      found.set(date, [...(found.get(date) ?? []), item]);
    }
    const today = formats.isoDay(data.now);
    return [...found].map(([date, items]) => ({ date, items, today: date === today }));
  });

  constructor() {
    const { api, site } = this.tools;
    if (this.own.draft) void import('./example').then((m) => m.noDeliveries(api, site, this.page));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected async showOlder(): Promise<void> {
    this.all.set(true);
    await this.page.following.refresh();
    keepPlace(this.injector, () => this.heading());
  }

  protected async takeBack(item: Delivery): Promise<void> {
    const { api } = this.tools;
    const done = await this.sending.run(() =>
      api.invoke(takeBackDelivery, { delivery_id: item.id }),
    );
    if (!done) return;
    await this.page.following.refresh();
    keepPlace(this.injector, () => this.heading());
  }
}
