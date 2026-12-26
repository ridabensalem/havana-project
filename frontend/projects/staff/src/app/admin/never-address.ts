import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Card, SectionHeading } from 'ui';

@Component({
  selector: 'hh-never-address',
  imports: [Card, SectionHeading, TranslocoDirective],
  template: `
    <section hhCard *transloco="let t">
      <h2 hhSectionHeading>{{ t('shelters.noAddress') }}</h2>
      <p class="small">{{ t('shelters.noAddressHint') }}</p>
      <p class="small">{{ t('shelters.notPublic') }}</p>
    </section>
  `,
  styleUrl: '../cases/cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NeverAddress {}
