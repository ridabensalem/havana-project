import { ChangeDetectionStrategy, Component, input } from '@angular/core';

export type ButtonKind = 'primary' | 'secondary';

/** `<button hhButton="primary">` or `<a hhButton="secondary">` */
@Component({
  selector: 'button[hhButton], a[hhButton]',
  template: '<ng-content />',
  styles: `
    :host {
      box-sizing: border-box;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      min-height: 48px;
      padding: 0 20px;
      border: 2px solid var(--action);
      border-radius: var(--radius-control);
      background: var(--action);
      color: var(--surface);
      font: inherit;
      font-weight: 700;
      font-size: 16px;
      text-decoration: none;
      cursor: pointer;
    }
    :host(.secondary) {
      padding: 0 18px;
      border-color: var(--line-button);
      background: var(--surface);
      color: var(--text);
    }
    :host([aria-disabled='true']) {
      border-color: var(--line-button);
      background: var(--surface-soft);
      color: var(--text-soft);
      cursor: default;
    }
  `,
  host: { '[class.secondary]': "hhButton() === 'secondary'" },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Button {
  readonly hhButton = input.required<ButtonKind>();
}
