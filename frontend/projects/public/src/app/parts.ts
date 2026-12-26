import { ChangeDetectionStrategy, Component, DOCUMENT, inject, input, output } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, keepLanguage, Language, LanguageCode, LANGUAGES, Logo } from 'ui';
import { addressIn } from './language';

@Component({
  selector: 'hh-site-header',
  imports: [Logo, RouterLink, TranslocoDirective],
  template: `
    <header *transloco="let t">
      <hh-logo>{{ t('name') }}</hh-logo>
      <nav [attr.aria-label]="t('menu.main')">
        <a routerLink="/" fragment="needs">{{ t('menu.give') }}</a>
        <a routerLink="/" fragment="shifts">{{ t('menu.volunteer') }}</a>
        <a routerLink="/" fragment="receipt">{{ t('menu.gift') }}</a>
      </nav>
      <div class="languages" role="group" [attr.aria-label]="t('language')">
        @for (language of others; track language.code) {
          <a
            [href]="address(language.code)"
            [lang]="language.code"
            [attr.hreflang]="language.code"
            (click)="keep(language.code)"
            >{{ language.name }}</a
          >
        }
      </div>
    </header>
  `,
  styles: `
    :host {
      display: block;
      background: var(--night);
      color: var(--surface);
    }
    :host(.alone) {
      padding-bottom: 20px;
    }
    header {
      box-sizing: border-box;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px 28px;
      width: 100%;
      max-width: 1200px;
      margin: 0 auto;
      padding: 20px 32px 0;
    }
    hh-logo {
      margin-inline-end: auto;
    }
    nav {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 24px;
    }
    a {
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      color: var(--surface);
    }
    /* In Arabic letters on an English page too. */
    a[lang='ar'] {
      font-family: var(--font-arabic);
    }
    .languages {
      display: flex;
      gap: 18px;
    }
    nav a:hover {
      color: var(--lit);
    }
  `,
  host: { '[class.alone]': 'alone()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SiteHeader {
  private readonly router = inject(Router);
  private readonly window = inject(DOCUMENT).defaultView;
  /** Without the large picture below it. */
  readonly alone = input(false);
  private readonly here = inject(Language).current();
  protected readonly others = LANGUAGES.filter(({ code }) => code !== this.here);

  /** The same page, with the key of a volunteer if there is one. */
  protected address(code: LanguageCode): string {
    return addressIn(code, this.router.url);
  }

  protected keep(code: LanguageCode): void {
    keepLanguage(this.window, code);
  }
}

/** Every page except the first one. */
@Component({
  selector: 'hh-site-page',
  imports: [RouterLink, SiteHeader],
  template: `
    <hh-site-header [alone]="true" />
    <main>
      <header>
        @if (back(); as link) {
          <a routerLink="/" [fragment]="link.to">{{ link.label }}</a>
        }
        <h1 tabindex="-1">{{ heading() }}</h1>
        <p>{{ text() }}</p>
      </header>
      <ng-content />
    </main>
  `,
  styles: `
    :host {
      display: contents;
    }
    main {
      box-sizing: border-box;
      display: flex;
      flex: 1 0 auto;
      flex-direction: column;
      gap: 24px;
      width: 100%;
      max-width: 1200px;
      margin: 0 auto;
      padding: 48px 32px 72px;
    }
    a {
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      font-size: 16px;
    }
    h1 {
      margin: 0;
      font-family: var(--font-title);
      font-weight: 700;
      font-size: 36px;
      line-height: 1.15;
      letter-spacing: -0.01em;
    }
    h1:focus {
      outline: none;
    }
    p {
      max-width: 620px;
      margin: 8px 0 0;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SitePage {
  readonly back = input<{ to: 'needs' | 'shifts'; label: string } | null>(null);
  readonly heading = input.required<string>();
  readonly text = input('');
}

/** Something did not load. */
@Component({
  selector: 'hh-not-loaded',
  imports: [Button, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <p>
        <strong>{{ text() }}</strong> {{ t('checkConnection') }}
      </p>
      <button type="button" hhButton="secondary" (click)="again.emit()">
        {{ t('tryAgain') }}
      </button>
    </ng-container>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 12px;
    }
    p {
      margin: 0;
      font-size: 20px;
    }
  `,
  host: { role: 'alert' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NotLoaded {
  readonly text = input.required<string>();
  readonly again = output();
}

/** The demo has no mail server. It shows the link here and says so. */
@Component({
  selector: 'hh-demo-link',
  imports: [RouterLink, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <strong>{{ t('demo.noEmail') }}</strong>
      <span>{{ t('demo.byEmail') }}</span>
      <a routerLink="/my-shifts" [fragment]="key()">{{ t('demo.open') }}</a>
    </ng-container>
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 12px 14px;
      border: 2px dashed var(--lit-frame);
      border-radius: var(--radius-control);
    }
    span {
      color: var(--text-soft);
      font-size: 14px;
    }
    a {
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      font-weight: 700;
    }
  `,
  host: { role: 'status' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DemoLink {
  /** `/my-shifts#key` */
  readonly link = input.required<string>();
  protected key(): string {
    return this.link().split('#')[1] ?? '';
  }
}
