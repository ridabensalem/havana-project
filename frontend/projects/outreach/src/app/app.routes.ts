import { inject } from '@angular/core';
import { ResolveFn, Routes } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { isDemo, isDraftInDemo } from 'api';
import { Code } from './code';
import { Compare } from './compare';
import { ContactPage } from './contact';
import { shiftIsOpen } from './entrance';
import { ForgotPin, PinPage, pinIsNeeded } from './pin';
import { SignIn } from './sign-in';
import { SignOut } from './sign-out';
import { Tonight } from './tonight';

const title =
  (key: string): ResolveFn<string> =>
  () =>
    inject(TranslocoService).translate(`title.${key}`);

const resolve = { demo: isDraftInDemo };

/** Every page is loaded at once, because later there may be no connection. */
export const routes: Routes = [
  { path: 'sign-in', component: SignIn, title: title('signIn'), resolve: { demo: isDemo } },
  { path: 'sign-in/code', component: Code, title: title('signIn') },
  { path: 'pin', component: PinPage, title: title('pin'), resolve, canActivate: [pinIsNeeded] },
  {
    path: 'pin/forgot',
    component: ForgotPin,
    title: title('pin'),
    resolve,
    canActivate: [pinIsNeeded],
  },
  {
    path: '',
    canActivateChild: [shiftIsOpen],
    children: [
      { path: '', component: Tonight, title: title('tonight'), resolve },
      { path: 'contacts/new', component: ContactPage, title: title('contact'), resolve },
      { path: 'contacts/:id', component: ContactPage, title: title('contact'), resolve },
      { path: 'contacts/:id/compare', component: Compare, title: title('contact'), resolve },
      { path: 'sign-out', component: SignOut, title: title('signOut'), resolve },
    ],
  },
  { path: '**', redirectTo: '' },
];
