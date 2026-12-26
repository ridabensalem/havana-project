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
import { Api, publishShift, Sending, siteShifts, SiteShifts, Skill } from 'api';
import {
  Button,
  Card,
  Chip,
  Field,
  markReadyWhen,
  Message,
  SectionHeading,
  TextInput,
  Uncertain,
} from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { Session } from '../session';
import { ShiftNews } from './volunteers';

export interface ShiftForm {
  name: string;
  day: string;
  starts: string;
  until: string;
  places: string;
  skill: Skill | '';
  onArrival: string;
}

const EMPTY: ShiftForm = {
  name: '',
  day: '',
  starts: '',
  until: '',
  places: '',
  skill: '',
  onArrival: '',
};

/** What is missing or wrong, by field, in the order of the page. */
export function mistakes(form: ShiftForm, today: string): Partial<Record<string, string>> {
  const found: Partial<Record<string, string>> = {};
  if (!form.name.trim()) found['name'] = 'volunteers.missing.name';
  if (!form.day) found['day'] = 'volunteers.missing.day';
  else if (form.day < today) found['day'] = 'volunteers.missing.passed';
  if (!form.starts) found['starts'] = 'volunteers.missing.time';
  if (!form.until || form.until === form.starts) found['until'] = 'volunteers.missing.time';
  if (!/^([1-9]\d?|100)$/.test(form.places.trim())) found['places'] = 'volunteers.missing.places';
  return found;
}

/** Everyone can read a shift, so the page warns about that. */
@Component({
  selector: 'hh-publish-shift',
  imports: [
    Button,
    Card,
    CaseHeading,
    Chip,
    Field,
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
        <hh-case-heading
          [back]="{ to: '/volunteers', label: t('volunteers.heading') }"
          [heading]="t('volunteers.publish')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <label hhField
                >{{ t('volunteers.what')
                }}<input
                  hhInput
                  id="shift-name"
                  type="text"
                  autocomplete="off"
                  maxlength="80"
                  [placeholder]="t('volunteers.whatExample')"
                  [readonly]="sending.busy()"
                  [attr.aria-invalid]="!!wrong()['name'] || null"
                  [value]="form().name"
                  (typed)="change({ name: $event })"
                />
                @if (wrong()['name']; as text) {
                  <span class="wrong">{{ t(text) }}</span>
                }
              </label>
              <div class="fields">
                @for (field of times; track field.key) {
                  <label hhField
                    >{{ t(field.label)
                    }}<input
                      hhInput
                      [id]="'shift-' + field.key"
                      [type]="field.type"
                      [readonly]="sending.busy()"
                      [attr.aria-invalid]="!!wrong()[field.key] || null"
                      [value]="form()[field.key]"
                      (typed)="set(field.key, $event)"
                    />
                    @if (wrong()[field.key]; as text) {
                      <span class="wrong">{{ t(text) }}</span>
                    }
                  </label>
                }
                <label hhField
                  >{{ t('volunteers.howMany')
                  }}<input
                    hhInput
                    id="shift-places"
                    type="text"
                    inputmode="numeric"
                    autocomplete="off"
                    maxlength="3"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="!!wrong()['places'] || null"
                    [value]="form().places"
                    (typed)="change({ places: $event })"
                  />
                  @if (wrong()['places']; as text) {
                    <span class="wrong">{{ t(text) }}</span>
                  }
                </label>
              </div>
              <div class="group" role="group" [attr.aria-label]="t('volunteers.need')">
                <span>{{ t('volunteers.need') }}</span>
                <div class="chips">
                  @for (skill of skills; track skill) {
                    <button
                      type="button"
                      hhChip
                      [pressed]="form().skill === skill"
                      (click)="change({ skill })"
                    >
                      {{ t('volunteers.skill.' + (skill || 'none')) }}
                    </button>
                  }
                </div>
              </div>
              <label hhField
                >{{ t('volunteers.arrive')
                }}<input
                  hhInput
                  type="text"
                  autocomplete="off"
                  maxlength="200"
                  [placeholder]="t('volunteers.arriveExample')"
                  [readonly]="sending.busy()"
                  [value]="form().onArrival"
                  (typed)="change({ onArrival: $event })"
              /></label>
              @if (sending.unanswered()) {
                <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                  t('cases.notSavedHint')
                }}</hh-uncertain>
              }
              @if (sending.problem(); as code) {
                <hh-message kind="problem" icon="warning">{{
                  t(
                    code === 'protected_site'
                      ? 'volunteers.protected'
                      : code === 'invalid'
                        ? 'volunteers.missing.passed'
                        : 'kitchen.problem.other'
                  )
                }}</hh-message>
              }
              <div class="actions">
                <button
                  type="button"
                  hhButton="primary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="publish()"
                >
                  {{ t('volunteers.publishNow') }}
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
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('volunteers.public') }}</h2>
              <p class="small">{{ t('volunteers.publicHint') }}</p>
              <p class="small">{{ t('volunteers.publicProtected') }}</p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="volunteers.failed"
          [back]="false"
          [heading]="t('volunteers.publish')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', '../kitchen/kitchen-forms.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PublishShift {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly news = inject(ShiftNews);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly site = inject(Session).firstSite(['shelter_manager']);
  protected readonly page = new Fetched<SiteShifts>((context) =>
    this.api.invoke(siteShifts, { slug: this.site }, context),
  );
  protected readonly formats = casePage(() => this.page.data()?.site.timezone).formats;
  protected readonly sending = new Sending();
  protected readonly form = signal(EMPTY);
  protected readonly skills: readonly (Skill | '')[] = ['', 'food_hygiene', 'driving'];
  protected readonly times = [
    { key: 'day', type: 'date', label: 'volunteers.day' },
    { key: 'starts', type: 'time', label: 'volunteers.from' },
    { key: 'until', type: 'time', label: 'volunteers.until' },
  ] as const;
  private readonly tried = signal(false);
  protected readonly wrong = computed(() => (this.tried() ? this.mistakes() : {}));

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  private mistakes() {
    const now = this.page.data()?.now;
    return mistakes(this.form(), now ? this.formats().isoDay(now) : '');
  }

  protected set(key: 'day' | 'starts' | 'until', value: string): void {
    this.change({ [key]: value });
  }

  protected change(more: Partial<ShiftForm>): void {
    if (!this.sending.busy()) this.form.update((form) => ({ ...form, ...more }));
  }

  protected leave(): void {
    if (!this.sending.busy()) void this.router.navigate(['/volunteers']);
  }

  protected async publish(): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const first = Object.keys(this.mistakes())[0];
    if (first) {
      const find = () => this.element.querySelector<HTMLElement>('#shift-' + first)?.focus();
      afterNextRender(find, { injector: this.injector });
      return;
    }
    const { name, day, starts, until, places, skill, onArrival } = this.form();
    const params = {
      slug: this.site,
      'Idempotency-Key': crypto.randomUUID(),
      body: {
        name: name.trim(),
        day,
        starts,
        until,
        places: Number(places),
        skill,
        on_arrival: onArrival.trim(),
      },
    };
    const saved = await this.sending.run(() => this.api.invoke(publishShift, params));
    if (!saved) return;
    this.news.name = saved.answer.name;
    void this.router.navigate(['/volunteers']);
  }
}
