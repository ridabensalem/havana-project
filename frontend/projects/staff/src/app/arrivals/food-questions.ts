import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { FoodAnswers, FoodNeed } from 'api';
import { Checkbox, Chip } from 'ui';

const NEEDS: readonly FoodNeed[] = ['no_pork', 'vegetarian', 'diabetes', 'no_nuts', 'soft_food'];

/** What a guest needs to eat, and whether the kitchen may count it. */
@Component({
  selector: 'hh-food-questions',
  imports: [Checkbox, Chip, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <div class="group" role="group" [attr.aria-label]="t('arrivals.food.what', { name: name() })">
        <span class="label">{{ t('arrivals.food.what', { name: name() }) }}</span>
        <div class="chips">
          @for (need of needs; track need) {
            <button
              type="button"
              hhChip
              [disabled]="done()"
              [pressed]="food().needs.includes(need)"
              (click)="turn(need)"
            >
              {{ t('foodNeed.' + need) }}
            </button>
          }
        </div>
      </div>
      <label>
        <input
          hhCheckbox
          type="checkbox"
          [checked]="food().agreed"
          [disabled]="done()"
          (change)="answer.emit({ needs: food().needs, agreed: !food().agreed })"
        />
        <span>{{ t('arrivals.food.agrees', { name: name() }) }}</span>
      </label>
      @if (unanswered()) {
        <span class="hint">{{ t('arrivals.notSavedYet') }}</span>
      }
    </ng-container>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      gap: 10px;
      padding: 0 0 14px 42px;
    }
    .group {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .label {
      font-weight: 700;
      font-size: 15px;
    }
    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .chips button {
      font-size: 16px;
    }
    .chips button[aria-pressed='false'] {
      font-weight: 400;
    }
    label {
      display: flex;
      align-items: center;
      gap: 12px;
      min-height: 44px;
      cursor: pointer;
    }
    .hint {
      color: var(--text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FoodQuestions {
  readonly name = input.required<string>();
  readonly food = input.required<FoodAnswers>();
  readonly unanswered = input(false);
  readonly done = input(false);
  readonly answer = output<FoodAnswers>();
  protected readonly needs = NEEDS;

  protected turn(need: FoodNeed): void {
    const { needs, agreed } = this.food();
    const others = needs.filter((item) => item !== need);
    this.answer.emit({ needs: needs.includes(need) ? others : [...needs, need], agreed });
  }
}
