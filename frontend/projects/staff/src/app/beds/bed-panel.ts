import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  input,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { BedAllocation, Waiting } from 'api';
import { Button, Choice, Formats, Message, PageHeading, Uncertain } from 'ui';
import { keepPlace, showIfBelow } from '../focus';
import { BoardStore } from './board-store';
import { insideSentence, roomLine, Translate, whyLine } from './sentences';

/** The server decides how long a hold lasts. Outreach guests still have to travel. */
function lastsAnHour(held: BedAllocation | null): boolean {
  if (!held?.ends_at) return false;
  return Date.parse(held.ends_at) - Date.parse(held.since) >= 60 * 60_000;
}

/** The white panel beside the board: one bed, and what staff can do with it now. */
@Component({
  selector: 'hh-bed-panel',
  imports: [Button, Choice, Message, PageHeading, RouterLink, TranslocoDirective, Uncertain],
  templateUrl: './bed-panel.html',
  styleUrl: './bed-panel.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BedPanel {
  readonly formats = input.required<Formats>();

  protected readonly store = inject(BoardStore);
  private readonly injector = inject(Injector);
  private readonly heading = viewChild<unknown, ElementRef<HTMLElement>>('heading', {
    read: ElementRef,
  });

  protected readonly offline = computed(() => this.store.connection() === 'lost');
  protected readonly blocked = computed(() => this.offline() || this.store.busy());
  protected readonly insideSentence = insideSentence;
  protected readonly roomLine = roomLine;
  protected readonly whyLine = whyLine;

  protected title(t: Translate): string {
    const bed = this.store.selected()?.bed;
    if (!bed) return '';
    if (this.store.unanswered()) return t('beds.title.unanswered');
    if (bed.status === 'closed' && bed.closed_reason === 'repair') {
      return t('beds.title.closedForRepair');
    }
    return t(`beds.title.${bed.status}`, { name: bed.allocation?.who.name });
  }

  protected text(t: Translate): string {
    const bed = this.store.selected()?.bed;
    if (!bed) return '';
    const waiting = this.store.unanswered();
    if (waiting) return t('beds.text.unanswered', { name: insideSentence(waiting) });
    if (bed.status === 'held' && lastsAnHour(bed.allocation)) return t('beds.text.heldHour');
    return t(`beds.text.${bed.status}`, { bed: bed.label });
  }

  protected holdText(entry: Waiting): string {
    if (this.offline()) return 'beds.holdLater';
    return entry.source === 'outreach' ? 'beds.holdEndsHour' : 'beds.holdEnds';
  }

  protected async run(work: Promise<void>): Promise<void> {
    await work;
    this.keepPlace();
  }

  protected pick(id: string): void {
    this.store.select(id);
    this.keepPlace();
  }

  showIfBelow(board: HTMLElement): void {
    showIfBelow(this.injector, () => this.heading(), board);
  }

  private keepPlace(): void {
    keepPlace(this.injector, () => this.heading());
  }
}
