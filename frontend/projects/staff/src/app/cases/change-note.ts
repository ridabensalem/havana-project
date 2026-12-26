import {
  ChangeDetectionStrategy,
  Component,
  effect,
  ElementRef,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, changeNote, note, NoteVersions, Sending } from 'api';
import {
  Button,
  Card,
  Field,
  markReadyWhen,
  Message,
  SectionHeading,
  TextArea,
  Uncertain,
} from 'ui';
import { Fetched } from '../fetched';
import { problemKey } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';

/** Saves a new version of a note. The older ones stay beside it. */
@Component({
  selector: 'hh-change-note',
  imports: [
    Button,
    Card,
    CaseHeading,
    Field,
    Message,
    NotLoaded,
    SectionHeading,
    TextArea,
    TranslocoDirective,
    Uncertain,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as note) {
        <hh-case-heading
          [back]="{ to: '/cases/' + ref, label: note.case.guest }"
          [heading]="t('cases.changeNote')"
          [text]="t('cases.byOn', { name: note.by, day: formats().dayOfMonth(note.written_at) })"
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
                  [readonly]="sending.busy() || !note.mine"
                  [attr.aria-invalid]="missing() || null"
                  [value]="text()"
                  (typed)="text.set($event)"
                ></textarea>
                @if (missing()) {
                  <span class="wrong">{{ t('cases.noteMissing') }}</span>
                }
              </label>
              @if (sending.unanswered()) {
                <hh-uncertain [heading]="t('cases.notSavedYet')">{{
                  t('cases.notSavedHint')
                }}</hh-uncertain>
              }
              @if (sending.problem(); as code) {
                <hh-message kind="problem" icon="warning">{{ t(problemKey(code)) }}</hh-message>
              }
              @if (!note.mine) {
                <p class="small">{{ t('cases.problem.not_your_note') }}</p>
              }
              <div class="actions">
                @if (note.mine) {
                  <button
                    type="button"
                    hhButton="primary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="save()"
                  >
                    {{ t('cases.saveChange') }}
                  </button>
                }
                <button
                  type="button"
                  hhButton="secondary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="cancel()"
                >
                  {{ t('cases.cancel') }}
                </button>
              </div>
            </section>
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('cases.older') }}</h2>
              <p class="small">{{ t(note.older.length ? 'cases.olderHint' : 'cases.noOlder') }}</p>
              @for (version of note.older; track version.number) {
                <div class="note">
                  <strong
                    ><bdi>{{ note.by }}</bdi
                    >{{ t('comma') }}{{ formats().dayOfMonth(version.saved_at) }}{{ t('comma')
                    }}{{ formats().time(version.saved_at) }}</strong
                  >
                  <p>
                    <bdi>{{ version.text }}</bdi>
                  </p>
                </div>
              }
            </section>
          </aside>
        </div>
      } @else {
        <hh-not-loaded
          what="page"
          [heading]="t('cases.changeNote')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChangeNotePage {
  private readonly api = inject(Api);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly router = inject(Router);
  protected readonly page = new Fetched<NoteVersions>((context) =>
    this.api.invoke(note, { note_id: this.id }, context),
  );
  private readonly tools = casePage(() => this.page.data()?.case.site.timezone);
  protected readonly ref: string = this.tools.param('id');
  private readonly id: string = this.tools.param('note');
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly text = signal('');
  protected readonly missing = signal(false);
  protected readonly problemKey = problemKey;
  /** The version that this form began with. */
  private version = 0;

  constructor() {
    const { draft } = this.tools;
    if (draft) void import('./example').then((m) => m.changedNote(this.api, this.page, this.id));
    else this.page.open();
    const filled = effect(() => {
      const data = this.page.data();
      if (!data) return;
      untracked(() => {
        this.version = data.version;
        this.text.set(data.text);
      });
      filled.destroy();
    });
    markReadyWhen(() => !!this.text() || this.page.failed());
  }

  protected cancel(): void {
    if (!this.sending.busy()) void this.router.navigate(['/cases', this.ref]);
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    const text = this.text().trim();
    this.missing.set(!text);
    if (!text) {
      this.element.querySelector<HTMLElement>('[data-field]')?.focus();
      return;
    }
    const key = crypto.randomUUID();
    const body = { text, version: this.version };
    const params = { note_id: this.id, 'Idempotency-Key': key, body };
    const saved = await this.sending.run(() => this.api.invoke(changeNote, params));
    if (saved) void this.router.navigate(['/cases', this.ref]);
  }
}
