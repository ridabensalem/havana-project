import { ChangeDetectionStrategy, Component } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, Field, markReadyAfterRender, TextInput } from 'ui';
import { EXAMPLE_QR } from './example-qr';
import { SignInFrame } from './frame';

@Component({
  selector: 'hh-set-up',
  imports: [Button, Field, ReactiveFormsModule, SignInFrame, TextInput, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-sign-in-frame [heading]="t('setUp.heading')" [next]="t('setUp.next')">
        <ol>
          <li>{{ t('setUp.install') }}</li>
          <li>
            {{ t('setUp.scan') }}
            <div class="scan">
              <svg
                class="qr"
                role="img"
                [attr.aria-label]="t('setUp.picture')"
                [attr.viewBox]="'0 0 ' + qr.size + ' ' + qr.size"
                shape-rendering="crispEdges"
              >
                <path [attr.d]="qr.path" />
              </svg>
              <div class="key">
                {{ t('setUp.cannotScan') }}
                <strong>INVE NTED KEYF ORPI CTUR E234</strong>
              </div>
            </div>
          </li>
          <li>{{ t('setUp.type') }}</li>
        </ol>
        <form [formGroup]="form">
          <label hhField
            >{{ t('code.label')
            }}<input
              hhInput
              type="text"
              inputmode="numeric"
              autocomplete="one-time-code"
              formControlName="code"
          /></label>
          <button hhButton="primary" type="submit">{{ t('setUp.continue') }}</button>
        </form>
      </hh-sign-in-frame>
    </ng-container>
  `,
  styleUrl: './sign-in.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetUp {
  protected readonly qr = EXAMPLE_QR;
  protected readonly form = new FormGroup({ code: new FormControl('', { nonNullable: true }) });

  constructor() {
    markReadyAfterRender();
  }
}
