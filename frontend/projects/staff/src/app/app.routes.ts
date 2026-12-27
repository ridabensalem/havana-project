import { isDemo, isDraftInDemo } from 'api';
import { inject } from '@angular/core';
import { Routes } from '@angular/router';
import { TranslocoService } from '@jsverse/transloco';
import { PAGES, WELCOME } from './pages';
import { mayOpen, signedIn, toFirstPage } from './session';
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
  cases: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/case-list').then((m) => m.CaseList),
    },
    {
      path: 'open',
      title: title('cases.openAnother'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/open-another').then((m) => m.OpenAnother),
    },
    {
      path: 'start/:guest',
      title: title('cases.start'),
      loadComponent: () => import('./cases/start-plan').then((m) => m.StartPlan),
    },
    {
      path: ':id',
      title: title('cases.plan'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/case-plan').then((m) => m.CasePlanPage),
    },
    {
      path: ':id/change',
      title: title('cases.changePlan'),
      loadComponent: () => import('./cases/change-plan').then((m) => m.ChangePlanPage),
    },
    {
      path: ':id/papers',
      title: title('cases.papers'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/papers').then((m) => m.PapersPage),
    },
    {
      path: ':id/notes/new',
      title: title('cases.addNote'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/add-note').then((m) => m.AddNote),
    },
    {
      path: ':id/notes/:note',
      title: title('cases.changeNote'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/change-note').then((m) => m.ChangeNotePage),
    },
    {
      path: ':id/referrals/new',
      title: title('cases.makeReferral'),
      loadComponent: () => import('./cases/make-referral').then((m) => m.MakeReferral),
    },
    {
      path: ':id/referrals/:referral',
      title: title('cases.referral'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/referral').then((m) => m.ReferralPage),
    },
  ],
  kitchen: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./kitchen/kitchen').then((m) => m.KitchenPage),
    },
    {
      path: 'count',
      title: title('kitchen.count'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./kitchen/count-stock').then((m) => m.CountStock),
    },
    {
      path: 'delivery',
      title: title('kitchen.record'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./kitchen/record-delivery').then((m) => m.RecordDelivery),
    },
    {
      path: 'day/:date',
      title: title('kitchen.week'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./kitchen/plan-day').then((m) => m.PlanDay),
    },
  ],
  deliveries: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./kitchen/deliveries').then((m) => m.DeliveriesPage),
    },
  ],
  tonight: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cold-night/tonight').then((m) => m.TonightPage),
    },
    {
      path: 'ride',
      title: title('ride.heading'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cold-night/ride').then((m) => m.RidePage),
    },
    {
      path: 'extra-beds',
      title: title('extraBeds.heading'),
      loadComponent: () => import('./cold-night/extra-beds').then((m) => m.ExtraBedsPage),
    },
  ],
  homes: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./homes/homes').then((m) => m.HomesPage),
    },
    {
      path: 'new',
      title: title('homes.add'),
      loadComponent: () => import('./homes/home-form').then((m) => m.HomeFormPage),
    },
    {
      path: 'lived-in/:tenancy',
      title: title('atHome.title'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./homes/at-home').then((m) => m.AtHomePage),
    },
    {
      path: ':home',
      title: title('homes.about'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./homes/home').then((m) => m.HomePageView),
    },
    {
      path: ':home/change',
      title: title('homeForm.change'),
      loadComponent: () => import('./homes/home-form').then((m) => m.HomeFormPage),
    },
    {
      path: ':home/move-in/:application',
      title: title('moveIn.title'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./homes/move-in').then((m) => m.MoveInPage),
    },
  ],
  donations: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./donations/donations').then((m) => m.DonationsPage),
    },
    {
      path: 'new',
      title: title('donations.brought'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./donations/goods').then((m) => m.GoodsPage),
    },
  ],
  volunteers: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./volunteers/volunteers').then((m) => m.VolunteersPage),
    },
    {
      path: 'new',
      title: title('volunteers.publish'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./volunteers/publish-shift').then((m) => m.PublishShift),
    },
  ],
  audit: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./admin/audit').then((m) => m.AuditPage),
    },
  ],
  reports: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./reports/reports').then((m) => m.ReportsPage),
    },
    {
      path: 'next-nights',
      loadComponent: () => import('./reports/next-nights').then((m) => m.NextNightsPage),
    },
  ],
  people: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./admin/people').then((m) => m.PeoplePage),
    },
    {
      path: 'new',
      title: title('people.add'),
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./admin/add-person').then((m) => m.AddPerson),
    },
    {
      path: ':id',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./admin/person').then((m) => m.PersonPage),
    },
  ],
  shelters: [
    {
      path: '',
      loadComponent: () => import('./admin/shelters').then((m) => m.SheltersPage),
    },
    {
      path: 'new',
      title: title('shelters.add'),
      loadComponent: () => import('./admin/add-shelter').then((m) => m.AddShelter),
    },
    {
      path: ':slug',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./admin/shelter').then((m) => m.ShelterPage),
    },
  ],
  keeping: [
    {
      path: '',
      loadComponent: () => import('./admin/keeping').then((m) => m.KeepingPage),
    },
  ],
  'guest-data': [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./guest-data/guest-data').then((m) => m.GuestDataPage),
    },
  ],
  reminders: [
    {
      path: '',
      resolve: { demo: isDraftInDemo },
      loadComponent: () => import('./cases/reminders').then((m) => m.RemindersPage),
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
        path: 'new-password',
        title: title('ownPassword.heading'),
        loadComponent: () => import('./sign-in/own-password').then((m) => m.OwnPassword),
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
        path: 'language',
        title: title('language.heading'),
        loadComponent: () => import('./language').then((m) => m.LanguagePage),
      },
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
