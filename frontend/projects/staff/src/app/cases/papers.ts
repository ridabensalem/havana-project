import { ChangeDetectionStrategy, Component, ElementRef, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { addPaper, Api, deletePaper, PaperKind, papers, PaperShown, Papers } from 'api';
import {
  Button,
  Card,
  Checkbox,
  Chip,
  Field,
  Icon,
  markReadyWhen,
  Message,
  SectionHeading,
  Uncertain,
} from 'ui';
import { Fetched } from '../fetched';
import { Sending } from '../sending';
import { placeText } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded } from './parts';

const BIGGEST = 10 * 1024 * 1024;
const TIME_TO_SEND = 60_000;
type Wrong = 'kind' | 'file' | 'size' | 'agreed';

/** Copies of identity papers. Opening one is recorded. */
@Component({
  selector: 'hh-papers',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Chip,
    Field,
    Icon,
    Message,
    NotLoaded,
    SectionHeading,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './papers.html',
  styleUrl: './cases.css',
  styles: `
    input[type='file'] {
      box-sizing: border-box;
      min-height: 48px;
      max-width: 100%;
      padding: 10px 0;
      font: inherit;
      font-weight: 400;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PapersPage {
  private readonly api = inject(Api);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly page = new Fetched<Papers>((context) =>
    this.api.invoke(papers, { case_ref: this.ref }, context),
  );
  private readonly tools = casePage(() => this.page.data()?.case.site.timezone);
  protected readonly ref: string = this.tools.param('id');
  protected readonly formats = this.tools.formats;
  protected readonly sending = new Sending();
  protected readonly placeText = placeText;
  protected readonly kinds: readonly PaperKind[] = [
    'identity_card',
    'passport',
    'birth_certificate',
    'letter',
    'other',
  ];
  protected readonly kind = signal<PaperKind | null>(null);
  protected readonly agreed = signal(false);
  protected readonly wrong = signal<Wrong | null>(null);
  /** Deleting cannot be undone, so it asks once more. */
  protected readonly deleting = signal('');

  constructor() {
    const { draft } = this.tools;
    if (draft) void import('./example').then((m) => m.papers(this.api, this.page, this.ref));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected nameOf(paper: PaperShown): string {
    return 'cases.paper.' + (paper.kind === 'letter' ? 'letter_saved' : paper.kind);
  }

  protected addressOf(paper: PaperShown): string {
    return `/api/v1/papers/${paper.id}`;
  }

  protected async save(input: HTMLInputElement): Promise<void> {
    if (this.sending.busy()) return;
    const [kind, file] = [this.kind(), input.files?.[0]];
    this.wrong.set(
      !kind
        ? 'kind'
        : !file
          ? 'file'
          : file.size > BIGGEST
            ? 'size'
            : !this.agreed()
              ? 'agreed'
              : null,
    );
    if (this.wrong() || !kind || !file) {
      this.focus(`[data-field="${this.wrong() === 'size' ? 'file' : (this.wrong() ?? '')}"]`);
      return;
    }
    const key = crypto.randomUUID();
    const body = { kind, file, agreed: true };
    const saved = await this.sending.run(
      () => this.api.invoke(addPaper, { case_ref: this.ref, 'Idempotency-Key': key, body }),
      TIME_TO_SEND,
    );
    if (!saved) return;
    this.kind.set(null);
    this.agreed.set(false);
    input.value = '';
    await this.page.following.refresh();
    this.focus('h2');
  }

  protected async remove(paper: PaperShown): Promise<void> {
    await this.sending.run(() => this.api.invoke(deletePaper, { paper_id: paper.id }));
    this.deleting.set('');
    await this.page.following.refresh();
    this.focus('h2');
  }

  protected ask(paper: PaperShown | null): void {
    this.deleting.set(paper?.id ?? '');
    setTimeout(() => {
      this.focus(paper ? '[data-field="keep"]' : 'h2');
    });
  }

  private focus(selector: string): void {
    this.element.querySelector<HTMLElement>(selector)?.focus();
  }
}
