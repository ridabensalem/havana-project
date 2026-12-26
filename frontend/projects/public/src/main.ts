import { bootstrapApplication } from '@angular/platform-browser';
import { browserLanguage, keptLanguage } from 'ui';
import { appConfig } from './app/app.config';
import { App } from './app/app';
import { addressIn, languageOf } from './app/language';

const { pathname, search, hash } = location;
const wanted = keptLanguage(window) ?? browserLanguage(window) ?? 'en';
if (languageOf(pathname) === 'en' && wanted !== 'en') {
  // The first visit opens in the language of the phone. "English" on the page brings it back.
  location.replace(addressIn(wanted, pathname) + search + hash);
} else {
  bootstrapApplication(App, appConfig).catch((err) => console.error(err));
}
