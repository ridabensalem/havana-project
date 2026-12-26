import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Shell } from 'ui';
import { PhoneNotices } from './admin/phone-notices';
import { BedRequestNotices } from './beds/bed-requests';
import { CaseNotices } from './cases/case-notices';
import { BED_ROLES } from './pages';
import { Session } from './session';

/** The side menu around every page after sign-in. */
@Component({
  selector: 'hh-layout',
  imports: [BedRequestNotices, CaseNotices, PhoneNotices, RouterOutlet, Shell, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @if (session.me(); as me) {
        <hh-shell
          [text]="{
            brand: t('brandLines'),
            menu: t('menu.label'),
            signOut: t('menu.signOut'),
            settings: t('language.heading'),
          }"
          settings="/language"
          [menu]="menu(t)"
          [name]="me.name"
          [role]="t('role.' + role())"
          (signOut)="session.signOut()"
        >
          @if (hasNotices()) {
            <hh-case-notices />
          }
          @if (isManager()) {
            <hh-phone-notices />
          }
          @if (givesBeds()) {
            <hh-bed-requests />
          }
          <router-outlet />
        </hh-shell>
      }
    </ng-container>
  `,
  // The outlet is an empty element. As a flex item it would add a gap above the page.
  styles: 'router-outlet { display: none; }',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Layout {
  protected readonly session = inject(Session);
  protected readonly role = computed(() => this.session.roles()[0]);

  protected readonly hasNotices = computed(() =>
    this.session.roles().some((role) => role === 'shelter_manager' || role === 'case_worker'),
  );

  protected readonly givesBeds = computed(() =>
    this.session.roles().some((role) => BED_ROLES.includes(role)),
  );

  protected readonly isManager = computed(() => this.session.roles().includes('shelter_manager'));

  protected menu(t: (key: string) => string) {
    return this.session
      .pages()
      .map((page) => ({ path: '/' + page.path, label: t(page.label), icon: page.icon }));
  }
}
