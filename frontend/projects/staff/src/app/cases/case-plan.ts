import { ChangeDetectionStrategy, Component, effect, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, casePlan, CasePlan, closeAccess, StepShown, tickStep } from 'api';
import { Button, Card, Checkbox, Icon, markReadyWhen, Message, SectionHeading } from 'ui';
import { Fetched } from '../fetched';
import { Sending } from '../sending';
import {
  aboutText,
  AREA_ICONS,
  openedAt,
  problemKey,
  stageDone,
  stageNote,
  STAGES,
  stepDate,
  summary,
} from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';

/** The plan of one guest. For the case team, or for one hour with a written reason. */
@Component({
  selector: 'hh-case-plan',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Icon,
    Message,
    NotLoaded,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  templateUrl: './case-plan.html',
  styleUrls: ['./cases.css', './case-plan.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CasePlanPage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  protected readonly page = new Fetched<CasePlan>(
    (context) => this.api.invoke(casePlan, { case_ref: this.ref }, context),
    (before) => {
      if (before?.reading_until) this.hourIsOver();
    },
  );
  private readonly tools = casePage(() => this.page.data()?.site.timezone);
  protected readonly ref: string = this.tools.param('id');
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  /** Ticked here and not saved yet. */
  protected readonly ticking = signal<{ id: string; done: boolean } | null>(null);

  /** Only for the design check. */
  private posed = false;
  protected readonly unanswered = () => this.posed || this.sending.unanswered();

  protected readonly stages = STAGES;
  protected readonly icons = AREA_ICONS;
  protected readonly aboutText = aboutText;
  protected readonly stageDone = stageDone;
  protected readonly stageNote = stageNote;
  protected readonly summary = summary;
  protected readonly stepDate = stepDate;
  protected readonly openedAt = openedAt;
  protected readonly problemKey = problemKey;

  constructor() {
    const { draft } = this.tools;
    if (draft)
      void import('./example').then((m) =>
        m.casePlan(this.api, this.page, draft.state, (step) => {
          this.ticking.set({ id: step, done: true });
          this.posed = true;
        }),
      );
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
    // The hour also ends on a computer without a connection.
    effect((onCleanup) => {
      const data = this.page.data();
      if (!data?.reading_until || draft) return;
      const left = Date.parse(data.reading_until) - Date.parse(data.now);
      const timer = setTimeout(() => {
        this.hourIsOver();
      }, left);
      onCleanup(() => {
        clearTimeout(timer);
      });
    });
  }

  protected names(plan: CasePlan): string[] {
    return plan.team.map((person) => person.short);
  }

  protected isDone(step: StepShown): boolean {
    const now = this.ticking();
    return now?.id === step.id ? now.done : !!step.done_on;
  }

  protected async tick(step: StepShown, event: Event): Promise<void> {
    const box = event.target as HTMLInputElement;
    const done = box.checked;
    if (this.sending.busy()) {
      box.checked = !done;
      return;
    }
    this.ticking.set({ id: step.id, done });
    const saved = await this.sending.run(() =>
      this.api.invoke(tickStep, { task_id: step.id, body: { done } }),
    );
    if (saved) this.replace(saved.answer);
    else box.checked = !!step.done_on;
    this.ticking.set(null);
    void this.page.following.refresh();
  }

  protected async close(): Promise<void> {
    const closed = await this.sending.run(() =>
      this.api.invoke(closeAccess, { case_ref: this.ref }),
    );
    if (closed) void this.router.navigateByUrl('/cases');
  }

  private replace(saved: StepShown): void {
    this.page.data.update(
      (before): CasePlan | null =>
        before && {
          ...before,
          goals: before.goals.map((goal) => ({
            ...goal,
            steps: goal.steps.map((step) => (step.id === saved.id ? saved : step)),
          })),
        },
    );
  }

  private hourIsOver(): void {
    this.page.data.set(null);
    void this.router.navigate(['/cases/open'], { state: { hourIsOver: true } });
  }
}
