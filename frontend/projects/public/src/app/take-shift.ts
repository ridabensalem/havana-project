import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  signal,
} from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  askForShift,
  codeOf,
  draftOf,
  inTime,
  PublicShift,
  publicShift,
  publicShifts,
  Sending,
} from 'api';
import {
  Button,
  Checkbox,
  Field,
  Language,
  markReadyWhen,
  Message,
  TextInput,
  Uncertain,
} from 'ui';
import { startOf } from './language';
import { DemoLink, NotLoaded, SitePage } from './parts';
import { longWhen, placesLeft, shortDay, translator } from './words';

/** Asks for a name and an email. The shift is taken only by the link in the email. */
@Component({
  selector: 'hh-take-shift',
  imports: [
    Button,
    Checkbox,
    DemoLink,
    Field,
    Message,
    NotLoaded,
    SitePage,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './take-shift.html',
  styleUrl: './page.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TakeShift {
  private readonly language = inject(Language).current;
  /** Each of the other evenings opens as a new page, so the address must be complete. */
  protected readonly start = startOf(this.language());
  private readonly api = inject(Api);
  private readonly route = inject(ActivatedRoute);
  private readonly title = inject(Title);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly t = translator();
  protected readonly sending = new Sending();
  protected readonly step = signal<'loading' | 'failed' | 'form' | 'sent' | 'full'>('loading');
  protected readonly shift = signal<PublicShift | null>(null);
  protected readonly others = signal<readonly PublicShift[]>([]);
  protected readonly name = signal('');
  protected readonly email = signal('');
  protected readonly hasSkill = signal(false);
  protected readonly link = signal<string | null>(null);
  /** Someone else took it while this page was open. */
  protected readonly justNow = signal(false);
  private readonly tried = signal(false);
  protected readonly longWhen = longWhen;
  protected readonly shortDay = shortDay;

  protected readonly wrong = computed(() => ({
    name: this.tried() && !this.name().trim(),
    email: this.tried() && !/^\S+@\S+\.\S+$/.test(this.email().trim()),
    skill: this.tried() && !!this.shift()?.skill && !this.hasSkill(),
  }));

  constructor() {
    const draft = draftOf(this.route.snapshot);
    void this.load(draft?.state ?? null);
    markReadyWhen(() => this.step() !== 'loading');
  }

  protected facts(shift: PublicShift): string {
    const t = this.t;
    const where = t('shift.where', { when: longWhen(t, shift), site: shift.site });
    if (this.step() !== 'form') return where;
    // A certificate has its own box below.
    const skill = shift.skill ? '' : ` ${t('skill.none')}.`;
    return `${where}${skill} ${placesLeft(t, shift.places_left)}.`;
  }

  protected async load(state: string | null = null): Promise<void> {
    this.step.set('loading');
    const code = this.route.snapshot.paramMap.get('code') ?? '';
    try {
      const shift = await inTime(this.api.invoke(publicShift, { code }));
      this.shift.set(shift);
      this.title.setTitle(this.t('title.of', { name: shift.name }));
      if (state === 'filled' || state === 'email') {
        this.name.set('Mina Falk');
        this.email.set('mina@example.org');
        this.hasSkill.set(true);
      }
      if (state === 'email') this.link.set('/my-shifts#example');
      if (state === 'full' || shift.places_left <= 0) await this.showFull(state === 'full');
      else this.step.set(state === 'email' ? 'sent' : 'form');
    } catch (error) {
      if (codeOf(error) === 'not_found') await this.showFull(false);
      else this.step.set('failed');
    }
  }

  private async showFull(justNow: boolean): Promise<void> {
    this.justNow.set(justNow);
    try {
      const { shifts } = await inTime(this.api.invoke(publicShifts));
      this.others.set(shifts.filter(({ code }) => code !== this.shift()?.code).slice(0, 5));
    } catch {
      // The list is only an extra here.
    }
    this.step.set('full');
  }

  protected async send(shift: PublicShift): Promise<void> {
    if (this.sending.busy()) return;
    this.tried.set(true);
    const first = Object.entries(this.wrong()).find(([, wrong]) => wrong)?.[0];
    if (first) return this.focus('#shift-' + first);
    const body = {
      shift: shift.code,
      name: this.name().trim(),
      email: this.email().trim(),
      has_skill: this.hasSkill(),
      language: this.language(),
    };
    // Sent twice, it only makes a second link.
    const sent = await this.sending.run(() => this.api.invoke(askForShift, { body }));
    if (sent) {
      this.link.set(sent.answer.link);
      this.step.set('sent');
    } else if (['full', 'not_found'].includes(this.sending.problem())) {
      await this.showFull(true);
    } else return;
    this.focus('h1');
  }

  protected problemKey(code: string): string {
    return 'problem.' + (['no_email', 'throttled', 'invalid'].includes(code) ? code : 'other');
  }

  private focus(selector: string): void {
    const find = () => this.element.querySelector<HTMLElement>(selector)?.focus();
    afterNextRender(find, { injector: this.injector });
  }
}
