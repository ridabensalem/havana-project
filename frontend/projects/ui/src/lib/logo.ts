import { ChangeDetectionStrategy, Component } from '@angular/core';

/** The house with one lit window. The name goes inside: `<hh-logo>Havana Home</hh-logo>`. */
@Component({
  selector: 'hh-logo',
  template: `
    <svg aria-hidden="true" width="34" height="34" viewBox="0 0 34 34">
      <path class="line" d="M3 14L17 3l14 11v17H3z" stroke-width="2.5" stroke-linejoin="round" />
      <rect class="line" x="9" y="15" width="6" height="6" stroke-width="1.8" />
      <rect class="lit" x="19" y="15" width="6" height="6" />
      <rect class="line" x="9" y="23" width="6" height="5" stroke-width="1.8" />
      <rect class="line" x="19" y="23" width="6" height="5" stroke-width="1.8" />
    </svg>
    <span><ng-content /></span>
  `,
  styles: `
    :host {
      display: flex;
      align-items: center;
      gap: 12px;
      font-family: var(--font-title);
      font-weight: 700;
      font-size: 20px;
    }
    svg {
      flex: none;
    }
    span {
      white-space: pre-line;
    }
    .line {
      fill: none;
      stroke: currentColor;
    }
    .lit {
      fill: var(--lit);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Logo {}
