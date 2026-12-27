import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, closeColdPlan, ColdNight, coldNight, openColdPlan, Sending } from 'api';
import {
  Button,
  Card,
  Field,
  Icon,
  markReadyWhen,
  Message,
  PageHeading,
  SectionHeading,
  TextInput,
  Uncertain,
} from 'ui';
import { focusLater } from '../admin/find-focus';
import { casePage } from '../cases/page';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { Session } from '../session';
import { pose } from './example';
import { planText, shelterText, teamText, teamTime } from './night-words';
import { TemperatureChart } from './temperature-chart';

const NUMBERS = ['asked', 'have_bed', 'on_the_way', 'turned_away'] as const;

/** The cold night: the plan, the promise, the forecast, the beds and the teams. */
@Component({
  selector: 'hh-tonight',
  imports: [
    Button,
    Card,
    Field,
    Icon,
    KitchenNotLoaded,
    Message,
    PageHeading,
    RouterLink,
    SectionHeading,
    TemperatureChart,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './tonight.html',
  styleUrl: './tonight.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TonightPage {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  protected readonly page = new Fetched<ColdNight>((context) =>
    this.api.invoke(coldNight, undefined, context),
  );
  private readonly own = casePage(() => this.page.data()?.timezone);
  protected readonly formats = this.own.formats;
  protected readonly sending = new Sending();
  protected readonly asks = signal(false);
  protected readonly reason = signal('');
  protected readonly missing = signal(false);

  protected readonly state = computed(() => {
    const plan = this.page.data()?.plan;
    if (!plan) return 'none';
    return plan.is_open ? 'open' : 'closed';
  });
  protected readonly planWords = computed(() => {
    const night = this.page.data();
    return night ? planText(night, this.own.t, this.formats()) : '';
  });
  protected readonly numbers = computed(() => {
    const promise = this.page.data()?.promise;
    return NUMBERS.map((key) => ({ key, count: promise?.[key] ?? 0 }));
  });
  protected readonly promiseWords = computed(() => {
    const { turned_away = 0, waiting = 0 } = this.page.data()?.promise ?? {};
    const t = this.own.t;
    const first = turned_away
      ? t('tonight.promise.broken', { count: turned_away })
      : t('tonight.promise.text');
    if (!waiting) return first;
    return `${first} ${t(turned_away ? 'tonight.promise.moreWait' : 'tonight.promise.wait', { count: waiting })}`;
  });
  protected readonly remind = computed(
    () => this.page.data()?.shelters.filter((shelter) => shelter.show_extra_beds) ?? [],
  );
  protected readonly shelters = computed(() =>
    (this.page.data()?.shelters ?? []).map((shelter) => {
      const [rooms, extra] = shelterText(shelter, this.own.t);
      const canOpen = shelter.mine && !!shelter.extra;
      return { ...shelter, rooms, extra, canOpen };
    }),
  );
  protected readonly teams = computed(() =>
    (this.page.data()?.teams ?? []).map((team) => ({
      ...team,
      text: teamText(team, this.own.t, this.formats()),
      time: teamTime(team, this.own.t, this.formats()),
    })),
  );

  constructor() {
    const site = inject(Session).firstSite(['shelter_manager']);
    const draft = this.own.draft;
    if (draft) {
      void this.api.invoke(coldNight).then((night) => this.page.pose(pose(night, draft.state)));
    } else this.page.following.start(site);
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected toggle(): void {
    if (this.sending.busy()) return;
    this.asks.update((asks) => !asks);
    this.reason.set('');
    this.missing.set(false);
    this.sending.problem.set('');
    if (this.asks()) this.focus('#reason');
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    const reason = this.reason().trim();
    if (!reason) {
      this.missing.set(true);
      this.focus('#reason');
      return;
    }
    const plan = this.page.data()?.plan;
    const body = { reason };
    const done = await this.sending.run(() =>
      plan?.is_open
        ? this.api.invoke(closeColdPlan, { plan_id: plan.id, body })
        : this.api.invoke(openColdPlan, { body }),
    );
    if (done) this.asks.set(false);
    // Someone else may have changed it. The page must not show the old plan.
    await this.page.following.refresh();
    this.focus('#plan');
  }
}
