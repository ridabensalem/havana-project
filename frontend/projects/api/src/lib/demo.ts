import { inject } from '@angular/core';
import { ActivatedRouteSnapshot, ResolveFn } from '@angular/router';
import { Api } from '../generated/api';
import { settings } from '../generated/functions';

/** Read before a sign-in page opens. The answer also brings the CSRF cookie. */
export const isDemo: ResolveFn<boolean> = async () => {
  try {
    return (await inject(Api).invoke(settings)).demo;
  } catch {
    return false; // Without a server, sign-in itself will explain the problem.
  }
};

/** For pages after sign-in. It only asks when someone wants an example, so pages open faster. */
export const isDraftInDemo: ResolveFn<boolean> = (route, state) =>
  route.queryParamMap.has('draft') && isDemo(route, state);

/**
 * `?draft=demo&state=wrong` shows an approved page with example data, for the design check.
 * It works only in demo mode, so nobody can send staff a link to a false set-up page.
 */
export function draftOf(route: ActivatedRouteSnapshot): { state: string | null } | null {
  const wanted = route.data['demo'] === true && route.queryParamMap.get('draft') === 'demo';
  return wanted ? { state: route.queryParamMap.get('state') } : null;
}
