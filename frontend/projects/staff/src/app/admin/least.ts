import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Card, SectionHeading } from 'ui';

/** Beside every form that gives rights. */
@Component({
  selector: 'hh-least',
  imports: [Card, SectionHeading, TranslocoDirective],
  template: `
    <section hhCard *transloco="let t">
      <h2 hhSectionHeading>{{ t('people.least') }}</h2>
      <p class="small">{{ t('people.leastHint') }}</p>
      <p class="small">{{ t('people.twoJobs') }}</p>
    </section>
  `,
  styleUrl: '../cases/cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Least {}

/** The first password, once. Closing the page is the end of it. */
export interface Secret {
  name: string;
  email: string;
  password: string;
}
