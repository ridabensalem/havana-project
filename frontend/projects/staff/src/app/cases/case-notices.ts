import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { Api, background, caseNotices, Notice, seeCaseNotice, settings } from 'api';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';
import { Button } from 'ui';
import { inTime } from '../answers';
import { Formats } from '../formats';
import { Sending } from '../sending';

const LOOK_EVERY = 15_000;

/** Tells the manager and the case team who opened a case with a reason, on every page. */
@Component({
  selector: 'hh-case-notices',
  imports: [Button, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <div class="all" role="status">
        @for (notice of notices(); track notice.id) {
          <div class="notice">
            <span
              ><strong>{{
                t('cases.notice.opened', {
                  staff: notice.staff,
                  guest: notice.guest,
                  when: when(notice),
                })
              }}</strong
              ><br />{{ t('cases.notice.reason', { reason: notice.reason }) }}</span
            >
            <button
              type="button"
              hhButton="secondary"
              [attr.aria-disabled]="sending.busy() || null"
              (click)="seen(notice)"
            >
              {{ t('cases.notice.seen') }}
            </button>
          </div>
        }
      </div>
    </ng-container>
  `,
  styles: `
    :host,
    .all {
      display: contents;
    }
    .notice {
      box-sizing: border-box;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 14px 22px;
      border: 2px dashed var(--lit-frame);
      border-radius: var(--radius-card);
      background: var(--surface);
    }
    span {
      flex: 1 1 400px;
      overflow-wrap: anywhere;
    }
    @media print {
      .all {
        display: none;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CaseNotices {
  private readonly api = inject(Api);
  private readonly transloco = inject(TranslocoService);
  protected readonly sending = new Sending();
  protected readonly notices = signal<readonly Notice[]>([]);
  private posed = false;

  constructor() {
    const router = inject(Router);
    const timer = setInterval(() => void this.look(), LOOK_EVERY);
    router.events
      .pipe(
        filter((event) => event instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe({
        next: () => void this.look(),
        complete: () => {
          clearInterval(timer);
        },
      });
    const query = router.parseUrl(router.url).queryParamMap;
    if (query.get('draft') === 'demo' && query.get('state') === 'manager-told') void this.pose();
    else void this.look();
  }

  protected when(notice: Notice): string {
    return new Formats(this.transloco.getActiveLang(), notice.timezone).time(notice.at);
  }

  protected async seen({ id }: Notice): Promise<void> {
    const saved = await this.sending.run(() => this.api.invoke(seeCaseNotice, { access_id: id }));
    if (saved) this.notices.update((all) => all.filter((notice) => notice.id !== id));
    else await this.look();
  }

  private async look(): Promise<void> {
    if (this.posed) return;
    try {
      const { notices } = await inTime(this.api.invoke(caseNotices, {}, background()));
      if (!this.posed) this.notices.set(notices);
    } catch {
      // The page itself says when there is no connection. The notices come with the next look.
    }
  }

  private async pose(): Promise<void> {
    const { demo } = await this.api.invoke(settings);
    if (!demo) return;
    this.posed = true;
    this.notices.set([(await import('./example')).NOTICE]);
  }
}
