import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { addHome, Api, changeHome, home, HomePage, Homes, homes, Sending } from 'api';
import {
  Button,
  Card,
  centsOf,
  Checkbox,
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
import { homeProblem } from './home-words';

type Wrong = '' | 'address' | 'people' | 'floor' | 'rent' | 'free' | 'landlord';

/** A whole number from what someone typed, or null. */
function whole(text: string, from: number, to: number): number | null {
  const found = /^\d{1,2}$/.test(text.trim()) ? Number(text) : null;
  return found !== null && found >= from && found <= to ? found : null;
}

/** Add a home, or change one. */
@Component({
  selector: 'hh-home-form',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Field,
    Message,
    NotLoaded,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (place(); as here) {
        <hh-case-heading
          [back]="
            before()
              ? { to: '/homes/' + before()!.id, label: before()!.address }
              : { to: '/homes', label: t('homes.heading') }
          "
          [heading]="heading()"
          [text]="t('kitchen.where', { site: here.site.name, day: formats().day(here.now) })"
        />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <h2 hhSectionHeading>{{ t('homeForm.which') }}</h2>
              <label hhField
                >{{ t('homeForm.address')
                }}<input
                  hhInput
                  id="address"
                  type="text"
                  autocomplete="off"
                  maxlength="120"
                  [readonly]="sending.busy()"
                  [attr.aria-invalid]="wrong() === 'address' || null"
                  [value]="address()"
                  (typed)="address.set($event)"
                />
                @if (wrong() === 'address') {
                  <span class="wrong">{{ t('homeForm.wrong.address') }}</span>
                }
              </label>
              <div class="fields">
                <label hhField
                  >{{ t('homeForm.people')
                  }}<input
                    hhInput
                    id="people"
                    type="text"
                    inputmode="numeric"
                    autocomplete="off"
                    maxlength="2"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="wrong() === 'people' || null"
                    [value]="people()"
                    (typed)="people.set($event)"
                  />
                  @if (wrong() === 'people') {
                    <span class="wrong">{{ t('homeForm.wrong.people') }}</span>
                  }
                </label>
                <label hhField
                  >{{ t('homeForm.floor')
                  }}<input
                    hhInput
                    id="floor"
                    type="text"
                    inputmode="numeric"
                    autocomplete="off"
                    maxlength="2"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="wrong() === 'floor' || null"
                    [value]="floor()"
                    (typed)="floor.set($event)"
                  />
                  @if (wrong() === 'floor') {
                    <span class="wrong">{{ t('homeForm.wrong.floor') }}</span>
                  }
                </label>
                <label hhField
                  >{{ t('homeForm.rent')
                  }}<input
                    hhInput
                    id="rent"
                    type="text"
                    inputmode="decimal"
                    autocomplete="off"
                    maxlength="9"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="wrong() === 'rent' || null"
                    [value]="rent()"
                    (typed)="rent.set($event)"
                  />
                  @if (wrong() === 'rent') {
                    <span class="wrong">{{ t('money.wrong') }}</span>
                  }
                </label>
                <label hhField
                  >{{ t('homeForm.free')
                  }}<input
                    hhInput
                    id="free"
                    type="date"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="wrong() === 'free' || null"
                    [value]="free()"
                    (typed)="free.set($event)"
                  />
                  @if (wrong() === 'free') {
                    <span class="wrong">{{ t('homeForm.wrong.free') }}</span>
                  }
                </label>
              </div>
              <label hhField
                >{{ t('homeForm.landlord')
                }}<input
                  hhInput
                  id="landlord"
                  type="text"
                  autocomplete="off"
                  maxlength="120"
                  aria-describedby="landlord-hint"
                  [readonly]="sending.busy()"
                  [attr.aria-invalid]="wrong() === 'landlord' || null"
                  [value]="landlord()"
                  (typed)="landlord.set($event)"
                />
                @if (wrong() === 'landlord') {
                  <span class="wrong">{{ t('homeForm.wrong.landlord') }}</span>
                }
              </label>
              <p class="small" id="landlord-hint">{{ t('homeForm.landlordHint') }}</p>
              @for (tick of ticks; track tick.name) {
                @if (tick.name !== 'gone' || before()) {
                  <label class="tick">
                    <input
                      hhCheckbox
                      type="checkbox"
                      [checked]="tick.on()"
                      (change)="tick.on.set(isTicked($event))"
                    />
                    <span class="text"
                      ><strong>{{ t('homeForm.' + tick.name) }}</strong></span
                    >
                  </label>
                }
              }
              @if (sending.unanswered()) {
                <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                  t('cases.notSavedHint')
                }}</hh-uncertain>
              }
              @if (sending.problem(); as code) {
                <hh-message kind="problem" icon="warning">{{ t(homeProblem(code)) }}</hh-message>
              }
              <div class="actions">
                <button
                  type="button"
                  hhButton="primary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="save()"
                >
                  {{ t(before() ? 'homeForm.saveChange' : 'homeForm.save') }}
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
              <h2 hhSectionHeading>{{ t('homeForm.whoSees') }}</h2>
              <p class="small">{{ t('homeForm.whoSeesHint') }}</p>
              <p class="small">{{ t('homeForm.neverPublic') }}</p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          what="page"
          [back]="false"
          [heading]="heading()"
          [failed]="failed()"
          (again)="open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './homes.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HomeFormPage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly focus = focusLater();
  /** It does not look again by itself, because someone is typing. */
  protected readonly place = signal<Pick<Homes, 'site' | 'now'> | null>(null);
  protected readonly before = signal<HomePage | null>(null);
  protected readonly failed = signal(false);
  private readonly tools = casePage(() => this.place()?.site.timezone);
  private readonly ref: string = this.tools.param('home');
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly homeProblem = homeProblem;
  protected readonly address = signal('');
  protected readonly people = signal('');
  protected readonly floor = signal('');
  protected readonly rent = signal('');
  protected readonly free = signal('');
  protected readonly landlord = signal('');
  protected readonly ticks = [
    { name: 'stepFree', on: signal(false) },
    { name: 'heating', on: signal(false) },
    { name: 'gone', on: signal(false) },
  ] as const;
  protected readonly wrong = signal<Wrong>('');

  constructor() {
    void this.open();
    markReadyWhen(() => !!this.place() || this.failed());
  }

  protected heading(): string {
    return this.tools.t(this.ref ? 'homeForm.change' : 'homes.add');
  }

  protected async open(): Promise<void> {
    this.failed.set(false);
    try {
      if (!this.ref) {
        this.place.set(await this.api.invoke(homes));
        return;
      }
      const found = await this.api.invoke(home, { home_ref: this.ref });
      this.place.set(found);
      this.before.set(found);
      this.address.set(found.address);
      this.people.set(String(found.people));
      this.floor.set(String(found.floor));
      this.rent.set((found.rent_cents / 100).toFixed(found.rent_cents % 100 ? 2 : 0));
      this.free.set(found.free_from);
      this.landlord.set(found.landlord);
      this.ticks[0].on.set(found.step_free);
      this.ticks[1].on.set(found.heating);
      this.ticks[2].on.set(found.taken);
    } catch {
      this.failed.set(true);
    }
  }

  protected isTicked(event: Event): boolean {
    return (event.target as HTMLInputElement).checked;
  }

  protected leave(): void {
    if (!this.sending.busy())
      void this.router.navigate(this.ref ? ['/homes', this.ref] : ['/homes']);
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    const [address, landlord] = [this.address().trim(), this.landlord().trim()];
    const [people, floor] = [whole(this.people(), 1, 20), whole(this.floor(), 0, 99)];
    const [rent_cents, free_from] = [centsOf(this.rent()), this.free()];
    const wrong: Wrong = !address
      ? 'address'
      : people === null
        ? 'people'
        : floor === null
          ? 'floor'
          : !rent_cents
            ? 'rent'
            : !free_from
              ? 'free'
              : !landlord
                ? 'landlord'
                : '';
    this.wrong.set(wrong);
    if (wrong || people === null || floor === null || !rent_cents) {
      this.focus('#' + wrong);
      return;
    }
    const [step_free, heating, gone] = this.ticks.map((tick) => tick.on()) as [
      boolean,
      boolean,
      boolean,
    ];
    const facts = { address, people, floor, rent_cents, free_from, landlord, step_free, heating };
    const key = crypto.randomUUID();
    const done = await this.sending.run(() =>
      this.ref
        ? this.api.invoke(changeHome, { home_ref: this.ref, body: { ...facts, gone } })
        : this.api.invoke(addHome, { 'Idempotency-Key': key, body: facts }),
    );
    if (done) void this.router.navigate(gone ? ['/homes'] : ['/homes', done.answer.id]);
  }
}
