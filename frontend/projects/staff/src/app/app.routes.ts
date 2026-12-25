import { inject } from '@angular/core';
import { Routes } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';

const title = (key: string) => () => inject(TranslocoService).translate<string>(key);

export const routes: Routes = [
  {
    path: 'sign-in',
    title: title('signIn.pageTitle'),
    loadComponent: () => import('./sign-in/sign-in').then((m) => m.SignIn),
  },
  { path: '', pathMatch: 'full', redirectTo: 'sign-in' },
];
