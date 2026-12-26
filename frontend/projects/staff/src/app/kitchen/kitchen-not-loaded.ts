import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button } from 'ui';
import { CaseHeading, Nothing } from '../cases/parts';

/** Loading, or it did not work. */
@Component({
  selector: 'hh-kitchen-not-loaded',
  imports: [Button, CaseHeading, Nothing, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-case-heading
        [back]="back() ? { to: '/kitchen', label: t('kitchen.heading') } : null"
        [heading]="heading()"
        [text]="t(failed() ? failedKey() : 'cases.loading')"
      />
      @if (failed()) {
        <hh-nothing [heading]="t(failedKey())" [text]="t('cases.failed.hint')">
          <button type="button" hhButton="primary" (click)="again.emit()">
            {{ t('beds.tryAgain') }}
          </button>
        </hh-nothing>
      }
    </ng-container>
  `,
  styles: ':host { display: contents; }',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class KitchenNotLoaded {
  readonly heading = input.required<string>();
  readonly failed = input.required<boolean>();
  readonly failedKey = input('kitchen.failed');
  readonly back = input(true);
  readonly again = output();
}
