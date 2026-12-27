import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { Reading } from 'api';
import { Card, Formats, isRightToLeft, SectionHeading } from 'ui';
import { draw, nextHour, WIDTH } from './hours';

/**
 * The temperature of each hour. The reading follows the pointer, a finger or the arrow keys.
 * A screen reader gets every hour as a list. "Entering" would not do for the pointer: the browser
 * says it for a resting mouse too when the page scrolls, and that would undo the arrow keys.
 */
@Component({
  selector: 'hh-temperature-chart',
  imports: [Card, SectionHeading, TranslocoDirective],
  template: `
    <section hhCard *transloco="let t">
      <div class="top">
        <h2 hhSectionHeading>{{ t('tonight.temperature') }}</h2>
        @if (hour(); as now) {
          <strong>{{ words(now) }}</strong>
        }
      </div>
      @if (hour(); as now) {
        <div
          class="chart"
          role="slider"
          tabindex="0"
          aria-valuemin="0"
          [attr.aria-label]="t('tonight.hour')"
          [attr.aria-valuemax]="readings().length - 1"
          [attr.aria-valuenow]="at()"
          [attr.aria-valuetext]="words(now)"
          (keydown)="move($event)"
        >
          <svg [attr.viewBox]="'0 0 ' + width + ' 244'" aria-hidden="true">
            @for (line of drawing().lines; track $index) {
              <path class="line" [attr.d]="across(line.y)" />
              <text [attr.x]="side(40)" [attr.y]="line.y + 5" text-anchor="end">
                {{ formats().temperature(line.degrees) }}
              </text>
            }
            @for (item of drawing().hours; track item.at; let place = $index) {
              @if (place % 3 === 0) {
                <text [attr.x]="item.x" y="236" text-anchor="middle">
                  {{ formats().time(item.at) }}
                </text>
              }
            }
            @for (limit of limits(); track limit.key) {
              <path class="limit" [attr.d]="across(limit.y)" />
              <text [attr.x]="side(690)" [attr.y]="limit.y + 5">
                {{ t(limit.key, { degrees: formats().temperature(limit.degrees, 1) }) }}
              </text>
            }
            <polyline [attr.points]="points()" />
            <circle [attr.cx]="coldest().x" [attr.cy]="coldest().y" r="5" />
            <text class="coldest" [attr.x]="coldestText().x" [attr.y]="coldestText().y">
              {{
                t('tonight.coldest', {
                  degrees: formats().temperature(coldest().temperature, 1),
                  time: formats().time(coldest().at),
                })
              }}
            </text>
            <path class="now" [attr.d]="'M' + now.x + ' 14V212'" />
            @for (item of drawing().hours; track item.at; let place = $index) {
              <rect
                [attr.x]="item.x - 21"
                y="10"
                width="42"
                height="205"
                (pointermove)="chosen.set(place)"
                (pointerdown)="chosen.set(place)"
              />
            }
          </svg>
        </div>
        <ol [attr.aria-label]="t('tonight.everyHour')">
          @for (item of drawing().hours; track item.at) {
            <li><span role="img" [attr.aria-label]="words(item)"></span></li>
          }
        </ol>
      } @else {
        <p>{{ t('tonight.noForecast') }}</p>
      }
    </section>
  `,
  styles: `
    [hhCard] {
      gap: 10px;
      padding: 22px 24px;
    }
    .top {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 10px;
    }
    p {
      margin: 0;
      color: var(--text-muted);
    }
    .chart:focus-visible {
      outline: 3px solid var(--focus);
      outline-offset: 2px;
    }
    svg {
      display: block;
      width: 100%;
      height: auto;
      font-size: 14px;
      fill: var(--text-soft);
    }
    .line {
      stroke: var(--line-chart);
    }
    .limit {
      stroke: var(--text-soft);
      stroke-width: 1.5;
      stroke-dasharray: 6 4;
    }
    polyline {
      fill: none;
      stroke: var(--action);
      stroke-width: 2.5;
      stroke-linejoin: round;
      stroke-linecap: round;
    }
    circle {
      fill: var(--action);
      stroke: var(--surface);
      stroke-width: 2;
    }
    .coldest {
      fill: var(--text);
      font-weight: 700;
    }
    .now {
      stroke: var(--text);
      stroke-width: 1;
    }
    rect {
      fill: transparent;
    }
    ol {
      position: absolute;
      width: 1px;
      height: 1px;
      margin: 0;
      padding: 0;
      overflow: hidden;
      list-style: none;
      clip-path: inset(50%);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TemperatureChart {
  readonly readings = input.required<readonly Reading[]>();
  readonly formats = input.required<Formats>();
  readonly opensAt = input.required<number>();
  readonly closesAbove = input.required<number>();

  protected readonly width = WIDTH;
  private readonly rtl = isRightToLeft(inject(TranslocoService).getActiveLang());
  protected readonly drawing = computed(() => draw(this.readings(), this.rtl));
  /** Empty until someone chooses an hour. Then it stays, also when a new forecast comes. */
  protected readonly chosen = signal<number | null>(null);
  protected readonly at = computed(() => {
    const last = this.readings().length - 1;
    return Math.min(this.chosen() ?? this.drawing().coldest, last);
  });
  protected readonly hour = computed(() => this.drawing().hours[this.at()]);
  protected readonly coldest = computed(() => {
    const { hours, coldest } = this.drawing();
    return hours[coldest] ?? { at: '', temperature: 0, x: 0, y: 0 };
  });
  protected readonly points = computed(() =>
    this.drawing()
      .hours.map(({ x, y }) => `${x},${y}`)
      .join(' '),
  );
  protected readonly limits = computed(() =>
    [
      { key: 'tonight.plansOpens', degrees: this.opensAt() },
      { key: 'tonight.plansCloses', degrees: this.closesAbove() },
    ].map((limit) => ({ ...limit, y: this.drawing().yOf(limit.degrees) })),
  );
  /** Below the curve, but on a mild night above it, where no dashed line crosses the words. */
  protected readonly coldestText = computed(() => {
    const { x, y } = this.coldest();
    const isMild = this.coldest().temperature > this.opensAt();
    return { x: x + (this.rtl ? -10 : 10), y: isMild ? y - 30 : y + 22 };
  });

  protected words(hour: { at: string; temperature: number }): string {
    return `${this.formats().time(hour.at)}, ${this.formats().temperature(hour.temperature, 1)}`;
  }

  protected side(x: number): number {
    return this.rtl ? WIDTH - x : x;
  }

  protected across(y: number): string {
    return `M${this.side(50)} ${y}H${this.side(680)}`;
  }

  protected move(event: KeyboardEvent): void {
    const next = nextHour(event.key, this.at(), this.readings().length, this.rtl);
    if (next === null || event.ctrlKey || event.metaKey || event.altKey) return;
    event.preventDefault();
    this.chosen.set(next);
  }
}
