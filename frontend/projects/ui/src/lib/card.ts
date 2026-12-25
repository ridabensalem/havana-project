import { ChangeDetectionStrategy, Component } from '@angular/core';

/** `<section hhCard>`. The gap between its parts differs per card, so the page sets it. */
@Component({
  selector: '[hhCard]',
  template: '<ng-content />',
  styles: `
    :host {
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      padding: 22px;
      border: 1px solid var(--line);
      border-radius: var(--radius-card);
      background: var(--surface);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Card {}
