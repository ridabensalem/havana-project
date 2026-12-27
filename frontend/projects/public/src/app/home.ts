import { afterNextRender, ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  codeOf,
  draftOf,
  inTime,
  PublicNeed,
  publicNeeds,
  PublicShift,
  publicShifts,
  Receipt,
  receipt,
} from 'api';
import { Button, Field, Formats, House, markReadyWhen, Message, TextInput } from 'ui';
import { NotLoaded, SiteHeader } from './parts';
import {
  euros,
  goodsText,
  neededText,
  placesLeft,
  shelterPhone,
  shortDay,
  shortWhen,
  translator,
} from './words';

/** The build writes this page as HTML. The two lists come after it opened. */
@Component({
  selector: 'hh-home',
  imports: [
    Button,
    Field,
    House,
    Message,
    NotLoaded,
    RouterLink,
    SiteHeader,
    TextInput,
    TranslocoDirective,
  ],
  templateUrl: './home.html',
  styleUrl: './home.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Home {
  private readonly api = inject(Api);
  private readonly t = translator();
  protected readonly phone = shelterPhone();
  /** Null while they are on their way. */
  protected readonly needs = signal<readonly PublicNeed[] | null>(null);
  protected readonly needsFailed = signal(false);
  protected readonly shifts = signal<readonly PublicShift[] | null>(null);
  protected readonly shiftsFailed = signal(false);

  protected readonly number = signal('');
  protected readonly looking = signal(false);
  protected readonly gift = signal<Receipt | null>(null);
  protected readonly giftProblem = signal('');

  protected readonly windows = ['xx.x.', 'xxx.x', '.xx.x', 'x.xx.'];
  protected readonly waiting = [1, 2, 3, 4];
  protected readonly neededText = neededText;
  protected readonly placesLeft = placesLeft;
  protected readonly shortWhen = shortWhen;
  protected readonly shortDay = shortDay;
  protected readonly euros = euros;
  private readonly shown = signal(false);
  /** From "Follow this gift". The number is not in the address. */
  private readonly givenNow = inject(Router).currentNavigation()?.extras.state?.['gift'] as
    string | undefined;

  constructor() {
    const draft = draftOf(inject(ActivatedRoute).snapshot);
    afterNextRender(() => void this.open(draft?.state ?? null));
    markReadyWhen(() => this.shown());
  }

  private async open(state: string | null): Promise<void> {
    if (state === 'nothing-needed') {
      this.needs.set([]);
      this.shifts.set([]);
    } else if (state === 'no-connection') {
      this.needsFailed.set(true);
      this.shiftsFailed.set(true);
    } else await Promise.all([this.loadNeeds(), this.loadShifts()]);
    if (state === 'gift' || state === 'no-gift') {
      this.number.set(state === 'gift' ? 'HH-2048' : 'HH-9999');
      await this.showGift();
    }
    if (state === 'gift-partly' || state === 'gift-goods') {
      const number = state === 'gift-partly' ? 'HH-2049' : 'HH-2050';
      this.number.set(number);
      const { partlyUsed } = await import('./example');
      const found = await this.api.invoke(receipt, { number });
      this.gift.set(state === 'gift-partly' ? partlyUsed(found) : found);
    }
    const given = this.givenNow;
    if (given) {
      this.number.set(given);
      await this.showGift();
    }
    this.shown.set(true);
  }

  protected async loadNeeds(): Promise<void> {
    this.needsFailed.set(false);
    try {
      this.needs.set((await inTime(this.api.invoke(publicNeeds))).needs);
    } catch {
      this.needsFailed.set(true);
    }
  }

  protected async loadShifts(): Promise<void> {
    this.shiftsFailed.set(false);
    try {
      this.shifts.set((await inTime(this.api.invoke(publicShifts))).shifts);
    } catch {
      this.shiftsFailed.set(true);
    }
  }

  protected share(need: PublicNeed): number {
    return Math.min(100, (100 * need.promised) / need.needed);
  }

  protected giftHeading(gift: Receipt): string {
    const day = new Formats(this.t('code'), 'UTC').date(gift.given_on);
    if (gift.goods) return this.t('gift.brought', { what: goodsText(this.t, gift.goods), day });
    return this.t('gift.given', { money: euros(this.t, gift.cents ?? 0), day });
  }

  protected async showGift(): Promise<void> {
    const number = this.number().trim();
    if (this.looking()) return;
    this.gift.set(null);
    this.giftProblem.set('');
    if (!number) return this.giftProblem.set('empty');
    this.looking.set(true);
    try {
      this.gift.set(await inTime(this.api.invoke(receipt, { number })));
    } catch (error) {
      const code = codeOf(error);
      this.giftProblem.set(['not_found', 'throttled'].includes(code) ? code : 'failed');
    } finally {
      this.looking.set(false);
    }
  }
}
