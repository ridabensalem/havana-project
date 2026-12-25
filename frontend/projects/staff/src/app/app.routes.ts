import { inject } from '@angular/core';
import { Routes } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { PAGES, WELCOME } from './pages';
import { mayOpen, signedIn, toFirstPage } from './session';
import { isDemo } from './settings';
import { newRecoveryCodes, SaveCodes } from './sign-in/save-codes';
import { phoneToSetUp, SetUp } from './sign-in/set-up';

const title = (key: string) => () => inject(TranslocoService).translate<string>(key);
const notReady = () => import('./not-ready/not-ready').then((m) => m.NotReady);

export const routes: Routes = [
  {
    path: 'sign-in',
    resolve: { demo: isDemo },
    children: [
      {
        path: '',
        pathMatch: 'full',
        title: title('signIn.pageTitle'),
        loadComponent: () => import('./sign-in/sign-in').then((m) => m.SignIn),
      },
      {
        path: 'code',
        title: title('code.pageTitle'),
        loadComponent: () => import('./sign-in/code').then((m) => m.Code),
      },
      {
        path: 'set-up',
        title: title('setUp.pageTitle'),
        resolve: { phone: phoneToSetUp },
        component: SetUp,
      },
      {
        path: 'recovery-codes',
        title: title('saveCodes.pageTitle'),
        resolve: { codes: newRecoveryCodes },
        component: SaveCodes,
      },
    ],
  },
  {
    path: '',
    canActivate: [signedIn],
    loadComponent: () => import('./layout').then((m) => m.Layout),
    children: [
      { path: '', pathMatch: 'full', canActivate: [toFirstPage], children: [] },
      // Steps 5 to 16 replace these one by one with the real pages.
      ...PAGES.map((page) => ({
        path: page.path,
        title: title(page.label),
        canActivate: [mayOpen(page)],
        data: { label: page.label },
        children: [
          { path: '', loadComponent: notReady },
          { path: ':id', loadComponent: notReady },
        ],
      })),
      {
        path: WELCOME,
        title: title('menu.welcome'),
        data: { label: 'menu.welcome' },
        loadComponent: notReady,
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
