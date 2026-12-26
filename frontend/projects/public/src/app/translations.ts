import { DOCUMENT, inject } from '@angular/core';
import { provideLanguages } from 'ui';
import { languageOf } from './language';

/** Here the address says which language it is, not the browser. */
export const provideTranslations = () =>
  provideLanguages(
    {
      en: () => import('../i18n/en.json'),
      ar: () => import('../i18n/ar.json'),
      fr: () => import('../i18n/fr.json'),
    },
    () => languageOf(inject(DOCUMENT).location.pathname),
  );
