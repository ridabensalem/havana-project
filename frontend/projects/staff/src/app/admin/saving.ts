import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Sending } from 'api';
import { Message, Uncertain } from 'ui';

const KNOWN = [
  'account_ended',
  'bed_taken',
  'day_passed',
  'email_taken',
  'has_role',
  'invalid',
  'name_taken',
  'not_now',
  'room_full',
  'site_needed',
  'sleeps_here',
  'works_elsewhere',
  'wrong_name',
  'yourself',
];

/** Says that a change is not saved yet, or why it was refused. */
@Component({
  selector: 'hh-saving',
  imports: [Message, TranslocoDirective, Uncertain],
  template: `
    <ng-container *transloco="let t">
      @if (sending().unanswered()) {
        <hh-uncertain [heading]="t('cases.notSavedYet')">{{
          t('cases.notSavedHint')
        }}</hh-uncertain>
      }
      @if (sending().problem()) {
        <hh-message kind="problem" icon="warning">{{ t('admin.problem.' + problem()) }}</hh-message>
      }
    </ng-container>
  `,
  styles: ':host { display: contents; }',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Saving {
  readonly sending = input.required<Sending>();
  protected readonly problem = computed(() => {
    const code = this.sending().problem();
    return KNOWN.includes(code) ? code : 'other';
  });
}
