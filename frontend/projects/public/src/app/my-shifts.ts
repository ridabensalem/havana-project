import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  Injector,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  askForLink,
  codeOf,
  draftOf,
  giveShiftBack,
  inTime,
  MyShift,
  MyShifts,
  myShifts,
  Sending,
} from 'api';
import { Button, Field, Language, markReadyWhen, Message, TextInput, Uncertain } from 'ui';
import { DemoLink, NotLoaded, SitePage } from './parts';
import { shortWhen } from './words';

/** Opens with the key after the # in the address. Browsers never send that part to a server. */
@Component({
  selector: 'hh-my-shifts',
  imports: [
    Button,
    DemoLink,
    Field,
    Message,
    NotLoaded,
    RouterLink,
    SitePage,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './my-shifts.html',
  styleUrl: './page.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MyShiftsPage {
  private readonly language = inject(Language).current;
  private readonly api = inject(Api);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly sending = new Sending();
  protected readonly step = signal<'loading' | 'failed' | 'open' | 'old'>('loading');
  protected readonly data = signal<MyShifts | null>(null);
  /** The shift of which someone pressed "I cannot come". */
  protected readonly sure = signal('');
  protected readonly email = signal('');
  protected readonly emailWrong = signal(false);
  protected readonly linkSent = signal(false);
  protected readonly link = signal<string | null>(null);
  protected readonly shortWhen = shortWhen;
  private key = '';

  constructor() {
    const route = inject(ActivatedRoute);
    const draft = draftOf(route.snapshot);
    if (draft) {
      void import('./example').then((m) => {
        this.data.set(m.shifts(draft.state));
        if (draft.state === 'cancel') this.sure.set('serve-dinner');
        this.step.set('open');
      });
    } else {
      // A new link on the same page changes only the part after the #.
      route.fragment.pipe(takeUntilDestroyed()).subscribe((key) => {
        this.key = key ?? '';
        void this.load();
      });
    }
    markReadyWhen(() => this.step() !== 'loading');
  }

  protected async load(): Promise<void> {
    this.linkSent.set(false);
    this.data.set(null);
    if (!this.key) return this.step.set('old');
    this.step.set('loading');
    const key = this.key;
    try {
      const data = await inTime(this.api.invoke(myShifts, { body: { key } }));
      // Someone may have opened another link meanwhile.
      if (key !== this.key) return;
      this.data.set(data);
      this.step.set('open');
    } catch (error) {
      if (key !== this.key) return;
      this.step.set(['old_link', 'invalid'].includes(codeOf(error)) ? 'old' : 'failed');
    }
  }

  protected ask(shift: MyShift): void {
    this.sure.set(shift.code);
    this.focus('#yes');
  }

  protected keep(shift: MyShift): void {
    if (this.sending.busy()) return;
    this.sure.set('');
    this.focus('#cannot-' + CSS.escape(shift.code));
  }

  protected async giveBack(shift: MyShift): Promise<void> {
    const body = { key: this.key, shift: shift.code };
    const saved = await this.sending.run(() => this.api.invoke(giveShiftBack, { body }));
    if (!saved) return;
    this.data.set(saved.answer);
    this.sure.set('');
    this.focus('h1');
  }

  protected async newLink(): Promise<void> {
    const email = this.email().trim();
    this.emailWrong.set(!/^\S+@\S+\.\S+$/.test(email));
    if (this.emailWrong()) return this.focus('#my-email');
    const body = { email, language: this.language() };
    const sent = await this.sending.run(() => this.api.invoke(askForLink, { body }));
    if (!sent) return;
    this.link.set(sent.answer.link);
    this.linkSent.set(true);
  }

  protected problemKey(code: string): string {
    return 'problem.' + (['no_email', 'throttled', 'invalid'].includes(code) ? code : 'other');
  }

  private focus(selector: string): void {
    const find = () => this.element.querySelector<HTMLElement>(selector)?.focus();
    afterNextRender(find, { injector: this.injector });
  }
}
