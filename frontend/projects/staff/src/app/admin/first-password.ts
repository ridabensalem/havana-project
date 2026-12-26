import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, Card, SectionHeading } from 'ui';
import { Secret } from './least';

@Component({
  selector: 'hh-first-password',
  imports: [Button, Card, SectionHeading, TranslocoDirective],
  template: `
    <section hhCard *transloco="let t">
      <h2 hhSectionHeading tabindex="-1" id="first-password">{{ t('people.firstPassword') }}</h2>
      <div class="password">{{ secret().password }}</div>
      <p>{{ t('people.tellThem') }}</p>
      <p>{{ t('people.howTheySignIn', { email: secret().email }) }}</p>
      <div class="actions">
        <button type="button" hhButton="primary" (click)="written.emit()">
          {{ t('people.written') }}
        </button>
      </div>
    </section>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FirstPassword {
  readonly secret = input.required<Secret>();
  readonly written = output();
}
