import { afterNextRender, ElementRef, inject, Injector } from '@angular/core';

/** Moves the keyboard to a part of this page after the next drawing. Call it in a field. */
export function focusLater(): (selector: string) => void {
  const injector = inject(Injector);
  const page = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  return (selector) => {
    const find = () => {
      page.querySelector<HTMLElement>(selector)?.focus();
    };
    afterNextRender(find, { injector });
  };
}
