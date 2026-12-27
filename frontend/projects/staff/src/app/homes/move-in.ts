import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  linkedSignal,
  signal,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, home, HomePage, moveIn, Sending } from 'api';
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
import { CaseHeading, NotLoaded, Nothing } from '../cases/parts';
import { Fetched } from '../fetched';
import { homeProblem, money } from './home-words';

const YEAR = 366 * 24 * 60 * 60 * 1000;

/** The day, the rent and the first things for the home. Only after the landlord said yes. */
@Component({
  selector: 'hh-move-in',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Field,
    Message,
    NotLoaded,
    Nothing,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [back]="{ to: '/homes/' + data.id, label: data.address }"
          [heading]="one() ? t('moveIn.heading', { name: one()!.guest }) : t('moveIn.title')"
          [text]="about()"
        />
        @if (one(); as one) {
          <div class="columns">
            <div class="wide">
              <section hhCard>
                <h2 hhSectionHeading>{{ t('moveIn.when') }}</h2>
                <div class="fields">
                  <label hhField
                    >{{ t('moveIn.day')
                    }}<input
                      hhInput
                      id="day"
                      type="date"
                      [readonly]="sending.busy()"
                      [attr.aria-invalid]="wrong() === 'day' || null"
                      [value]="day()"
                      (typed)="day.set($event)"
                    />
                    @if (wrong() === 'day') {
                      <span class="wrong">{{ t('moveIn.wrong.day') }}</span>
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
                    >{{ t('moveIn.help')
                    }}<input
                      hhInput
                      id="help"
                      type="text"
                      inputmode="decimal"
                      autocomplete="off"
                      maxlength="9"
                      [readonly]="sending.busy()"
                      [attr.aria-invalid]="wrong() === 'help' || null"
                      [value]="help()"
                      (typed)="help.set($event)"
                    />
                    @if (wrong() === 'help') {
                      <span class="wrong">{{ t('moveIn.wrong.help') }}</span>
                    }
                  </label>
                  <label hhField
                    >{{ t('moveIn.helpUntil')
                    }}<input
                      hhInput
                      id="until"
                      type="date"
                      [readonly]="sending.busy()"
                      [attr.aria-invalid]="wrong() === 'until' || null"
                      [value]="until()"
                      (typed)="until.set($event)"
                    />
                    @if (wrong() === 'until') {
                      <span class="wrong">{{ t('moveIn.wrong.until') }}</span>
                    }
                  </label>
                </div>
                <p class="small" role="status">{{ whoPays() }}</p>
              </section>
              <section hhCard>
                <h2 hhSectionHeading>{{ t('moveIn.kit') }}</h2>
                @for (tick of kit; track tick.name) {
                  <label class="tick">
                    <input
                      hhCheckbox
                      type="checkbox"
                      [checked]="tick.on()"
                      (change)="tick.on.set(isTicked($event))"
                    />
                    <span class="text"
                      ><strong>{{
                        t('moveIn.' + tick.name, { name: one.guest, staff: data.me })
                      }}</strong></span
                    >
                    <span class="date"></span>
                  </label>
                }
              </section>
              <section hhCard>
                <h2 hhSectionHeading>{{ t('moveIn.after') }}</h2>
                <p class="small">{{ t('moveIn.afterHint') }}</p>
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
                    (click)="save(data)"
                  >
                    {{ t('moveIn.heading', { name: one.guest }) }}
                  </button>
                  <button
                    type="button"
                    hhButton="secondary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="leave(data)"
                  >
                    {{ t('cases.cancel') }}
                  </button>
                </div>
              </section>
            </div>
            <aside>
              <section hhCard>
                <h2 hhSectionHeading>{{ t('moveIn.onlyYes') }}</h2>
                <p class="small">{{ t('moveIn.onlyYesHint') }}</p>
                <p class="small">{{ t('moveIn.bed') }}</p>
              </section>
            </aside>
          </div>
        } @else {
          <hh-nothing [heading]="t('moveIn.onlyYes')" [text]="t('homes.problem.not_accepted')" />
        }
      } @else {
        <hh-not-loaded
          what="page"
          [back]="false"
          [heading]="t('moveIn.title')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './homes.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MoveInPage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly focus = focusLater();
  protected readonly tools = casePage(() => this.page.data()?.site.timezone);
  private readonly ref: string = this.tools.param('home');
  private readonly application: string = this.tools.param('application');
  protected readonly page = new Fetched<HomePage>((context) =>
    this.api.invoke(home, { home_ref: this.ref }, context),
  );
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly homeProblem = homeProblem;
  protected readonly one = computed(() =>
    this.page
      .data()
      ?.applications.find((one) => one.id === this.application && one.answer === 'yes'),
  );
  protected readonly day = signal('');
  /** The rent of the home, until someone types another one. */
  protected readonly rent = linkedSignal<number | undefined, string>({
    source: () => this.page.data()?.rent_cents,
    computation: (cents, before) =>
      before?.value || (cents ? (cents / 100).toFixed(cents % 100 ? 2 : 0) : ''),
  });
  protected readonly help = signal('');
  protected readonly until = signal('');
  protected readonly kit = [
    { name: 'bedding', on: signal(false) },
    { name: 'cooking', on: signal(false) },
    { name: 'contact', on: signal(false) },
  ] as const;
  protected readonly wrong = signal<'' | 'day' | 'rent' | 'help' | 'until'>('');
  protected readonly about = computed(() => {
    const [data, one] = [this.page.data(), this.one()];
    if (!data || !one?.answered_on) return data?.address ?? '';
    const day = this.formats().shortDate(one.answered_on);
    return this.tools.t('moveIn.about', { home: data.address, day });
  });
  protected readonly whoPays = computed(() => {
    const [rent, help, name] = [centsOf(this.rent()), centsOf(this.help()), this.one()?.guest];
    if (!rent) return '';
    const text = (cents: number) => money(this.tools.t, this.formats(), cents);
    if (!help || help > rent || !this.until())
      return this.tools.t('moveIn.paysAll', { name, rent: text(rent) });
    const day = this.formats().date(this.until());
    const values = { name, part: text(rent - help), day, rent: text(rent) };
    return this.tools.t('moveIn.pays', values);
  });

  constructor() {
    if (this.tools.draft)
      void import('./example').then(async (m) => {
        await m.moveInPage(this.api, this.page);
        this.day.set('2027-01-08');
        this.help.set('180');
        this.until.set('2027-06-30');
        this.kit[0].on.set(true);
        this.kit[1].on.set(true);
      });
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected isTicked(event: Event): boolean {
    return (event.target as HTMLInputElement).checked;
  }

  protected leave(data: HomePage): void {
    if (!this.sending.busy()) void this.router.navigate(['/homes', data.id]);
  }

  protected async save(data: HomePage): Promise<void> {
    if (this.sending.busy()) return;
    const [starts_on, rent_cents] = [this.day(), centsOf(this.rent())];
    const help_cents = this.help().trim() ? centsOf(this.help()) : 0;
    const until = this.until();
    const away = Math.abs(Date.parse(starts_on) - Date.parse(data.today));
    this.wrong.set(
      !starts_on || away > YEAR
        ? 'day'
        : !rent_cents
          ? 'rent'
          : help_cents === null || help_cents > rent_cents
            ? 'help'
            : help_cents && (!until || until < starts_on)
              ? 'until'
              : '',
    );
    if (this.wrong() || !rent_cents || help_cents === null) {
      this.focus('#' + this.wrong());
      return;
    }
    const [bedding, cooking, contact] = this.kit.map((tick) => tick.on()) as [
      boolean,
      boolean,
      boolean,
    ];
    const params = {
      application_id: this.application,
      'Idempotency-Key': crypto.randomUUID(),
      body: {
        ...{ starts_on, rent_cents, help_cents, bedding, cooking, contact },
        help_until: help_cents ? until : null,
      },
    };
    const done = await this.sending.run(() => this.api.invoke(moveIn, params));
    if (done) void this.router.navigate(['/homes/lived-in', done.answer.id]);
  }
}
