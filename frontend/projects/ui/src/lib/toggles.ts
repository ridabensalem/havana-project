import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** `<button type="button" hhChip [pressed]="on()">`. dark: the filters on the bed board. */
@Component({
  selector: 'button[hhChip]',
  template: '<ng-content />',
  styles: `
    :host {
      min-height: 44px;
      padding: 0 16px;
      border: 2px solid var(--line-button);
      border-radius: var(--radius-chip);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-weight: 700;
      font-size: 15px;
      cursor: pointer;
    }
    :host([aria-pressed='true']) {
      border-color: var(--action);
      background: var(--action-soft);
    }
    :host(.dark) {
      padding: 0 14px;
      border-color: var(--night-line-strong);
      background: var(--night);
      color: var(--surface);
    }
    :host(.dark[aria-pressed='true']) {
      border-color: var(--surface);
      background: var(--surface);
      color: var(--text);
    }
  `,
  host: { '[attr.aria-pressed]': 'pressed()', '[class.dark]': 'dark()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Chip {
  readonly pressed = input.required<boolean>();
  readonly dark = input(false);
}

/**
 * `<button type="button" hhChoice [pressed]="on()">`
 *
 * compact: people waiting, on the bed board. roomy: suggested beds, for a new guest.
 */
@Component({
  selector: 'button[hhChoice]',
  template: '<ng-content />',
  styles: `
    :host {
      padding: 10px 14px;
      border: 2px solid var(--line-choice);
      border-radius: var(--radius-control);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      text-align: start;
      cursor: pointer;
    }
    :host(.roomy) {
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding: 14px 16px;
      border-radius: var(--radius-choice);
    }
    :host([aria-pressed='true']) {
      border-color: var(--action);
      background: var(--action-soft);
    }
  `,
  host: { '[attr.aria-pressed]': 'pressed()', '[class.roomy]': "hhChoice() === 'roomy'" },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Choice {
  readonly hhChoice = input.required<'compact' | 'roomy'>();
  readonly pressed = input.required<boolean>();
}
