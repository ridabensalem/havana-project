import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, Homes, homes, LivedIn } from 'api';
import { Button, Card, markReadyWhen, SectionHeading } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading, NotLoaded } from '../cases/parts';
import { Fetched } from '../fetched';
import { homeLine, whoApplies } from './home-words';

/** Homes that are free, and guests of my case teams who live in one. */
@Component({
  selector: 'hh-homes',
  imports: [Button, Card, CaseHeading, NotLoaded, RouterLink, SectionHeading, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [heading]="t('homes.heading')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        >
          <a hhButton="primary" routerLink="/homes/new">{{ t('homes.add') }}</a>
        </hh-case-heading>
        <section hhCard>
          <h2 hhSectionHeading>{{ t('homes.free') }}</h2>
          @for (home of data.homes; track home.id) {
            <div class="row">
              <div>
                <strong
                  ><bdi>{{ home.address }}</bdi></strong
                >
                <div class="muted">
                  {{ line(tools.t, formats(), home, data.today) }}
                  @for (one of home.applications; track one.id) {
                    <br />{{ who(tools.t, formats(), one) }}
                  }
                  @if (home.others) {
                    <br />{{ t('homes.othersApply', { n: home.others }) }}
                  } @else if (!home.applications.length) {
                    <br />{{ t('homes.nobodyYet') }}
                  }
                </div>
              </div>
              <a
                hhButton="secondary"
                [routerLink]="['/homes', home.id]"
                [attr.aria-label]="t('homes.openWhat', { what: home.address })"
                >{{ t('homes.open') }}</a
              >
            </div>
          } @empty {
            <p class="small">{{ t('homes.noneFree') }}</p>
          }
        </section>
        @if (data.lived_in.length) {
          <section hhCard>
            <h2 hhSectionHeading>{{ t('homes.now') }}</h2>
            <p class="small">{{ t('homes.nowHint') }}</p>
            @for (one of data.lived_in; track one.id) {
              @let name = t('homes.who', { name: one.guest, address: one.address });
              <div class="row">
                <div>
                  <strong>{{ name }}</strong>
                  <div class="muted">
                    {{ since(one, data.today) }}
                    @if (one.next_visit) {
                      <br /><strong class="strong">{{ t('homes.nextVisit') }}</strong>
                      {{ formats().shortDate(one.next_visit) }}
                    }
                  </div>
                </div>
                <a
                  hhButton="secondary"
                  [routerLink]="['/homes/lived-in', one.id]"
                  [attr.aria-label]="t('homes.openWhat', { what: name })"
                  >{{ t('homes.open') }}</a
                >
              </div>
            }
          </section>
        }
      } @else {
        <hh-not-loaded
          what="page"
          [back]="false"
          [heading]="t('homes.heading')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './homes.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HomesPage {
  private readonly api = inject(Api);
  protected readonly page = new Fetched<Homes>((context) =>
    this.api.invoke(homes, undefined, context),
  );
  protected readonly tools = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.tools.formats;
  protected readonly line = homeLine;
  protected readonly who = whoApplies;

  constructor() {
    if (this.tools.draft) void import('./example').then((m) => m.homesPage(this.api, this.page));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected since(one: LivedIn, today: string): string {
    const { t } = this.tools;
    const day = this.formats().date(one.starts_on);
    return [
      t(one.starts_on > today ? 'homes.movesIn' : 'homes.movedIn', { day }),
      one.help_until
        ? t('homes.helpUntil', { day: this.formats().date(one.help_until) })
        : t('homes.noHelp'),
    ].join('. ');
  }
}
