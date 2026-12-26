import { ChangeDetectionStrategy, Component, inject, input, output } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, Formats, Message } from 'ui';
import { Translate } from '../beds/sentences';
import { SuggestionCards } from '../guests/suggestion-cards';
import { bedName } from '../guests/words';
import { nameOf } from './arrival-words';
import { ArrivalsStore } from './arrivals-store';

/** Replaces the steps while staff choose another bed. */
@Component({
  selector: 'hh-other-bed',
  imports: [Button, Message, SuggestionCards, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @if (store.otherBed(); as other) {
        <div class="beds">
          @if (other.lost) {
            <hh-message kind="problem" icon="warning">{{
              t('newGuest.lost.' + other.lost.code, { bed: t('beds.bed', { bed: other.lost.bed }) })
            }}</hh-message>
            <div>
              {{
                t(
                  other.checkingIn
                    ? 'arrivals.other.notCheckedIn'
                    : 'arrivals.other.nothingChanged',
                  {
                    name: nameOf(other.person),
                  }
                )
              }}
            </div>
          } @else if (other.suggestions?.length) {
            <p class="muted">{{ t('newGuest.beds.youDecide') }}</p>
          }
          @if (other.failed) {
            <p class="muted" role="status">{{ t('arrivals.other.failed') }}</p>
          } @else if (!other.suggestions) {
            <p class="muted" role="status">{{ t('newGuest.beds.looking') }}</p>
          } @else if (!other.suggestions.length) {
            <div role="status">
              <strong>{{
                t('arrivals.other.none', { name: nameOf(other.person) })
              }}</strong><br />{{ noneHint(t) }}
            </div>
          } @else {
            <hh-suggestion-cards
              [formats]="formats()"
              [suggestions]="other.suggestions"
              [chosen]="store.chosenBed()"
              [whyMissing]="other.whyMissing"
              [(why)]="store.why"
              (choose)="store.chooseBed($event)"
            />
          }
        </div>
        <div class="actions">
          @if (store.chosenBed(); as chosen) {
            <button
              type="button"
              hhButton="primary"
              [attr.aria-disabled]="store.blocked() || !chosen.ready || null"
              (click)="take.emit()"
            >
              {{
                t(other.person.departure ? 'arrivals.other.move' : 'arrivals.other.hold', {
                  bed: bedName(t, chosen),
                })
              }}
            </button>
          }
          <button type="button" hhButton="secondary" (click)="back.emit()">
            {{
              other.person.bed && !other.checkingIn
                ? t('arrivals.other.keep', { bed: other.person.bed.label })
                : t('arrivals.other.back')
            }}
          </button>
        </div>
        @if (store.chosenBed(); as chosen) {
          @if (!chosen.ready) {
            <p class="small">{{ t('arrivals.other.cleaning') }}</p>
          } @else if (!other.lost) {
            <p class="small">
              {{
                other.person.departure
                  ? t('arrivals.other.afterMove', { bed: other.person.bed?.label })
                  : t(
                      other.person.arrival?.hold_minutes === 60
                        ? 'arrivals.other.afterHoldHour'
                        : 'arrivals.other.afterHold'
                    )
              }}
            </p>
          }
        }
      }
    </ng-container>
  `,
  styles: `
    :host {
      display: contents;
    }
    .beds {
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 12px;
      margin-top: 8px;
    }
    p {
      margin: 0;
    }
    .muted {
      color: var(--text-muted);
    }
    .small {
      color: var(--text-muted);
      font-size: 14px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OtherBed {
  readonly formats = input.required<Formats>();
  readonly take = output();
  readonly back = output();

  protected readonly store = inject(ArrivalsStore);
  protected readonly nameOf = nameOf;
  protected readonly bedName = bedName;

  protected noneHint(t: Translate): string {
    const person = this.store.otherBed()?.person;
    const values = { bed: person?.bed?.label, name: person ? nameOf(person) : '' };
    if (person?.departure) return t('arrivals.other.stillStays', values);
    const held = person?.bed && !person.arrival?.hold_ended;
    return t(held ? 'arrivals.other.stillHeld' : 'arrivals.other.wait', values);
  }
}
