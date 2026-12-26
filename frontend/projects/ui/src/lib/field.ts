import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  input,
  output,
} from '@angular/core';

/** `<label hhField>Nickname<input hhInput /></label>` */
@Component({
  selector: 'label[hhField]',
  template: '<ng-content />',
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      gap: 6px;
      font-weight: 700;
      font-size: 15px;
      color: var(--text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Field {}

/** A real input, so forms, autofill and screen readers work as usual. `(typed)` gives its text. */
@Component({
  selector: 'input[hhInput]',
  template: '',
  styles: `
    :host {
      box-sizing: border-box;
      width: 100%;
      min-height: 48px;
      padding: 0 14px;
      border: 1px solid var(--line-input);
      border-radius: var(--radius-control);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-weight: 400;
      font-size: 16px;
    }
  `,
  host: { '(input)': 'typed.emit(element.value)' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TextInput {
  protected readonly element = inject<ElementRef<HTMLInputElement>>(ElementRef).nativeElement;
  readonly typed = output<string>();
}

/** `<textarea hhTextArea rows="4"></textarea>`, for longer texts. */
@Component({
  selector: 'textarea[hhTextArea]',
  template: '',
  styles: `
    :host {
      box-sizing: border-box;
      width: 100%;
      padding: 12px 14px;
      border: 1px solid var(--line-input);
      border-radius: var(--radius-control);
      background: var(--surface);
      color: var(--text);
      font: inherit;
      font-weight: 400;
      font-size: 16px;
      line-height: 1.45;
      resize: vertical;
    }
  `,
  host: { '(input)': 'typed.emit(element.value)' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TextArea {
  protected readonly element = inject<ElementRef<HTMLTextAreaElement>>(ElementRef).nativeElement;
  readonly typed = output<string>();
}

/** `<input type="checkbox" hhCheckbox [size]="24" />` */
@Component({
  selector: 'input[hhCheckbox]',
  template: '',
  styles: ':host { flex: none; accent-color: var(--action); }',
  host: { '[style.width.px]': 'size()', '[style.height.px]': 'size()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Checkbox {
  readonly size = input<22 | 24 | 26>(22);
}
