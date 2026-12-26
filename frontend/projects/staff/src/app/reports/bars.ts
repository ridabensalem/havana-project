import { ChangeDetectionStrategy, Component, input } from '@angular/core';

export interface Bar {
  label: string;
  /** Null when the number is hidden. */
  value: number | null;
  /** Percent of the chart. */
  height: number;
  /** The whole bar in words, for people who do not see it. */
  spoken: string;
}

/** A small bar chart. Every bar has its number, so nobody has to guess a height. */
@Component({
  selector: 'hh-bars',
  template: `
    <div>
      <strong>{{ heading() }}</strong>
      <div class="muted">{{ text() }}</div>
    </div>
    <div
      class="bars"
      [class.many]="many()"
      [attr.tabindex]="many() ? 0 : null"
      [attr.role]="many() ? 'region' : null"
      [attr.aria-label]="many() ? heading() : null"
    >
      @for (bar of bars(); track $index) {
        <div class="bar" role="img" [attr.aria-label]="bar.spoken">
          <strong>{{ bar.value ?? '–' }}</strong>
          <span class="track" [class.beds]="look() === 'beds'"
            ><span [style.height.%]="bar.height"></span
          ></span>
          <span class="label">
            @for (word of bar.label.split(' '); track $index) {
              @if (!$first) {
                <br />
              }
              {{ word }}
            }
          </span>
        </div>
      }
    </div>
  `,
  styles: `
    :host {
      flex: 1 1 260px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      min-width: 0;
    }
    .muted {
      color: var(--text-muted);
    }
    .bars {
      display: flex;
      gap: 4px;
      overflow-x: auto;
    }
    /* Room for a month name that is wider than its bar. */
    .many {
      padding-inline: 3px;
    }
    .bar {
      flex: 1 1 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 4px;
      min-width: 22px;
    }
    .bar strong {
      font-size: 15px;
    }
    .track {
      display: flex;
      align-items: flex-end;
      width: 24px;
      max-width: 100%;
      height: 110px;
      border-radius: 4px 4px 0 0;
    }
    .track.beds {
      background: var(--track);
    }
    .track span {
      display: block;
      width: 100%;
      border-radius: 4px 4px 0 0;
      background: var(--action);
    }
    .track.beds span {
      background: var(--lit);
    }
    .label {
      color: var(--text-muted);
      font-size: 13px;
      line-height: 1.2;
      text-align: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Bars {
  readonly heading = input.required<string>();
  readonly text = input.required<string>();
  readonly bars = input.required<readonly Bar[]>();
  readonly look = input.required<'beds' | 'dinners'>();
  /** More than a week may need scrolling on a phone, so the keyboard must reach it. */
  protected readonly many = () => this.bars().length > 7;
}
