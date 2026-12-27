import { inject } from '@angular/core';
import { ResolveFn, Routes } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { isDraftInDemo } from 'api';
import { Home } from './home';

const title =
  (key: string): ResolveFn<string> =>
  () =>
    inject(TranslocoService).translate(key);
const resolve = { demo: isDraftInDemo };

export const routes: Routes = [
  { path: '', component: Home, title: title('title.home'), resolve },
  {
    path: 'shifts/:code',
    title: title('title.shift'),
    resolve,
    loadComponent: () => import('./take-shift').then((m) => m.TakeShift),
  },
  {
    path: 'my-shifts',
    title: title('title.myShifts'),
    resolve,
    loadComponent: () => import('./my-shifts').then((m) => m.MyShiftsPage),
  },
  {
    path: 'give/:need',
    title: title('title.give'),
    resolve,
    loadComponent: () => import('./promise').then((m) => m.PromisePage),
  },
  {
    path: 'give-money',
    title: title('title.giveMoney'),
    resolve,
    loadComponent: () => import('./give-money').then((m) => m.GiveMoneyPage),
  },
  // Only for the build, which writes these two first pages as HTML. In the browser, /ar/ and
  // /fr/ are where all addresses of the language begin.
  { path: 'ar', component: Home, title: title('title.home') },
  { path: 'fr', component: Home, title: title('title.home') },
  { path: '**', redirectTo: '' },
];
