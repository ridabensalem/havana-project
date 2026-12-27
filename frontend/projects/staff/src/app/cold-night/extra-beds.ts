import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  linkedSignal,
  signal,
} from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  closeExtraBeds,
  countExtraBeds,
  ExtraBeds,
  extraBeds,
  Sending,
  showExtraBeds,
} from 'api';
import {
  Button,
  Card,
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
import { Session } from '../session';

const PROBLEMS = ['beds_taken', 'no_plan'];

@Component({
  selector: 'hh-extra-beds',
  imports: [
    Button,
    Card,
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
          <h1 hhPageHeading>{{ t('extraBeds.heading') }}</h1>
          <p class="muted">
            {{ t('kitchen.where', { site: data.site, day: formats().day(data.now) }) }}
          </p>
        </header>
        @if (!data.place) {
          <hh-nothing [heading]="t('extraBeds.noSpace')" [text]="t('extraBeds.noSpaceHint')" />
        } @else {
          <div class="columns">
            <div class="wide">
              <section hhCard>
                <h2 hhSectionHeading tabindex="-1" id="place">{{ data.place }}</h2>
                <p class="small" role="status">{{ words() }}</p>
                @if (data.plan_is_open) {
                  <label hhField
                    >{{ t('extraBeds.howMany')
                    }}<input
                      hhInput
                      id="ready"
                      type="text"
                      inputmode="numeric"
                      autocomplete="off"
                      maxlength="2"
                      [readonly]="sending.busy()"
                      [attr.aria-invalid]="wrong() || null"
                      [value]="ready()"
                      (typed)="ready.set($event); wrong.set(false)"
                    />
                    @if (wrong()) {
                      <span class="wrong">{{ t('extraBeds.wrong', { count: data.at_most }) }}</span>
                    }
                  </label>
                } @else {
                  <hh-message kind="note" icon="snow">{{
                    t('extraBeds.problem.no_plan')
                  }}</hh-message>
                }
                @if (sending.unanswered()) {
                  <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                    t('cases.notSavedHint')
                  }}</hh-uncertain>
                }
                @if (problem(); as code) {
                  <hh-message kind="problem" icon="warning">{{
                    t('extraBeds.problem.' + code)
                  }}</hh-message>
                }
                <div class="actions">
                  @if (data.plan_is_open) {
                    <button
                      type="button"
                      hhButton="primary"
                      [attr.aria-disabled]="sending.busy() || null"
                      (click)="save(data)"
                    >
                      {{ t('extraBeds.save') }}
                    </button>
                    @if (data.ready && !data.on_board) {
                      <button
                        type="button"
                        hhButton="secondary"
                        [attr.aria-disabled]="sending.busy() || null"
                        (click)="show()"
                      >
                        {{ t('extraBeds.show') }}
                      </button>
                    }
                  }
                  @if (data.ready) {
                    <button
                      type="button"
                      hhButton="secondary"
                      [attr.aria-disabled]="sending.busy() || null"
                      (click)="close()"
                    >
                      {{ t('extraBeds.close') }}
                    </button>
                  }
                </div>
              </section>
            </div>
            <aside>
              <section hhCard>
                <h2 hhSectionHeading>{{ t('extraBeds.before') }}</h2>
                <p class="small">{{ t('extraBeds.countWarm') }}</p>
                <p class="small">{{ t('extraBeds.until') }}</p>
              </section>
            </aside>
          </div>
        }
      } @else {
        <hh-kitchen-not-loaded
          failedKey="tonight.failed"
          [back]="false"
          [heading]="t('extraBeds.heading')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './forms.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExtraBedsPage {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  private readonly slug =
    inject(ActivatedRoute).snapshot.queryParamMap.get('shelter') ??
    inject(Session).firstSite(['shelter_manager']);
  protected readonly page = new Fetched<ExtraBeds>((context) =>
    this.api.invoke(extraBeds, { slug: this.slug }, context),
  );
  private readonly own = casePage(() => this.page.data()?.timezone);
  protected readonly formats = this.own.formats;
  protected readonly sending = new Sending();
  protected readonly wrong = signal(false);
  /** What someone typed stays when the page looks again by itself. */
  protected readonly ready = linkedSignal<ExtraBeds | null, string>({
    source: this.page.data,
    computation: (data, before) => {
      if (before?.source && data?.ready === before.source.ready) return before.value;
      return data?.ready ? String(data.ready) : '';
    },
  });
  protected readonly words = computed(() => {
    const data = this.page.data();
    if (!data) return '';
    const t = this.own.t;
    if (!data.ready) return t('extraBeds.none', { count: data.at_most });
    return [
      t('extraBeds.open', { count: data.ready }),
      t('extraBeds.taken', { count: data.taken }),
      t(data.on_board ? 'extraBeds.onBoard' : 'extraBeds.notOnBoard'),
    ].join(' ');
  });
  protected readonly problem = computed(() => {
    const code = this.sending.problem();
    return code && (PROBLEMS.includes(code) ? code : 'other');
  });

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected save(data: ExtraBeds): void {
    const text = this.ready().trim();
    const ready = Number(text);
    if (!/^\d+$/.test(text) || ready < 1 || ready > data.at_most) {
      this.wrong.set(true);
      this.focus('#ready');
      return;
    }
    const params = { slug: this.slug, body: { ready } };
    void this.send(() => this.api.invoke(countExtraBeds, params));
  }

  protected show(): void {
    void this.send(() => this.api.invoke(showExtraBeds, { slug: this.slug }));
  }

  protected close(): void {
    void this.send(() => this.api.invoke(closeExtraBeds, { slug: this.slug }));
  }

  private async send(ask: () => Promise<ExtraBeds>): Promise<void> {
    const done = await this.sending.run(ask);
    if (done) {
      this.page.data.set(done.answer);
      this.focus('#place');
    } else if (this.sending.problem()) void this.page.following.refresh();
  }
}
