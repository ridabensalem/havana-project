import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { HomePage } from 'api';
import { Button, Card, SectionHeading } from 'ui';
import { casePage } from '../cases/page';
import { homeFacts } from './home-words';

@Component({
  selector: 'hh-about-home',
  imports: [Button, Card, RouterLink, SectionHeading, TranslocoDirective],
  template: `
    <section hhCard *transloco="let t">
      <h2 hhSectionHeading>{{ t('homes.about') }}</h2>
      @for (line of lines(); track $index) {
        <p class="small">{{ line }}</p>
      }
      <div class="actions">
        <a
          hhButton="secondary"
          [routerLink]="['/homes', home().id, 'change']"
          [attr.aria-label]="t('homes.changeWhat', { what: home().address })"
          >{{ t('homes.change') }}</a
        >
      </div>
    </section>
  `,
  styleUrl: '../cases/cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AboutHome {
  readonly home = input.required<HomePage>();
  private readonly tools = casePage(() => this.home().site.timezone);
  protected readonly lines = computed(() =>
    homeFacts(this.tools.t, this.tools.formats(), this.home()),
  );
}
