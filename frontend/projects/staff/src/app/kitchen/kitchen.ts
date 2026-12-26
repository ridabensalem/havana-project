import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Dinner, NeedCount, planDay } from 'api';
import { Button, Card, Icon, markReadyWhen, Message, SectionHeading } from 'ui';
import { CaseHeading } from '../cases/parts';
import { Sending } from '../sending';
import { KitchenNotLoaded } from './kitchen-not-loaded';
import { KitchenNews, kitchenPage } from './kitchen-tools';
import { amountText, BADGES, cookText, lastsText, problemKey } from './kitchen-words';

/** Pressing + five times is one change. */
const SAVE_AFTER = 1_000;
const MOST_SPARE = 500;
/** The longest bar, in percent of its row. */
const LONGEST = 72;

/** Tonight's portions, food needs as numbers, stock and the week. It never has a guest name. */
@Component({
  selector: 'hh-kitchen',
  imports: [
    Button,
    Card,
    CaseHeading,
    Icon,
    KitchenNotLoaded,
    Message,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  templateUrl: './kitchen.html',
  styleUrl: './kitchen.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class KitchenPage {
  private readonly tools = kitchenPage();
  protected readonly page = this.tools.page;
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly news = signal(inject(KitchenNews).take());
  protected readonly badges = BADGES;
  protected readonly amountText = amountText;
  protected readonly cookText = cookText;
  protected readonly lastsText = lastsText;
  protected readonly problemKey = problemKey;

  /** Chosen here and not saved yet. */
  private readonly wanted = signal<number | null>(null);
  protected readonly spare = computed(() => this.wanted() ?? this.page.data()?.dinner.spare ?? 0);
  private timer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    const { draft, api, site, posed } = this.tools;
    if (draft) {
      void import('./example').then(async (m) => {
        await m.kitchenPage(api, site, this.page, draft.state, (news) => this.news.set(news));
        posed.set(true);
      });
    } else this.page.open();
    inject(DestroyRef).onDestroy(() => {
      // Someone who presses + and leaves at once has still decided it.
      if (this.timer) this.send().catch(() => undefined);
      clearTimeout(this.timer);
    });
    markReadyWhen(() => (draft ? posed() : !!this.page.data() || this.page.failed()));
  }

  protected portions(dinner: Dinner): number {
    return dinner.guests_in + dinner.expected + this.spare();
  }

  protected width(counts: readonly NeedCount[], guests: number): number {
    return (LONGEST * guests) / Math.max(...counts.map((row) => row.guests));
  }

  protected adjust(by: 1 | -1): void {
    const next = this.spare() + by;
    if (next < 0 || next > MOST_SPARE) return;
    this.wanted.set(next);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.save(), SAVE_AFTER);
  }

  private async save(): Promise<void> {
    this.timer = undefined;
    if (this.sending.busy()) return; // The one on its way looks again when it is done.
    const wanted = this.wanted();
    const saved = await this.sending.run(() => this.send());
    if (saved) {
      const { spare } = saved.answer;
      this.page.data.update((data) => data && { ...data, dinner: { ...data.dinner, spare } });
    }
    if (this.wanted() !== wanted && saved) {
      if (!this.timer) await this.save();
      return;
    }
    this.wanted.set(null);
    void this.page.following.refresh();
  }

  private async send() {
    const day = this.page.data()?.today ?? '';
    const body = { spare: this.spare() };
    return this.tools.api.invoke(planDay, { slug: this.tools.site, day, body });
  }
}
