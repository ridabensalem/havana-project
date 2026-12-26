import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  AccountChange,
  Api,
  endAccount,
  endRole,
  giveRole,
  person,
  removePhone,
  RoleRow,
  Sending,
  StaffPerson,
} from 'api';
import { Router } from '@angular/router';
import { Button, Card, Field, markReadyWhen, Message, SectionHeading, TextInput } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { actionText } from './audit-words';
import { focusLater } from './find-focus';
import { FirstPassword } from './first-password';
import { Secret } from './least';
import { AdminNews, lastDay } from './people';
import { jobBody, JobForm, jobMistakes, NO_JOB, RoleFields } from './role-fields';
import { Saving } from './saving';

type Open = '' | 'role' | 'phone' | 'end';

/** One person: their roles, a lost phone, and the end of the account. */
@Component({
  selector: 'hh-person',
  imports: [
    Button,
    Card,
    CaseHeading,
    Field,
    FirstPassword,
    KitchenNotLoaded,
    Message,
    RoleFields,
    Saving,
    SectionHeading,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [back]="{ to: '/people', label: t('menu.people') }"
          [heading]="data.name"
          [text]="data.email"
        />
        <div class="columns">
          <div class="wide">
            @if (secret(); as secret) {
              <hh-first-password [secret]="secret" (written)="secret_.set(null)" />
            }
            @if (data.ended_at) {
              <hh-message kind="note" icon="clock">{{
                t('people.endedOn', { day: formats().day(data.ended_at) })
              }}</hh-message>
            } @else {
              <section hhCard>
                <h2 hhSectionHeading tabindex="-1" id="roles">{{ t('people.roles') }}</h2>
                @for (role of data.roles; track role.id) {
                  <div class="row">
                    <div>
                      <strong>{{ t('role.' + role.role) }}</strong>
                      <div class="muted">{{ about(role) }}</div>
                    </div>
                    @if (sure() === role.id) {
                      <div class="actions">
                        <button
                          type="button"
                          hhButton="primary"
                          id="yes-role"
                          [attr.aria-disabled]="sending.busy() || null"
                          (click)="finish(role)"
                        >
                          {{ t('people.yesEndRole') }}
                        </button>
                        <button type="button" hhButton="secondary" (click)="sure.set('')">
                          {{ t('volunteers.keep') }}
                        </button>
                      </div>
                    } @else {
                      <button
                        type="button"
                        hhButton="secondary"
                        [attr.aria-label]="
                          t('people.endRoleOf', { role: lower('role.' + role.role) })
                        "
                        (click)="ask(role)"
                      >
                        {{ t('people.endRole') }}
                      </button>
                    }
                  </div>
                } @empty {
                  <p class="small">{{ t('people.noRole') }}</p>
                }
                @if (open() === 'role') {
                  <div class="form">
                    <hh-role-fields
                      [job]="job()"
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
                        (click)="give()"
                      >
                        {{ t('people.giveRole') }}
                      </button>
                      <button type="button" hhButton="secondary" (click)="close()">
                        {{ t('cases.cancel') }}
                      </button>
                    </div>
                  </div>
                } @else {
                  @if (!open()) {
                    <hh-saving [sending]="sending" />
                  }
                  <div class="actions">
                    <button
                      type="button"
                      hhButton="secondary"
                      id="open-role"
                      (click)="show('role')"
                    >
                      {{ t('people.addRole') }}
                    </button>
                  </div>
                }
              </section>
              @if (!data.is_you) {
                <section hhCard>
                  <h2 hhSectionHeading>{{ t('people.lostPhone') }}</h2>
                  @if (open() === 'phone') {
                    <p>
                      <strong>{{ t('people.isIt', { name: data.name }) }}</strong>
                      {{ t('people.pretend') }}
                    </p>
                    <label hhField
                      >{{ t('people.how')
                      }}<input
                        hhInput
                        id="how"
                        type="text"
                        autocomplete="off"
                        maxlength="300"
                        [placeholder]="t('people.howExample')"
                        [readonly]="sending.busy()"
                        [attr.aria-invalid]="!!wrong()['how'] || null"
                        [value]="how()"
                        (typed)="how.set($event)"
                      />
                      @if (wrong()['how']; as text) {
                        <span class="wrong">{{ t(text) }}</span>
                      }
                    </label>
                    <p class="small">{{ t('people.phoneThen') }}</p>
                    <hh-saving [sending]="sending" />
                    <div class="actions">
                      <button
                        type="button"
                        hhButton="primary"
                        [attr.aria-disabled]="sending.busy() || null"
                        (click)="removePhone(data)"
                      >
                        {{ t('people.removePhone') }}
                      </button>
                      <button type="button" hhButton="secondary" (click)="close()">
                        {{ t('cases.cancel') }}
                      </button>
                    </div>
                  } @else {
                    <p class="small">{{ t('people.phoneHint') }}</p>
                    <div class="actions">
                      <button
                        type="button"
                        hhButton="secondary"
                        id="open-phone"
                        (click)="show('phone')"
                      >
                        {{ t('people.removePhone') }}
                      </button>
                    </div>
                  }
                </section>
                <section hhCard>
                  @if (open() === 'end') {
                    <h2 hhSectionHeading>{{ t('people.endOf', { name: data.name }) }}</h2>
                    <p class="small">{{ t('people.endThen') }}</p>
                    <hh-saving [sending]="sending" />
                    <div class="actions">
                      <button
                        type="button"
                        hhButton="primary"
                        id="yes-end"
                        [attr.aria-disabled]="sending.busy() || null"
                        (click)="end(data)"
                      >
                        {{ t('people.yesEnd') }}
                      </button>
                      <button type="button" hhButton="secondary" (click)="close()">
                        {{ t('volunteers.keep') }}
                      </button>
                    </div>
                  } @else {
                    <h2 hhSectionHeading>{{ t('people.leaves') }}</h2>
                    <p class="small">{{ t('people.endHint') }}</p>
                    <div class="actions">
                      <button
                        type="button"
                        hhButton="secondary"
                        id="open-end"
                        (click)="show('end')"
                      >
                        {{ t('people.end') }}
                      </button>
                    </div>
                  }
                </section>
              }
            }
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('people.changes') }}</h2>
              @for (change of changes(); track $index) {
                <div class="change">
                  <span>{{ words(change) }}</span>
                  <span class="muted">{{
                    t('people.by', {
                      name: change.by ?? t('audit.system'),
                      day: formats().dayOfMonth(change.at),
                    })
                  }}</span>
                </div>
              } @empty {
                <p class="small">{{ t('people.noChanges') }}</p>
              }
            </section>
          </aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('menu.people')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PersonPage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly news = inject(AdminNews);
  private readonly focus = focusLater();
  protected readonly page: Fetched<StaffPerson> = new Fetched<StaffPerson>((context) =>
    this.api.invoke(person, { staff_id: this.id }, context),
  );
  private readonly own = casePage(() => this.page.data()?.timezone);
  private readonly id = this.own.param('id');
  protected readonly formats = this.own.formats;
  protected readonly sending = new Sending();
  protected readonly open = signal<Open>(this.posed());
  /** The role of which someone pressed "End this role". */
  protected readonly sure = signal('');
  protected readonly job = signal(NO_JOB);
  protected readonly how = signal('');
  protected readonly secret_ = signal<Secret | null>(null);
  protected readonly secret = this.secret_.asReadonly();
  private readonly tried = signal(false);
  protected readonly wrong = computed(() => (this.tried() ? this.mistakes() : {}));
  /** Only for the design check. */
  private readonly example = signal<readonly AccountChange[] | null>(null);
  protected readonly changes = computed(() => this.example() ?? this.page.data()?.changes ?? []);

  constructor() {
    this.page.open();
    const { draft } = this.own;
    markReadyWhen(() => (!!this.page.data() && (!draft || !!this.example())) || this.page.failed());
    if (draft)
      void import('./example').then((m) => {
        this.example.set(m.CHANGES);
      });
  }

  private posed(): Open {
    const state = this.own.draft?.state;
    return state === 'phone' || state === 'end' ? state : '';
  }

  private mistakes(): Partial<Record<string, string>> {
    if (this.open() === 'phone') return this.how().trim() ? {} : { how: 'admin.missing.how' };
    const now = this.page.data()?.now;
    return jobMistakes(this.job(), now ? this.formats().isoDay(now) : '');
  }

  protected lower(key: string): string {
    const text = this.own.t(key);
    return text.charAt(0).toLowerCase() + text.slice(1);
  }

  protected words(change: AccountChange): string {
    return actionText(this.own.t, change.action);
  }

  protected about(role: RoleRow): string {
    const site = this.page.data()?.sites.find((item) => item.slug === role.site)?.name;
    const values = {
      site: site ?? this.own.t('people.allShelters'),
      from: this.formats().day(role.starts_at),
    };
    if (!role.ends_at) return this.own.t('people.since', values);
    const until = this.formats().day(lastDay(role.ends_at));
    return this.own.t('people.sinceUntil', { ...values, until });
  }

  protected show(open: Open): void {
    if (this.sending.busy()) return;
    this.sending.problem.set('');
    this.sure.set('');
    this.tried.set(false);
    this.open.set(open);
    this.focus({ '': '', role: '#new-role', phone: '#how', end: '#yes-end' }[open] || 'h1');
  }

  protected close(): void {
    if (this.sending.busy()) return;
    const was = this.open();
    this.sending.problem.set('');
    this.open.set('');
    this.focus('#open-' + was);
  }

  protected change(more: Partial<JobForm>): void {
    if (!this.sending.busy()) this.job.update((job) => ({ ...job, ...more }));
  }

  protected ask(role: RoleRow): void {
    if (this.sending.busy()) return;
    this.sending.problem.set('');
    this.open.set('');
    this.sure.set(role.id);
    this.focus('#yes-role');
  }

  protected async finish(role: RoleRow): Promise<void> {
    const done = await this.sending.run(() => this.api.invoke(endRole, { role_id: role.id }));
    this.sure.set('');
    if (!done) return;
    await this.page.following.refresh();
    this.focus('#roles');
  }

  protected async give(): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const first = Object.keys(this.mistakes())[0];
    if (first) {
      this.focus('#new-' + first);
      return;
    }
    const params = {
      staff_id: this.id,
      'Idempotency-Key': crypto.randomUUID(),
      body: jobBody(this.job()),
    };
    const saved = await this.sending.run(() => this.api.invoke(giveRole, params));
    if (!saved) return;
    this.open.set('');
    this.job.set(NO_JOB);
    await this.page.following.refresh();
    this.focus('#roles');
  }

  protected async removePhone(data: StaffPerson): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    if (this.mistakes()['how']) {
      this.focus('#how');
      return;
    }
    const params = { staff_id: data.id, body: { how: this.how().trim() } };
    const saved = await this.sending.run(() => this.api.invoke(removePhone, params));
    if (!saved) return;
    this.open.set('');
    this.how.set('');
    this.secret_.set({
      name: data.name,
      email: data.email,
      password: saved.answer.first_password,
    });
    await this.page.following.refresh();
    this.focus('#first-password');
  }

  protected async end(data: StaffPerson): Promise<void> {
    const done = await this.sending.run(() => this.api.invoke(endAccount, { staff_id: data.id }));
    if (!done) return;
    this.news.text = this.own.t('people.nowEnded', { name: data.name });
    void this.router.navigate(['/people']);
  }
}
