import { ChangeDetectionStrategy, Component, input } from '@angular/core';

export type BedLook = 'free' | 'held' | 'occupied' | 'cleaning' | 'closed';

/** `<button type="button" hhBedTile look="free" label="Free" [selected]="false">1-07</button>` */
@Component({
  selector: 'button[hhBedTile]',
  template: '<span class="bed"><ng-content /></span><span class="label">{{ label() }}</span>',
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      min-height: 62px;
      padding: 7px 10px;
      border: 2px solid var(--surface);
      border-radius: var(--radius-bed);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      text-align: start;
      cursor: pointer;
    }
    :host(.occupied) {
      border-color: var(--lit);
      background: var(--lit);
    }
    :host(.held) {
      border: 2px dashed var(--lit-frame);
      background: var(--held-stripes);
    }
    :host(.cleaning) {
      border: 2px dashed var(--night-dashed);
      background: var(--night-soft);
      color: var(--surface);
    }
    :host(.closed) {
      border-color: var(--night-line);
      background: var(--night-deep);
      color: var(--on-dark-muted);
    }
    :host(.faded) {
      opacity: 0.22;
    }
    :host([aria-pressed='true']) {
      box-shadow:
        0 0 0 3px var(--night),
        0 0 0 6px var(--selected-ring);
    }
    .bed {
      font-size: 13px;
      line-height: 1.2;
    }
    .label {
      font-weight: 700;
      font-size: 15px;
      line-height: 1.2;
    }
  `,
  host: {
    '[class]': 'look()',
    '[class.faded]': 'faded()',
    '[attr.aria-pressed]': 'selected()',
  },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BedTile {
  readonly look = input.required<BedLook>();
  readonly label = input.required<string>();
  readonly selected = input.required<boolean>();
  /** A filter fades the other beds and keeps them in place. */
  readonly faded = input(false);
}
