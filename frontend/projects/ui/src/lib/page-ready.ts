import { afterNextRender, inject, DOCUMENT } from '@angular/core';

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
