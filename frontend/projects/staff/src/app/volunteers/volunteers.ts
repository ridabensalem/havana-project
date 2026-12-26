import {
  afterNextRender,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  inject,
  Injectable,
  Injector,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  cancelShift,
  PersonOnShift,
  sawSkill,
  Sending,
  ShiftCancelled,
  SiteShift,
  siteShifts,
  SiteShifts,
} from 'api';
import { Button, Card, markReadyWhen, Message, SectionHeading } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading, Nothing } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { Session } from '../session';

/** What was just published. The list says it once. */
@Injectable({ providedIn: 'root' })
export class ShiftNews {
  name = '';

  take(): string {
    const name = this.name;
    this.name = '';
    return name;
  }
}

/** Coming shifts, who comes, and whose papers a manager must still see. */
@Component({
  selector: 'hh-volunteers',
  imports: [
    Button,
    Card,
    CaseHeading,
    KitchenNotLoaded,
    Message,
    Nothing,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        @if (page.connection() === 'lost') {
          <hh-message kind="connection" icon="offline">{{
            t('volunteers.noConnection', { time: formats().time(data.now) })
          }}</hh-message>
        }
        <hh-case-heading
          [heading]="t('volunteers.heading')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        >
          @if (data.shifts.length && !data.site.protected) {
            <a hhButton="primary" routerLink="/volunteers/new">{{ t('volunteers.publish') }}</a>
          }
        </hh-case-heading>
        @if (published) {
          <hh-message kind="note" icon="check">{{
            t('volunteers.published', { name: published })
          }}</hh-message>
        }
        @if (cancelled(); as done) {
          <hh-message
            kind="note"
            [icon]="done.emailed || !done.people.length ? 'check' : 'warning'"
            >{{
              t(
                !done.people.length
                  ? 'volunteers.cancelled'
                  : done.emailed
                    ? 'volunteers.cancelledTold'
                    : 'volunteers.cancelledTell',
                { name: done.name, people: formats().list(done.people) }
              )
            }}</hh-message
          >
        }
        @if (sending.unanswered()) {
          <hh-message kind="connection" icon="offline">{{ t('arrivals.notSavedYet') }}</hh-message>
        }
        @if (sending.problem()) {
          <hh-message kind="problem" icon="warning">{{ t('kitchen.problem.other') }}</hh-message>
        }
        @for (shift of data.shifts; track shift.id) {
          <section hhCard>
            <div class="top">
              <div>
                <h2 hhSectionHeading>{{ shift.name }}</h2>
                <div class="muted">
                  {{
                    t('volunteers.when', {
                      day: formats().day(shift.starts_at),
                      from: formats().time(shift.starts_at),
                      to: formats().time(shift.ends_at),
                      skill: t('volunteers.skill.' + (shift.skill || 'none')),
                    })
                  }}
                </div>
              </div>
              <strong>{{
                t('volunteers.taken', { taken: shift.people.length, places: shift.places })
              }}</strong>
            </div>
            @for (person of shift.people; track person.id) {
              <div class="row">
                <div>
                  <strong
                    ><bdi>{{ person.name }}</bdi></strong
                  >
                  <div class="muted">{{ person.email }}{{ seenText(t, shift, person) }}</div>
                </div>
                @if (person.skill_seen === false) {
                  <button
                    type="button"
                    hhButton="secondary"
                    [attr.aria-label]="t('volunteers.sawOf.' + shift.skill, { name: person.name })"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="saw(person)"
                  >
                    {{ t('volunteers.saw.' + shift.skill) }}
                  </button>
                }
              </div>
            } @empty {
              <p class="small">{{ t('volunteers.nobody') }}</p>
            }
            <div class="actions">
              @if (sure() === shift.id) {
                <strong>{{ t('volunteers.sure') }}</strong>
                <button
                  type="button"
                  hhButton="primary"
                  id="yes"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="cancel(shift)"
                >
                  {{ t('volunteers.yes') }}
                </button>
                <button
                  type="button"
                  hhButton="secondary"
                  [attr.aria-disabled]="sending.busy() || null"
                  (click)="keep(shift)"
                >
                  {{ t('volunteers.keep') }}
                </button>
              } @else {
                <button
                  type="button"
                  hhButton="secondary"
                  [id]="'cancel-' + shift.id"
                  [attr.aria-label]="t('volunteers.cancelOf', { name: shift.name })"
                  (click)="ask(shift)"
                >
                  {{ t('volunteers.cancel') }}
                </button>
              }
            </div>
          </section>
        } @empty {
          @if (data.site.protected) {
            <hh-nothing [heading]="t('volunteers.none')" [text]="t('volunteers.protected')" />
          } @else {
            <hh-nothing [heading]="t('volunteers.none')" [text]="t('volunteers.noneHint')">
              <a hhButton="primary" routerLink="/volunteers/new">{{ t('volunteers.publish') }}</a>
            </hh-nothing>
          }
        }
      } @else {
        <hh-kitchen-not-loaded
          failedKey="volunteers.failed"
          [back]="false"
          [heading]="t('volunteers.heading')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: '../cases/cases.css',
  styles: `
    .top {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      justify-content: space-between;
      gap: 6px 14px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VolunteersPage {
  private readonly api = inject(Api);
  private readonly injector = inject(Injector);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  // The design has no way to choose, so someone with several shelters sees the first.
  private readonly site = inject(Session).firstSite(['shelter_manager']);
  protected readonly page = new Fetched<SiteShifts>((context) =>
    this.api.invoke(siteShifts, { slug: this.site }, context),
  );
  private readonly own = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.own.formats;
  protected readonly sending = new Sending();
  protected readonly published = inject(ShiftNews).take();
  protected readonly cancelled = signal<ShiftCancelled | null>(null);
  /** The shift of which someone pressed "Cancel this shift". */
  protected readonly sure = signal('');

  constructor() {
    if (this.own.draft) {
      void this.api.invoke(siteShifts, { slug: this.site }).then((data) => {
        this.page.pose({ ...data, shifts: [] });
      });
    } else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected seenText(t: (key: string) => string, shift: SiteShift, person: PersonOnShift): string {
    if (person.skill_seen === null) return '';
    const key = person.skill_seen ? 'volunteers.seen.' : 'volunteers.notSeen.';
    return '. ' + t(key + shift.skill);
  }

  protected ask(shift: SiteShift): void {
    if (this.sending.busy()) return;
    this.sure.set(shift.id);
    this.focus('#yes');
  }

  protected keep(shift: SiteShift): void {
    if (this.sending.busy()) return;
    this.sure.set('');
    this.focus('#cancel-' + CSS.escape(shift.id));
  }

  protected async cancel(shift: SiteShift): Promise<void> {
    const params = { shift_id: shift.id, 'Idempotency-Key': crypto.randomUUID() };
    const done = await this.sending.run(() => this.api.invoke(cancelShift, params));
    if (!done) return;
    this.sure.set('');
    this.cancelled.set(done.answer);
    await this.page.following.refresh();
    this.focus('a[hhButton]');
  }

  protected async saw(person: PersonOnShift): Promise<void> {
    const params = { signup_id: person.id };
    const done = await this.sending.run(() => this.api.invoke(sawSkill, params));
    if (!done) return;
    await this.page.following.refresh();
    this.focus('button');
  }

  private focus(selector: string): void {
    const find = () => {
      const lost = document.activeElement === document.body;
      if (lost || selector.startsWith('#')) {
        this.element.querySelector<HTMLElement>(selector)?.focus();
      }
    };
    afterNextRender(find, { injector: this.injector });
  }
}
