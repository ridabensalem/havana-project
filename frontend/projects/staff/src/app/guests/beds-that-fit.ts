import { ChangeDetectionStrategy, Component, inject, input, output } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { RoomKind } from 'api';
import { Button, Chip, Icon, Message, SectionHeading, Uncertain } from 'ui';
import { Formats } from '../formats';
import { NewGuestStore } from './new-guest-store';
import { SuggestionCards } from './suggestion-cards';
import { bedName } from './words';

/** The card beside the form: suggested beds with their reasons, and the two ways to save. */
@Component({
  selector: 'hh-beds-that-fit',
  imports: [
    Button,
    Chip,
    Icon,
    Message,
    SectionHeading,
    SuggestionCards,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './beds-that-fit.html',
  styleUrl: './beds-that-fit.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BedsThatFit {
  readonly formats = input.required<Formats>();
  readonly save = output<boolean>();

  protected readonly store = inject(NewGuestStore);
  protected readonly roomKinds: readonly RoomKind[] = ['men', 'women', 'family'];
  protected readonly bedName = bedName;

  protected toggleRoom(kind: RoomKind): void {
    this.store.fits.update((before) =>
      before.includes(kind) ? before.filter((item) => item !== kind) : [...before, kind],
    );
  }
}
