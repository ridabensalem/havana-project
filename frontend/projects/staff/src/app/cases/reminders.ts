import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, Reminder, Reminders, reminders, Sending, tickStep } from 'api';
import { Button, Card, Checkbox, markReadyWhen, Message, SectionHeading } from 'ui';
import { Fetched } from '../fetched';
import { problemKey } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded, Nothing } from './parts';

const WEEK = 7 * 24 * 60 * 60 * 1000;

export interface Group {
  name: 'late' | 'week' | 'later';
  items: Reminder[];
}

export function grouped(today: string, items: readonly Reminder[]): Group[] {
  const lastDay = new Date(Date.parse(today) + WEEK).toISOString().slice(0, 10);
  const groups: Group[] = [
    { name: 'late', items: items.filter(({ due }) => due < today) },
    { name: 'week', items: items.filter(({ due }) => due >= today && due <= lastDay) },
    { name: 'later', items: items.filter(({ due }) => due > lastDay) },
  ];
  return groups.filter((group) => group.items.length);
}

/** Steps with a date, and referrals that wait for an answer. */
@Component({
  selector: 'hh-reminders',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Message,
    NotLoaded,
    Nothing,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        @if (page.connection() === 'lost') {
          <hh-message kind="connection" icon="offline">{{
            t('cases.noConnection', { time: formats().time(data.now) })
          }}</hh-message>
        }
        <hh-case-heading [heading]="t('reminders.heading')" [text]="t('reminders.hint')" />
        @if (sending.problem(); as code) {
          <hh-message kind="problem" icon="warning">{{ t(problemKey(code)) }}</hh-message>
        }
        @for (group of groups(); track group.name) {
          <section hhCard>
            @if (group.name === 'late') {
              <hh-message kind="problem" icon="warning">{{
                t('reminders.late', {
                  n: group.items.length,
                })
              }}</hh-message>
            } @else {
              <h2 hhSectionHeading>{{ t('reminders.' + group.name) }}</h2>
            }
            @for (item of group.items; track item.id) {
              @if (item.kind === 'step') {
                <label class="tick">
                  <input
                    hhCheckbox
                    type="checkbox"
                    [checked]="isTicked(item)"
                    (change)="tick(item, $event)"
                  />
                  <span class="text"
                    ><strong
                      ><bdi>{{ item.text }}</bdi></strong
                    ><br /><span class="muted"
                      ><a [routerLink]="['/cases', item.case]">{{ item.guest }}</a
                      >{{ t('comma') }}{{ t('cases.area.' + item.area) }}</span
                    ></span
                  >
                  <span class="date">{{
                    waiting() === item.id && sending.unanswered()
                      ? t('cases.notSavedYet')
                      : isDone(item)
                        ? t('reminders.done')
                        : formats().shortDate(item.due)
                  }}</span>
                </label>
              } @else {
                <div class="tick still">
                  <span class="text"
                    ><a
                      [routerLink]="
                        item.tenancy
                          ? ['/homes/lived-in', item.tenancy]
                          : ['/cases', item.case, 'referrals', item.id]
                      "
                      ><strong>{{
                        item.tenancy
                          ? t('reminders.atHome', { name: item.guest }) + t('comma') + item.text
                          : t('reminders.ask', { to: item.text })
                      }}</strong></a
                    ><br /><span class="muted"
                      ><a [routerLink]="['/cases', item.case]">{{ item.guest }}</a
                      >{{ t('comma') }}{{ t('cases.area.' + item.area) }}</span
                    ></span
                  >
                  <span class="date">{{ formats().shortDate(item.due) }}</span>
                </div>
              }
            }
          </section>
        } @empty {
          <hh-nothing [heading]="t('reminders.none')" [text]="t('reminders.noneHint')">
            <a hhButton="secondary" routerLink="/cases">{{ t('reminders.seeCases') }}</a>
          </hh-nothing>
        }
      } @else {
        <hh-not-loaded
          what="page"
          [back]="false"
          [heading]="t('reminders.heading')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  styles: `
    [hhCard] {
      gap: 8px;
    }
    .still {
      cursor: default;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RemindersPage {
  private readonly api = inject(Api);
  protected readonly page = new Fetched<Reminders>((context) =>
    this.api.invoke(reminders, {}, context),
  );
  private readonly tools = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly problemKey = problemKey;
  /** Steps ticked on this page. They stay in the list, so that a wrong tick can be undone. */
  private readonly done = signal<readonly Reminder[]>([]);
  protected readonly waiting = signal('');
  protected readonly groups = computed(() => {
    const data = this.page.data();
    if (!data) return [];
    const open = data.reminders.filter((item) => !this.isDone(item));
    const all = [...open, ...this.done()].sort((a, b) =>
      (a.due + a.text).localeCompare(b.due + b.text),
    );
    return grouped(data.today, all);
  });

  constructor() {
    const { draft } = this.tools;
    if (draft) void import('./example').then((m) => m.reminders(this.api, this.page, draft.state));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected isDone(item: Reminder): boolean {
    return this.done().some(({ id }) => id === item.id);
  }

  protected isTicked(item: Reminder): boolean {
    return this.isDone(item) !== (this.waiting() === item.id);
  }

  protected async tick(item: Reminder, event: Event): Promise<void> {
    const box = event.target as HTMLInputElement;
    const done = box.checked;
    if (this.sending.busy()) {
      box.checked = !done;
      return;
    }
    this.waiting.set(item.id);
    const saved = await this.sending.run(() =>
      this.api.invoke(tickStep, { task_id: item.id, body: { done } }),
    );
    if (saved) {
      this.done.update((all) => (done ? [...all, item] : all.filter(({ id }) => id !== item.id)));
    } else box.checked = !done;
    this.waiting.set('');
    void this.page.following.refresh();
  }
}
