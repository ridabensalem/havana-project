import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  applicationSent,
  home,
  HomeApplication,
  HomePage,
  landlordAnswered,
  planHomeVisit,
  Sending,
  stopApplication,
} from 'api';
import {
  Button,
  Card,
  Choice,
  Field,
  markReadyWhen,
  Message,
  SectionHeading,
  TextInput,
  Uncertain,
} from 'ui';
import { focusLater } from '../admin/find-focus';
import { casePage } from '../cases/page';
import { CaseHeading, NotLoaded } from '../cases/parts';
import { Fetched } from '../fetched';
import { AboutHome } from './about-home';
import { freeText, homeProblem, howFar } from './home-words';

/** One home: who applies for it, and visits with a guest. */
@Component({
  selector: 'hh-home-page',
  imports: [
    AboutHome,
    Button,
    Card,
    CaseHeading,
    Choice,
    Field,
    Message,
    NgTemplateOutlet,
    NotLoaded,
    RouterLink,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './home.html',
  styleUrls: ['../cases/cases.css', '../cold-night/forms.css', './homes.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HomePageView {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  protected readonly tools = casePage(() => this.page.data()?.site.timezone);
  private readonly ref: string = this.tools.param('home');
  protected readonly page = new Fetched<HomePage>((context) =>
    this.api.invoke(home, { home_ref: this.ref }, context),
  );
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly homeProblem = homeProblem;
  protected readonly howFar = howFar;
  protected readonly case = signal('');
  protected readonly day = signal('');
  protected readonly wrong = signal<'' | 'guest' | 'day' | 'answer'>('');
  /** What just happened, for everyone who does not see the list change. */
  protected readonly said = signal('');
  /** The application whose answer someone writes down. */
  private readonly answeringId = signal('');
  protected readonly answering = computed(() =>
    this.page.data()?.applications.find((one) => one.id === this.answeringId()),
  );
  protected readonly yes = signal<boolean | null>(null);
  protected readonly about = computed(() => {
    const data = this.page.data();
    if (!data) return '';
    const { t } = this.tools;
    return `${t('homes.flat', { n: data.people })}. ${freeText(t, this.formats(), data, data.today)}`;
  });

  constructor() {
    const { draft } = this.tools;
    if (draft)
      void import('./example').then(async (m) => {
        const posed = await m.homePage(this.api, this.page, this.ref, draft.state);
        this.case.set(posed.case);
        this.day.set(posed.day);
        this.answeringId.set(posed.answering);
        this.yes.set(posed.answering ? true : null);
      });
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected answerFor(one: HomeApplication): void {
    if (this.sending.busy()) return;
    this.said.set('');
    this.wrong.set('');
    this.yes.set(null);
    this.answeringId.set(one.id);
    this.focus('#who');
  }

  protected leave(): void {
    if (this.sending.busy()) return;
    this.answeringId.set('');
    this.wrong.set('');
    this.focus('#applies');
  }

  protected visitText(one: HomeApplication): string {
    const sent = this.formats().shortDate(one.sent_on ?? '');
    if (!one.visited_on) return this.tools.t('homes.onlySent', { sent });
    const visited = this.formats().shortDate(one.visited_on);
    return this.tools.t('homes.visitedSent', { visited, sent });
  }

  protected async plan(data: HomePage): Promise<void> {
    if (this.sending.busy()) return;
    const [chosen, day] = [data.guests.find((one) => one.case === this.case()), this.day()];
    this.wrong.set(!chosen ? 'guest' : !day || day < data.today ? 'day' : '');
    if (this.wrong() || !chosen) {
      this.focus(chosen ? '#day' : '[aria-labelledby=plan] button');
      return;
    }
    const step = this.tools.t('homes.visitStep', { home: data.address });
    const params = {
      home_ref: data.id,
      'Idempotency-Key': crypto.randomUUID(),
      body: { case: chosen.case, day, step },
    };
    const done = await this.send(() => this.api.invoke(planHomeVisit, params));
    if (!done) return;
    this.case.set('');
    this.day.set('');
    this.tell('planned', chosen.guest);
  }

  protected async wasSent(one: HomeApplication): Promise<void> {
    const params = { application_id: one.id, 'Idempotency-Key': crypto.randomUUID() };
    if (await this.send(() => this.api.invoke(applicationSent, params))) this.focus('#applies');
  }

  protected async stop(one: HomeApplication): Promise<void> {
    const params = { application_id: one.id, 'Idempotency-Key': crypto.randomUUID() };
    if (await this.send(() => this.api.invoke(stopApplication, params)))
      this.tell('stopped', one.guest);
  }

  protected async answer(one: HomeApplication): Promise<void> {
    if (this.sending.busy()) return;
    const yes = this.yes();
    this.wrong.set(yes === null ? 'answer' : '');
    if (yes === null) {
      this.focus('[aria-labelledby=said] button');
      return;
    }
    const params = {
      application_id: one.id,
      'Idempotency-Key': crypto.randomUUID(),
      body: { yes },
    };
    if (!(await this.send(() => this.api.invoke(landlordAnswered, params)))) return;
    this.answeringId.set('');
    if (yes) this.focus('#applies');
    else this.tell('no', one.guest);
  }

  private tell(what: 'planned' | 'stopped' | 'no', name: string): void {
    this.said.set(this.tools.t('homes.done.' + what, { name }));
    this.focus('#applies');
  }

  /** Either way the page then shows what is true now. */
  private async send(ask: () => Promise<unknown>): Promise<boolean> {
    if (this.sending.busy()) return false;
    this.said.set('');
    const done = await this.sending.run(ask);
    if (done || this.sending.problem()) await this.page.following.refresh();
    return !!done;
  }
}
