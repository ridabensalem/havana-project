import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { Language, LanguageCode, LANGUAGES, markReadyAfterRender, Message } from 'ui';

/** Behind the own name in the menu, because everyone here may use another language. */
@Component({
  selector: 'hh-language',
  imports: [Message, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <header>
        <h1 id="language">{{ t('language.heading') }}</h1>
        <p>{{ t('language.hint') }}</p>
      </header>
      @if (failed()) {
        <hh-message kind="problem" icon="warning">{{ t('signIn.problem.offline') }}</hh-message>
      }
      <div class="choices" role="radiogroup" aria-labelledby="language">
        @for (language of languages; track language.code) {
          <label [class.chosen]="language.code === current()">
            <input
              #choice
              type="radio"
              name="language"
              [value]="language.code"
              [checked]="language.code === current()"
              (change)="choose(language.code, choice)"
            /><span [lang]="language.code">{{ language.name }}</span>
          </label>
        }
      </div>
    </ng-container>
  `,
  styles: `
    :host {
      display: contents;
    }
    h1 {
      margin: 0;
      font-family: var(--font-title);
      font-weight: 700;
      font-size: 30px;
      line-height: 1.15;
      letter-spacing: -0.01em;
    }
    p {
      margin: 4px 0 0;
      color: var(--text-muted);
    }
    .choices {
      display: flex;
      flex-direction: column;
      gap: 10px;
      max-width: 460px;
    }
    label {
      box-sizing: border-box;
      display: flex;
      align-items: center;
      gap: 14px;
      min-height: 56px;
      padding: 12px 16px;
      border: 2px solid var(--line-choice);
      border-radius: var(--radius-choice);
      background: var(--surface);
      font-weight: 700;
      font-size: 17px;
      cursor: pointer;
    }
    .chosen {
      border-color: var(--action);
      background: var(--action-soft);
    }
    input {
      flex: none;
      width: 22px;
      height: 22px;
      margin: 0;
      accent-color: var(--action);
    }
    span:lang(ar) {
      font-family: var(--font-arabic);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LanguagePage {
  private readonly language = inject(Language);
  protected readonly languages = LANGUAGES;
  protected readonly current = this.language.current;
  protected readonly failed = signal(false);

  constructor() {
    markReadyAfterRender();
  }

  protected async choose(code: LanguageCode, choice: HTMLInputElement): Promise<void> {
    this.failed.set(!(await this.language.choose(code, 'language.heading')));
    // The page still speaks the old language, so the choice must say so too.
    if (this.failed()) {
      choice.checked = false;
      const old = choice
        .closest('.choices')
        ?.querySelector<HTMLInputElement>(`input[value="${this.current()}"]`);
      if (old) old.checked = true;
    }
  }
}
