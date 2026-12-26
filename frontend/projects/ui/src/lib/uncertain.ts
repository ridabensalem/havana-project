import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** `<hh-uncertain heading="Not confirmed">...</hh-uncertain>`. Dashed means not certain yet. */
@Component({
  selector: 'hh-uncertain',
  template: '<strong>{{ heading() }}</strong><span><ng-content /></span>',
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 12px 14px;
      border: 2px dashed var(--lit-frame);
      border-radius: var(--radius-control);
    }
    span {
      color: var(--text-soft);
      font-size: 14px;
    }
  `,
  host: { role: 'status' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Uncertain {
  readonly heading = input.required<string>();
}
