import { ChangeDetectionStrategy, Component, ElementRef, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, CaseArea, makeReferral, referrals, Referrals } from 'api';
import {
  Button,
  Card,
  Checkbox,
  Chip,
  Field,
  markReadyWhen,
  Message,
  SectionHeading,
  TextArea,
  TextInput,
  Uncertain,
} from 'ui';
import { Fetched } from '../fetched';
import { Sending } from '../sending';
import { AREAS, placeText, problemKey } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';

type Wrong = 'to' | 'area' | 'text' | 'agreed';

/** Writes down what a partner may know. The system does not send it. */
@Component({
  selector: 'hh-make-referral',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Chip,
    Field,
    Message,
    NotLoaded,
    RouterLink,
    SectionHeading,
    TextArea,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './make-referral.html',
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MakeReferral {
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly page = new Fetched<Referrals>((context) =>
    this.api.invoke(referrals, { case_ref: this.ref }, context),
  );
  private readonly tools = casePage(() => this.page.data()?.case.site.timezone);
  protected readonly ref: string = this.tools.param('id');
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly areas = AREAS;
  protected readonly placeText = placeText;
  protected readonly problemKey = problemKey;
  protected readonly to = signal('');
  protected readonly area = signal<CaseArea | null>(null);
  protected readonly text = signal('');
  protected readonly remindOn = signal('');
  protected readonly agreed = signal(false);
  protected readonly wrong = signal<Wrong | null>(null);

  constructor() {
    this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected async save(): Promise<void> {
    if (this.sending.busy()) return;
    const [to, area, text] = [this.to().trim(), this.area(), this.text().trim()];
    this.wrong.set(!to ? 'to' : !area ? 'area' : !text ? 'text' : !this.agreed() ? 'agreed' : null);
    if (this.wrong() || !area) {
      this.element.querySelector<HTMLElement>(`[data-field="${this.wrong() ?? ''}"]`)?.focus();
      return;
    }
    const body = { to, area, text, remind_on: this.remindOn() || null, agreed: true };
    const params = { case_ref: this.ref, 'Idempotency-Key': crypto.randomUUID(), body };
    const saved = await this.sending.run(() => this.api.invoke(makeReferral, params));
    if (saved) void this.router.navigate(['/cases', this.ref, 'referrals', saved.answer.id]);
  }
}
