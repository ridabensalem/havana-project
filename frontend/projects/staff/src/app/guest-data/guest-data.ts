import { DOCUMENT } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import {
  Api,
  copyGuestData,
  deleteGuest,
  findGuest,
  FoundGuest,
  FoundGuests,
  Sending,
  siteShifts,
  SiteShifts,
} from 'api';
import {
  Button,
  Card,
  Checkbox,
  Field,
  markReadyWhen,
  Message,
  SectionHeading,
  TextInput,
} from 'ui';
import { focusLater } from '../admin/find-focus';
import { Saving } from '../admin/saving';
import { casePage } from '../cases/page';
import { CaseHeading } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { Session } from '../session';
import { copyFile } from './copy-file';

/** A guest asks what we know, or asks us to delete it. */
@Component({
  selector: 'hh-guest-data',
  imports: [
    Button,
    Card,
    CaseHeading,
    Checkbox,
    Field,
    KitchenNotLoaded,
    Message,
    Saving,
    SectionHeading,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [heading]="t('menu.guestData')"
          [text]="t('kitchen.where', { site: data.site.name, day: formats().day(data.now) })"
        />
        <div class="columns">
          <div class="wide">
            @if (deleted()) {
              <hh-message kind="note" icon="check">{{ t('guestData.deleted') }}</hh-message>
            }
            <section hhCard>
              <form (submit)="$event.preventDefault(); search()">
                <label hhField
                  >{{ t('guestData.which') }}
                  <div class="search">
                    <input
                      hhInput
                      id="guest-name"
                      [attr.aria-label]="t('guestData.which')"
                      type="text"
                      autocomplete="off"
                      maxlength="80"
                      [readonly]="searching.busy()"
                      [value]="name()"
                      (typed)="name.set($event)"
                    /><button
                      type="submit"
                      hhButton="primary"
                      [attr.aria-disabled]="searching.busy() || null"
                    >
                      {{ t('guestData.search') }}
                    </button>
                  </div></label
                >
              </form>
              <hh-saving [sending]="searching" />
              @if (answer(); as answer) {
                @for (guest of answer.found; track guest.id) {
                  <div class="row">
                    <div>
                      <strong>{{ guest.name }}</strong>
                      <div class="muted">{{ about(guest) }}</div>
                    </div>
                    @if (answer.found.length > 1) {
                      <button
                        type="button"
                        hhButton="secondary"
                        [attr.aria-pressed]="chosen()?.id === guest.id"
                        [attr.aria-label]="t('guestData.chooseOf', { name: guest.name })"
                        (click)="choose(guest)"
                      >
                        {{ t(chosen()?.id === guest.id ? 'guestData.chosen' : 'guestData.choose') }}
                      </button>
                    }
                  </div>
                } @empty {
                  <p class="small" role="status">{{ t('guestData.nobody') }}</p>
                }
                @if (answer.more) {
                  <p class="small">{{ t('guestData.more') }}</p>
                }
              }
            </section>
            @if (chosen(); as guest) {
              @if (!deleting()) {
                <section hhCard>
                  <h2 hhSectionHeading tabindex="-1" id="copy">
                    {{ t('guestData.copyFor', { name: guest.name }) }}
                  </h2>
                  <p class="small">{{ t('guestData.copyHint') }}</p>
                  @if (copied()) {
                    <hh-message kind="note" icon="check">{{ t('guestData.copied') }}</hh-message>
                  }
                  <hh-saving [sending]="copying" />
                  <div class="actions">
                    <button
                      type="button"
                      hhButton="secondary"
                      [attr.aria-disabled]="copying.busy() || null"
                      (click)="copy(guest)"
                    >
                      {{ t('guestData.copy') }}
                    </button>
                  </div>
                </section>
                <section hhCard>
                  <h2 hhSectionHeading>{{ t('guestData.deleteAbout', { name: guest.name }) }}</h2>
                  <p class="small">{{ t('guestData.noUndo') }}</p>
                  <div class="actions">
                    <button type="button" hhButton="secondary" id="ask" (click)="ask()">
                      {{ t('guestData.delete') }}
                    </button>
                  </div>
                </section>
              } @else {
                <section hhCard>
                  <h2 hhSectionHeading tabindex="-1" id="sure">
                    {{ t('guestData.deleteQuestion', { name: guest.name }) }}
                  </h2>
                  <p>{{ t('guestData.deleteWhat') }}</p>
                  @if (guest.bed) {
                    <hh-message kind="problem" icon="warning">{{
                      t('guestData.sleepsHere', { name: guest.name })
                    }}</hh-message>
                  }
                  <label class="tick"
                    ><input
                      type="checkbox"
                      hhCheckbox
                      id="asked"
                      [checked]="asked()"
                      (change)="asked.set(!asked())"
                    /><span class="text"
                      ><strong>{{ t('guestData.asked', { name: guest.name }) }}</strong></span
                    ></label
                  >
                  <label hhField class="name"
                    >{{ t('guestData.typeName')
                    }}<input
                      hhInput
                      id="typed"
                      type="text"
                      autocomplete="off"
                      maxlength="80"
                      [readonly]="sending.busy()"
                      [value]="typed()"
                      (typed)="typed.set($event)"
                  /></label>
                  <hh-saving [sending]="sending" />
                  <div class="actions">
                    <button
                      type="button"
                      hhButton="primary"
                      [attr.aria-disabled]="!mayDelete() || null"
                      (click)="remove(guest)"
                    >
                      {{ t('guestData.delete') }}
                    </button>
                    <button type="button" hhButton="secondary" (click)="keep()">
                      {{ t('cases.cancel') }}
                    </button>
                  </div>
                </section>
              }
            }
          </div>
          <aside>
            <section hhCard>
              <h2 hhSectionHeading>{{ t('guestData.theirs') }}</h2>
              <p class="small">{{ t('guestData.theirsHint') }}</p>
              <p class="small">{{ t('guestData.careful') }}</p>
            </section>
          </aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('menu.guestData')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrl: '../cases/cases.css',
  styles: `
    form {
      display: contents;
    }
    .search {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
    }
    .search input {
      flex: 1 1 220px;
      width: auto;
    }
    .name {
      max-width: 320px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GuestDataPage {
  private readonly api = inject(Api);
  private readonly document = inject(DOCUMENT);
  private readonly transloco = inject(TranslocoService);
  private readonly focus = focusLater();
  private readonly site = inject(Session).firstSite(['shelter_manager']);
  /** Only for the name of the shelter and the time there. */
  protected readonly page = new Fetched<SiteShifts>((context) =>
    this.api.invoke(siteShifts, { slug: this.site }, context),
  );
  private readonly own = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.own.formats;
  protected readonly searching = new Sending();
  protected readonly copying = new Sending();
  protected readonly sending = new Sending();

  protected readonly name = signal('');
  protected readonly answer = signal<FoundGuests | null>(null);
  protected readonly chosen = signal<FoundGuest | null>(null);
  protected readonly copied = signal(false);
  protected readonly deleting = signal(false);
  protected readonly deleted = signal(false);
  protected readonly asked = signal(false);
  protected readonly typed = signal('');
  protected readonly mayDelete = computed(() => {
    const guest = this.chosen();
    const same = this.typed().trim().toLowerCase() === guest?.name.toLowerCase();
    return !!guest && !guest.bed && this.asked() && same && !this.sending.busy();
  });
  private readonly posing = signal(!!this.own.draft);

  constructor() {
    this.page.open();
    markReadyWhen(() => (!!this.page.data() && !this.posing()) || this.page.failed());
    if (this.own.draft) void this.pose(this.own.draft.state === 'delete');
  }

  private async pose(deleting: boolean): Promise<void> {
    this.name.set('Birch');
    await this.search();
    // The picture shows another arrival day than the demo.
    this.answer.update(
      (answer) =>
        answer && {
          ...answer,
          found: answer.found.map((guest) => ({ ...guest, since: '2026-12-21T18:00:00Z' })),
        },
    );
    if (deleting) {
      this.deleting.set(true);
      this.asked.set(true);
      this.typed.set('Birch');
    }
    (this.document.activeElement as HTMLElement | null)?.blur();
    this.posing.set(false);
  }

  protected about(guest: FoundGuest): string {
    const t = this.own.t;
    const day = (moment: string) => this.formats().day(moment);
    const text =
      guest.bed && guest.since
        ? t('guestData.here', { bed: guest.bed, day: day(guest.since) })
        : guest.last_night
          ? t('guestData.wasHere', { day: day(guest.last_night) })
          : t('guestData.neverStayed');
    return guest.is_family ? `${text}. ${t('guestData.family')}` : text;
  }

  protected async search(): Promise<void> {
    const text = this.name().trim();
    if (!text || this.searching.busy()) {
      this.focus('#guest-name');
      return;
    }
    this.deleted.set(false);
    this.choose(null);
    this.answer.set(null);
    const params = { slug: this.site, body: { text } };
    const done = await this.searching.run(() => this.api.invoke(findGuest, params));
    if (!done) return;
    this.answer.set(done.answer);
    const [only, second] = done.answer.found;
    if (only && !second) this.chosen.set(only);
  }

  protected choose(guest: FoundGuest | null): void {
    if (this.sending.busy() || this.copying.busy()) return;
    this.chosen.set(guest);
    this.copied.set(false);
    this.deleting.set(false);
    this.sending.problem.set('');
    this.copying.problem.set('');
    if (guest) this.focus('#copy');
  }

  protected async copy(guest: FoundGuest): Promise<void> {
    this.copied.set(false);
    const params = { slug: this.site, who_id: guest.id };
    const done = await this.copying.run(() => this.api.invoke(copyGuestData, params));
    if (!done) return;
    const text = copyFile(done.answer, this.own.t, this.formats(), this.transloco.getActiveLang());
    const address = URL.createObjectURL(new Blob([text], { type: 'text/html' }));
    const link = this.document.createElement('a');
    link.href = address;
    link.download = 'guest-data.html'; // Without a name, because downloads stay on the computer.
    link.click();
    URL.revokeObjectURL(address);
    this.copied.set(true);
  }

  protected ask(): void {
    this.asked.set(false);
    this.typed.set('');
    this.deleting.set(true);
    this.focus('#sure');
  }

  protected keep(): void {
    if (this.sending.busy()) return;
    this.sending.problem.set('');
    this.deleting.set(false);
    this.focus('#ask');
  }

  protected async remove(guest: FoundGuest): Promise<void> {
    if (!this.mayDelete()) return;
    const body = { name: this.typed().trim(), asked: true };
    const params = { slug: this.site, who_id: guest.id, body };
    let first = true;
    const done = await this.sending.run(async () => {
      try {
        await this.api.invoke(deleteGuest, params);
      } catch (error) {
        // The first request may have worked although its answer got lost.
        if (first || !isGone(error)) throw error;
      } finally {
        first = false;
      }
      return true;
    });
    if (!done) return;
    this.answer.set(null);
    this.chosen.set(null);
    this.deleting.set(false);
    this.name.set('');
    this.deleted.set(true);
    this.focus('#guest-name');
  }
}

const isGone = (error: unknown) => (error as { status?: number } | null)?.status === 404;
