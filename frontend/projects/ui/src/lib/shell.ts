import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { Icon, IconName } from './icon';
import { Logo } from './logo';

export interface MenuItem {
  path: string;
  label: string;
  icon: IconName;
}

export interface ShellText {
  /** Two lines, separated by a line break. */
  brand: string;
  menu: string;
  signOut: string;
  /** What someone finds behind their own name. */
  settings: string;
}

/** The side menu and the content beside it. On a narrow screen the menu moves above. */
@Component({
  selector: 'hh-shell',
  imports: [Icon, Logo, RouterLink, RouterLinkActive],
  template: `
    <nav [attr.aria-label]="text().menu">
      <hh-logo>{{ text().brand }}</hh-logo>
      <div class="items">
        @for (item of menu(); track item.path) {
          <a [routerLink]="item.path" routerLinkActive ariaCurrentWhenActive="page">
            <svg [hhIcon]="item.icon"></svg><span>{{ item.label }}</span>
          </a>
        }
      </div>
      <div class="account">
        <a
          class="person"
          [routerLink]="settings()"
          routerLinkActive
          ariaCurrentWhenActive="page"
          [title]="text().settings"
        >
          <span class="initial" aria-hidden="true">{{ initial() }}</span>
          <span class="who">
            <span class="name"
              ><bdi>{{ name() }}</bdi></span
            >
            <span class="role">{{ role() }}</span>
          </span>
        </a>
        <button type="button" (click)="signOut.emit()">{{ text().signOut }}</button>
      </div>
    </nav>
    <main><ng-content /></main>
  `,
  styleUrl: './shell.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Shell {
  readonly text = input.required<ShellText>();
  /** Only what the role may use. The API decides that, not this menu. */
  readonly menu = input.required<readonly MenuItem[]>();
  readonly name = input.required<string>();
  readonly role = input.required<string>();
  /** The page behind the name of the person. */
  readonly settings = input.required<string>();
  readonly signOut = output();

  protected readonly initial = computed(() => [...this.name()][0] ?? '');
}
