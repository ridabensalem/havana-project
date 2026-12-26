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
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Kitchen, recordDelivery, StockItem, Unit } from 'api';
import {
  Button,
  Card,
  Checkbox,
  Field,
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
import { problemKey, toAmount, UNITS } from './kitchen-words';

const NEW = 'new';

export interface DeliveryForm {
  item: string;
  name: string;
  unit: Unit;
  daily: string;
  amount: string;
  code: string;
  useBy: string;
  noDate: boolean;
  from: string;
}

export const EMPTY: DeliveryForm = {
  item: '',
  name: '',
  unit: 'kg',
  daily: '',
  amount: '',
  code: '',
  useBy: '',
  noDate: false,
  from: '',
};

/** The first thing that is missing or wrong, by field. */
export function mistakes(form: DeliveryForm, today: string): Partial<Record<string, string>> {
  const found: Partial<Record<string, string>> = {};
  const positive = (text: string) => (toAmount(text) ?? 0) > 0;
  if (!form.item) found['item'] = 'kitchen.missing.item';
  if (form.item === NEW) {
    if (!form.name.trim()) found['name'] = 'kitchen.missing.name';
    if (!positive(form.daily)) found['daily'] = 'kitchen.writeNumber';
  }
  if (!positive(form.amount)) found['amount'] = 'kitchen.writeNumber';
  if (!form.noDate && !form.useBy) found['useBy'] = 'kitchen.missing.useBy';
  if (!form.noDate && form.useBy && form.useBy < today) found['useBy'] = 'kitchen.missing.passed';
  return found;
}

/** Something arrived. Without an answer the form stays here and is sent again. */
@Component({
  selector: 'hh-record-delivery',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Field,
    KitchenNotLoaded,
    Message,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './record-delivery.html',
  styleUrls: ['../cases/cases.css', './kitchen-forms.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RecordDelivery {
  private readonly tools = kitchenPage();
  private readonly router = inject(Router);
  private readonly news = inject(KitchenNews);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly page = this.tools.page;
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly form = signal<DeliveryForm>(EMPTY);
  protected readonly tried = signal(false);
  protected readonly NEW = NEW;
  protected readonly units = UNITS;
  protected readonly problemKey = problemKey;
  private readonly posedOffline = signal(false);
  protected readonly unanswered = () => this.posedOffline() || this.sending.unanswered();
  protected readonly busy = () => this.posedOffline() || this.sending.busy();
  protected readonly wrong = computed(() =>
    this.tried() ? mistakes(this.form(), this.page.data()?.today ?? '') : {},
  );

  constructor() {
    const { draft, posed, api, site } = this.tools;
    if (draft) {
      void import('./example').then(async (m) => {
        const example = await m.delivery(api, site, this.page, draft.state);
        this.form.set(example.form);
        this.posedOffline.set(example.offline);
        posed.set(true);
      });
    } else this.page.open();
    markReadyWhen(() => (draft ? posed() : !!this.page.data() || this.page.failed()));
  }

  protected change(more: Partial<DeliveryForm>): void {
    if (!this.busy()) this.form.update((form) => ({ ...form, ...more }));
  }

  protected chooseItem(event: Event): void {
    this.change({ item: (event.target as HTMLSelectElement).value });
  }

  protected chooseUnit(event: Event): void {
    this.change({ unit: (event.target as HTMLSelectElement).value as Unit });
  }

  /** The unit in "How much, in kg", or null for things that we count one by one. */
  protected unitOf(items: readonly StockItem[]): Unit | null {
    const { item, unit } = this.form();
    const known = item === NEW ? unit : items.find(({ id }) => id === item)?.unit;
    return known && known !== 'pieces' ? known : null;
  }

  protected cancel(): void {
    if (!this.busy()) void this.router.navigate(['/kitchen']);
  }

  protected async save(data: Kitchen): Promise<void> {
    if (this.busy()) return;
    this.tried.set(true);
    const form = this.form();
    const first = Object.keys(mistakes(form, data.today))[0];
    if (first) {
      const find = () => this.element.querySelector<HTMLElement>('#delivery-' + first)?.focus();
      afterNextRender(find, { injector: this.injector });
      return;
    }
    const isNew = form.item === NEW;
    const body = {
      ...(isNew
        ? {
            new_item: {
              name: form.name.trim(),
              unit: form.unit,
              daily_use: toAmount(form.daily) ?? 0,
            },
          }
        : { item: form.item }),
      amount: toAmount(form.amount) ?? 0,
      code: form.code.trim(),
      use_by: form.noDate ? null : form.useBy,
      came_from: form.from.trim(),
    };
    const params = { slug: this.tools.site, 'Idempotency-Key': crypto.randomUUID(), body };
    const saved = await this.sending.run(() => this.tools.api.invoke(recordDelivery, params));
    if (!saved) return;
    if (body.code) this.news.tell('kitchen.deliverySaved');
    else this.news.tell('kitchen.deliverySavedCode', { code: saved.answer.code });
    void this.router.navigate(['/kitchen']);
  }
}
