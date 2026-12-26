import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { addShelter, Api, Sending, shelters, Shelters } from 'api';
import { Button, Card, Checkbox, Chip, Field, markReadyWhen, TextInput } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { focusLater } from './find-focus';
import { NeverAddress } from './never-address';
import { Saving } from './saving';

@Component({
  selector: 'hh-add-shelter',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Chip,
    Field,
    KitchenNotLoaded,
    NeverAddress,
    Saving,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [back]="{ to: '/shelters', label: t('menu.shelters') }"
          [heading]="t('shelters.add')"
          [text]="t('kitchen.where', { site: t('brand'), day: formats().day(data.now) })"
        />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <label hhField
                >{{ t('people.name')
                }}<input
                  hhInput
                  id="shelter-name"
                  type="text"
                  autocomplete="off"
                  maxlength="80"
                  [placeholder]="t('shelters.nameExample')"
                  [readonly]="sending.busy()"
                  [attr.aria-invalid]="!!wrong()['name'] || null"
                  [value]="name()"
                  (typed)="name.set($event)"
                />
                @if (wrong()['name']; as text) {
                  <span class="wrong">{{ t(text) }}</span>
                }
              </label>
              <div class="group" role="group" [attr.aria-label]="t('shelters.zone')">
                <span>{{ t('shelters.zone') }}</span>
                <div class="chips">
                  <button type="button" hhChip [pressed]="same()" (click)="same.set(true)">
                    {{ t('shelters.sameZone') }}
                  </button>
                  <button type="button" hhChip [pressed]="!same()" (click)="same.set(false)">
                    {{ t('shelters.otherZone') }}
                  </button>
                </div>
              </div>
              @if (!same()) {
                <label hhField class="short"
                  >{{ t('shelters.whichZone')
                  }}<select id="shelter-zone" (change)="choose($event)">
                    <option value="" [selected]="!zone()">{{ t('shelters.chooseZone') }}</option>
                    @for (item of zones; track item) {
                      <option [value]="item" [selected]="item === zone()">{{ item }}</option>
                    }
                  </select>
                  @if (wrong()['zone']; as text) {
                    <span class="wrong">{{ t(text) }}</span>
                  }
                </label>
              }
              <label hhField class="short"
                >{{ t('shelters.van')
                }}<input
                  hhInput
                  id="shelter-van"
                  type="text"
                  inputmode="numeric"
                  autocomplete="off"
                  maxlength="3"
                  [readonly]="sending.busy()"
                  [attr.aria-invalid]="!!wrong()['van'] || null"
                  [value]="van()"
                  (typed)="van.set($event)"
                />
                @if (wrong()['van']; as text) {
                  <span class="wrong">{{ t(text) }}</span>
                }
              </label>
              <label class="tick"
                ><input
                  type="checkbox"
                  hhCheckbox
                  [checked]="secret()"
                  (change)="secret.set(!secret())"
                /><span class="text"
                  ><strong>{{ t('shelters.isSecret') }}</strong
                  ><br /><span class="muted">{{ t('shelters.isSecretHint') }}</span></span
                ></label
              >
              <hh-saving [sending]="sending" />
              <div class="actions">
                <button
                  type="button"
                  hhButton="primary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="add()"
                >
                  {{ t('shelters.addNow') }}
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
          <aside><hh-never-address /></aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('shelters.add')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AddShelter {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly focus = focusLater();
  protected readonly page = new Fetched<Shelters>((context) =>
    this.api.invoke(shelters, {}, context),
  );
  protected readonly formats = casePage(() => this.page.data()?.timezone).formats;
  protected readonly sending = new Sending();
  protected readonly zones = Intl.supportedValuesOf('timeZone');
  protected readonly name = signal('');
  protected readonly same = signal(true);
  protected readonly zone = signal('');
  protected readonly van = signal('');
  protected readonly secret = signal(false);
  private readonly tried = signal(false);
  protected readonly wrong = computed(() => (this.tried() ? this.mistakes() : {}));

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  private mistakes(): Partial<Record<string, string>> {
    const van = this.van().trim();
    return {
      ...(this.name().trim() ? {} : { name: 'admin.missing.name' }),
      ...(this.same() || this.zone() ? {} : { zone: 'admin.missing.zone' }),
      ...(!van || (/^\d+$/.test(van) && Number(van) <= 600) ? {} : { van: 'admin.missing.van' }),
    };
  }

  protected choose(event: Event): void {
    this.zone.set((event.target as HTMLSelectElement).value);
  }

  protected leave(): void {
    if (!this.sending.busy()) void this.router.navigate(['/shelters']);
  }

  protected async add(): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const first = Object.keys(this.mistakes())[0];
    if (first) {
      this.focus('#shelter-' + first);
      return;
    }
    const params = {
      'Idempotency-Key': crypto.randomUUID(),
      body: {
        name: this.name().trim(),
        protected: this.secret(),
        timezone: this.same() ? null : this.zone(),
        minutes_by_van: this.van().trim() ? Number(this.van().trim()) : null,
      },
    };
    const saved = await this.sending.run(() => this.api.invoke(addShelter, params));
    if (saved) void this.router.navigate(['/shelters', saved.answer.slug]);
  }
}
