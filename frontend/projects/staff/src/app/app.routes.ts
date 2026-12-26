import { inject } from '@angular/core';
import { Routes } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { PAGES, WELCOME } from './pages';
import { mayOpen, signedIn, toFirstPage } from './session';
import { isDemo, isDraftInDemo } from './settings';
import { newRecoveryCodes, SaveCodes } from './sign-in/save-codes';
import { phoneToSetUp, SetUp } from './sign-in/set-up';

const title = (key: string) => () => inject(TranslocoService).translate<string>(key);
const notReady = () => import('./not-ready/not-ready').then((m) => m.NotReady);

/** The pages that are built. */
const READY: Partial<Record<string, Routes>> = {
  beds: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./beds/beds').then((m) => m.Beds),
    },
  ],
  arrivals: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./arrivals/arrivals').then((m) => m.ArrivalsPage),
    },
  ],
  'guests/new': [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./guests/new-guest').then((m) => m.NewGuest),
    },
  ],
};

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
        children: READY[page.path] ?? [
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
