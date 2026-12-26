import { CaseArea, CasePlan, CaseStage, GoalShown, StepShown } from 'api';
import { IconName } from 'ui';
import { Translate } from '../beds/sentences';
import { Formats } from '../formats';

export const AREAS: readonly CaseArea[] = ['papers', 'health', 'income', 'family', 'housing'];
export const STAGES: readonly CaseStage[] = [
  'plan_made',
  'home_found',
  'application_accepted',
  'moved_in',
  'still_home',
];
export const AREA_ICONS: Record<CaseArea, IconName> = {
  papers: 'plan',
  health: 'person',
  income: 'pot',
  family: 'people',
  housing: 'home',
};
const PLAN_DAYS = 7;

export function dayText(t: Translate, day: number | null): string {
  if (!day) return '';
  return t(day <= PLAN_DAYS ? 'cases.dayOf7' : 'cases.day', { day });
}

/** "Bed 2-02, Harbour Street" */
export function placeText(t: Translate, bed: string | null, site: string): string {
  return bed ? t('cases.place', { bed, site }) : site;
}

/** "Bed 2-02, Harbour Street. Arrived 21 December. Speaks Spanish." */
export function aboutText(t: Translate, formats: Formats, plan: CasePlan): string {
  const { stay, site, speaks } = plan;
  const parts = [placeText(t, stay && !stay.until ? stay.bed : null, site.name)];
  if (stay) parts.push(t('cases.arrived', { day: formats.dayOfMonth(stay.since) }));
  if (stay?.until) parts.push(t('cases.left', { day: formats.dayOfMonth(stay.until) }));
  if (speaks) parts.push(t('cases.speaks', { languages: speaks }));
  return parts.join('. ') + '.';
}

/** Only steps that say so are visits. Another step about housing is not one. */
function visits(t: Translate, goal: GoalShown | undefined): number {
  const word = t('cases.visitWord').toLowerCase();
  const isVisit = (step: StepShown) =>
    !step.done_on && step.due && step.text.toLowerCase().startsWith(word);
  return goal?.steps.filter(isVisit).length ?? 0;
}

function counted(t: Translate, key: string, n: number): string {
  return t(`${key}${n < 3 ? String(n) : 'Many'}`, { n });
}

export function summary(t: Translate, goal: GoalShown, name: string): string {
  const all = goal.steps.length;
  const done = goal.steps.filter((step) => step.done_on).length;
  if (!all) return t('cases.noSteps');
  const planned = goal.area === 'housing' ? visits(t, goal) : 0;
  if (planned) return counted(t, 'cases.visits', planned);
  if (done) return t('cases.done', { done, all });
  const noDates = goal.steps.every((step) => !step.due);
  return goal.area === 'family' && noDates ? t('cases.choice', { name }) : t('cases.notStarted');
}

export function stageDone(plan: CasePlan, stage: CaseStage): boolean {
  return STAGES.indexOf(stage) <= STAGES.indexOf(plan.stage);
}

export function stageNote(t: Translate, plan: CasePlan, stage: CaseStage): string {
  if (stage === 'plan_made') return dayText(t, plan.day) || t('cases.stageDone');
  if (stageDone(plan, stage)) return t('cases.stageDone');
  if (stage === 'home_found') {
    const housing = plan.goals.find((goal) => goal.area === 'housing');
    return counted(t, 'cases.flats', visits(t, housing));
  }
  return t(`cases.stageNote.${stage}`);
}

export function stepDate(t: Translate, formats: Formats, step: StepShown): string {
  if (step.done_on) return t('cases.doneOn', { day: formats.shorterDate(step.done_on) });
  return step.due ? formats.shortDate(step.due) : t('cases.noDate');
}

/** "Today 17:12" */
export function openedAt(t: Translate, formats: Formats, at: string, now: string): string {
  const time = formats.time(at);
  if (formats.isoDay(at) === formats.isoDay(now)) return t('cases.today', { time });
  return `${formats.shorterDate(formats.isoDay(at))} ${time}`;
}

const PROBLEMS = ['changed_meanwhile', 'last_in_team', 'has_plan', 'not_your_note'];

export function problemKey(code: string): string {
  return 'cases.problem.' + (PROBLEMS.includes(code) ? code : 'refused');
}
