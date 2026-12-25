import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { Button, Card, BedTile, Chip, Icon, markReadyWhen, Message, PageHeading } from 'ui';
import { Formats } from '../formats';
import { Session } from '../session';
import { draftOf } from '../settings';
import { LastRegistration } from '../guests/just-registered';
import { SavedLine } from '../guests/saved-line';
import { BedPanel } from './bed-panel';
import { BoardStore, Filter } from './board-store';
import { tileLabel } from './sentences';

const BED_ROLES: readonly string[] = ['intake_worker', 'shelter_manager'];

/** Every bed of one shelter, live. */
@Component({
  selector: 'hh-beds',
  imports: [
    BedPanel,
    BedTile,
    Button,
    Card,
    Chip,
    Icon,
    Message,
    PageHeading,
    RouterLink,
    SavedLine,
    TranslocoDirective,
  ],
  providers: [BoardStore],
  templateUrl: './beds.html',
  styleUrl: './beds.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Beds {
  protected readonly store = inject(BoardStore);
  private readonly panel = viewChild(BedPanel);
  private readonly boardSection = viewChild.required<ElementRef<HTMLElement>>('boardSection');
  private readonly session = inject(Session);
  private readonly transloco = inject(TranslocoService);

  protected readonly filters: readonly Filter[] = [
    'all',
    'free',
    'held',
    'occupied',
    'cleaning',
    'closed',
  ];
  /** Empty outlines while the beds load, in five rooms. */
  protected readonly outlines = [12, 8, 4, 4, 2].map((beds) => Array.from({ length: beds }));
  protected readonly mayRegister = computed(() => this.session.roles().includes('intake_worker'));
  protected readonly formats = computed(
    () => new Formats(this.transloco.getActiveLang(), this.store.board()?.site.timezone ?? 'UTC'),
  );
  protected readonly tileLabel = tileLabel;

  constructor() {
    // The design has no way to choose, so someone with several shelters sees the first.
    const site = this.session
      .me()
      ?.roles.filter((held) => BED_ROLES.includes(held.role))
      .flatMap((held) => held.sites)[0]?.slug;
    const last = inject(LastRegistration);
    inject(DestroyRef).onDestroy(() => {
      last.forget();
    });
    const draft = draftOf(inject(ActivatedRoute).snapshot);
    if (draft) {
      void import('./example').then((m) =>
        m.show(this.store, site ?? '', draft.state, (result) => {
          last.tell(result);
        }),
      );
    } else {
      this.store.open(site ?? '', last.result()?.held?.bed);
    }
    markReadyWhen(() => this.store.phase() !== 'loading' || draft?.state === 'loading');
  }

  /** On a phone the panel is below all the beds, so go there. */
  protected open(bed: string): void {
    this.store.select(bed);
    this.panel()?.showIfBelow(this.boardSection().nativeElement);
  }
}
