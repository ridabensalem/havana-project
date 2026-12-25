import { ChangeDetectionStrategy, Component } from '@angular/core';

/** `<h1 hhPageHeading>`. Also used on the h2 of the selected bed. */
@Component({
  selector: 'h1[hhPageHeading], h2[hhPageHeading]',
  template: '<ng-content />',
  styles: `
    :host {
      margin: 0;
      font-family: var(--font-title);
      font-weight: 700;
      font-size: 30px;
      line-height: 1.15;
      letter-spacing: -0.01em;
      color: var(--text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PageHeading {}

/** `<h2 hhSectionHeading>` */
@Component({
  selector: 'h2[hhSectionHeading]',
  template: '<ng-content />',
  styles: `
    :host {
      margin: 0;
      font-family: var(--font-title);
      font-weight: 700;
      font-size: 19px;
      line-height: 1.25;
      color: var(--text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SectionHeading {}
