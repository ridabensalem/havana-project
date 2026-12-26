import { ChangeDetectionStrategy, Component, input, output, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Colleague } from 'api';
import { Button, Card, Field, SectionHeading } from 'ui';

export interface Member extends Colleague {
  me: boolean;
}

/** Who is in the case team, and who can join. The page saves it. */
@Component({
  selector: 'hh-case-team',
  imports: [Button, Card, Field, SectionHeading, TranslocoDirective],
  template: `
    <section hhCard *transloco="let t">
      <h2 hhSectionHeading>{{ t('cases.team') }}</h2>
      <p class="small">{{ t('cases.teamHint') }}</p>
      @for (person of team(); track person.id) {
        <div class="row">
          <div>
            <strong
              ><bdi>{{ person.name }}</bdi></strong
            >
            <div class="muted">{{ person.me ? t('cases.you') : t('role.case_worker') }}</div>
          </div>
          @if (!starting() || !person.me) {
            <button
              type="button"
              hhButton="secondary"
              [attr.aria-disabled]="busy() || null"
              [attr.aria-label]="t('cases.removeWhat', { what: person.name })"
              (click)="busy() || removed.emit(person)"
            >
              {{ t('cases.remove') }}
            </button>
          }
        </div>
      }
      <label hhField
        >{{ t('cases.addColleague') }}
        <select #choice [value]="chosen()" (change)="chosen.set(choice.value)">
          <option value="">{{ t('cases.chooseColleague') }}</option>
          @for (person of colleagues(); track person.id) {
            <option dir="auto" [value]="person.id">{{ person.name }}</option>
          }
        </select>
      </label>
      <div class="actions">
        <button
          type="button"
          hhButton="secondary"
          [attr.aria-label]="t('cases.addToTeam')"
          [attr.aria-disabled]="busy() || null"
          (click)="add(choice)"
        >
          {{ t('cases.add') }}
        </button>
      </div>
    </section>
  `,
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CaseTeam {
  readonly team = input.required<readonly Member[]>();
  readonly colleagues = input.required<readonly Colleague[]>();
  readonly busy = input(false);
  /** A new plan. The person who starts it is always in the team. */
  readonly starting = input(false);
  readonly added = output<Colleague>();
  readonly removed = output<Member>();
  protected readonly chosen = signal('');

  protected add(choice: HTMLSelectElement): void {
    const person = this.colleagues().find((item) => item.id === this.chosen());
    if (this.busy()) return;
    if (person) this.added.emit(person);
    this.chosen.set('');
    choice.focus();
  }
}
