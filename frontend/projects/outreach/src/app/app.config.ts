import { provideHttpClient, withInterceptors, withXsrfConfiguration } from '@angular/common/http';
import { ApplicationConfig, isDevMode, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideRouter } from '@angular/router';
import { provideServiceWorker } from '@angular/service-worker';
import { markBackground, traced } from 'api';
import { routes } from './app.routes';
import { provideTranslations } from './translations';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideHttpClient(
      withInterceptors([markBackground, traced]),
      withXsrfConfiguration({ cookieName: '__Host-csrf', headerName: 'X-CSRFToken' }),
    ),
    provideRouter(routes),
    provideTranslations(),
    provideServiceWorker('ngsw-worker.js', {
      enabled: !isDevMode(),
      scope: '/outreach/',
      registrationStrategy: 'registerImmediately',
    }),
  ],
};
