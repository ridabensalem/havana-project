import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { ConsentPurpose, Need, Registered, Suggestion } from 'api';
import {
  Button,
  Card,
  Checkbox,
  Chip,
  Field,
  Icon,
  markReadyWhen,
  Message,
  PageHeading,
  SectionHeading,
  TextInput,
} from 'ui';
import { Translate } from '../beds/sentences';
import { Formats } from '../formats';
import { Session } from '../session';
import { draftOf } from '../settings';
import { BedsThatFit } from './beds-that-fit';
import { Family } from './family';
import { LastRegistration } from './just-registered';
import { NewGuestStore } from './new-guest-store';
import { bedName, consentUntil, matchText } from './words';

const FIELDS = { nickname: 'nickname', birthYear: 'birth-year', why: 'why' } as const;

/** Registers a guest. A nickname is enough, and nothing counts as saved before the server says so. */
@Component({
  selector: 'hh-new-guest',
  imports: [
    BedsThatFit,
    Button,
    Card,
    Checkbox,
    Chip,
    Family,
    Field,
    Icon,
    Message,
    PageHeading,
    SectionHeading,
    TextInput,
    TranslocoDirective,
  ],
  providers: [NewGuestStore],
  templateUrl: './new-guest.html',
  styleUrl: './new-guest.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NewGuest {
  protected readonly store = inject(NewGuestStore);
  private readonly session = inject(Session);
  private readonly router = inject(Router);
  private readonly transloco = inject(TranslocoService);
  private readonly last = inject(LastRegistration);
  private readonly injector = inject(Injector);
  private readonly family = viewChild(Family);
  private readonly page = inject<ElementRef<HTMLElement>>(ElementRef);

  protected readonly needs: readonly Need[] = [
    'lower_bunk',
    'step_free',
    'quiet_spot',
    'medicine_fridge',
    'pet',
    'interpreter',
  ];
  protected readonly formats = computed(
    () => new Formats(this.transloco.getActiveLang(), this.store.board()?.site.timezone ?? 'UTC'),
  );
  protected readonly matchText = matchText;
  protected readonly consentUntil = consentUntil;
  private readonly prepared = signal(false);

  constructor() {
    this.store.whenSaved((result, chosen) => this.finish(result, chosen));
    // The design has no way to choose, so someone with several shelters uses the first.
    const site =
      this.session
        .me()
        ?.roles.filter((held) => held.role === 'intake_worker')
        .flatMap((held) => held.sites)[0]?.slug ?? '';
    const draft = draftOf(inject(ActivatedRoute).snapshot);
    void this.prepare(site, draft && { state: draft.state });
    markReadyWhen(() => this.prepared());
  }

  protected tryAgain(): void {
    void this.prepare(
      this.session.me()?.roles.find((held) => held.role === 'intake_worker')?.sites[0]?.slug ?? '',
      null,
    );
  }

  private async prepare(site: string, draft: { state: string | null } | null): Promise<void> {
    if (draft) {
      const example = await import('./example');
      await example.show(this.store, site, draft.state, (name) => {
        this.family()?.open.set(true);
        this.family()?.name.set(name);
      });
    } else {
      await this.store.open(site);
    }
    this.prepared.set(true);
  }

  protected shelters(t: Translate, n: number): string {
    return n === 3 ? t('newGuest.consent.three') : String(n);
  }

  protected toggleNeed(need: Need): void {
    this.store.needs.update((before) => toggled(before, need));
  }

  protected toggleConsent(purpose: ConsentPurpose): void {
    this.store.agreed.update((before) => toggled(before, purpose));
  }

  /** The panel changes into another one, so the keyboard goes on from its first button. */
  protected decide(same: boolean): void {
    this.store.decide(same);
    this.focus('.duplicate button, .decided button');
  }

  protected undoDecision(): void {
    this.store.undoDecision();
    this.focus('.duplicate button');
  }

  protected async save(withBed: boolean): Promise<void> {
    const wrong = await this.store.save(withBed);
    if (wrong) this.focus('#' + FIELDS[wrong]);
  }

  private focus(selector: string): void {
    afterNextRender(() => this.page.nativeElement.querySelector<HTMLElement>(selector)?.focus(), {
      injector: this.injector,
    });
  }

  private finish(result: Registered, chosen: Suggestion | null): void {
    const t: Translate = (key, values) => this.transloco.translate(key, values);
    this.last.tell({
      name: this.store.nickname().trim(),
      held:
        chosen && result.ends_at
          ? {
              what: bedName(t, chosen),
              many: chosen.beds.length > 1,
              until: this.formats().time(result.ends_at),
              bed: result.beds[0] ?? '',
            }
          : null,
      linkedTo: result.merge ? (this.store.same()?.nickname ?? null) : null,
      merge: result.merge,
    });
    // Step 7 changes this to the arrivals page.
    void this.router.navigateByUrl('/beds');
  }
}

function toggled<T>(all: readonly T[], one: T): readonly T[] {
  return all.includes(one) ? all.filter((item) => item !== one) : [...all, one];
}
