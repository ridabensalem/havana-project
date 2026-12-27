import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, ForecastNight, ForecastShelter, nextNights, NextNights } from 'api';
import { Card, Icon, markReadyWhen, Message, SectionHeading } from 'ui';
import { counted } from '../admin/shelters';
import { Translate } from '../beds/sentences';
import { casePage } from '../cases/page';
import { CaseHeading, NotLoaded } from '../cases/parts';
import { Fetched } from '../fetched';

/** "18 to 21 people", or "24 people" when the range is one number. */
export function rangeText(t: Translate, night: ForecastNight): string {
  if (night.low === night.high) return t('forecast.people', { n: night.high });
  return t('forecast.range', { low: night.low, n: night.high });
}

/** Where the range begins and how wide it is, in percent of the line. */
export function rangeBar(
  night: ForecastNight,
  shelter: ForecastShelter,
): { from: number; width: number; beds: number } {
  const all = Math.max(shelter.beds, ...shelter.nights.map((one) => one.high), 1);
  const from = (100 * night.low) / all;
  // A range of one number must still be seen.
  const width = Math.max((100 * night.high) / all - from, 2);
  return { from: Math.min(from, 100 - width), width, beds: (100 * shelter.beds) / all };
}

/** How many people may need a bed. A range, how sure it is, and which way we used. */
@Component({
  selector: 'hh-next-nights',
  imports: [Card, CaseHeading, Icon, Message, NotLoaded, SectionHeading, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        @if (page.connection() === 'lost') {
          <hh-message kind="connection" icon="offline">{{
            t('cases.noConnection', { time: formats().time(data.now) })
          }}</hh-message>
        }
        <hh-case-heading
          [back]="{ to: '/reports', label: t('menu.reports') }"
          [heading]="t('forecast.heading')"
          [text]="t('forecast.text')"
        />
        <div class="columns">
          <div class="wide">
            @for (shelter of data.shelters; track shelter.slug) {
              <section hhCard>
                <div>
                  <h2 hhSectionHeading>{{ shelter.name }}</h2>
                  <div class="muted">{{ counted(t, 'beds', shelter.beds) }}</div>
                </div>
                @if (shelter.few_guests) {
                  <p class="hidden">
                    <svg hhIcon="lock"></svg><span>{{ t('forecast.few') }}</span>
                  </p>
                } @else {
                  @for (night of shelter.nights; track night.night) {
                    @let bar = rangeBar(night, shelter);
                    <div class="row">
                      <div class="day">
                        <strong>{{
                          $first ? t('forecast.tonight') : formats().shortDate(night.night)
                        }}</strong>
                      </div>
                      <div class="line" aria-hidden="true">
                        <span [style.margin-inline-start.%]="bar.from" [style.width.%]="bar.width">
                        </span>
                      </div>
                      <div class="number">
                        <strong>{{ rangeText(t, night) }}</strong>
                        <div class="muted">{{ t('forecast.likely', { n: night.likely }) }}</div>
                        @if (night.high > shelter.beds) {
                          <div class="full">{{ t('forecast.full') }}</div>
                        }
                      </div>
                    </div>
                  } @empty {
                    <p class="small">{{ t('forecast.short', { n: data.enough }) }}</p>
                  }
                }
              </section>
            }
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('forecast.sure') }}</h2>
              <p class="small">{{ t('forecast.inside') }}</p>
              @for (shelter of data.shelters; track shelter.slug) {
                @if (shelter.nights.length) {
                  <p class="small">{{ howText(t, shelter) }}</p>
                }
              }
              <p class="small">{{ t('forecast.counts') }}</p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          what="page"
          [back]="false"
          [heading]="t('forecast.heading')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: '../cases/cases.css',
  styles: `
    .hidden {
      display: flex;
      gap: 8px;
    }
    .row > .day {
      flex: 0 0 110px;
    }
    .row > .line {
      flex: 1 1 160px;
      align-self: center;
      height: 14px;
      border-radius: 7px;
      background: var(--track);
      overflow: hidden;
    }
    .line span {
      display: block;
      height: 100%;
      border-radius: 7px;
      background: var(--action);
    }
    .row > .number {
      flex: 0 1 200px;
    }
    .full {
      color: var(--danger-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NextNightsPage {
  private readonly api = inject(Api);
  protected readonly page = new Fetched<NextNights>((context) =>
    this.api.invoke(nextNights, undefined, context),
  );
  protected readonly formats = casePage(() => undefined).formats;
  protected readonly counted = counted;
  protected readonly rangeBar = rangeBar;
  protected readonly rangeText = rangeText;

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  /** Says which way was closer, also when it was the simple one. */
  protected howText(t: Translate, shelter: ForecastShelter): string {
    const number = (value: number | null) => this.formats().number(value ?? 0);
    const [model, same] = [number(shelter.model_error), number(shelter.same_night_error)];
    const name = shelter.name;
    return shelter.uses_model
      ? t('forecast.model', { name, ours: model, other: same })
      : t('forecast.same', { name, ours: same, other: model });
  }
}
