import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, ShelterRow, shelters, Shelters } from 'api';
import { Button, Card, Icon, markReadyWhen, SectionHeading } from 'ui';
import { Translate } from '../beds/sentences';
import { casePage } from '../cases/page';
import { CaseHeading, Nothing } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';

/** "1 bed" or "30 beds" */
export function counted(t: Translate, what: 'beds' | 'rooms' | 'closed', n: number): string {
  return t(`shelters.${what}${n === 1 ? '1' : ''}`, { n });
}

/** "5 rooms, 30 beds" */
export function size(t: Translate, rooms: number, beds: number): string {
  return t('shelters.size', { rooms: counted(t, 'rooms', rooms), beds: counted(t, 'beds', beds) });
}

@Component({
  selector: 'hh-shelters',
  imports: [
    Button,
    Card,
    CaseHeading,
    Icon,
    KitchenNotLoaded,
    Nothing,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [heading]="t('menu.shelters')"
          [text]="t('kitchen.where', { site: t('brand'), day: formats().day(data.now) })"
        >
          <a hhButton="primary" routerLink="/shelters/new">{{ t('shelters.add') }}</a>
        </hh-case-heading>
        @for (shelter of data.shelters; track shelter.slug) {
          <section hhCard>
            <div class="top">
              <div>
                <h2 hhSectionHeading>{{ shelter.name }}</h2>
                <div class="muted">{{ about(t, shelter) }}</div>
                @if (shelter.protected) {
                  <div class="secret"><svg hhIcon="lock"></svg>{{ t('shelters.secret') }}</div>
                }
              </div>
              <a
                hhButton="secondary"
                [routerLink]="['/shelters', shelter.slug]"
                [attr.aria-label]="t('people.openOf', { name: shelter.name })"
                >{{ t('people.open') }}</a
              >
            </div>
          </section>
        } @empty {
          <hh-nothing [heading]="t('shelters.none')" [text]="t('shelters.noneHint')" />
        }
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('menu.shelters')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SheltersPage {
  private readonly api = inject(Api);
  protected readonly page = new Fetched<Shelters>((context) =>
    this.api.invoke(shelters, {}, context),
  );
  protected readonly formats = casePage(() => this.page.data()?.timezone).formats;

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected about(t: Translate, shelter: ShelterRow): string {
    const text = size(t, shelter.rooms, shelter.beds);
    if (!shelter.closed) return text;
    return `${text}. ${counted(t, 'closed', shelter.closed)}`;
  }
}
