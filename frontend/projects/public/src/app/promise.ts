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
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, draftOf, inTime, promise, Promised, PublicNeed, publicNeeds, Sending } from 'api';
import { Button, Field, Formats, markReadyWhen, Message, TextInput, Uncertain } from 'ui';
import { NotLoaded, SitePage } from './parts';
import { amount, inSentence, neededText, shelterPhone, translator } from './words';

/** Promise to bring something. It needs no name. */
@Component({
  selector: 'hh-promise',
  imports: [
    Button,
    Field,
    Message,
    NotLoaded,
    RouterLink,
    SitePage,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './promise.html',
  styleUrl: './page.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PromisePage {
  private readonly api = inject(Api);
  private readonly route = inject(ActivatedRoute);
  private readonly title = inject(Title);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly t = translator();
  protected readonly phone = shelterPhone();
  protected readonly sending = new Sending();
  protected readonly step = signal<'loading' | 'failed' | 'form' | 'done' | 'enough'>('loading');
  protected readonly need = signal<PublicNeed | null>(null);
  protected readonly text = signal('');
  protected readonly done = signal<Promised | null>(null);
  protected readonly wrong = signal(false);
  protected readonly neededText = neededText;
  protected readonly inSentence = inSentence;

  /** Whole numbers only. */
  protected readonly number = computed(() => {
    const text = this.text().trim();
    return /^[1-9]\d{0,3}$/.test(text) ? Number(text) : 0;
  });

  constructor() {
    const draft = draftOf(this.route.snapshot);
    void this.load(draft?.state ?? null);
    markReadyWhen(() => this.step() !== 'loading');
  }

  protected async load(state: string | null = null): Promise<void> {
    this.step.set('loading');
    const code = this.route.snapshot.paramMap.get('need');
    try {
      const { needs } = await inTime(this.api.invoke(publicNeeds));
      const need = needs.find((item) => item.code === code) ?? null;
      this.need.set(need);
      if (need) {
        const name = this.t('promise.heading', { name: inSentence(need.name) });
        this.title.setTitle(this.t('title.of', { name }));
      }
      if (state) this.text.set('5');
      if (state === 'done') this.done.set({ code: 'P-7K3M', amount: 5, until: '2027-01-01' });
      if (state === 'done') this.step.set('done');
      else this.step.set(need && need.promised < need.needed ? 'form' : 'enough');
    } catch {
      this.step.set('failed');
    }
  }

  /** "5 blankets", "5 kg of red lentils", "5 pairs of warm socks" */
  protected what(need: PublicNeed, n: number): string {
    const values = { amount: amount(this.t, n, need.unit), name: inSentence(need.name) };
    if (need.unit !== 'pieces') return this.t('promise.measured', values);
    return n === 1 ? this.t('promise.one') : this.t('promise.counted', values);
  }

  protected isFood(need: PublicNeed): boolean {
    return !['pieces', 'pairs'].includes(need.unit);
  }

  protected lastDay(done: Promised): string {
    return new Formats(this.t('code'), 'UTC').fullDate(done.until);
  }

  protected async send(need: PublicNeed): Promise<void> {
    if (this.sending.busy()) return;
    const amount = this.number();
    this.wrong.set(!amount);
    if (!amount) return this.focus('#amount');
    const params = {
      'Idempotency-Key': crypto.randomUUID(),
      body: { need: need.code, amount },
    };
    const sent = await this.sending.run(() => this.api.invoke(promise, params));
    if (sent) {
      this.done.set(sent.answer);
      this.step.set('done');
      this.focus('h1');
      return;
    }
    if (['too_many', 'all_promised', 'not_found'].includes(this.sending.problem())) {
      await this.look();
    }
  }

  /** Others promised something meanwhile, so show the new numbers. */
  private async look(): Promise<void> {
    try {
      const { needs } = await inTime(this.api.invoke(publicNeeds));
      const need = needs.find((item) => item.code === this.need()?.code) ?? null;
      if (!need || need.promised >= need.needed) this.step.set('enough');
      else this.need.set(need);
    } catch {
      // The message about the problem is on the page already.
    }
  }

  protected problem(need: PublicNeed): string {
    const code = this.sending.problem();
    if (code === 'too_many') {
      const left = amount(this.t, need.needed - need.promised, need.unit);
      return this.t('promise.tooMany', { left });
    }
    return this.t('problem.' + (code === 'throttled' ? code : 'other'));
  }

  private focus(selector: string): void {
    const find = () => this.element.querySelector<HTMLElement>(selector)?.focus();
    afterNextRender(find, { injector: this.injector });
  }
}
