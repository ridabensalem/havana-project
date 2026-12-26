import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  Injector,
  input,
  model,
} from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { CaseArea } from 'api';
import { Button, Card, Field, SectionHeading, TextInput } from 'ui';
import { GoalForm, newStep, StepForm } from './plan-form';

/** One goal for each of the five areas, and the steps that are still open. */
@Component({
  selector: 'hh-plan-fields',
  imports: [Button, Card, Field, SectionHeading, TextInput, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @for (goal of goals(); track goal.area) {
        <section hhCard>
          <h2 hhSectionHeading>{{ t('cases.area.' + goal.area) }}</h2>
          <label hhField
            >{{ t('cases.goal')
            }}<input
              hhInput
              type="text"
              autocomplete="off"
              maxlength="200"
              [id]="'goal-' + goal.area"
              [attr.aria-label]="t('cases.goalFor', { area: t('cases.area.' + goal.area) })"
              [attr.aria-invalid]="missing() === goal.area || null"
              [value]="goal.text"
              (typed)="changeGoal(goal.area, $event)"
            />
            @if (missing() === goal.area) {
              <span class="wrong">{{ t('cases.goalMissing') }}</span>
            }
          </label>
          @if (withSteps()) {
            @for (step of goal.steps; track step.key) {
              <div class="step">
                <label hhField class="what"
                  >{{ t('cases.step')
                  }}<input
                    hhInput
                    type="text"
                    autocomplete="off"
                    maxlength="200"
                    [id]="'step-' + step.key"
                    [value]="step.text"
                    (typed)="changeStep(goal.area, step, { text: $event })"
                /></label>
                <label hhField class="when"
                  >{{ t('cases.date')
                  }}<input
                    hhInput
                    type="date"
                    [value]="step.due"
                    (typed)="changeStep(goal.area, step, { due: $event })"
                /></label>
                <button
                  type="button"
                  hhButton="secondary"
                  [attr.aria-label]="
                    step.text ? t('cases.removeWhat', { what: step.text }) : t('cases.removeStep')
                  "
                  (click)="remove(goal.area, step)"
                >
                  {{ t('cases.remove') }}
                </button>
              </div>
            }
            <div class="actions">
              <button
                type="button"
                hhButton="secondary"
                [id]="'add-' + goal.area"
                [attr.aria-label]="t('cases.addStepFor', { area: t('cases.area.' + goal.area) })"
                (click)="add(goal.area)"
              >
                {{ t('cases.addStep') }}
              </button>
            </div>
          }
        </section>
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  styles: `
    .step {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      gap: 12px;
    }
    .what {
      flex: 3 1 220px;
    }
    .when {
      flex: 1 1 150px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanFields {
  readonly goals = model.required<readonly GoalForm[]>();
  readonly withSteps = input(true);
  /** An area with steps but without a goal. */
  readonly missing = input<CaseArea | null>(null);
  private readonly injector = inject(Injector);
  private readonly page = inject<ElementRef<HTMLElement>>(ElementRef);

  protected changeGoal(area: CaseArea, text: string): void {
    this.change(area, (goal) => ({ ...goal, text }));
  }

  protected changeStep(area: CaseArea, step: StepForm, more: Partial<StepForm>): void {
    this.change(area, (goal) => ({
      ...goal,
      steps: goal.steps.map((item) => (item.key === step.key ? { ...item, ...more } : item)),
    }));
  }

  protected add(area: CaseArea): void {
    const step = newStep();
    this.change(area, (goal) => ({ ...goal, steps: [...goal.steps, step] }));
    this.focus('step-' + step.key);
  }

  protected remove(area: CaseArea, step: StepForm): void {
    this.change(area, (goal) => ({
      ...goal,
      steps: goal.steps.filter((item) => item.key !== step.key),
    }));
    this.focus('add-' + area);
  }

  private change(area: CaseArea, how: (goal: GoalForm) => GoalForm): void {
    this.goals.update((all) => all.map((goal) => (goal.area === area ? how(goal) : goal)));
  }

  private focus(id: string): void {
    afterNextRender(
      () => this.page.nativeElement.querySelector<HTMLElement>('#' + CSS.escape(id))?.focus(),
      { injector: this.injector },
    );
  }
}
