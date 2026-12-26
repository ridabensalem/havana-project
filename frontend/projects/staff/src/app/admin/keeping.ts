import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, Keeping, keeping, saveKeeping, Sending } from 'api';
import { Button, Card, markReadyWhen, Message, SectionHeading, TextInput } from 'ui';
import { Translate } from '../beds/sentences';
import { casePage } from '../cases/page';
import { CaseHeading } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { focusLater } from './find-focus';
import { Saving } from './saving';

type Name = 'guests' | 'cases' | 'never_stayed';
const NAMES: readonly Name[] = ['guests', 'cases', 'never_stayed'];

/** "2 guests and 1 case", or that there is nothing to delete. */
export function nextCleanUp(t: Translate, guests: number, cases: number): string {
  if (!guests && !cases) return t('keeping.nextNothing');
  return t('keeping.next', {
    guests: t(guests === 1 ? 'keeping.guests1' : 'keeping.guests', { n: guests }),
    cases: t(cases === 1 ? 'keeping.cases1' : 'keeping.cases', { n: cases }),
  });
}

@Component({
  selector: 'hh-keeping',
  imports: [
    Button,
    Card,
    CaseHeading,
    KitchenNotLoaded,
    Message,
    Saving,
    SectionHeading,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading [heading]="t('menu.keeping')" [text]="t('keeping.hint')" />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <h2 hhSectionHeading>{{ t('keeping.how') }}</h2>
              @for (name of names; track name) {
                <div class="row">
                  <div>
                    <strong>{{ t('keeping.what.' + name) }}</strong>
                    <div class="muted">{{ t('keeping.after.' + name) }}</div>
                    @if (wrong()[name]) {
                      <span class="wrong" [id]="'wrong-' + name">{{
                        t('admin.missing.months')
                      }}</span>
                    }
                  </div>
                  <label class="months"
                    ><input
                      hhInput
                      type="text"
                      inputmode="numeric"
                      autocomplete="off"
                      maxlength="3"
                      [id]="'months-' + name"
                      [readonly]="sending.busy()"
                      [attr.aria-label]="t('keeping.monthsOf', { what: t('keeping.what.' + name) })"
                      [attr.aria-invalid]="wrong()[name] || null"
                      [attr.aria-describedby]="wrong()[name] ? 'wrong-' + name : null"
                      [value]="typed()[name] ?? '' + data[name]"
                      (typed)="type(name, $event)"
                    /><span>{{ t('keeping.months') }}</span></label
                  >
                </div>
              }
              <div class="row">
                <div>
                  <strong>{{ t('menu.audit') }}</strong>
                  <div class="muted">{{ t('keeping.auditHint') }}</div>
                </div>
                <span>{{ t('keeping.forEver') }}</span>
              </div>
              <div class="row">
                <div>
                  <strong>{{ t('menu.volunteers') }}</strong>
                  <div class="muted">{{ t('keeping.volunteersHint') }}</div>
                </div>
                <span>{{ t('keeping.volunteersDays') }}</span>
              </div>
              <hh-saving [sending]="sending" />
              @if (saved()) {
                <hh-message kind="note" icon="check">{{ t('keeping.saved') }}</hh-message>
              }
              <div class="actions">
                <button
                  type="button"
                  hhButton="primary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="save(data)"
                >
                  {{ t('keeping.save') }}
                </button>
              </div>
            </section>
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('keeping.stays') }}</h2>
              <p class="small">{{ t('keeping.staysHint') }}</p>
            </section>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('keeping.nextHeading') }}</h2>
              <p class="small" role="status">
                {{ t('keeping.when', { time: formats().time(data.next_run) }) }}
                {{ next(t, data.next_guests, data.next_cases) }}
              </p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('menu.keeping')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class KeepingPage {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  protected readonly page = new Fetched<Keeping>((context) =>
    this.api.invoke(keeping, {}, context),
  );
  protected readonly formats = casePage(() => this.page.data()?.timezone).formats;
  protected readonly sending = new Sending();
  protected readonly names = NAMES;
  protected readonly next = nextCleanUp;
  protected readonly typed = signal<Partial<Record<Name, string>>>({});
  protected readonly saved = signal(false);
  private readonly tried = signal(false);
  protected readonly wrong = computed<Partial<Record<Name, boolean>>>(() =>
    this.tried() ? this.mistakes() : {},
  );

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected type(name: Name, value: string): void {
    this.saved.set(false);
    this.typed.update((typed) => ({ ...typed, [name]: value }));
  }

  private mistakes(): Partial<Record<Name, boolean>> {
    const bad = NAMES.filter((name) => {
      const text = this.typed()[name]?.trim();
      return text !== undefined && !(/^[1-9]\d*$/.test(text) && Number(text) <= 120);
    });
    return Object.fromEntries(bad.map((name) => [name, true]));
  }

  protected async save(data: Keeping): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const first = NAMES.find((name) => this.mistakes()[name]);
    if (first) {
      this.focus('#months-' + first);
      return;
    }
    const value = (name: Name) => Number(this.typed()[name]?.trim() ?? data[name]);
    const body = {
      guests: value('guests'),
      cases: value('cases'),
      never_stayed: value('never_stayed'),
    };
    const done = await this.sending.run(() => this.api.invoke(saveKeeping, { body }));
    if (!done) return;
    this.page.data.set(done.answer);
    this.typed.set({});
    this.saved.set(true);
  }
}
