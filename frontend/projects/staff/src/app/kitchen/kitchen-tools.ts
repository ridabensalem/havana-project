import { inject, Injectable, Signal, signal } from '@angular/core';
import { Api, kitchen, Kitchen, Role } from 'api';
import { Translate } from '../beds/sentences';
import { casePage } from '../cases/page';
import { Fetched } from '../fetched';
import { Formats } from '../formats';
import { Session } from '../session';

const KITCHEN_ROLES: readonly Role[] = ['kitchen_lead', 'shelter_manager'];

/** What was just saved on another page. The kitchen page says it once. */
@Injectable({ providedIn: 'root' })
export class KitchenNews {
  private text: { key: string; values: Record<string, string | number> } | null = null;

  tell(key: string, values: Record<string, string | number> = {}): void {
    this.text = { key, values };
  }

  take() {
    const text = this.text;
    this.text = null;
    return text;
  }
}

/** The shelter whose kitchen this is. The design has no way to choose, so it is the first. */
export function kitchenSite(): { api: Api; site: string } {
  return { api: inject(Api), site: inject(Session).firstSite(KITCHEN_ROLES) };
}

/** What the pages that show the kitchen need. Call it in a field of the page. */
export function kitchenPage(): {
  api: Api;
  site: string;
  page: Fetched<Kitchen>;
  formats: Signal<Formats>;
  t: Translate;
  param: (name: string) => string;
  draft: { state: string | null } | null;
  /** True after the example of the design check is on the page. */
  posed: ReturnType<typeof signal<boolean>>;
} {
  const { api, site } = kitchenSite();
  const page = new Fetched<Kitchen>((context) => api.invoke(kitchen, { slug: site }, context));
  return {
    api,
    site,
    page,
    posed: signal(false),
    ...casePage(() => page.data()?.site.timezone),
  };
}
