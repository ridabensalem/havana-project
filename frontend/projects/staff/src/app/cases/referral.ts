import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { answerReferral, Api, Referral, referral, ReferralAnswer, Sending } from 'api';
import { Button, Card, Chip, markReadyWhen, Message, SectionHeading, Uncertain } from 'ui';
import { Fetched } from '../fetched';
import { problemKey } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';

/** One saved referral: print it, and write down the answer. */
@Component({
  selector: 'hh-referral',
  imports: [
    Button,
    Card,
    CaseHeading,
    Chip,
    Message,
    NotLoaded,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          class="screen"
          [back]="{ to: '/cases/' + ref, label: data.case.guest }"
          [heading]="t('cases.referralTo', { to: data.to })"
          [text]="
            t('cases.savedBy', {
              name: firstName(data.by),
              day: formats().dayOfMonth(data.made_at),
            })
          "
        />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <h2 hhSectionHeading class="screen">{{ t('cases.whatTheyGet') }}</h2>
              <p class="paper">
                <strong>{{ t('cases.about', { name: data.case.guest }) }}</strong>
              </p>
              <p class="words">
                <bdi>{{ data.text }}</bdi>
              </p>
              <p class="small">
                {{ t('cases.from', { name: data.by, site: data.case.site.name }) }}
              </p>
              <p class="paper">{{ t('cases.phone', { phone: data.phone }) }}</p>
              <div class="actions screen">
                <button type="button" hhButton="primary" (click)="print()">
                  {{ t('cases.print') }}
                </button>
                <a hhButton="secondary" [routerLink]="['/cases', ref]">{{
                  t('cases.backToPlan')
                }}</a>
              </div>
            </section>
          </div>
          <aside class="screen">
            <section hhCard>
              <div class="group" role="group" [attr.aria-label]="t('cases.whatAnswer')">
                <span>{{ t('cases.whatAnswer') }}</span>
                <div class="chips">
                  @for (answer of answers; track answer) {
                    <button
                      type="button"
                      hhChip
                      [pressed]="data.answer === answer"
                      (click)="save(answer)"
                    >
                      {{ t('cases.answer.' + answer) }}
                    </button>
                  }
                </div>
              </div>
              @if (data.answer === 'none' && data.remind_on) {
                <p class="small">
                  {{ t('cases.weRemind', { day: formats().shortDate(data.remind_on) }) }}
                </p>
              }
              @if (sending.unanswered()) {
                <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                  t('cases.notSavedHint')
                }}</hh-uncertain>
              }
              @if (sending.problem(); as code) {
                <hh-message kind="problem" icon="warning">{{ t(problemKey(code)) }}</hh-message>
              }
            </section>
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          what="page"
          [heading]="t('cases.referral')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  styles: `
    .words {
      white-space: pre-line;
      overflow-wrap: anywhere;
    }
    .paper {
      display: none;
    }
    /* The partner gets the name, the words, who wrote them and the phone number. */
    @media print {
      .screen {
        display: none !important;
      }
      .paper {
        display: block;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReferralPage {
  private readonly api = inject(Api);
  protected readonly page = new Fetched<Referral>((context) =>
    this.api.invoke(referral, { referral_id: this.id }, context),
  );
  private readonly tools = casePage(() => this.page.data()?.case.site.timezone);
  protected readonly ref: string = this.tools.param('id');
  private readonly id: string = this.tools.param('referral');
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly answers: readonly ReferralAnswer[] = ['none', 'yes', 'no'];
  protected readonly problemKey = problemKey;

  constructor() {
    const { draft } = this.tools;
    if (draft) void import('./example').then((m) => m.savedReferral(this.api, this.page, this.ref));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected firstName(name: string): string {
    return name.split(' ')[0] ?? name;
  }

  protected print(): void {
    globalThis.print();
  }

  /** The chip changes after the server has it, not before. */
  protected async save(answer: ReferralAnswer): Promise<void> {
    const params = { referral_id: this.id, body: { answer } };
    const saved = await this.sending.run(() => this.api.invoke(answerReferral, params));
    if (saved) this.page.data.update((before) => before && { ...before, answer });
  }
}
