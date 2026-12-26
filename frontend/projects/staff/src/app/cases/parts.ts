import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Button, Card, PageHeading, SectionHeading } from 'ui';

/** The top of a page about cases. The buttons go inside. */
@Component({
  selector: 'hh-case-heading',
  imports: [PageHeading, RouterLink],
  template: `
    <header>
      <div>
        @if (back(); as link) {
          <a [routerLink]="link.to">{{ link.label }}</a>
        }
        <h1 hhPageHeading [class.below]="back()" [class.big]="big()">
          <bdi>{{ heading() }}</bdi>
        </h1>
        <p [class.close]="big()">{{ text() }}</p>
      </div>
      <ng-content />
    </header>
  `,
  styles: `
    :host {
      display: contents;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      justify-content: space-between;
      gap: 16px;
    }
    a {
      font-size: 15px;
    }
    .below {
      margin-top: 4px;
    }
    .big {
      font-size: 36px;
    }
    p {
      margin: 4px 0 0;
      color: var(--text-muted);
    }
    .close {
      margin: 0;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CaseHeading {
  readonly back = input<{ to: string; label: string } | null>(null);
  readonly heading = input.required<string>();
  readonly text = input('');
  readonly big = input(false);
}

/** A card that says why there is nothing here, and what to do. */
@Component({
  selector: 'hh-nothing',
  imports: [Card, SectionHeading],
  template: `
    <section hhCard>
      <div class="empty" role="status">
        <h2 hhSectionHeading>{{ heading() }}</h2>
        <div>{{ text() }}</div>
        <ng-content />
      </div>
    </section>
  `,
  styles: `
    :host {
      display: contents;
    }
    section {
      display: block;
      padding: 28px;
    }
    .empty {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 12px;
      max-width: 380px;
      margin: auto;
      padding: 60px 0;
      color: var(--text-muted);
      text-align: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Nothing {
  readonly heading = input.required<string>();
  readonly text = input.required<string>();
}

/** Loading, or it did not work. */
@Component({
  selector: 'hh-not-loaded',
  imports: [Button, CaseHeading, Nothing, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-case-heading
        [back]="back() ? { to: '/cases', label: t('cases.all') } : null"
        [heading]="heading()"
        [text]="t(failed() ? 'cases.failed.' + what() : 'cases.loading')"
      />
      @if (failed()) {
        <hh-nothing [heading]="t('cases.failed.' + what())" [text]="t('cases.failed.hint')">
          <button type="button" hhButton="primary" (click)="again.emit()">
            {{ t('beds.tryAgain') }}
          </button>
        </hh-nothing>
      }
    </ng-container>
  `,
  styles: ':host { display: contents; }',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NotLoaded {
  readonly heading = input.required<string>();
  readonly failed = input.required<boolean>();
  readonly what = input<'case' | 'page'>('case');
  readonly back = input(true);
  readonly again = output();
}
