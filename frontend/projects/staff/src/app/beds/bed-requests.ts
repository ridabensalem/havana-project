import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import {
  Api,
  background,
  BedRequest,
  bedRequests,
  inTime,
  noBedTonight,
  Sending,
  settings,
} from 'api';
import { filter } from 'rxjs';
import { Button, Formats } from 'ui';
import { BoardNews } from './board-news';

const LOOK_EVERY = 15_000;

/** An outreach team asks for a bed. Holding one answers it, and so does "No bed tonight". */
@Component({
  selector: 'hh-bed-requests',
  imports: [Button, TranslocoDirective],
  template: `
    <div class="all" role="status" *transloco="let t">
      @for (request of requests(); track request.id) {
        <div class="notice">
          <span
            ><strong>{{
              t(request.team ? 'beds.request.asks' : 'beds.request.asksAlone', {
                team: request.team,
                name: request.name,
              })
            }}</strong
            ><br />{{
              t('beds.request.where', { place: request.place, time: time(request) })
            }}</span
          >
          <button
            type="button"
            hhButton="secondary"
            [attr.aria-label]="t('beds.request.noBedFor', { name: request.name })"
            [attr.aria-disabled]="sending.busy() || null"
            (click)="refuse(request)"
          >
            {{ t('beds.request.noBed') }}
          </button>
        </div>
      }
    </div>
  `,
  styleUrl: '../admin/phone-notices.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BedRequestNotices {
  private readonly api = inject(Api);
  private readonly transloco = inject(TranslocoService);
  protected readonly sending = new Sending();
  protected readonly requests = signal<readonly BedRequest[]>([]);
  private posed = false;

  constructor() {
    const router = inject(Router);
    const timer = setInterval(() => void this.look(), LOOK_EVERY);
    router.events
      .pipe(
        filter((event) => event instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe({ next: () => void this.look(), complete: () => clearInterval(timer) });
    inject(BoardNews)
      .changed.pipe(takeUntilDestroyed())
      .subscribe(() => void this.look());
    const query = router.parseUrl(router.url).queryParamMap;
    if (query.get('draft') === 'demo' && query.get('state') === 'outreach-asked') void this.pose();
    else void this.look();
  }

  protected time(request: BedRequest): string {
    return new Formats(this.transloco.getActiveLang(), request.timezone).time(request.met_at);
  }

  protected async refuse({ id }: BedRequest): Promise<void> {
    if (this.posed) return;
    const saved = await this.sending.run(() => this.api.invoke(noBedTonight, { ask_id: id }));
    if (saved) this.requests.update((all) => all.filter((request) => request.id !== id));
    await this.look();
  }

  private async look(): Promise<void> {
    if (this.posed) return;
    try {
      const { requests } = await inTime(this.api.invoke(bedRequests, {}, background()));
      if (!this.posed) this.requests.set(requests);
    } catch {
      // The page itself says when there is no connection. The requests come with the next look.
    }
  }

  private async pose(): Promise<void> {
    const { demo } = await this.api.invoke(settings);
    if (!demo) return;
    this.posed = true;
    this.requests.set([
      {
        id: 'example',
        team: 'Team Station',
        name: 'Woman, red scarf',
        place: 'Bus station',
        met_at: '2026-12-25T18:34:00Z',
        timezone: 'UTC',
      },
    ]);
  }
}
