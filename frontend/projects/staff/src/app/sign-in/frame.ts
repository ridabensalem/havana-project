import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { House, Logo, PageHeading } from 'ui';

/** The house on one side and a narrow column on the other, for every sign-in page. */
@Component({
  selector: 'hh-sign-in-frame',
  imports: [House, Logo, PageHeading, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <div class="night">
        <div class="top">
          <hh-logo>{{ t('brand') }}</hh-logo>
          <ng-content select="hh-languages" />
        </div>
        <p class="promise">{{ t('signIn.promise') }}</p>
        <hh-house [label]="t('signIn.house')" [floors]="floors" />
      </div>
      <main>
        <div class="column">
          <div>
            <h1 hhPageHeading>{{ heading() }}</h1>
            <p class="next">{{ next() }}</p>
          </div>
          <ng-content />
        </div>
      </main>
    </ng-container>
  `,
  styleUrl: './frame.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SignInFrame {
  readonly heading = input.required<string>();
  /** The sentence under the heading. */
  readonly next = input.required<string>();
  protected readonly floors = ['xx.xx.', 'x.xx.x', 'xx.xxx', '.xx.x.', 'xx.xx.'];
}
