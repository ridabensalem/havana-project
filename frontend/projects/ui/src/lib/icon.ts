import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

interface Drawing {
  path: string;
  circles?: readonly { cx: number; cy: number; r: number }[];
}

/** Copied from design/screens. Every icon is 24 units wide with round 2px lines. */
const DRAWINGS = {
  bed: {
    path: 'M3 18V6M3 14h18v4M21 14v-2a3 3 0 0 0-3-3h-7v5',
    circles: [{ cx: 7, cy: 10.5, r: 1.6 }],
  },
  box: { path: 'M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8' },
  chart: { path: 'M4 20V4M4 20h16M8.5 16v-4M13 16V8M17.5 16v-6' },
  check: { path: 'M5 12.5l4.5 4.5L19 7.5' },
  clock: { path: 'M12 7v5l3.5 2', circles: [{ cx: 12, cy: 12, r: 8.5 }] },
  door: { path: 'M6 21V4h9v17M3 21h18M12 12.5v.5' },
  eye: {
    path: 'M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z',
    circles: [{ cx: 12, cy: 12, r: 3 }],
  },
  gift: {
    path: 'M4 10h16v10H4zM3 6h18v4H3zM12 6v14M12 6c-5 0-5-4-2-4 1.5 0 2 2 2 4zM12 6c5 0 5-4 2-4-1.5 0-2 2-2 4z',
  },
  home: { path: 'M4 11l8-7 8 7v9H4zM10 20v-5h4v5' },
  lock: { path: 'M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3' },
  offline: {
    path: 'M4 4l16 16M5 12.5a10 10 0 0 1 4-2.5M19 12.5a10 10 0 0 0-5-2.8M8.5 16a5 5 0 0 1 7 0M12 19.5v.2',
  },
  people: {
    path: 'M3 19c.7-3.3 3-4.6 6-4.6s5.3 1.3 6 4.6M15.5 6.5a3 3 0 0 1 0 5.5M17.5 14.8c2 .6 3.1 2 3.5 4.2',
    circles: [{ cx: 9, cy: 9, r: 3 }],
  },
  person: {
    path: 'M4.5 20c1-4 4-5.6 7.5-5.6s6.5 1.6 7.5 5.6',
    circles: [{ cx: 12, cy: 8, r: 3.6 }],
  },
  plan: { path: 'M6 3h12v18H6zM9 8h6M9 12h6M9 16h3' },
  pot: {
    path: 'M5 10h14v7a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3zM3 12h2M19 12h2M9 6.5V4M13 6.5V4',
  },
  snow: { path: 'M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9' },
  van: {
    path: 'M3 16V7h11v9M14 10h4l3 3.5V16h-2M10 16h5',
    circles: [
      { cx: 7.5, cy: 16.5, r: 2 },
      { cx: 17, cy: 16.5, r: 2 },
    ],
  },
  volunteers: {
    path: 'M3 20c0-3.5 2.6-6 6-6s6 2.5 6 6M15.5 5.2a3.2 3.2 0 0 1 0 5.6M17.5 14.5c2.1.8 3.5 2.9 3.5 5.5',
    circles: [{ cx: 9, cy: 8, r: 3.2 }],
  },
  warning: { path: 'M12 4l9 16H3zM12 10v4M12 17v.3' },
} satisfies Record<string, Drawing>;

export type IconName = keyof typeof DRAWINGS;

/** They drive, read or count in the direction of the text, so Arabic shows them mirrored. */
const TURNS: ReadonlySet<IconName> = new Set<IconName>(['chart', 'plan', 'van']);

/** `<svg hhIcon="bed"></svg>`. Decorative, so the text beside it must say what it means. */
@Component({
  selector: 'svg[hhIcon]',
  template: `
    @for (circle of drawing().circles; track $index) {
      <svg:circle [attr.cx]="circle.cx" [attr.cy]="circle.cy" [attr.r]="circle.r" />
    }
    <svg:path [attr.d]="drawing().path" />
  `,
  styles: `
    :host {
      flex: none;
    }
    :host(.turns:dir(rtl)) {
      transform: scaleX(-1);
    }
  `,
  host: {
    'aria-hidden': 'true',
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    'stroke-width': '2',
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    '[class.turns]': 'turns()',
    '[attr.width]': 'size()',
    '[attr.height]': 'size()',
  },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Icon {
  readonly hhIcon = input.required<IconName>();
  readonly size = input(20);
  protected readonly turns = computed(() => TURNS.has(this.hhIcon()));
  protected readonly drawing = computed<Drawing>(() => DRAWINGS[this.hhIcon()]);
}
