import { LanguageCode } from 'ui';

/** Arabic is under /ar/ and French under /fr/, so each has an address that people can share. */
const OWN_ADDRESS = /^\/(ar|fr)(?=\/|$)/;

export function languageOf(path: string): LanguageCode {
  return (OWN_ADDRESS.exec(path)?.[1] as LanguageCode | undefined) ?? 'en';
}

/** Where every address of this language begins. */
export const startOf = (code: LanguageCode) => (code === 'en' ? '/' : `/${code}/`);

/** The same page in another language: /shifts/x becomes /ar/shifts/x. */
export function addressIn(code: LanguageCode, path: string): string {
  const page = path.replace(OWN_ADDRESS, '').replace(/^\//, '');
  return startOf(code) + page;
}
