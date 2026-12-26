import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, caseToStart, Colleague, startCase, ToStart } from 'api';
import { Button, Card, markReadyWhen, Message, Uncertain } from 'ui';
import { Fetched } from '../fetched';
import { Sending } from '../sending';
import { Session } from '../session';
import { CaseTeam } from './case-team';
import { dayText, placeText, problemKey } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';
import { PlanFields } from './plan-fields';
import { emptyGoals, GoalForm, toSave } from './plan-form';

/** The first goals of a guest. Whoever starts a plan is in its team. */
@Component({
  selector: 'hh-start-plan',
  imports: [
    Button,
    Card,
    CaseHeading,
    CaseTeam,
    Message,
    NotLoaded,
    PlanFields,
    RouterLink,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as guest) {
        <hh-case-heading
          [back]="{ to: '/cases', label: t('cases.all') }"
          [heading]="t('cases.planFor', { name: guest.name })"
          [text]="placeText(t, guest.bed, guest.site.name) + '. ' + dayText(t, guest.day)"
        />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <p class="small">{{ t('cases.together', { name: guest.name }) }}</p>
            </section>
            <hh-plan-fields
              [(goals)]="goals"
              [withSteps]="false"
              [attr.inert]="sending.busy() ? '' : null"
            />
            @if (sending.unanswered()) {
              <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                t('cases.notSavedHint')
              }}</hh-uncertain>
            }
            @if (sending.problem(); as code) {
              <hh-message kind="problem" icon="warning">{{ t(problemKey(code)) }}</hh-message>
            }
            <div class="actions">
              <button
                type="button"
                hhButton="primary"
                [attr.aria-disabled]="sending.busy() || null"
                (click)="save()"
              >
                {{ t('cases.savePlan') }}
              </button>
              <a hhButton="secondary" routerLink="/cases">{{ t('cases.cancel') }}</a>
            </div>
          </div>
          <aside>
            <hh-case-team
              [starting]="true"
              [team]="team()"
              [colleagues]="colleagues()"
              [busy]="sending.busy()"
              (added)="joined.set([...joined(), $event])"
              (removed)="leave($event)"
            />
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          what="page"
          [heading]="t('cases.plan')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StartPlan {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly session = inject(Session);
  protected readonly page = new Fetched<ToStart>((context) =>
    this.api.invoke(caseToStart, { guest_id: this.guest }, context),
  );
  private readonly guest: string = casePage(() => this.page.data()?.site.timezone).param('guest');
  protected readonly sending = new Sending();
  protected readonly goals = signal<readonly GoalForm[]>(emptyGoals());
  protected readonly joined = signal<readonly Colleague[]>([]);
  protected readonly team = computed(() => [
    { id: '', name: this.session.me()?.name ?? '', me: true },
    ...this.joined().map((person) => ({ ...person, me: false })),
  ]);
  protected readonly colleagues = computed(() =>
    (this.page.data()?.colleagues ?? []).filter(
      ({ id }) => !this.joined().some((person) => person.id === id),
    ),
  );
  protected readonly dayText = dayText;
  protected readonly placeText = placeText;
  protected readonly problemKey = problemKey;

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected leave({ id }: Colleague): void {
    this.joined.update((all) => all.filter((person) => person.id !== id));
  }

  protected async save(): Promise<void> {
    const body = {
      guest: this.guest,
      goals: toSave(this.goals()),
      team: this.joined().map(({ id }) => id),
    };
    const key = crypto.randomUUID();
    const saved = await this.sending.run(() =>
      this.api.invoke(startCase, { 'Idempotency-Key': key, body }),
    );
    if (saved) void this.router.navigate(['/cases', saved.answer.id]);
  }
}
