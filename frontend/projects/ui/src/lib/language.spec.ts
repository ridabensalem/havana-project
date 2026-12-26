import { TestBed } from '@angular/core/testing';
import { ApplicationInitStatus } from '@angular/core';
import { TranslocoService } from '@jsverse/transloco';
import { Language, languageToStart, provideLanguages } from './language';

const visit = (search: string, languages: string[], kept?: string) =>
  ({
    location: { search },
    navigator: { languages },
    localStorage: { getItem: () => kept ?? null },
  }) as unknown as Window;

describe('the first language', () => {
  it('is the one of the browser, if we have it', () => {
    expect(languageToStart(visit('', ['de-DE', 'ar-EG', 'en']))).toBe('ar');
    expect(languageToStart(visit('', ['fr-CA']))).toBe('fr');
    expect(languageToStart(visit('', ['de']))).toBe('en');
  });

  it('is what someone chose before, and the address goes first', () => {
    expect(languageToStart(visit('', ['ar'], 'en'))).toBe('en');
    expect(languageToStart(visit('?lang=fr', ['ar'], 'en'))).toBe('fr');
    expect(languageToStart(visit('?lang=xx', ['ar'], 'nonsense'))).toBe('ar');
  });

  it('works when the browser forbids to store anything', () => {
    const strict = visit('', ['fr']);
    Object.defineProperty(strict, 'localStorage', {
      get: () => {
        throw new Error('no');
      },
    });
    expect(languageToStart(strict)).toBe('fr');
  });
});

describe('Language', () => {
  const text = (title: string, bed: string) => () => Promise.resolve({ default: { title, bed } });
  const failing = () => Promise.reject(new Error('no connection'));

  async function start(fr = text('Lits', 'Lit {{bed}}')): Promise<Language> {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: provideLanguages(
        { en: text('Beds', 'Bed {{bed}}'), ar: text('الأسرّة', 'سرير {{bed}}'), fr },
        () => 'en',
      ),
    });
    await TestBed.inject(ApplicationInitStatus).donePromise;
    return TestBed.inject(Language);
  }

  it('changes the words, the direction and the title, and remembers it', async () => {
    const language = await start();
    expect(await language.choose('ar', 'title')).toBe(true);
    expect(document.documentElement.dir).toBe('rtl');
    expect(document.documentElement.lang).toBe('ar');
    expect(document.title).toBe('الأسرّة');
    expect(localStorage.getItem('havana-language')).toBe('ar');
    expect(TestBed.inject(TranslocoService).translate('bed', { bed: '1-07' })).toBe(
      'سرير \u20681-07\u2069',
    );
    await language.choose('en', 'title');
    expect(document.documentElement.dir).toBe('ltr');
  });

  it('keeps the old language when the new one does not load', async () => {
    const language = await start(failing);
    expect(await language.choose('fr', 'title')).toBe(false);
    expect(language.current()).toBe('en');
    expect(localStorage.getItem('havana-language')).toBeNull();
  });
});
