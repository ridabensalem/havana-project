import {
  afterNextRender,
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
import { Button, Choice, Message, PageHeading } from 'ui';
import { Formats } from '../formats';
import { BoardStore } from './board-store';
import { insideSentence, roomLine, Translate, whyLine } from './sentences';

/** The white panel beside the board: one bed, and what staff can do with it now. */
@Component({
  selector: 'hh-bed-panel',
  imports: [Button, Choice, Message, PageHeading, RouterLink, TranslocoDirective],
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
    return t(`beds.text.${bed.status}`, { bed: bed.label });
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
    afterNextRender(
      () => {
        const heading = this.heading()?.nativeElement;
        if (!heading) return;
        if (heading.getBoundingClientRect().top < board.getBoundingClientRect().bottom) return;
        heading.focus({ preventScroll: true });
        (heading.closest('aside') ?? heading).scrollIntoView({ block: 'start' });
      },
      { injector: this.injector },
    );
  }

  /** The button that was pressed is often gone. Keyboard users go on from the bed's name. */
  private keepPlace(): void {
    afterNextRender(
      () => {
        if (document.activeElement === document.body) this.heading()?.nativeElement.focus();
      },
      { injector: this.injector },
    );
  }
}
