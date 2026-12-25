import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

const WINDOW = { width: 60, height: 50, stepX: 82, stepY: 72 };

/**
 * A house at night. Each text is a floor from the top: `x` is a lit window, `.` a dark one.
 * `['xx.xx.', 'x.xx.x']` is two floors with six windows each.
 */
@Component({
  selector: 'hh-house',
  template: `
    <svg role="img" [attr.aria-label]="label()" [attr.viewBox]="size().viewBox">
      <path class="roof" [attr.d]="size().roof" />
      <rect class="wall" x="20" y="90" [attr.width]="size().wall" [attr.height]="size().floors" />
      @for (window of windows(); track $index) {
        <rect
          class="window"
          [class.lit]="window.lit"
          [attr.x]="window.x"
          [attr.y]="window.y"
          width="60"
          height="50"
          rx="3"
        />
        @if (window.lit) {
          <path class="bars" [attr.d]="window.bars" />
        }
      }
      <path class="ground" [attr.d]="size().ground" />
    </svg>
  `,
  styles: `
    :host,
    svg {
      display: block;
      width: 100%;
    }
    svg {
      height: auto;
    }
    .roof {
      fill: var(--night-soft);
    }
    .wall {
      fill: var(--night-wall);
    }
    .window {
      fill: var(--night);
      stroke: var(--night-window);
      stroke-width: 2;
    }
    .window.lit {
      fill: var(--lit);
      stroke: var(--lit);
    }
    .bars {
      stroke: var(--lit-frame);
      stroke-width: 2;
    }
    .ground {
      stroke: var(--ground);
      stroke-width: 4;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class House {
  readonly label = input.required<string>();
  readonly floors = input.required<readonly string[]>();

  protected readonly size = computed(() => {
    const wall = (this.floors()[0]?.length ?? 0) * WINDOW.stepX + 22;
    const floors = this.floors().length * WINDOW.stepY + 22;
    const width = wall + 40;
    return {
      wall,
      floors,
      viewBox: `0 0 ${width} ${floors + 94}`,
      roof: `M4 92L${width / 2} 6L${width - 4} 92z`,
      ground: `M0 ${floors + 92}h${width}`,
    };
  });

  protected readonly windows = computed(() =>
    this.floors().flatMap((floor, row) =>
      [...floor].map((state, column) => {
        const x = 42 + column * WINDOW.stepX;
        const y = 112 + row * WINDOW.stepY;
        const bars = `M${x + WINDOW.width / 2} ${y}v${WINDOW.height}M${x} ${y + WINDOW.height / 2}h${WINDOW.width}`;
        return { x, y, bars, lit: state === 'x' };
      }),
    ),
  );
}
