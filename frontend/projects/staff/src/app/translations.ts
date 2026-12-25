import {
  EnvironmentProviders,
  inject,
  Injectable,
  isDevMode,
  provideAppInitializer,
} from '@angular/core';
import {
  provideTransloco,
  Translation,
  TranslocoLoader,
  TranslocoService,
} from '@jsverse/transloco';
import { firstValueFrom } from 'rxjs';

const LANGUAGES: Record<string, () => Promise<{ default: Translation }>> = {
  en: () => import('../i18n/en.json'),
};

@Injectable({ providedIn: 'root' })
export class BundledTranslations implements TranslocoLoader {
  async getTranslation(language: string): Promise<Translation> {
    const load = LANGUAGES[language];
    if (!load) throw new Error(`No translation for ${language}`);
    return (await load()).default;
  }
}

/** Loads the first language before the app starts, so no page ever shows a key. */
export function provideTranslations(): EnvironmentProviders[] {
  return [
    ...provideTransloco({
      config: {
        availableLangs: Object.keys(LANGUAGES),
        defaultLang: 'en',
        reRenderOnLangChange: true,
        prodMode: !isDevMode(),
      },
      loader: BundledTranslations,
    }),
    provideAppInitializer(() => firstValueFrom(inject(TranslocoService).load('en'))),
  ];
}
