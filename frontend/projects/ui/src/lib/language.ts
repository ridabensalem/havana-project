import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DOCUMENT,
  EnvironmentProviders,
  inject,
  Injectable,
  InjectionToken,
  Injector,
  input,
  isDevMode,
  output,
  provideAppInitializer,
  Provider,
} from '@angular/core';
import { Title } from '@angular/platform-browser';
import {
  DefaultTranspiler,
  provideTransloco,
  provideTranslocoTranspiler,
  Translation,
  TranslocoLoader,
  TranslocoService,
} from '@jsverse/transloco';
import { firstValueFrom } from 'rxjs';
import { fill, isRightToLeft } from './fill';

export type LanguageCode = 'en' | 'ar' | 'fr';

/** Each language in its own words, so that everyone finds theirs. */
export const LANGUAGES: readonly { code: LanguageCode; name: string }[] = [
  { code: 'en', name: 'English' },
  { code: 'ar', name: 'العربية' },
  { code: 'fr', name: 'Français' },
];
const KEPT_AS = 'havana-language';

export function toLanguage(text: string | null | undefined): LanguageCode | null {
  const code = text?.slice(0, 2).toLowerCase();
  return LANGUAGES.find((language) => language.code === code)?.code ?? null;
}

/** What someone chose here before. A browser may forbid to look. */
export function keptLanguage(window: Window | null): LanguageCode | null {
  try {
    return toLanguage(window?.localStorage.getItem(KEPT_AS));
  } catch {
    return null;
  }
}

export function keepLanguage(window: Window | null, code: LanguageCode): void {
  try {
    window?.localStorage.setItem(KEPT_AS, code);
  } catch {
    // The words change all the same. They are only not remembered.
  }
}

/** The first language of the phone or browser that we have. */
export function browserLanguage(window: Window | null): LanguageCode | null {
  for (const wanted of window?.navigator.languages ?? []) {
    const code = toLanguage(wanted);
    if (code) return code;
  }
  return null;
}

/** `?lang=ar`, then the choice made here before, then the language of the browser. */
export function languageToStart(window: Window | null): LanguageCode {
  const asked = new URLSearchParams(window?.location.search ?? '').get('lang');
  return toLanguage(asked) ?? keptLanguage(window) ?? browserLanguage(window) ?? 'en';
}

type Files = Record<LanguageCode, () => Promise<{ default: object }>>;
const FILES = new InjectionToken<Files>('the texts of this app');

@Injectable()
class BundledTexts implements TranslocoLoader {
  private readonly files = inject(FILES);
  async getTranslation(language: string): Promise<Translation> {
    return (await this.files[toLanguage(language) ?? 'en']()).default as Translation;
  }
}

/** Knows plurals, and keeps bed numbers in order in Arabic. */
@Injectable()
class Texts extends DefaultTranspiler {
  private readonly injector = inject(Injector);
  override transpile(parts: Parameters<DefaultTranspiler['transpile']>[0]): unknown {
    if (typeof parts.value !== 'string') return super.transpile(parts);
    // The service itself needs this class, so ask for it late.
    const language = this.injector.get(TranslocoService).getActiveLang();
    return fill(parts.value, parts.params ?? {}, language);
  }
}

@Injectable({ providedIn: 'root' })
export class Language {
  private readonly transloco = inject(TranslocoService);
  private readonly document = inject(DOCUMENT);
  private readonly title = inject(Title);
  /** Follow this, and dates change together with the words. */
  readonly current = computed(() => toLanguage(this.transloco.activeLang()) ?? 'en');

  async use(code: LanguageCode): Promise<void> {
    await firstValueFrom(this.transloco.load(code));
    this.transloco.setActiveLang(code);
    this.document.documentElement.lang = code;
    this.document.documentElement.dir = isRightToLeft(code) ? 'rtl' : 'ltr';
  }

  /** Someone chose it. False when the words could not be loaded, and then nothing changes. */
  async choose(code: LanguageCode, titleKey: string): Promise<boolean> {
    try {
      await this.use(code);
    } catch {
      return false;
    }
    keepLanguage(this.document.defaultView, code);
    this.title.setTitle(this.transloco.translate(titleKey));
    return true;
  }
}

/** Loads the first language before the app starts, so no page ever shows a key. */
export function provideLanguages(
  files: Files,
  start: () => LanguageCode = () => languageToStart(inject(DOCUMENT).defaultView),
): (Provider | EnvironmentProviders)[] {
  return [
    { provide: FILES, useValue: files },
    provideTransloco({
      config: {
        availableLangs: LANGUAGES.map(({ code }) => code),
        defaultLang: 'en',
        reRenderOnLangChange: true,
        prodMode: !isDevMode(),
      },
      loader: BundledTexts,
    }),
    provideTranslocoTranspiler(Texts),
    provideAppInitializer(() => {
      const language = inject(Language);
      // An app in English is better than no app.
      return language.use(start()).catch(() => language.use('en'));
    }),
  ];
}

/** The three languages beside the logo on a sign-in page. */
@Component({
  selector: 'hh-languages',
  template: `
    @for (language of languages; track language.code) {
      <button
        type="button"
        [lang]="language.code"
        [attr.aria-current]="language.code === current() || null"
        (click)="chosen.emit(language.code)"
      >
        {{ language.name }}
      </button>
    }
  `,
  styles: `
    :host {
      display: flex;
      flex-wrap: wrap;
      gap: 0 14px;
      margin-inline-start: auto;
    }
    button {
      display: inline-flex;
      align-items: center;
      min-height: 32px;
      padding: 0;
      border: 0;
      background: none;
      color: var(--ground);
      font: inherit;
      font-size: 15px;
      text-decoration: underline;
      white-space: nowrap;
      cursor: pointer;
    }
    button[aria-current] {
      color: var(--surface);
      font-weight: 700;
      text-decoration: none;
    }
    button:lang(ar) {
      font-family: var(--font-arabic);
    }
  `,
  host: { role: 'group', '[attr.aria-label]': 'label()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Languages {
  readonly label = input.required<string>();
  readonly chosen = output<LanguageCode>();
  protected readonly languages = LANGUAGES;
  protected readonly current = inject(Language).current;
}
