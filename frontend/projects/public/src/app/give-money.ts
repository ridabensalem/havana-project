import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  signal,
} from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, draftOf, Given, giveMoney, Sending } from 'api';
import {
  Button,
  centsOf,
  Choice,
  Field,
  Formats,
  markReadyWhen,
  Message,
  TextInput,
  Uncertain,
} from 'ui';
import { SitePage } from './parts';
import { euros, translator } from './words';

/** Only an example, so that a sum means something. */
const KILO_OF_LENTILS = 190;
const LEAST = 100;
const MOST = 500_000;

/** Give money without an account or a name. In test mode no money moves. */
@Component({
  selector: 'hh-give-money',
  imports: [
    Button,
    Choice,
    Field,
    Message,
    RouterLink,
    SitePage,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './give-money.html',
  styleUrl: './page.css',
  styles: `
    .amounts {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 12px;
    }
    .amounts button {
      min-height: 60px;
      border-radius: var(--radius-choice);
    }
    .amounts span {
      color: var(--text-soft);
      font-size: 15px;
    }
    .number {
      font-family: var(--font-title);
      font-weight: 700;
      font-size: 30px;
      line-height: 1.15;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GiveMoneyPage {
  private readonly api = inject(Api);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly t = translator();
  protected readonly sending = new Sending();
  protected readonly amounts = [1_000, 2_500, 6_000].map((cents) => ({
    cents,
    lentils: Math.floor(cents / KILO_OF_LENTILS),
  }));
  protected readonly euros = euros;
  protected readonly chosen = signal<number | 'other' | null>(null);
  protected readonly other = signal('');
  protected readonly wrong = signal<'' | 'choose' | 'amount'>('');
  protected readonly done = signal<Given | null>(null);
  protected readonly cents = computed(() => {
    const chosen = this.chosen();
    const cents = chosen === 'other' ? centsOf(this.other()) : chosen;
    return cents && cents >= LEAST && cents <= MOST ? cents : 0;
  });

  constructor() {
    const draft = draftOf(inject(ActivatedRoute).snapshot);
    if (draft?.state === 'done')
      this.done.set({ number: 'HH-2052', cents: 2_500, given_on: '2026-12-25', pay_at: '' });
    else if (draft) this.chosen.set(2_500);
    markReadyWhen(() => true);
  }

  protected proof(done: Given): string {
    const formats = new Formats(this.t('code'), 'UTC');
    const day = `${formats.date(done.given_on ?? '')} ${(done.given_on ?? '').slice(0, 4)}`;
    return this.t('given.proof', { money: euros(this.t, done.cents), day });
  }

  protected choose(amount: number | 'other'): void {
    if (this.sending.busy()) return;
    this.chosen.set(amount);
    this.wrong.set('');
    if (amount === 'other') this.focus('#amount');
  }

  protected print(): void {
    window.print();
  }

  protected async give(): Promise<void> {
    if (this.sending.busy()) return;
    const cents = this.cents();
    this.wrong.set(cents ? '' : this.chosen() === 'other' ? 'amount' : 'choose');
    if (!cents) return this.focus(this.wrong() === 'amount' ? '#amount' : '.amounts button');
    const params = { 'Idempotency-Key': crypto.randomUUID(), body: { cents } };
    const sent = await this.sending.run(() => this.api.invoke(giveMoney, params));
    if (!sent) return;
    if (sent.answer.pay_at) return window.location.assign(sent.answer.pay_at);
    this.done.set(sent.answer);
    this.focus('h1');
  }

  private focus(selector: string): void {
    const find = () => this.element.querySelector<HTMLElement>(selector)?.focus();
    afterNextRender(find, { injector: this.injector });
  }
}
