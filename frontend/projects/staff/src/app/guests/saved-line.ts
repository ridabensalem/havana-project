import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  Injector,
  viewChild,
} from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button } from 'ui';
import { Translate } from '../beds/sentences';
import { JustRegistered, LastRegistration } from './just-registered';

/** Says once what the form for a new guest just saved. */
@Component({
  selector: 'hh-saved-line',
  imports: [Button, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      @if (last.result(); as result) {
        <div #line class="line" role="status" tabindex="-1">
          <span>{{ text(t, result) }}</span>
          @if (result.merge && last.undo() !== 'done') {
            <button
              type="button"
              hhButton="secondary"
              [attr.aria-disabled]="last.undo() === 'busy' || null"
              (click)="undo()"
            >
              {{ t('newGuest.saved.undoLink') }}
            </button>
          }
        </div>
      }
    </ng-container>
  `,
  styles: `
    :host {
      display: contents;
    }
    .line {
      box-sizing: border-box;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 14px 22px;
      border: 1px solid var(--line);
      border-radius: var(--radius-card);
      background: var(--surface);
    }
    .line:focus-visible {
      outline: 3px solid var(--focus);
      outline-offset: 2px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SavedLine {
  protected readonly last = inject(LastRegistration);
  private readonly injector = inject(Injector);
  private readonly line = viewChild<ElementRef<HTMLElement>>('line');

  constructor() {
    // The form is gone, so screen readers and the keyboard go on from the result.
    afterNextRender(() => this.line()?.nativeElement.focus());
  }

  protected text(t: Translate, result: JustRegistered): string {
    const { name, held, linkedTo } = result;
    const undo = this.last.undo();
    if (undo === 'done') return t('newGuest.saved.done', { name, other: linkedTo });
    if (undo === 'no_answer' || undo === 'refused') return t(`newGuest.saved.${undo}`);
    const parts = held
      ? [
          t('newGuest.saved.registered', { name }),
          t(held.many ? 'newGuest.saved.heldMany' : 'newGuest.saved.held', held),
        ]
      : [t('newGuest.saved.withoutBed', { name })];
    if (linkedTo) parts.push(t('newGuest.match.linked', { name: linkedTo }));
    return parts.join(' ');
  }

  protected async undo(): Promise<void> {
    await this.last.undoLink();
    afterNextRender(
      () => {
        if (document.activeElement === document.body) this.line()?.nativeElement.focus();
      },
      { injector: this.injector },
    );
  }
}
