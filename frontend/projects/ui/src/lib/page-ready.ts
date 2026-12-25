import { afterNextRender, DOCUMENT, effect, inject, Injector } from '@angular/core';

/**
 * Says that a page shows its first data, by setting `data-ready` on `<html>`.
 * The design check waits for it. Call it in the constructor of a page without data.
 */
export function markReadyAfterRender(): void {
  const root = inject(DOCUMENT).documentElement;
  afterNextRender(() => {
    root.dataset['ready'] = 'true';
  });
}

/** For a page with data: the same, once `isShown` is true. Call it in the constructor. */
export function markReadyWhen(isShown: () => boolean): void {
  const root = inject(DOCUMENT).documentElement;
  const injector = inject(Injector);
  const waiting = effect(() => {
    if (!isShown()) return;
    waiting.destroy();
    afterNextRender(() => (root.dataset['ready'] = 'true'), { injector });
  });
}
