import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  Injector,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, Choice, Field, Icon, TextInput } from 'ui';
import { Formats } from '../formats';
import { NewGuestStore, Relative, relative } from './new-guest-store';
import { relativeText } from './words';

/** Who stays together with the new guest: people who are here already, or new ones. */
@Component({
  selector: 'hh-family',
  imports: [Button, Choice, Field, Icon, TextInput, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @if (store.family().length) {
        <div class="linked">
          <span class="label">{{ t('newGuest.family.together') }}</span>
          @for (person of store.family(); track person) {
            <div class="person">
              <span
                ><strong>{{ person.nickname }}</strong
                ><br /><span class="muted">{{ text(t, formats(), person) }}</span></span
              >
              <button
                type="button"
                hhButton="secondary"
                [attr.aria-label]="t('newGuest.family.removeWho', { name: person.nickname })"
                (click)="remove(person)"
              >
                {{ t('newGuest.family.remove') }}
              </button>
            </div>
          }
        </div>
      }
      @if (open()) {
        <div class="panel">
          <h3>{{ t('newGuest.family.link') }}</h3>
          <p class="muted">{{ t('newGuest.family.hint') }}</p>
          <label hhField
            >{{ t('newGuest.nickname')
            }}<input
              #field
              hhInput
              type="text"
              autocomplete="off"
              maxlength="80"
              [value]="name()"
              (typed)="name.set($event)"
          /></label>
          @if (found().length) {
            <div class="group">
              <h4>{{ t('newGuest.family.here') }}</h4>
              @for (person of found(); track person.guest) {
                <button type="button" hhChoice="compact" [pressed]="false" (click)="add(person)">
                  <span class="name">{{ person.nickname }}</span>
                  <span class="why">{{ text(t, formats(), person) }}</span>
                </button>
              }
            </div>
          }
          @if (name().trim(); as typed) {
            <div class="group">
              <h4>{{ t('newGuest.family.notYet') }}</h4>
              <div class="buttons">
                <button type="button" hhButton="secondary" (click)="addNew(false)">
                  {{ t('newGuest.family.addAdult', { name: typed }) }}
                </button>
                <button type="button" hhButton="secondary" (click)="addNew(true)">
                  {{ t('newGuest.family.addChild', { name: typed }) }}
                </button>
              </div>
            </div>
          }
          <div>
            <button type="button" hhButton="secondary" (click)="close()">
              {{ t('newGuest.family.close') }}
            </button>
          </div>
        </div>
      } @else {
        <button #opener class="opener" type="button" hhButton="secondary" (click)="show()">
          <svg hhIcon="people"></svg>{{ t('newGuest.family.link') }}
        </button>
      }
    </ng-container>
  `,
  styleUrl: './family.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Family {
  readonly formats = input.required<Formats>();

  protected readonly store = inject(NewGuestStore);
  private readonly injector = inject(Injector);
  private readonly field = viewChild<unknown, ElementRef<HTMLInputElement>>('field', {
    read: ElementRef,
  });
  private readonly opener = viewChild<unknown, ElementRef<HTMLButtonElement>>('opener', {
    read: ElementRef,
  });

  readonly open = signal(false);
  readonly name = signal('');
  protected readonly text = relativeText;
  /** People here whose nickname begins with what was typed. */
  protected readonly found = computed(() => {
    const typed = this.name().trim().toLocaleLowerCase();
    if (!typed) return [];
    return this.store
      .peopleHere()
      .filter((person) => person.nickname.toLocaleLowerCase().startsWith(typed))
      .slice(0, 5);
  });

  protected show(): void {
    this.open.set(true);
    this.focus(() => this.field());
  }

  protected close(): void {
    this.open.set(false);
    this.name.set('');
    this.focus(() => this.opener());
  }

  protected add(person: Relative): void {
    this.store.link(person);
    this.close();
  }

  protected addNew(isChild: boolean): void {
    this.add(relative(null, this.name().trim(), { isChild }));
  }

  protected remove(person: Relative): void {
    this.store.unlink(person);
    this.focus(() => this.opener() ?? this.field());
  }

  /** The button that was pressed is gone, so keyboard users go on from the next useful place. */
  private focus(where: () => ElementRef<HTMLElement> | undefined): void {
    afterNextRender(() => where()?.nativeElement.focus(), { injector: this.injector });
  }
}
