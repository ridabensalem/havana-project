import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  ElementRef,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  CaseArea,
  casePlan,
  CaseStage,
  changePlan,
  Colleague,
  joinCase,
  leaveCase,
  CasePlan,
} from 'api';
import { Button, Card, Chip, markReadyWhen, Message, SectionHeading, Uncertain } from 'ui';
import { Fetched } from '../fetched';
import { Sending } from '../sending';
import { CaseTeam, Member } from './case-team';
import { problemKey, STAGES } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';
import { PlanFields } from './plan-fields';
import { GoalForm, toForm, toSave, withoutGoal } from './plan-form';

/** Goals, open steps, the way home and the case team. */
@Component({
  selector: 'hh-change-plan',
  imports: [
    Button,
    Card,
    CaseHeading,
    CaseTeam,
    Chip,
    Message,
    NotLoaded,
    PlanFields,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (plan(); as plan) {
        <hh-case-heading
          [back]="{ to: '/cases/' + ref, label: plan.guest }"
          [heading]="t('cases.changePlan')"
          [text]="t('cases.changePlanHint', { name: plan.guest })"
        />
        <div class="columns">
          <div class="wide">
            <hh-plan-fields
              [(goals)]="goals"
              [missing]="missing()"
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
              <a hhButton="secondary" [routerLink]="['/cases', ref]">{{ t('cases.cancel') }}</a>
            </div>
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('cases.wayHome') }}</h2>
              <div
                class="group"
                role="group"
                [attr.aria-label]="t('cases.howFar', { name: plan.guest })"
              >
                <span>{{ t('cases.howFar', { name: plan.guest }) }}</span>
                <div class="chips">
                  @for (item of stages; track item) {
                    <button
                      type="button"
                      hhChip
                      [pressed]="stage() === item"
                      (click)="sending.busy() || stage.set(item)"
                    >
                      {{ t('cases.stage.' + item) }}
                    </button>
                  }
                </div>
              </div>
            </section>
            <hh-case-team
              [team]="plan.team"
              [colleagues]="plan.colleagues"
              [busy]="teamSending.busy()"
              (added)="join($event)"
              (removed)="leave($event)"
            />
            @if (teamSending.unanswered()) {
              <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                t('cases.notSavedHint')
              }}</hh-uncertain>
            }
            @if (teamSending.problem(); as code) {
              <hh-message kind="problem" icon="warning">{{ t(problemKey(code)) }}</hh-message>
            }
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          [heading]="t('cases.changePlan')"
          [failed]="page.failed() || readOnly()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChangePlanPage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly page = new Fetched<CasePlan>((context) =>
    this.api.invoke(casePlan, { case_ref: this.ref }, context),
  );
  protected readonly ref: string = casePage(() => this.page.data()?.site.timezone).param('id');
  protected readonly sending = new Sending();
  protected readonly teamSending = new Sending();
  protected readonly stages = STAGES;
  protected readonly goals = signal<readonly GoalForm[]>([]);
  protected readonly stage = signal<CaseStage>('plan_made');
  protected readonly missing = signal<CaseArea | null>(null);
  protected readonly readOnly = computed(() => !!this.page.data()?.reading_until);
  protected readonly plan = computed(() => (this.readOnly() ? null : this.page.data()));
  protected readonly problemKey = problemKey;
  /** The version that this form began with. A colleague may save a newer one meanwhile. */
  private version = 0;

  constructor() {
    this.page.open();
    const filled = effect(() => {
      const plan = this.plan();
      if (!plan) return;
      untracked(() => {
        this.version = plan.version;
        this.goals.set(toForm(plan));
        this.stage.set(plan.stage);
      });
      filled.destroy();
    });
    markReadyWhen(() => this.goals().length > 0 || this.page.failed() || this.readOnly());
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    this.missing.set(withoutGoal(this.goals()));
    if (this.missing()) {
      this.element.querySelector<HTMLElement>(`#goal-${this.missing() ?? ''}`)?.focus();
      return;
    }
    const body = { version: this.version, stage: this.stage(), goals: toSave(this.goals()) };
    const key = crypto.randomUUID();
    const saved = await this.sending.run(() =>
      this.api.invoke(changePlan, { case_ref: this.ref, 'Idempotency-Key': key, body }),
    );
    if (saved) void this.router.navigate(['/cases', this.ref]);
  }

  protected async join({ id }: Colleague): Promise<void> {
    await this.teamSending.run(() =>
      this.api.invoke(joinCase, { case_ref: this.ref, body: { staff: id } }),
    );
    void this.page.following.refresh();
  }

  /** Someone who leaves a team cannot open the case any more. */
  protected async leave({ id, me }: Member): Promise<void> {
    const left = await this.teamSending.run(() =>
      this.api.invoke(leaveCase, { case_ref: this.ref, staff_id: id }),
    );
    if (left && me) void this.router.navigateByUrl('/cases');
    else void this.page.following.refresh();
  }
}
