import { ChangeDetectionStrategy, Component, input, model, output } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Suggestion } from 'api';
import { Choice, Field, TextInput } from 'ui';
import { Formats } from '../formats';
import { badText, bedName, goodText, keyOf } from './words';

/** Suggested beds with reasons for and against. Not taking the first one asks why. */
@Component({
  selector: 'hh-suggestion-cards',
  imports: [Choice, Field, TextInput, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @for (item of suggestions(); track keyOf(item)) {
        <button
          type="button"
          hhChoice="roomy"
          [pressed]="item === chosen()"
          (click)="choose.emit(item)"
        >
          <span class="bed">
            <span>{{ bedName(t, item) }}</span>
            <span>{{ item === chosen() ? t('newGuest.beds.chosen') : '' }}</span>
          </span>
          <span class="good">{{ goodText(t, formats(), item) }}</span>
          <span class="bad">{{ badText(t, item) }}</span>
        </button>
      }
      @if (chosen() && chosen() !== suggestions()[0]) {
        <label hhField
          >{{ t('newGuest.beds.whyNotFirst')
          }}<input
            id="why"
            hhInput
            type="text"
            autocomplete="off"
            maxlength="300"
            [placeholder]="t('newGuest.beds.fewWords')"
            [attr.aria-invalid]="whyMissing() || null"
            [value]="why()"
            (typed)="why.set($event)"
          />
          @if (whyMissing()) {
            <span class="wrong">{{ t('newGuest.invalid.why') }}</span>
          }
        </label>
      }
    </ng-container>
  `,
  styles: `
    :host {
      display: contents;
    }
    .bed {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      font-weight: 700;
      font-size: 18px;
    }
    .good {
      font-size: 15px;
    }
    .bad {
      color: var(--text-soft);
      font-size: 15px;
    }
    input[aria-invalid='true'] {
      padding: 0 13px;
      border: 2px solid var(--danger-text);
    }
    .wrong {
      color: var(--danger-text);
      font-size: 14px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SuggestionCards {
  readonly formats = input.required<Formats>();
  readonly suggestions = input.required<readonly Suggestion[]>();
  readonly chosen = input.required<Suggestion | null>();
  readonly whyMissing = input.required<boolean>();
  readonly why = model.required<string>();
  readonly choose = output<Suggestion>();

  protected readonly keyOf = keyOf;
  protected readonly bedName = bedName;
  protected readonly goodText = goodText;
  protected readonly badText = badText;
}
