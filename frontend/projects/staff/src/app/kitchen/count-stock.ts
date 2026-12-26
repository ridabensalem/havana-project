import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  effect,
  ElementRef,
  inject,
  Injector,
  signal,
  untracked,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { CountReason, countStock, StockRow } from 'api';
import {
  Button,
  Card,
  Chip,
  markReadyWhen,
  Message,
  SectionHeading,
  TextInput,
  Uncertain,
} from 'ui';
import { CaseHeading } from '../cases/parts';
import { Sending } from '../sending';
import { KitchenNotLoaded } from './kitchen-not-loaded';
import { KitchenNews, kitchenPage } from './kitchen-tools';
import { amountText, expectText, problemKey, toAmount } from './kitchen-words';

const LESS: readonly CountReason[] = ['used', 'thrown_away', 'counted_wrong'];
const MORE: readonly CountReason[] = ['delivery_not_recorded', 'counted_wrong'];

export interface Counted {
  text: string;
  reason: CountReason | null;
}

/** What is really on the shelf. Each difference needs a reason. */
@Component({
  selector: 'hh-count-stock',
  imports: [
    Button,
    Card,
    CaseHeading,
    Chip,
    KitchenNotLoaded,
    Message,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        @if (sending.unanswered()) {
          <hh-message kind="connection" icon="offline">{{ t('kitchen.countOffline') }}</hh-message>
        }
        <hh-case-heading
          [back]="{ to: '/kitchen', label: t('kitchen.heading') }"
          [heading]="t('kitchen.count')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <h2 hhSectionHeading>{{ t('kitchen.shelf') }}</h2>
              <p class="small">{{ t('kitchen.shelfHint') }}</p>
              @for (row of rows(); track row.batch) {
                @let entry = entries()[row.batch];
                @let difference = differenceOf(row);
                <div class="line">
                  <div class="facts">
                    <div>
                      <strong>{{ row.item }}</strong>
                      <div class="muted">{{ expectText(t, formats(), row) }}</div>
                    </div>
                    <span class="amount">
                      <input
                        hhInput
                        type="text"
                        inputmode="decimal"
                        autocomplete="off"
                        maxlength="10"
                        [id]="'count-' + row.batch"
                        [readonly]="sending.busy()"
                        [attr.aria-label]="t('kitchen.countOf', { item: row.item, code: row.code })"
                        [attr.aria-invalid]="wrongNumber(row) || null"
                        [value]="entry?.text ?? ''"
                        (typed)="type(row, $event)"
                      />
                      <span class="unit">{{
                        row.unit === 'pieces' ? '' : t('kitchen.unit.many.' + row.unit)
                      }}</span>
                    </span>
                  </div>
                  @if (wrongNumber(row)) {
                    <span class="wrong">{{ t('kitchen.writeNumber') }}</span>
                  } @else if (difference === 0) {
                    <p class="small">{{ t('kitchen.same') }}</p>
                  } @else if (difference) {
                    @let label =
                      t(difference < 0 ? 'kitchen.lessThan' : 'kitchen.moreThan', {
                        amount: amountText(t, formats(), absolute(difference), row.unit),
                      });
                    <div class="group" role="group" [attr.aria-label]="row.item + '. ' + label">
                      <span>{{ label }}</span>
                      <div class="chips">
                        @for (reason of difference < 0 ? less : more; track reason) {
                          <button
                            type="button"
                            hhChip
                            [id]="'reason-' + row.batch + ($first ? '' : '-' + reason)"
                            [pressed]="entry?.reason === reason"
                            (click)="choose(row, reason)"
                          >
                            {{ t('kitchen.reason.' + reason) }}
                          </button>
                        }
                      </div>
                      @if (tried() && !entry?.reason) {
                        <span class="wrong">{{ t('kitchen.chooseReason') }}</span>
                      }
                    </div>
                  }
                </div>
              } @empty {
                <p class="small">{{ t('kitchen.noStockHint') }}</p>
              }
              @if (nothing()) {
                <hh-message kind="problem" icon="warning">{{
                  t('kitchen.countNothing')
                }}</hh-message>
              }
              @if (sending.unanswered()) {
                <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                  t('cases.notSavedHint')
                }}</hh-uncertain>
              }
              @if (sending.problem(); as code) {
                <hh-message kind="problem" icon="warning">{{ t(problemKey(code)) }}</hh-message>
              }
              <div class="actions">
                <button
                  type="button"
                  hhButton="primary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="save()"
                >
                  {{ t('kitchen.saveCount') }}
                </button>
                <button
                  type="button"
                  hhButton="secondary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="cancel()"
                >
                  {{ t('cases.cancel') }}
                </button>
              </div>
            </section>
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('kitchen.nothingLost') }}</h2>
              <p class="small">{{ t('kitchen.nothingLostHint') }}</p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          [heading]="t('kitchen.count')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './kitchen-forms.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CountStock {
  private readonly tools = kitchenPage();
  private readonly router = inject(Router);
  private readonly news = inject(KitchenNews);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly page = this.tools.page;
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  /** As they were when the page opened. A number that changes while you count is confusing. */
  protected readonly rows = signal<readonly StockRow[]>([]);
  protected readonly entries = signal<Readonly<Partial<Record<string, Counted>>>>({});
  protected readonly tried = signal(false);
  protected readonly nothing = signal(false);
  protected readonly less = LESS;
  protected readonly more = MORE;
  protected readonly absolute = Math.abs;
  protected readonly amountText = amountText;
  protected readonly expectText = expectText;
  protected readonly problemKey = problemKey;

  constructor() {
    this.page.open();
    effect(() => {
      const data = this.page.data();
      if (data && !untracked(this.rows).length) this.rows.set(data.stock);
    });
    const { draft, posed } = this.tools;
    if (draft?.state === 'filled') {
      effect(() => {
        const rows = this.rows();
        if (!rows.length || untracked(posed)) return;
        void import('./example').then((m) => {
          this.entries.set(m.counted(rows));
          posed.set(true);
        });
      });
    }
    markReadyWhen(() => (!!this.page.data() && !!draft === posed()) || this.page.failed());
  }

  protected wrongNumber(row: StockRow): boolean {
    const text = this.entries()[row.batch]?.text.trim();
    return this.tried() && !!text && toAmount(text) === null;
  }

  /** Null if it is not counted, or not a number. */
  protected differenceOf(row: StockRow): number | null {
    const counted = toAmount(this.entries()[row.batch]?.text ?? '');
    return counted === null ? null : Math.round((counted - row.amount) * 100) / 100;
  }

  protected type(row: StockRow, text: string): void {
    this.nothing.set(false);
    // A reason for less does not fit more, so a new number asks again.
    this.entries.update((all) => ({ ...all, [row.batch]: { text, reason: null } }));
  }

  protected choose(row: StockRow, reason: CountReason): void {
    if (this.sending.busy()) return;
    const text = this.entries()[row.batch]?.text ?? '';
    this.entries.update((all) => ({ ...all, [row.batch]: { text, reason } }));
  }

  protected cancel(): void {
    if (!this.sending.busy()) void this.router.navigate(['/kitchen']);
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const counted = this.rows().filter((row) => this.entries()[row.batch]?.text.trim());
    this.nothing.set(!counted.length);
    const first = this.rows()[0];
    if (!counted.length) {
      if (first) this.focus('count-' + first.batch);
      return;
    }
    for (const row of counted) {
      const difference = this.differenceOf(row);
      if (difference === null) return this.focus('count-' + row.batch);
      if (difference && !this.entries()[row.batch]?.reason) {
        return this.focus('reason-' + row.batch);
      }
    }
    const counts = counted.map((row) => ({
      batch: row.batch,
      expected: row.amount,
      counted: toAmount(this.entries()[row.batch]?.text ?? '') ?? 0,
      reason: this.entries()[row.batch]?.reason ?? undefined,
    }));
    const params = {
      slug: this.tools.site,
      'Idempotency-Key': crypto.randomUUID(),
      body: { counts },
    };
    const saved = await this.sending.run(() => this.tools.api.invoke(countStock, params));
    if (saved) {
      const { counted: n, changed } = saved.answer;
      this.news.tell(n === 1 ? 'kitchen.countSaved1' : 'kitchen.countSaved', { n, changed });
      void this.router.navigate(['/kitchen']);
    } else if (this.sending.problem() === 'changed_meanwhile') {
      await this.page.following.refresh();
      this.rows.set(this.page.data()?.stock ?? []);
      this.entries.update((all) =>
        Object.fromEntries(
          Object.entries(all).map(([batch, entry]) => [
            batch,
            { text: entry?.text ?? '', reason: null },
          ]),
        ),
      );
    }
  }

  private focus(id: string): void {
    const find = () => this.element.querySelector<HTMLElement>('#' + CSS.escape(id))?.focus();
    afterNextRender(find, { injector: this.injector });
  }
}
