import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, Checkbox, markReadyAfterRender } from 'ui';
import { SignInFrame } from './frame';

@Component({
  selector: 'hh-save-codes',
  imports: [Button, Checkbox, SignInFrame, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-sign-in-frame [heading]="t('saveCodes.heading')" [next]="t('saveCodes.next')">
        <ul class="codes" [attr.aria-label]="t('saveCodes.list')">
          @for (code of codes; track code) {
            <li>{{ code }}</li>
          }
        </ul>
        <div>{{ t('saveCodes.keep') }}</div>
        <button hhButton="secondary" type="button">{{ t('saveCodes.print') }}</button>
        <form>
          <label class="shared"
            ><input hhCheckbox type="checkbox" />{{ t('saveCodes.saved') }}</label
          >
          <button hhButton="primary" type="button">{{ t('saveCodes.continue') }}</button>
        </form>
      </hh-sign-in-frame>
    </ng-container>
  `,
  styleUrl: './sign-in.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SaveCodes {
  // Invented, only for the static page.
  protected readonly codes = [
    '1000 0001',
    '1000 0002',
    '1000 0003',
    '1000 0004',
    '1000 0005',
    '1000 0006',
    '1000 0007',
    '1000 0008',
    '1000 0009',
    '1000 0010',
  ];

  constructor() {
    markReadyAfterRender();
  }
}
