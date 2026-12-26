import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { Api, background, inTime, PhoneNotice, phoneNotices, sawPhoneNotice, Sending } from 'api';
import { filter } from 'rxjs';
import { Button, Formats } from 'ui';

/** Tells the manager that an admin gave someone of their shelter a new way to sign in. */
@Component({
  selector: 'hh-phone-notices',
  imports: [Button, TranslocoDirective],
  template: `
    <div class="all" role="status" *transloco="let t">
      @for (notice of notices(); track notice.id) {
        <div class="notice">
          <span
            ><strong>{{
              t('people.notice', { by: notice.by, name: notice.name, day: day(notice) })
            }}</strong
            ><br />{{ t('people.noticeHow', { how: notice.how }) }}</span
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
  `,
  styleUrl: './phone-notices.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PhoneNotices {
  private readonly api = inject(Api);
  private readonly transloco = inject(TranslocoService);
  protected readonly sending = new Sending();
  protected readonly notices = signal<readonly PhoneNotice[]>([]);

  constructor() {
    inject(Router)
      .events.pipe(
        filter((event) => event instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe(() => void this.look());
    void this.look();
  }

  protected day(notice: PhoneNotice): string {
    return new Formats(this.transloco.getActiveLang(), 'UTC').dayOfMonth(notice.at);
  }

  protected async seen({ id }: PhoneNotice): Promise<void> {
    await this.sending.run(() => this.api.invoke(sawPhoneNotice, { notice_id: id }));
    await this.look();
  }

  private async look(): Promise<void> {
    try {
      this.notices.set((await inTime(this.api.invoke(phoneNotices, {}, background()))).notices);
    } catch {
      // The notices come with the next page.
    }
  }
}
