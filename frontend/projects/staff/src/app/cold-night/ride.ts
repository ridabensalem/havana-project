import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  linkedSignal,
  signal,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, coldNight, planRide, Rider, Sending, teamRide, TeamRidePlan } from 'api';
import {
  Button,
  Card,
  Choice,
  Field,
  markReadyWhen,
  Message,
  PageHeading,
  SectionHeading,
  TextInput,
  Uncertain,
} from 'ui';
import { focusLater } from '../admin/find-focus';
import { casePage } from '../cases/page';
import { Nothing } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { poseRide } from './example';

/** "19:10" from what someone typed, like 1910, 19.10 or 7:05. Empty if it is no time. */
export function timeOf(text: string): string {
  const found = /^([01]?\d|2[0-3])[:.]?([0-5]\d)$/.exec(text.trim());
  return found ? `${(found[1] ?? '').padStart(2, '0')}:${found[2] ?? ''}` : '';
}

/** People who have a bed held at this shelter do not need a free one there. */
export function bedsNeeded(people: readonly Rider[], site: string): number {
  return people.filter((person) => !person.bed_held || person.held_at !== site).length;
}

const PROBLEMS = ['changed_meanwhile', 'not_enough_beds', 'too_late'];

@Component({
  selector: 'hh-ride',
  imports: [
    Button,
    Card,
    Choice,
    Field,
    KitchenNotLoaded,
    Message,
    Nothing,
    PageHeading,
    RouterLink,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <a class="back" routerLink="/tonight">{{ t('tonight.back') }}</a>
        <header>
          <h1 hhPageHeading>{{ t('ride.heading') }}</h1>
          <p class="muted">
            {{ t('kitchen.where', { site: data.team.name, day: formats().day(data.now) }) }}
          </p>
        </header>
        @if (data.people.length) {
          <div class="columns">
            <div class="wide">
              <section hhCard>
                <h2 hhSectionHeading id="who">{{ t('ride.who') }}</h2>
                <div class="choices" role="group" aria-labelledby="who">
                  @for (person of data.people; track person.id) {
                    <button
                      type="button"
                      hhChoice="compact"
                      [pressed]="chosen().has(person.id)"
                      (click)="toggle(person.id)"
                    >
                      <strong>{{ person.name }}</strong><br /><span>{{ about(person) }}</span>
                    </button>
                  }
                </div>
                @if (wrong() === 'who') {
                  <span class="wrong" role="alert">{{ t('ride.missing.who') }}</span>
                }
              </section>
              <section hhCard>
                <h2 hhSectionHeading id="where">{{ t('ride.where') }}</h2>
                <div class="choices" role="group" aria-labelledby="where">
                  @for (site of shelters(); track site.slug) {
                    <button
                      type="button"
                      hhChoice="compact"
                      [pressed]="to() === site.slug"
                      [attr.aria-disabled]="!site.fits || null"
                      (click)="choose(site)"
                    >
                      <strong>{{ site.name }}</strong><br /><span>{{
                        t(site.fits ? 'ride.free' : 'ride.tooFew', { count: site.free })
                      }}</span>
                    </button>
                  }
                </div>
                @if (wrong() === 'where') {
                  <span class="wrong" role="alert">{{ t('ride.missing.where') }}</span>
                }
                <label hhField
                  >{{ t('ride.when')
                  }}<input
                    hhInput
                    id="arrives"
                    type="text"
                    inputmode="numeric"
                    autocomplete="off"
                    maxlength="5"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="wrong() === 'when' || null"
                    [value]="arrives()"
                    (typed)="arrives.set($event); wrong.set('')"
                  />
                  @if (wrong() === 'when') {
                    <span class="wrong">{{ t('ride.missing.when') }}</span>
                  }
                </label>
                @if (sending.unanswered()) {
                  <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                    t('ride.notSavedYet')
                  }}</hh-uncertain>
                }
                @if (problem(); as code) {
                  <hh-message kind="problem" icon="warning">{{
                    t('ride.problem.' + code)
                  }}</hh-message>
                }
                <div class="actions">
                  <button
                    type="button"
                    hhButton="primary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="plan()"
                  >
                    {{ t('ride.plan') }}
                  </button>
                  <button
                    type="button"
                    hhButton="secondary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="leave()"
                  >
                    {{ t('cases.cancel') }}
                  </button>
                </div>
              </section>
            </div>
            <aside>
              <section hhCard>
                <h2 hhSectionHeading>{{ t('ride.toBed') }}</h2>
                <p class="small">{{ t('ride.enoughBeds') }}</p>
                <p class="small">{{ t('ride.holdsNothing') }}</p>
                <p class="small">{{ t('ride.protected') }}</p>
              </section>
            </aside>
          </div>
        } @else {
          <hh-nothing [heading]="t('ride.nobody')" [text]="t('ride.nobodyHint')" />
        }
      } @else {
        <hh-kitchen-not-loaded
          failedKey="tonight.failed"
          [back]="false"
          [heading]="t('ride.heading')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './forms.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RidePage {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly focus = focusLater();
  private readonly team = inject(ActivatedRoute).snapshot.queryParamMap.get('team');
  protected readonly page = new Fetched<TeamRidePlan>((context) => this.read(context));
  private readonly own = casePage(() => this.page.data()?.timezone);
  protected readonly formats = this.own.formats;
  protected readonly sending = new Sending();
  protected readonly wrong = signal<'' | 'who' | 'where' | 'when'>('');
  /** The page looks again by itself. What someone chose stays. */
  protected readonly chosen = linkedSignal<TeamRidePlan | null, ReadonlySet<string>>({
    source: this.page.data,
    computation: (data, before) => {
      if (before?.source) {
        const there = new Set(data?.people.map((person) => person.id));
        return new Set([...before.value].filter((id) => there.has(id)));
      }
      return new Set(data?.people.filter((one) => one.comes_along).map((one) => one.id));
    },
  });
  protected readonly to = linkedSignal<TeamRidePlan | null, string>({
    source: this.page.data,
    computation: (data, before) => (before?.source ? before.value : (data?.to ?? '')),
  });
  protected readonly arrives = linkedSignal<TeamRidePlan | null, string>({
    source: this.page.data,
    computation: (data, before) => {
      if (before?.source) return before.value;
      return data?.arrives_at ? this.formats().time(data.arrives_at) : '';
    },
  });
  protected readonly shelters = computed(() => {
    const data = this.page.data();
    const riders = data?.people.filter((person) => this.chosen().has(person.id)) ?? [];
    return (data?.shelters ?? []).map((site) => ({
      ...site,
      fits: site.free >= bedsNeeded(riders, site.name),
    }));
  });
  protected readonly problem = computed(() => {
    const code = this.sending.problem();
    return code && (PROBLEMS.includes(code) ? code : 'other');
  });

  constructor() {
    if (this.own.draft) void this.read().then((data) => this.page.pose(poseRide(data)));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  private async read(context?: Parameters<Api['invoke']>[2]): Promise<TeamRidePlan> {
    const team = this.team ?? (await this.api.invoke(coldNight, undefined, context)).teams[0]?.id;
    return this.api.invoke(teamRide, { team_id: team ?? '' }, context);
  }

  protected about(person: Rider): string {
    const t = this.own.t;
    const asked = t('ride.asked', {
      place: person.place,
      time: this.formats().time(person.asked_at),
    });
    const bed = person.held_at
      ? t('ride.heldAt', { site: person.held_at })
      : t(person.bed_held ? 'ride.heldElsewhere' : 'ride.notHeld');
    const other = person.ride_with && !person.comes_along;
    return other && person.ride_at
      ? `${asked}. ${bed}. ${t('ride.with', { team: person.ride_with, time: this.formats().time(person.ride_at) })}`
      : `${asked}. ${bed}`;
  }

  protected toggle(id: string): void {
    if (this.sending.busy()) return;
    this.wrong.set('');
    this.chosen.update((before) => {
      const after = new Set(before);
      if (!after.delete(id)) after.add(id);
      return after;
    });
  }

  protected choose(site: { slug: string; fits: boolean }): void {
    if (this.sending.busy() || !site.fits) return;
    this.wrong.set('');
    this.to.set(site.slug);
  }

  protected leave(): void {
    if (!this.sending.busy()) void this.router.navigate(['/tonight']);
  }

  protected async plan(): Promise<void> {
    const data = this.page.data();
    if (!data || this.sending.busy()) return;
    const arrives = timeOf(this.arrives());
    const site = this.shelters().find((one) => one.slug === this.to());
    const missing = !this.chosen().size ? 'who' : !site?.fits ? 'where' : !arrives ? 'when' : '';
    this.wrong.set(missing);
    if (missing) {
      this.focus(missing === 'when' ? '#arrives' : `[aria-labelledby=${missing}] button`);
      return;
    }
    const body = { people: [...this.chosen()], to: this.to(), arrives };
    const params = { team_id: data.team.id, body };
    const done = await this.sending.run(() => this.api.invoke(planRide, params));
    if (done) void this.router.navigate(['/tonight']);
    else if (this.sending.problem()) void this.page.following.refresh();
  }
}
