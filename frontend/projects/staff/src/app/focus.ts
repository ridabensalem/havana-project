import { afterNextRender, ElementRef, Injector } from '@angular/core';

type Find = () => ElementRef<HTMLElement> | undefined;

/** The button that was pressed is often gone. Keyboard users go on from this place. */
export function keepPlace(injector: Injector, find: Find): void {
  afterNextRender(
    () => {
      if (document.activeElement === document.body) find()?.nativeElement.focus();
    },
    { injector },
  );
}

/** On a phone the details are below the list, so choosing something goes there. */
export function showIfBelow(injector: Injector, find: Find, list: HTMLElement): void {
  afterNextRender(
    () => {
      const heading = find()?.nativeElement;
      if (!heading) return;
      if (heading.getBoundingClientRect().top < list.getBoundingClientRect().bottom) return;
      heading.focus({ preventScroll: true });
      (heading.closest('aside, [hhCard]') ?? heading).scrollIntoView({ block: 'start' });
    },
    { injector },
  );
}
