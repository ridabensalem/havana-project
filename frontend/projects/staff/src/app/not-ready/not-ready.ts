import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Card, markReadyAfterRender, PageHeading, SectionHeading } from 'ui';

/** Stands in for a page that a later step builds. */
@Component({
  selector: 'hh-not-ready',
  imports: [Card, PageHeading, SectionHeading, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <h1 hhPageHeading>{{ t(label()) }}</h1>
      <section hhCard>
        <h2 hhSectionHeading>{{ t('notReady.heading') }}</h2>
        <div>{{ t('notReady.tryAnother') }}</div>
      </section>
    </ng-container>
  `,
  styles: `
    :host {
      display: contents;
    }
    section {
      gap: 10px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NotReady {
  /** Translation key of the page name. */
  readonly label = input.required<string>();

  constructor() {
    markReadyAfterRender();
  }
}
