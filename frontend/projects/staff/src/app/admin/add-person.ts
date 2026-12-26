import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { addPerson, Api, people, People, Sending } from 'api';
import { Button, Card, Field, markReadyWhen, TextInput } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { focusLater } from './find-focus';
import { FirstPassword } from './first-password';
import { Least, Secret } from './least';
import { jobBody, JobForm, jobMistakes, NO_JOB, RoleFields } from './role-fields';
import { Saving } from './saving';

interface PersonForm extends JobForm {
  name: string;
  email: string;
}

const EMPTY: PersonForm = { ...NO_JOB, name: '', email: '' };

export function mistakes(form: PersonForm, today: string): Partial<Record<string, string>> {
  return {
    ...(form.name.trim() ? {} : { name: 'admin.missing.name' }),
    ...(/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())
      ? {}
      : { email: 'admin.missing.email' }),
    ...jobMistakes(form, today),
  };
}

@Component({
  selector: 'hh-add-person',
  imports: [
    Button,
    Card,
    CaseHeading,
    Field,
    FirstPassword,
    KitchenNotLoaded,
    Least,
    RoleFields,
    Saving,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [back]="{ to: '/people', label: t('menu.people') }"
          [heading]="secret() ? t('people.hasAccount', { name: secret()!.name }) : t('people.add')"
          [text]="t('kitchen.where', { site: t('brand'), day: formats().day(data.now) })"
        />
        <div class="columns">
          <div class="wide">
            @if (secret(); as secret) {
              <hh-first-password [secret]="secret" (written)="leave()" />
            } @else {
              <section hhCard>
                <label hhField
                  >{{ t('people.name')
                  }}<input
                    hhInput
                    id="new-name"
                    type="text"
                    autocomplete="off"
                    maxlength="120"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="!!wrong()['name'] || null"
                    [value]="form().name"
                    (typed)="change({ name: $event })"
                  />
                  @if (wrong()['name']; as text) {
                    <span class="wrong">{{ t(text) }}</span>
                  }
                </label>
                <label hhField
                  >{{ t('signIn.email')
                  }}<input
                    hhInput
                    id="new-email"
                    type="email"
                    autocomplete="off"
                    maxlength="254"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="!!wrong()['email'] || null"
                    [value]="form().email"
                    (typed)="change({ email: $event })"
                  />
                  @if (wrong()['email']; as text) {
                    <span class="wrong">{{ t(text) }}</span>
                  }
                </label>
                <hh-role-fields
                  [job]="form()"
                  [sites]="data.sites"
                  [wrong]="wrong()"
                  (changed)="change($event)"
                />
                <hh-saving [sending]="sending" />
                <div class="actions">
                  <button
                    type="button"
                    hhButton="primary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="add()"
                  >
                    {{ t('people.make') }}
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
            }
          </div>
          <aside><hh-least /></aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('people.add')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AddPerson {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly focus = focusLater();
  protected readonly page = new Fetched<People>((context) => this.api.invoke(people, {}, context));
  private readonly own = casePage(() => this.page.data()?.timezone);
  protected readonly formats = this.own.formats;
  protected readonly sending = new Sending();
  protected readonly form = signal(EMPTY);
  protected readonly secret = signal<Secret | null>(null);
  private readonly tried = signal(false);
  protected readonly wrong = computed(() => (this.tried() ? this.mistakes() : {}));

  constructor() {
    this.page.open();
    markReadyWhen(() => (!!this.page.data() && !this.waiting()) || this.page.failed());
    if (this.own.draft) void this.pose(this.own.draft.state);
  }

  /** The example of the design check comes a moment later. */
  private readonly waiting = signal(!!this.own.draft);

  private async pose(state: string | null): Promise<void> {
    const { NEW_PERSON, NEW_SECRET } = await import('./example');
    this.form.set(NEW_PERSON);
    if (state === 'added') this.secret.set(NEW_SECRET);
    this.waiting.set(false);
  }

  private mistakes() {
    const now = this.page.data()?.now;
    return mistakes(this.form(), now ? this.formats().isoDay(now) : '');
  }

  protected change(more: Partial<PersonForm>): void {
    if (!this.sending.busy()) this.form.update((form) => ({ ...form, ...more }));
  }

  protected leave(): void {
    if (!this.sending.busy()) void this.router.navigate(['/people']);
  }

  protected async add(): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const first = Object.keys(this.mistakes())[0];
    if (first) {
      this.focus('#new-' + first);
      return;
    }
    const form = this.form();
    const [name, email] = [form.name.trim(), form.email.trim()];
    const params = {
      'Idempotency-Key': crypto.randomUUID(),
      body: { name, email, ...jobBody(form) },
    };
    const saved = await this.sending.run(() => this.api.invoke(addPerson, params));
    if (!saved) return;
    this.secret.set({ name, email, password: saved.answer.first_password });
    this.focus('#first-password');
  }
}
