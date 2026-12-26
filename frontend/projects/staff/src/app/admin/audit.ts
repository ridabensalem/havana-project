import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, auditEvents, AuditEvent, auditFilters, AuditFilters, inTime } from 'api';
import { Button, Card, Field, markReadyWhen, Message, SectionHeading, TextInput } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading, Nothing } from '../cases/parts';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { actionText } from './audit-words';
import { focusLater } from './find-focus';

interface Wanted {
  action: string;
  site: string;
  staff: string;
  since: string;
  until: string;
}

/** Read only, for auditors. Guests are codes here, and never names. */
@Component({
  selector: 'hh-audit',
  imports: [
    Button,
    Card,
    CaseHeading,
    Field,
    KitchenNotLoaded,
    Message,
    Nothing,
    SectionHeading,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (filters(); as choices) {
        <hh-case-heading [heading]="t('menu.audit')" [text]="t('audit.hint')" />
        <section hhCard>
          <div class="filters">
            <label hhField class="what"
              >{{ t('audit.what')
              }}<select id="audit-action" (change)="want({ action: valueOf($event) })">
                <option value="" [selected]="!wanted().action">{{ t('audit.everything') }}</option>
                @for (item of actions(); track item.id) {
                  <option [value]="item.id" [selected]="item.id === wanted().action">
                    {{ item.text }}
                  </option>
                }
              </select></label
            >
            <label hhField class="which"
              >{{ t('audit.shelter')
              }}<select (change)="want({ site: valueOf($event) })">
                <option value="" [selected]="!wanted().site">{{ t('people.allShelters') }}</option>
                @for (site of choices.sites; track site.slug) {
                  <option [value]="site.slug" [selected]="site.slug === wanted().site">
                    {{ site.name }}
                  </option>
                }
              </select></label
            >
            <label hhField class="which"
              >{{ t('audit.who')
              }}<select (change)="want({ staff: valueOf($event) })">
                <option value="" [selected]="!wanted().staff">{{ t('audit.everyone') }}</option>
                @for (person of choices.staff; track person.id) {
                  <option dir="auto" [value]="person.id" [selected]="person.id === wanted().staff">
                    {{ person.name }}
                  </option>
                }
              </select></label
            >
            <label hhField class="when"
              >{{ t('audit.from')
              }}<input
                hhInput
                type="date"
                [value]="wanted().since"
                (typed)="want({ since: $event })"
            /></label>
            <label hhField class="when"
              >{{ t('audit.until')
              }}<input
                hhInput
                type="date"
                [value]="wanted().until"
                (typed)="want({ until: $event })"
            /></label>
          </div>
        </section>
        @if (failed()) {
          <hh-message kind="problem" icon="warning">{{ t('audit.failed') }}</hh-message>
        }
        <div class="results" [attr.aria-busy]="busy()">
          @for (day of days(); track day.name) {
            <section hhCard>
              <h2 hhSectionHeading>{{ day.name }}</h2>
              <div class="scroll" tabindex="0" role="region" [attr.aria-label]="t('audit.table')">
                <table>
                  <caption>
                    {{
                      t('audit.table')
                    }}
                  </caption>
                  <thead>
                    <tr>
                      @for (head of heads; track head) {
                        <th scope="col">{{ t('audit.' + head) }}</th>
                      }
                    </tr>
                  </thead>
                  <tbody>
                    @for (event of day.events; track event.id) {
                      <tr>
                        <th scope="row">{{ formats().time(event.at) }}</th>
                        <td>
                          {{ words(event) }}
                          @if (event.about) {
                            <div class="muted">{{ t('audit.about', { name: event.about }) }}</div>
                          }
                          @if (event.reason) {
                            <div class="muted">
                              “<bdi>{{ event.reason }}</bdi
                              >”
                            </div>
                          }
                        </td>
                        <td>
                          <bdi>{{ event.staff ?? t('audit.system') }}</bdi>
                        </td>
                        <td>{{ event.guest }}</td>
                        <td>{{ event.site ?? t('people.allShelters') }}</td>
                      </tr>
                    }
                  </tbody>
                </table>
              </div>
              @if ($last && older()) {
                <div class="actions">
                  <button
                    type="button"
                    hhButton="secondary"
                    id="older"
                    [attr.aria-disabled]="busy() || null"
                    (click)="more()"
                  >
                    {{ t('audit.older') }}
                  </button>
                </div>
              }
            </section>
          } @empty {
            @if (!busy() && !failed()) {
              <hh-nothing [heading]="t('audit.none')" [text]="t('audit.noneHint')">
                <button type="button" hhButton="secondary" (click)="all()">
                  {{ t('audit.showAll') }}
                </button>
              </hh-nothing>
            }
          }
        </div>
        @if (days().length) {
          <p class="small">{{ t('audit.codes') }}</p>
        }
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('menu.audit')"
          [failed]="failed()"
          (again)="begin()"
        />
      }
    </ng-container>
  `,
  styleUrl: '../cases/cases.css',
  styles: `
    .filters {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      gap: 12px;
    }
    .what {
      flex: 1 1 200px;
    }
    .which {
      flex: 1 1 170px;
    }
    .when {
      flex: 1 1 150px;
    }
    .results {
      display: flex;
      flex-direction: column;
      gap: 20px;
      min-width: 0;
    }
    .scroll {
      overflow-x: auto;
    }
    table {
      width: 100%;
      min-width: 620px;
      border-collapse: collapse;
    }
    caption {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
    }
    th {
      text-align: start;
    }
    thead th {
      padding: 0 12px 8px 0;
      color: var(--text-muted);
      font-size: 14px;
    }
    tbody th,
    td {
      padding: 12px 12px 12px 0;
      border-top: 1px solid var(--line);
    }
    td {
      vertical-align: middle;
      overflow-wrap: anywhere;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AuditPage {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  protected readonly filters = signal<AuditFilters | null>(null);
  private readonly own = casePage(() => this.filters()?.timezone);
  protected readonly formats = this.own.formats;
  protected readonly wanted = signal<Wanted>({
    action: '',
    site: '',
    staff: '',
    since: '',
    until: '',
  });
  protected readonly events = signal<readonly AuditEvent[]>([]);
  protected readonly older = signal('');
  protected readonly busy = signal(true);
  protected readonly failed = signal(false);
  protected readonly heads = ['time', 'what', 'whoShort', 'guest', 'shelter'];
  /** Only the answer to the newest question counts. */
  private question = 0;

  protected readonly actions = computed(() =>
    (this.filters()?.actions ?? [])
      .map((id) => ({ id, text: this.words({ action: id }) }))
      .sort((a, b) => a.text.localeCompare(b.text)),
  );
  protected readonly days = computed(() => {
    const days: { name: string; events: AuditEvent[] }[] = [];
    for (const event of this.events()) {
      const name = this.formats().day(event.at);
      const last = days.at(-1);
      if (last?.name === name) last.events.push(event);
      else days.push({ name, events: [event] });
    }
    return days;
  });

  constructor() {
    void this.begin();
    markReadyWhen(() => !this.busy());
  }

  protected words(event: { action: string }): string {
    return actionText(this.own.t, event.action);
  }

  protected valueOf(event: Event): string {
    return (event.target as HTMLSelectElement).value;
  }

  protected async begin(): Promise<void> {
    this.failed.set(false);
    try {
      this.filters.set(await inTime(this.api.invoke(auditFilters)));
    } catch {
      this.failed.set(true);
      this.busy.set(false);
      return;
    }
    const now = this.filters()?.now ?? '';
    const today = this.formats().isoDay(now);
    this.wanted.update((wanted) => ({ ...wanted, since: today, until: today }));
    if (this.own.draft) await this.pose(this.own.draft.state === 'none');
    else await this.ask('');
  }

  protected want(more: Partial<Wanted>): void {
    this.wanted.update((wanted) => ({ ...wanted, ...more }));
    void this.ask('');
  }

  protected all(): void {
    this.want({ action: '', site: '', staff: '', since: '', until: '' });
    this.focus('#audit-action');
  }

  protected async more(): Promise<void> {
    if (!this.busy()) await this.ask(this.older());
  }

  private async ask(cursor: string): Promise<void> {
    const question = ++this.question;
    this.busy.set(true);
    this.failed.set(false);
    const chosen = Object.entries({ ...this.wanted(), cursor }).filter(([, value]) => value);
    try {
      const params = Object.fromEntries(chosen);
      const answer = await inTime(this.api.invoke(auditEvents, params));
      if (question !== this.question) return;
      this.events.update((before) => [...(cursor ? before : []), ...answer.results]);
      this.older.set(cursorOf(answer.next));
    } catch {
      if (question !== this.question) return;
      if (!cursor) this.events.set([]);
      this.failed.set(true);
    }
    this.busy.set(false);
  }

  private async pose(none: boolean): Promise<void> {
    // Only the choices in the picture. What visitors of the demo did would add more.
    const actions = none ? ['guests_merged'] : [];
    this.filters.update((filters) => filters && { ...filters, actions, sites: [], staff: [] });
    if (none) this.wanted.update((wanted) => ({ ...wanted, action: 'guests_merged' }));
    else {
      this.events.set((await import('./example')).TRAIL);
      this.older.set('example');
    }
    this.busy.set(false);
  }
}

function cursorOf(next: string | null | undefined): string {
  return next ? (new URL(next).searchParams.get('cursor') ?? '') : '';
}
