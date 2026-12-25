import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Card, markReadyAfterRender, PageHeading, SectionHeading, Shell } from 'ui';

/** Stands in for a page that a later step builds. Static: always the intake worker's beds. */
@Component({
  selector: 'hh-not-ready',
  imports: [Card, PageHeading, SectionHeading, Shell, TranslocoDirective],
  template: `
    <hh-shell
      *transloco="let t"
      [text]="{ brand: t('brandLines'), menu: t('menu.label'), signOut: t('menu.signOut') }"
      [menu]="[
        { path: '/beds', label: t('menu.beds'), icon: 'bed' },
        { path: '/guests/new', label: t('menu.newGuest'), icon: 'person' },
        { path: '/arrivals', label: t('menu.arrivals'), icon: 'door' },
      ]"
      name="Dana K."
      [role]="t('role.intakeWorker')"
    >
      <h1 hhPageHeading>{{ t('menu.beds') }}</h1>
      <section hhCard>
        <h2 hhSectionHeading>{{ t('notReady.heading') }}</h2>
        <div>{{ t('notReady.text') }}</div>
      </section>
    </hh-shell>
  `,
  styles: 'section { gap: 10px; }',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NotReady {
  constructor() {
    markReadyAfterRender();
  }
}
