import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  Injector,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { Api, Destination } from 'api';
import {
  Button,
  Card,
  Checkbox,
  Icon,
  markReadyWhen,
  Message,
  PageHeading,
  SectionHeading,
  Switch,
  Uncertain,
} from 'ui';
import { Translate } from '../beds/sentences';
import { BED_ROLES } from '../pages';
import { keepPlace, showIfBelow } from '../focus';
import { Formats } from '../formats';
import { LastRegistration } from '../guests/just-registered';
import { SavedLine } from '../guests/saved-line';
import { bedName } from '../guests/words';
import { Session } from '../session';
import { draftOf } from '../settings';
import { nameOf, noteText, whenText } from './arrival-words';
import { ArrivalsStore, Person } from './arrivals-store';
import { FoodQuestions } from './food-questions';
import { OtherBed } from './other-bed';

/** Checking in and out, step by step. */
@Component({
  selector: 'hh-arrivals',
  imports: [
    Button,
    Card,
    Checkbox,
    FoodQuestions,
    Icon,
    Message,
    OtherBed,
    PageHeading,
    RouterLink,
    SavedLine,
    SectionHeading,
    Switch,
    TranslocoDirective,
    Uncertain,
  ],
  providers: [ArrivalsStore],
  templateUrl: './arrivals.html',
  styleUrl: './arrivals.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ArrivalsPage {
  protected readonly store = inject(ArrivalsStore);
  private readonly transloco = inject(TranslocoService);
  private readonly injector = inject(Injector);
  private readonly heading = viewChild<unknown, ElementRef<HTMLElement>>('heading', {
    read: ElementRef,
  });
  private readonly list = viewChild<ElementRef<HTMLElement>>('list');
  private readonly page = inject<ElementRef<HTMLElement>>(ElementRef);

  protected readonly destinations: readonly Destination[] = [
    'own_home',
    'family_or_friends',
    'another_shelter',
    'hospital',
    'not_said',
  ];
  protected readonly formats = computed(
    () => new Formats(this.transloco.getActiveLang(), this.store.lists()?.site.timezone ?? 'UTC'),
  );
  protected readonly nameOf = nameOf;
  protected readonly noteText = noteText;
  protected readonly whenText = whenText;

  constructor() {
    // The design has no way to choose, so someone with several shelters sees the first.
    const site = inject(Session).firstSite(BED_ROLES);
    const last = inject(LastRegistration);
    const api = inject(Api);
    inject(DestroyRef).onDestroy(() => {
      last.forget();
    });
    const route = inject(ActivatedRoute).snapshot;
    const draft = draftOf(route);
    if (draft) {
      void import('./example').then((m) => m.show(this.store, last, api, site, draft.state));
    } else {
      this.store.open(site, {
        stay: route.queryParamMap.get('stay'),
        bed: route.queryParamMap.get('bed') ?? last.result()?.held?.bed,
      });
    }
    markReadyWhen(() => this.store.phase() !== 'loading');
  }

  protected savedCount(): number {
    return this.store.steps().filter((item) => item.saved).length;
  }

  protected title(t: Translate, person: Person): string {
    const name = nameOf(person);
    if (this.store.otherBed()) {
      return t(person.bed || person.arrival?.hold ? 'arrivals.otherBed' : 'arrivals.aBed', {
        name,
      });
    }
    return t(person.departure ? 'arrivals.checkOutWho' : 'arrivals.checkInWho', { name });
  }

  protected doneText(t: Translate, { who, bed, departure }: Person): string {
    const values = { name: who.name, bed: bed?.label };
    return t(departure ? 'arrivals.hasLeft' : 'arrivals.isCheckedIn', values);
  }

  protected unansweredText(t: Translate, person: Person): string {
    const asked = this.store.unanswered();
    if (!asked) return '';
    const bed = asked.bed ? bedName(t, asked.bed) : '';
    return t(`arrivals.unanswered.${asked.action}`, { name: nameOf(person), bed });
  }

  protected select(person: Person): void {
    this.store.select(person);
    const list = this.list()?.nativeElement;
    if (list) showIfBelow(this.injector, () => this.heading(), list);
  }

  protected chooseDestination(event: Event): void {
    this.store.chooseDestination((event.target as HTMLSelectElement).value as Destination);
  }

  protected async finish(person: Person): Promise<void> {
    if (person.departure) {
      if (!(await this.store.checkOut())) {
        this.page.nativeElement.querySelector('select')?.focus();
        return;
      }
    } else await this.store.checkIn();
    this.goOn();
  }

  protected async openOtherBed(): Promise<void> {
    await this.store.openOtherBed();
    this.goOn();
  }

  protected closeOtherBed(): void {
    this.store.closeOtherBed();
    this.goOn();
  }

  protected async takeOtherBed(): Promise<void> {
    if (await this.store.takeOtherBed()) this.goOn();
    else this.page.nativeElement.querySelector<HTMLElement>('#why')?.focus();
  }

  private goOn(): void {
    keepPlace(this.injector, () => this.heading());
  }
}
