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
  {
    path: 'sign-in/code',
    title: title('code.pageTitle'),
    loadComponent: () => import('./sign-in/code').then((m) => m.Code),
  },
  {
    path: 'sign-in/set-up',
    title: title('setUp.pageTitle'),
    loadComponent: () => import('./sign-in/set-up').then((m) => m.SetUp),
  },
  {
    path: 'sign-in/recovery-codes',
    title: title('saveCodes.pageTitle'),
    loadComponent: () => import('./sign-in/save-codes').then((m) => m.SaveCodes),
  },
  {
    path: 'beds',
    title: title('menu.beds'),
    loadComponent: () => import('./not-ready/not-ready').then((m) => m.NotReady),
  },
  { path: '', pathMatch: 'full', redirectTo: 'sign-in' },
];
