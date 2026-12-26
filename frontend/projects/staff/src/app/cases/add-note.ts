import { ChangeDetectionStrategy, Component, ElementRef, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { addNote, Api, CasePlan, casePlan, Sending } from 'api';
import {
  Button,
  Card,
  Field,
  Icon,
  markReadyWhen,
  Message,
  SectionHeading,
  TextArea,
  Uncertain,
} from 'ui';
import { Fetched } from '../fetched';
import { placeText, problemKey } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';

/** Writes a private note. Without an answer the text stays here and is sent again. */
@Component({
  selector: 'hh-add-note',
  imports: [
    Button,
    Card,
    CaseHeading,
    Field,
    Icon,
    Message,
    NotLoaded,
    RouterLink,
    SectionHeading,
    TextArea,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as plan) {
        @if (unanswered()) {
          <hh-message kind="connection" icon="offline">{{ t('cases.noteOffline') }}</hh-message>
        }
        <hh-case-heading
          [back]="{ to: '/cases/' + ref, label: plan.guest }"
          [heading]="t('cases.addNote')"
          [text]="placeText(t, plan.stay?.until ? null : (plan.stay?.bed ?? null), plan.site.name)"
        />
        <div class="columns">
          <div class="wide">
            <section hhCard>
              <label hhField
                >{{ t('cases.note')
                }}<textarea
                  data-field="text"
                  hhTextArea
                  rows="6"
                  maxlength="5000"
                  [readonly]="busy()"
                  [attr.aria-invalid]="missing() || null"
                  [value]="text()"
                  (typed)="text.set($event)"
                ></textarea>
                @if (missing()) {
                  <span class="wrong">{{ t('cases.noteMissing') }}</span>
                }
              </label>
              <p class="small">{{ t('cases.noteHint', { name: plan.guest }) }}</p>
              @if (unanswered()) {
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
                  [attr.aria-disabled]="busy() || null"
                  (click)="save()"
                >
                  {{ t('cases.saveNote') }}
                </button>
                <button
                  type="button"
                  hhButton="secondary"
                  [attr.aria-disabled]="busy() || null"
                  (click)="cancel()"
                >
                  {{ t('cases.cancel') }}
                </button>
              </div>
            </section>
          </div>
          <aside>
            <section hhCard>
              <div class="with-icon">
                <svg hhIcon="lock"></svg>
                <h2 hhSectionHeading>{{ t('cases.privateNotes') }}</h2>
              </div>
              <p class="small">
                {{ t('cases.onlyTeamReadsThis', { names: formats().list(names(plan)) }) }}
              </p>
              @for (note of plan.notes; track note.id) {
                <div class="note">
                  <strong
                    ><bdi>{{ note.by }}</bdi
                    >{{ t('comma') }}{{ formats().dayOfMonth(note.written_at) }}</strong
                  >
                  <p>
                    <bdi>{{ note.text }}</bdi>
                  </p>
                  @if (note.mine) {
                    <div class="actions">
                      <a
                        class="link"
                        [routerLink]="['/cases', ref, 'notes', note.id]"
                        [attr.aria-label]="
                          t('cases.changeNoteOf', { day: formats().dayOfMonth(note.written_at) })
                        "
                        >{{ t('cases.change') }}</a
                      >
                    </div>
                  }
                </div>
              }
            </section>
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          [heading]="t('cases.addNote')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AddNote {
  private readonly api = inject(Api);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly router = inject(Router);
  protected readonly page = new Fetched<CasePlan>((context) =>
    this.api.invoke(casePlan, { case_ref: this.ref }, context),
  );
  private readonly tools = casePage(() => this.page.data()?.site.timezone);
  protected readonly ref: string = this.tools.param('id');
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly text = signal('');
  protected readonly missing = signal(false);
  /** Only for the design check. */
  private readonly posed = signal(false);
  protected readonly unanswered = () => this.posed() || this.sending.unanswered();
  protected readonly busy = () => this.posed() || this.sending.busy();
  protected readonly placeText = placeText;
  protected readonly problemKey = problemKey;

  constructor() {
    this.page.open();
    if (this.tools.draft?.state === 'not-saved') {
      void import('./example').then((m) => {
        this.text.set(m.NOTE_ON_ITS_WAY);
        this.posed.set(true);
      });
    }
    const posing = !!this.tools.draft;
    markReadyWhen(() => (!!this.page.data() && posing === this.posed()) || this.page.failed());
  }

  protected names(plan: CasePlan): string[] {
    return plan.team.map((person) => person.short);
  }

  protected cancel(): void {
    if (!this.busy()) void this.router.navigate(['/cases', this.ref]);
  }

  protected async save(): Promise<void> {
    if (this.busy()) return;
    const text = this.text().trim();
    this.missing.set(!text);
    if (!text) {
      this.element.querySelector<HTMLElement>('[data-field]')?.focus();
      return;
    }
    const key = crypto.randomUUID();
    const params = { case_ref: this.ref, 'Idempotency-Key': key, body: { text } };
    const saved = await this.sending.run(() => this.api.invoke(addNote, params));
    if (saved) void this.router.navigate(['/cases', this.ref]);
  }
}
