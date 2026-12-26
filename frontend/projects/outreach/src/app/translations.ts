import { provideLanguages } from 'ui';

/** Each language is a file of its own, loaded when someone needs it. All three are stored for use without a connection. */
export const provideTranslations = () =>
  provideLanguages({
    en: () => import('../i18n/en.json'),
    ar: () => import('../i18n/ar.json'),
    fr: () => import('../i18n/fr.json'),
  });
