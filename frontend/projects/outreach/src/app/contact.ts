import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { draftOf, Gift } from 'api';
import { Button, Checkbox, Chip, Field, Icon, markReadyWhen, Message, TextInput } from 'ui';
import { focusLater } from './focus';
import { Connection } from './parts';
import { Shift } from './store/shift';

const GIFTS: readonly Gift[] = ['hot_drink', 'blanket', 'coat', 'socks', 'hygiene_kit'];

/** Write down someone new, or change a record. It is always saved on this phone first. */
@Component({
  selector: 'hh-contact',
  imports: [
    Button,
    Checkbox,
    Chip,
    Connection,
    Field,
    Icon,
    Message,
    RouterLink,
    TextInput,
    TranslocoDirective,
  ],
  templateUrl: './contact.html',
  styleUrls: ['./page.css', './contact.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ContactPage {
  protected readonly shift = inject(Shift);
  private readonly route = inject(ActivatedRoute).snapshot;
  private readonly draft = draftOf(this.route);
  private readonly nameField = viewChild<unknown, ElementRef<HTMLElement>>('nameField', {
    read: ElementRef,
  });
  private readonly placeField = viewChild<unknown, ElementRef<HTMLElement>>('placeField', {
    read: ElementRef,
  });
  private readonly outcome = viewChild<ElementRef<HTMLElement>>('outcome');

  protected readonly gifts = GIFTS;
  protected readonly id = this.route.paramMap.get('id');
  private readonly known = this.id ? this.shift.wordsOf(this.id) : null;
  protected readonly gone = !!this.id && !this.known;
  private readonly hadBed = !!this.known?.wants_bed;

  protected readonly name = signal(this.known?.name ?? '');
  protected readonly place = signal(this.known?.place ?? '');
  protected readonly gave = signal<readonly Gift[]>(this.known?.gave ?? []);
  protected readonly wantsBed = signal(this.hadBed);
  protected readonly problem = signal<'needName' | 'needPlace' | 'notSaved' | null>(null);
  /** The id after saving. */
  protected readonly saved = signal<string | null>(null);
  private saving = false;

  protected readonly hint = computed(() => {
    if (this.hadBed && this.wantsBed()) return 'contact.knows';
    return this.shift.online() ? 'contact.answerHere' : 'contact.answerLater';
  });

  /** Is it still only here? The page says "sent" only after the server's answer. */
  protected readonly after = computed(() => {
    const mine = this.shift.entries().filter((entry) => entry.contact === this.saved());
    const bed = this.wantsBed();
    const known = this.shift.tonight()?.contacts.find((item) => item.id === this.saved());
    if (!mine.length && known) {
      // Someone may have answered already. That is for the list to say.
      const heading = bed && known.bed.status !== 'confirmed' ? 'saved.sentBed' : 'saved.sent';
      return { sent: true, heading, text: heading + 'Text' };
    }
    const needsYou = mine.some((entry) => entry.state !== 'waiting');
    return {
      sent: false,
      heading: bed ? 'saved.bed' : 'saved.plain',
      text: needsYou ? 'saved.needsYou' : 'saved.text',
    };
  });

  constructor() {
    if (this.shift.conflictOf(this.id ?? '')) {
      // Two versions wait for a choice. A third one would only hide them.
      void inject(Router).navigate(['/contacts', this.id, 'compare'], { replaceUrl: true });
    }
    // `state=empty` is the form as it really opens.
    if (this.draft && this.draft.state !== 'empty' && !this.id) {
      this.place.set(inject(TranslocoService).translate('contact.example'));
      this.gave.set(['hot_drink', 'blanket']);
      this.wantsBed.set(true);
      if (this.draft.state === 'sent') this.saved.set('example');
    }
    markReadyWhen(() => this.shift.state() === 'open');
  }

  protected flip(gift: Gift): void {
    this.gave.update((all) =>
      GIFTS.filter((item) => (item === gift ? !all.includes(gift) : all.includes(item))),
    );
  }

  protected async save(): Promise<void> {
    if (this.saving) return;
    const words = {
      name: this.name().trim(),
      place: this.place().trim(),
      gave: [...this.gave()],
      wants_bed: this.wantsBed(),
    };
    this.problem.set(words.name ? (words.place ? null : 'needPlace') : 'needName');
    // The approved example has no name, and must still be able to show the next page.
    if (this.problem() === 'needName' && this.draft) this.problem.set(null);
    if (this.problem()) {
      const field = this.problem() === 'needName' ? this.nameField() : this.placeField();
      field?.nativeElement.focus();
      return;
    }
    this.saving = true;
    try {
      if (words.name) {
        const id = await this.shift.write(words, this.id ?? undefined);
        this.saved.set(id);
        void this.shift.sync();
      } else {
        this.saved.set('example');
      }
      focusLater(() => this.outcome()?.nativeElement);
    } catch {
      this.problem.set('notSaved');
    } finally {
      this.saving = false;
    }
  }
}
