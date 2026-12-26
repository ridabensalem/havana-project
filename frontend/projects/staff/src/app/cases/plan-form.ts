import { CaseArea, CasePlan, ChangePlan } from 'api';
import { AREAS } from './case-words';

export interface StepForm {
  /** Tells the rows apart, also before a step is saved. */
  key: string;
  id?: string;
  text: string;
  due: string;
}

export interface GoalForm {
  area: CaseArea;
  text: string;
  steps: readonly StepForm[];
}

export function emptyGoals(): GoalForm[] {
  return AREAS.map((area) => ({ area, text: '', steps: [] }));
}

export function newStep(): StepForm {
  return { key: crypto.randomUUID(), text: '', due: '' };
}

/** Steps that are done stay in the plan, so the form does not show them. */
export function toForm(plan: CasePlan): GoalForm[] {
  return emptyGoals().map((empty) => {
    const goal = plan.goals.find((item) => item.area === empty.area);
    if (!goal) return empty;
    const open = goal.steps.filter((step) => !step.done_on);
    const steps = open.map(({ id, text, due }) => ({ key: id, id, text, due: due ?? '' }));
    return { ...empty, text: goal.text, steps };
  });
}

/** Steps are part of a goal, so an area with steps needs one. */
export function withoutGoal(goals: readonly GoalForm[]): CaseArea | null {
  const missing = goals.find((goal) => !goal.text.trim() && goal.steps.some(isWritten));
  return missing?.area ?? null;
}

const isWritten = (step: StepForm) => !!step.text.trim();

export function toSave(goals: readonly GoalForm[]): ChangePlan['goals'] {
  return goals
    .filter((goal) => goal.text.trim())
    .map((goal) => ({
      area: goal.area,
      text: goal.text.trim(),
      steps: goal.steps.filter(isWritten).map(({ id, text, due }) => ({
        ...(id && { id }),
        text: text.trim(),
        due: due || null,
      })),
    }));
}
