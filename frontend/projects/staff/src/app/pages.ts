import { Role } from 'api';
import { IconName } from 'ui';

/** Who works with beds and sees who sleeps where. */
export const BED_ROLES: readonly Role[] = ['intake_worker', 'shelter_manager'];

export interface Page {
  path: string;
  /** Translation key of the name in the menu. */
  label: string;
  icon: IconName;
  roles: readonly Role[];
}

/**
 * Every page of the staff console and who sees it in the menu, in menu order.
 * This only decides what to show. The API decides what a role may read or change.
 */
export const PAGES: readonly Page[] = [
  { path: 'tonight', label: 'menu.tonight', icon: 'snow', roles: ['shelter_manager'] },
  { path: 'beds', label: 'menu.beds', icon: 'bed', roles: BED_ROLES },
  { path: 'guests/new', label: 'menu.newGuest', icon: 'person', roles: ['intake_worker'] },
  {
    path: 'arrivals',
    label: 'menu.arrivals',
    icon: 'door',
    roles: BED_ROLES,
  },
  { path: 'cases', label: 'menu.cases', icon: 'plan', roles: ['case_worker'] },
  { path: 'homes', label: 'menu.homes', icon: 'home', roles: ['case_worker'] },
  { path: 'reminders', label: 'menu.reminders', icon: 'clock', roles: ['case_worker'] },
  {
    path: 'kitchen',
    label: 'menu.kitchen',
    icon: 'pot',
    roles: ['kitchen_lead', 'shelter_manager'],
  },
  {
    path: 'volunteers',
    label: 'menu.volunteers',
    icon: 'volunteers',
    roles: ['shelter_manager'],
  },
  { path: 'donations', label: 'menu.donations', icon: 'gift', roles: ['shelter_manager'] },
  { path: 'audit', label: 'menu.audit', icon: 'eye', roles: ['auditor'] },
  {
    path: 'reports',
    label: 'menu.reports',
    icon: 'chart',
    roles: ['shelter_manager', 'organisation_admin', 'auditor'],
  },
  { path: 'people', label: 'menu.people', icon: 'volunteers', roles: ['organisation_admin'] },
  { path: 'shelters', label: 'menu.shelters', icon: 'home', roles: ['organisation_admin'] },
  { path: 'keeping', label: 'menu.keeping', icon: 'clock', roles: ['organisation_admin'] },
  { path: 'guest-data', label: 'menu.guestData', icon: 'person', roles: ['shelter_manager'] },
  { path: 'deliveries', label: 'menu.deliveries', icon: 'box', roles: ['kitchen_lead'] },
];

/** For roles whose own pages come in a later step. */
export const WELCOME = 'welcome';

export function pagesFor(roles: readonly Role[]): readonly Page[] {
  return PAGES.filter((page) => page.roles.some((role) => roles.includes(role)));
}

export function firstPageFor(roles: readonly Role[]): string {
  return '/' + (pagesFor(roles)[0]?.path ?? WELCOME);
}
