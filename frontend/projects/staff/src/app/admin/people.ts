import { ChangeDetectionStrategy, Component, computed, inject, Injectable } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, people, People, PersonRow, RoleRow } from 'api';
import { Button, Card, Formats, markReadyWhen, Message, SectionHeading } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading } from '../cases/parts';
import { Translate } from '../beds/sentences';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';

/** What an admin just did. The next page says it once. */
@Injectable({ providedIn: 'root' })
export class AdminNews {
  text = '';

  take(): string {
    const text = this.text;
    this.text = '';
    return text;
  }
}

/** The last day of a role. It ends when that day is over. */
export function lastDay(endsAt: string): string {
  return new Date(new Date(endsAt).getTime() - 1).toISOString();
}

interface Group {
  id: string;
  name: string;
  people: { person: PersonRow; roles: RoleRow[] }[];
}

/** One group for each shelter, then those who work everywhere, then those without a role. */
export function grouped(data: People, everywhere: string, nowhere: string): Group[] {
  const working = data.people.filter((person) => !person.ended_at);
  const at = (site: string | null) =>
    working
      .map((person) => ({ person, roles: person.roles.filter((role) => role.site === site) }))
      .filter((entry) => entry.roles.length);
  const none = working.filter((person) => !person.roles.length);
  return [
    ...data.sites.map((site) => ({ id: site.slug, name: site.name, people: at(site.slug) })),
    { id: '*', name: everywhere, people: at(null) },
    { id: '-', name: nowhere, people: none.map((person) => ({ person, roles: [] })) },
  ].filter((group) => group.people.length);
}

@Component({
  selector: 'hh-people',
  imports: [
    Button,
    Card,
    CaseHeading,
    KitchenNotLoaded,
    Message,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [heading]="t('menu.people')"
          [text]="t('kitchen.where', { site: t('brand'), day: formats().day(data.now) })"
        >
          <a hhButton="primary" routerLink="/people/new">{{ t('people.add') }}</a>
        </hh-case-heading>
        @if (news) {
          <hh-message kind="note" icon="check">{{ news }}</hh-message>
        }
        @for (group of groups(); track group.id) {
          <section hhCard>
            <h2 hhSectionHeading>{{ group.name }}</h2>
            @for (entry of group.people; track entry.person.id) {
              <div class="row">
                <div>
                  <strong
                    ><bdi>{{ entry.person.name }}</bdi></strong
                  >
                  <div class="muted">{{ entry.person.email }}</div>
                </div>
                <div class="job">
                  @if (entry.roles.length) {
                    <span>{{ jobs(t, formats(), entry.roles) }}</span>
                  }
                  <a
                    hhButton="secondary"
                    [routerLink]="['/people', entry.person.id]"
                    [attr.aria-label]="t('people.openOf', { name: entry.person.name })"
                    >{{ t('people.open') }}</a
                  >
                </div>
              </div>
            }
          </section>
        }
        @if (ended().length) {
          <section hhCard>
            <h2 hhSectionHeading>{{ t('people.ended') }}</h2>
            @for (person of ended(); track person.id) {
              <div class="row">
                <div>
                  <strong
                    ><bdi>{{ person.name }}</bdi></strong
                  >
                  <div class="muted">
                    {{ t('people.endedOn', { day: formats().day(person.ended_at!) }) }}
                  </div>
                </div>
                <div class="job">
                  <a
                    hhButton="secondary"
                    [routerLink]="['/people', person.id]"
                    [attr.aria-label]="t('people.openOf', { name: person.name })"
                    >{{ t('people.open') }}</a
                  >
                </div>
              </div>
            }
          </section>
        }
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
export class PeoplePage {
  private readonly api = inject(Api);
  protected readonly page = new Fetched<People>((context) => this.api.invoke(people, {}, context));
  private readonly own = casePage(() => this.page.data()?.timezone);
  protected readonly formats = this.own.formats;
  protected readonly news = inject(AdminNews).take();
  /** For the design check: only the people of the demo, not the accounts of its visitors. */
  private readonly shown = computed<People | null>(() => {
    const data = this.page.data();
    if (!data || !this.own.draft) return data;
    const ours = (person: PersonRow) => person.email.endsWith('@demo.invalid');
    return { ...data, people: data.people.filter(ours) };
  });
  protected readonly groups = computed(() => {
    const data = this.shown();
    return data ? grouped(data, this.own.t('people.allShelters'), this.own.t('people.noRole')) : [];
  });
  protected readonly ended = computed(
    () => this.shown()?.people.filter((person) => person.ended_at) ?? [],
  );

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected jobs(t: Translate, formats: Formats, roles: readonly RoleRow[]): string {
    return roles
      .map((role) => {
        const name = t('role.' + role.role);
        if (!role.ends_at) return name;
        return t('people.roleUntil', { role: name, day: formats.day(lastDay(role.ends_at)) });
      })
      .join('. ');
  }
}
