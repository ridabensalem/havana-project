import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, Report, ReportColumn, ReportHomes, reports, ReportShelter } from 'api';
import { Card, Chip, Icon, markReadyWhen, Message, SectionHeading } from 'ui';
import { Translate } from '../beds/sentences';
import { counted } from '../admin/shelters';
import { casePage } from '../cases/page';
import { CaseHeading, Nothing } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { Session } from '../session';
import { Bar, Bars } from './bars';

type Period = 7 | 30 | 90;
const HOUR = 60;
const DAY = 24 * HOUR;

/** 42 minutes, 3 hours or 2 days: the largest unit that still says enough. */
export function waited(minutes: number): { n: number; unit: 'minutes' | 'hours' | 'days' } {
  if (minutes < 2 * HOUR) return { n: minutes, unit: 'minutes' };
  if (minutes < 2 * DAY) return { n: Math.round(minutes / HOUR), unit: 'hours' };
  return { n: Math.round(minutes / DAY), unit: 'days' };
}

/** The top of the dinner charts. All shelters share it, so that their bars compare. */
export function topOf(shelters: readonly ReportShelter[]): number {
  const all = shelters.flatMap((shelter) => shelter.columns.map((column) => column.dinners ?? 0));
  return Math.max(5, Math.ceil(Math.max(0, ...all) / 5) * 5);
}

interface HomeNumber {
  heading: 'movedIn' | 'stillHome' | 'toHome';
  n: number | null;
  unit: 'guests' | 'days';
  hint: 'fromPlan' | 'others' | 'halfLess';
}

export function homeNumbers(homes: ReportHomes): HomeNumber[] {
  return [
    { heading: 'movedIn', n: homes.moved_in, unit: 'guests', hint: 'fromPlan' },
    { heading: 'stillHome', n: homes.still_home, unit: 'guests', hint: 'others' },
    { heading: 'toHome', n: homes.days, unit: 'days', hint: 'halfLess' },
  ];
}

/** Beds, dinners and waiting time. The server has already hidden what is too small. */
@Component({
  selector: 'hh-reports',
  imports: [
    Bars,
    Card,
    CaseHeading,
    Chip,
    Icon,
    KitchenNotLoaded,
    Message,
    Nothing,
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
        <hh-case-heading [heading]="t('menu.reports')" [text]="when()" />
        <div class="chips" role="group" [attr.aria-label]="t('reports.which')">
          @for (item of periods; track item) {
            <button type="button" hhChip [pressed]="period() === item" (click)="choose(item)">
              {{ t('reports.last', { n: item }) }}
            </button>
          }
        </div>
        @for (shelter of data.shelters; track shelter.slug) {
          <section hhCard [class.numbers]="!shelter.no_numbers">
            <div>
              <h2 hhSectionHeading>{{ shelter.name }}</h2>
              <div class="muted">{{ counted(t, 'beds', shelter.beds) }}</div>
            </div>
            @if (shelter.no_numbers) {
              <p class="hidden">
                <svg hhIcon="lock"></svg><span>{{ t('reports.few') }}</span>
              </p>
            } @else {
              <div class="charts">
                <hh-bars
                  look="beds"
                  [heading]="t('reports.beds')"
                  [text]="
                    shelter.percent === null
                      ? t('reports.someHidden')
                      : t('reports.percent', { n: shelter.percent })
                  "
                  [bars]="beds(t, data.nights, shelter)"
                />
                <hh-bars
                  look="dinners"
                  [heading]="t('reports.dinners')"
                  [text]="
                    shelter.dinners === null
                      ? t('reports.someHidden')
                      : t('reports.total', {
                          n: formats().number(shelter.dinners),
                          nights: data.nights,
                        })
                  "
                  [bars]="dinners(t, data.nights, shelter)"
                />
                <div class="wait">
                  <strong>{{ t('reports.wait') }}</strong>
                  @if (shelter.wait.few_guests) {
                    <div class="muted">{{ t('reports.fewWaited') }}</div>
                  } @else if (shelter.wait.minutes === null) {
                    <div class="muted">{{ t('reports.nobodyWaited') }}</div>
                  } @else {
                    @let usual = waited(shelter.wait.minutes);
                    <div>
                      <span class="big">{{ usual.n }}</span>
                      <span class="unit">{{
                        ' ' + t('reports.' + usual.unit, { n: usual.n })
                      }}</span>
                    </div>
                    <div class="muted">
                      {{ t('reports.waitedGuests', { n: shelter.wait.guests }) }}
                    </div>
                  }
                </div>
              </div>
            }
          </section>
          @let homes = shelter.homes;
          @if (homes.few_guests || homes.moved_in) {
            <section hhCard [class.numbers]="!homes.few_guests">
              <div>
                <h2 hhSectionHeading>{{ t('reports.homes') }}</h2>
                <div class="muted">{{ t('reports.homesOf', { name: shelter.name }) }}</div>
              </div>
              @if (homes.few_guests) {
                <p class="hidden">
                  <svg hhIcon="lock"></svg><span>{{ t('reports.few') }}</span>
                </p>
              } @else {
                <div class="charts">
                  @for (item of homeNumbers(homes); track item.heading) {
                    <div class="wait">
                      <strong>{{ t('reports.' + item.heading) }}</strong>
                      @if (item.n === null) {
                        <div class="muted">{{ t('reports.small') }}</div>
                      } @else {
                        <div>
                          <span class="big">{{ item.n }}</span>
                          <span class="unit">{{
                            ' ' + t('reports.' + item.unit, { n: item.n })
                          }}</span>
                        </div>
                        <div class="muted">{{ t('reports.' + item.hint) }}</div>
                      }
                    </div>
                  }
                </div>
              }
            </section>
          }
        } @empty {
          <hh-nothing [heading]="t('shelters.none')" [text]="t('reports.noneHint')" />
        }
        <section hhCard>
          <h2 hhSectionHeading>{{ t('reports.why') }}</h2>
          <p class="small">{{ t('reports.whyHint') }}</p>
          <p class="small">{{ t('reports.how') }}</p>
          @if (showsHomes()) {
            <p class="small">{{ t('reports.homesHow') }}</p>
          }
        </section>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('menu.reports')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: '../cases/cases.css',
  styles: `
    .numbers {
      gap: 18px;
    }
    .charts {
      display: flex;
      flex-wrap: wrap;
      gap: 24px 36px;
    }
    .hidden {
      display: flex;
      gap: 8px;
    }
    .wait {
      flex: 1 1 170px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .big {
      font-family: var(--font-title);
      font-weight: 700;
      font-size: 44px;
      line-height: 1;
    }
    .unit {
      font-size: 18px;
      white-space: pre;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReportsPage {
  private readonly api = inject(Api);
  private readonly session = inject(Session);
  protected readonly periods: readonly Period[] = [7, 30, 90];
  protected readonly period = signal<Period>(7);
  protected readonly page = new Fetched<Report>((context) =>
    this.api.invoke(reports, { nights: this.period() }, context),
  );
  private readonly own = casePage(() => undefined);
  protected readonly formats = this.own.formats;
  protected readonly waited = waited;
  protected readonly counted = counted;
  private readonly top = computed(() => topOf(this.page.data()?.shelters ?? []));

  protected readonly when = computed(() => {
    const data = this.page.data();
    const shelter = data?.shelters[0];
    if (!shelter) return '';
    const [first, last] = [
      this.formats().fullDate(shelter.first),
      this.formats().fullDate(shelter.last),
    ];
    // "Friday 18 to Thursday 24 December" when it is one month.
    const sameMonth = shelter.first.slice(0, 7) === shelter.last.slice(0, 7);
    const from = sameMonth ? first.split(' ').slice(0, 2).join(' ') : first;
    const text = this.own.t('reports.when', { from, until: last });
    const roles = this.session.roles();
    const own = !roles.includes('auditor') && !roles.includes('organisation_admin');
    const place = own && data.shelters.length === 1 ? shelter.name + '. ' : '';
    return place + text + (data.nights === 7 ? '' : ' ' + this.own.t('reports.weeks'));
  });

  /** Nobody moved in yet? Then there is nothing to say. */
  protected readonly showsHomes = computed(() =>
    this.page.data()?.shelters.some((one) => one.homes.few_guests || one.homes.moved_in),
  );
  protected readonly homeNumbers = homeNumbers;

  constructor() {
    if (this.own.draft?.state === 'homes')
      void import('./example').then((example) => example.withHomes(this.api, this.page));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected choose(period: Period): void {
    this.period.set(period);
    this.page.open();
  }

  private label(t: Translate, nights: number, column: ReportColumn): [string, string] {
    if (nights === 7) {
      const day = this.formats().weekday(column.first);
      // Seven Arabic names fit under the bars on a phone without their article.
      return [day.replace(/^ال/, ''), day];
    }
    const day = this.formats().shorterDate(column.first);
    return [day, t('reports.weekFrom', { day })];
  }

  private bar(
    t: Translate,
    nights: number,
    column: ReportColumn,
    value: number | null,
    top: number,
    words: string,
  ): Bar {
    const [label, spoken] = this.label(t, nights, column);
    const text = value === null ? t('reports.hidden') : words;
    return {
      label,
      value,
      height: value === null || !top ? 0 : Math.min(100, Math.round((100 * value) / top)),
      spoken: `${spoken}: ${text}`,
    };
  }

  protected beds(t: Translate, nights: number, shelter: ReportShelter): Bar[] {
    return shelter.columns.map((column) => {
      const words = t('reports.bedsOf', { n: column.beds, all: shelter.beds });
      return this.bar(t, nights, column, column.beds, shelter.beds, words);
    });
  }

  protected dinners(t: Translate, nights: number, shelter: ReportShelter): Bar[] {
    return shelter.columns.map((column) => {
      const words = t('reports.dinnersOf', { n: column.dinners });
      return this.bar(t, nights, column, column.dinners, this.top(), words);
    });
  }
}
