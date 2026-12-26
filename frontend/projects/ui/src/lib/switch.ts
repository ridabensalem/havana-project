import { ChangeDetectionStrategy, Component, input, model } from '@angular/core';

/** Two or more views of one page. `<hh-switch label="Show" [options]="..." [(value)]="tab" />` */
@Component({
  selector: 'hh-switch',
  template: `
    @for (option of options(); track option.value) {
      <button
        type="button"
        [attr.aria-pressed]="option.value === value()"
        (click)="value.set(option.value)"
      >
        {{ option.label }}
      </button>
    }
  `,
  styles: `
    :host {
      display: flex;
      gap: 4px;
      padding: 4px;
      border-radius: var(--radius-choice);
      background: var(--switch);
    }
    button {
      min-height: 44px;
      padding: 0 20px;
      border: 0;
      border-radius: 9px;
      background: transparent;
      color: var(--text);
      font: inherit;
      font-weight: 700;
      cursor: pointer;
    }
    button[aria-pressed='true'] {
      background: var(--surface);
    }
  `,
  host: { role: 'group', '[attr.aria-label]': 'label()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Switch {
  readonly label = input.required<string>();
  readonly options = input.required<readonly { value: string; label: string }[]>();
  readonly value = model.required<string>();
}
