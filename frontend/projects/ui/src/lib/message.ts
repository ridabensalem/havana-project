import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { Icon, IconName } from './icon';

/**
 * One short message. A problem is read aloud at once, the others when there is a pause.
 * connection: the yellow bar above a page that has no connection.
 */
@Component({
  selector: 'hh-message',
  imports: [Icon],
  template: '<svg [hhIcon]="icon()" [size]="22"></svg><span><ng-content /></span>',
  styles: `
    :host {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 12px 14px;
      border-radius: var(--radius-control);
      background: var(--surface-soft);
      color: var(--text);
    }
    :host(.problem) {
      background: var(--danger-bg);
      color: var(--danger-text);
      font-weight: 700;
    }
    :host(.connection) {
      align-items: center;
      padding: 12px 20px;
      background: var(--lit);
      font-weight: 700;
    }
  `,
  host: {
    '[class.problem]': "kind() === 'problem'",
    '[class.connection]': "kind() === 'connection'",
    '[attr.role]': "kind() === 'problem' ? 'alert' : 'status'",
  },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Message {
  readonly kind = input.required<'problem' | 'note' | 'connection'>();
  readonly icon = input.required<IconName>();
}
