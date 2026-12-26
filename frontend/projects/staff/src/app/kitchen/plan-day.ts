import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  ElementRef,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Cook, MealDay, planDay } from 'api';
import { Button, Card, Chip, Field, markReadyWhen, Message, TextInput, Uncertain } from 'ui';
import { CaseHeading } from '../cases/parts';
import { Sending } from '../sending';
import { KitchenNotLoaded } from './kitchen-not-loaded';
import { KitchenNews, kitchenPage } from './kitchen-tools';
import { problemKey } from './kitchen-words';

/** Who cooks on one day of this week, and what there is to eat. */
@Component({
  selector: 'hh-plan-day',
  imports: [
    Button,
    Card,
    CaseHeading,
    Chip,
    Field,
    KitchenNotLoaded,
    Message,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (day(); as form) {
        <hh-case-heading
          [back]="{ to: '/kitchen', label: t('kitchen.heading') }"
          [heading]="formats().fullDate(form.date)"
          [text]="t('kitchen.dayHint')"
        />
        <div class="narrow">
          <section hhCard>
            <div class="group" role="group" [attr.aria-label]="t('kitchen.whoCooks')">
              <span>{{ t('kitchen.whoCooks') }}</span>
              <div class="chips">
                @for (cook of cooks; track cook) {
                  <button
                    type="button"
                    hhChip
                    [pressed]="form.cook === cook"
                    (click)="change({ cook })"
                  >
                    {{ t('kitchen.cook.' + cook) }}
                  </button>
                }
              </div>
            </div>
            @if (form.cook === 'sponsor') {
              <label hhField
                >{{ t('kitchen.sponsorName')
                }}<input
                  hhInput
                  id="sponsor"
                  type="text"
                  autocomplete="off"
                  maxlength="80"
                  [placeholder]="t('kitchen.sponsorExample')"
                  [readonly]="sending.busy()"
                  [attr.aria-invalid]="missing() || null"
                  [value]="form.sponsor"
                  (typed)="change({ sponsor: $event })"
                />
                @if (missing()) {
                  <span class="wrong">{{ t('kitchen.missing.sponsor') }}</span>
                }
              </label>
              <p class="small">{{ t('kitchen.noPrivatePerson') }}</p>
            }
            <label hhField
              >{{ t('kitchen.menu')
              }}<input
                hhInput
                type="text"
                autocomplete="off"
                maxlength="200"
                [readonly]="sending.busy()"
                [value]="form.menu"
                (typed)="change({ menu: $event })"
            /></label>
            <label hhField
              >{{ t('kitchen.dinnerIsAt')
              }}<input
                hhInput
                type="time"
                [readonly]="sending.busy()"
                [value]="form.dinner_at"
                (typed)="change({ dinner_at: $event })"
            /></label>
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
                (click)="save(form)"
              >
                {{ t('kitchen.saveDay') }}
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
      } @else {
        <hh-kitchen-not-loaded
          [heading]="t('kitchen.week')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: '../cases/cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanDay {
  private readonly tools = kitchenPage();
  private readonly router = inject(Router);
  private readonly news = inject(KitchenNews);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly page = this.tools.page;
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly cooks: readonly Cook[] = ['our_kitchen', 'sponsor', 'nobody'];
  protected readonly problemKey = problemKey;
  protected readonly day = signal<MealDay | null>(null);
  private readonly tried = signal(false);
  protected readonly missing = computed(() => this.tried() && !this.day()?.sponsor.trim());

  constructor() {
    this.page.open();
    const { draft, param } = this.tools;
    effect(() => {
      const data = this.page.data();
      if (!data || untracked(this.day)) return;
      const found = data.week.find(({ date }) => date === param('date'));
      if (!found) void this.router.navigate(['/kitchen']);
      else this.day.set(draft?.state === 'sponsor' ? { ...found, cook: 'sponsor' } : found);
    });
    markReadyWhen(() => !!this.day() || this.page.failed());
  }

  protected change(more: Partial<MealDay>): void {
    if (!this.sending.busy()) this.day.update((day) => day && { ...day, ...more });
  }

  protected cancel(): void {
    if (!this.sending.busy()) void this.router.navigate(['/kitchen']);
  }

  protected async save(form: MealDay): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const { cook, sponsor, menu, dinner_at, date } = form;
    if (cook === 'sponsor' && !sponsor.trim()) {
      this.element.querySelector<HTMLElement>('#sponsor')?.focus();
      return;
    }
    const time = dinner_at ? { dinner_at } : {};
    const body = {
      cook,
      sponsor: cook === 'sponsor' ? sponsor.trim() : '',
      menu: menu.trim(),
      ...time,
    };
    const params = { slug: this.tools.site, day: date, body };
    const saved = await this.sending.run(() => this.tools.api.invoke(planDay, params));
    if (!saved) return;
    this.news.tell('kitchen.daySaved', { day: this.formats().fullDate(date) });
    void this.router.navigate(['/kitchen']);
  }
}
