import { draftOf } from 'api';
import { Formats } from 'ui';
import { computed, inject, Signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { Translate } from '../beds/sentences';

/** What most pages about cases need. Call it in a field of the page. */
export function casePage(timezone: () => string | undefined): {
  formats: Signal<Formats>;
  t: Translate;
  param: (name: string) => string;
  draft: { state: string | null } | null;
} {
  const transloco = inject(TranslocoService);
  const route = inject(ActivatedRoute).snapshot;
  return {
    formats: computed(() => new Formats(transloco.getActiveLang(), timezone() ?? 'UTC')),
    t: (key, values) => transloco.translate(key, values),
    param: (name) => route.paramMap.get(name) ?? '',
    draft: draftOf(route),
  };
}
