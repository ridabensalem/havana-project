import { inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';

/** Shows one state of a static page, such as `?state=wrong`. Goes away when login is connected. */
export function previewState(): string | null {
  return inject(ActivatedRoute).snapshot.queryParamMap.get('state');
}
