import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  addBed,
  addRoom,
  Api,
  closeBed,
  ClosedReason,
  openBed,
  RoomKind,
  Sending,
  shelter,
  Shelter,
  ShelterBed,
  ShelterRoom,
} from 'api';
import { Button, Card, Chip, Field, markReadyWhen, SectionHeading, TextInput } from 'ui';
import { casePage } from '../cases/page';
import { CaseHeading, Nothing } from '../cases/parts';
import { Fetched } from '../fetched';
import { KitchenNotLoaded } from '../kitchen/kitchen-not-loaded';
import { focusLater } from './find-focus';
import { NeverAddress } from './never-address';
import { Saving } from './saving';
import { counted, size } from './shelters';

const REASONS: readonly ClosedReason[] = ['repair', 'pests', 'staff', 'other'];
const KINDS: readonly RoomKind[] = ['men', 'women', 'family', 'step_free'];

/** Rooms and beds. An admin does not see who sleeps where, only that a bed is taken. */
@Component({
  selector: 'hh-shelter',
  imports: [
    Button,
    Card,
    CaseHeading,
    Chip,
    Field,
    KitchenNotLoaded,
    NeverAddress,
    Nothing,
    Saving,
    SectionHeading,
    TextInput,
    TranslocoDirective,
  ],
  template: `
    <ng-container *transloco="let t">
      @if (page.data(); as data) {
        <hh-case-heading
          [back]="{ to: '/shelters', label: t('menu.shelters') }"
          [heading]="data.name"
          [text]="t('shelters.press', { size: size(t, data.rooms.length, all()) })"
        >
          <button type="button" hhButton="primary" id="open-room" (click)="showRoom()">
            {{ t('shelters.addRoom') }}
          </button>
        </hh-case-heading>
        <div class="columns">
          <div class="wide">
            @if (open() === 'room') {
              <section hhCard>
                <h2 hhSectionHeading>{{ t('shelters.addRoom') }}</h2>
                <label hhField
                  >{{ t('people.name')
                  }}<input
                    hhInput
                    id="room-name"
                    type="text"
                    autocomplete="off"
                    maxlength="60"
                    [placeholder]="t('shelters.roomExample')"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="!!wrong()['name'] || null"
                    [value]="name()"
                    (typed)="name.set($event)"
                  />
                  @if (wrong()['name']; as text) {
                    <span class="wrong">{{ t(text) }}</span>
                  }
                </label>
                <div class="group" role="group" [attr.aria-label]="t('shelters.whoFor')">
                  <span>{{ t('shelters.whoFor') }}</span>
                  <div class="chips">
                    @for (item of kinds; track item; let first = $first) {
                      <button
                        type="button"
                        hhChip
                        [id]="first ? 'room-kind' : null"
                        [pressed]="kind() === item"
                        (click)="kind.set(item)"
                      >
                        {{ t('beds.kind.' + item) }}
                      </button>
                    }
                  </div>
                  @if (wrong()['kind']; as text) {
                    <span class="wrong" role="alert">{{ t(text) }}</span>
                  }
                </div>
                <label hhField class="short"
                  >{{ t('shelters.howManyBeds')
                  }}<input
                    hhInput
                    id="room-beds"
                    type="text"
                    inputmode="numeric"
                    autocomplete="off"
                    maxlength="2"
                    [readonly]="sending.busy()"
                    [attr.aria-invalid]="!!wrong()['beds'] || null"
                    [value]="number()"
                    (typed)="number.set($event)"
                  />
                  @if (wrong()['beds']; as text) {
                    <span class="wrong">{{ t(text) }}</span>
                  }
                </label>
                <hh-saving [sending]="sending" />
                <div class="actions">
                  <button
                    type="button"
                    hhButton="primary"
                    [attr.aria-disabled]="sending.busy() || null"
                    (click)="saveRoom()"
                  >
                    {{ t('shelters.addRoomNow') }}
                  </button>
                  <button type="button" hhButton="secondary" (click)="close('#open-room')">
                    {{ t('cases.cancel') }}
                  </button>
                </div>
              </section>
            }
            @for (room of data.rooms; track room.id) {
              <section hhCard>
                <div class="top">
                  <div>
                    <h2 hhSectionHeading>{{ room.name }}</h2>
                    <div class="muted">
                      {{
                        t('shelters.room', {
                          kind: t('beds.kind.' + room.kind),
                          beds: counted(t, 'beds', room.beds.length),
                        })
                      }}
                    </div>
                  </div>
                  <button
                    type="button"
                    hhButton="secondary"
                    [id]="'to-room-' + room.id"
                    [attr.aria-label]="t('shelters.addBedTo', { room: room.name })"
                    (click)="showBed(room)"
                  >
                    {{ t('shelters.addBed') }}
                  </button>
                </div>
                <div class="beds">
                  @for (bed of room.beds; track bed.id) {
                    <button
                      type="button"
                      [id]="'one-bed-' + bed.id"
                      [class.closed]="bed.closed_reason"
                      [attr.aria-pressed]="chosen()?.id === bed.id ? true : null"
                      (click)="choose(bed)"
                    >
                      <strong>{{ bed.label }}</strong>
                      @if (bed.closed_reason) {
                        <br /><span>{{ t('shelters.closedFor.' + bed.closed_reason) }}</span>
                      }
                    </button>
                  }
                </div>
                @if (open() === 'add-' + room.id) {
                  <div class="form">
                    <label hhField class="short"
                      >{{ t('shelters.bedName')
                      }}<input
                        hhInput
                        id="new-bed-name"
                        type="text"
                        autocomplete="off"
                        maxlength="20"
                        [readonly]="sending.busy()"
                        [attr.aria-invalid]="!!wrong()['label'] || null"
                        [value]="name()"
                        (typed)="name.set($event)"
                      />
                      @if (wrong()['label']; as text) {
                        <span class="wrong">{{ t(text) }}</span>
                      }
                    </label>
                    <hh-saving [sending]="sending" />
                    <div class="actions">
                      <button
                        type="button"
                        hhButton="primary"
                        [attr.aria-disabled]="sending.busy() || null"
                        (click)="saveBed(room)"
                      >
                        {{ t('shelters.addBedNow') }}
                      </button>
                      <button
                        type="button"
                        hhButton="secondary"
                        (click)="close('#to-room-' + room.id)"
                      >
                        {{ t('cases.cancel') }}
                      </button>
                    </div>
                  </div>
                }
                @if (chosenIn(room); as bed) {
                  <div class="form">
                    @if (bed.closed_reason) {
                      <strong>{{ t('shelters.openQuestion', { bed: bed.label }) }}</strong>
                      <p class="small">{{ t('shelters.openHint') }}</p>
                    } @else {
                      <strong>{{ t('shelters.closeQuestion', { bed: bed.label }) }}</strong>
                      <div class="group" role="group" [attr.aria-label]="t('shelters.why')">
                        <span>{{ t('shelters.why') }}</span>
                        <div class="chips">
                          @for (item of reasons; track item; let first = $first) {
                            <button
                              type="button"
                              hhChip
                              [id]="first ? 'why' : null"
                              [pressed]="reason() === item"
                              (click)="reason.set(item)"
                            >
                              {{ t('shelters.reason.' + item) }}
                            </button>
                          }
                        </div>
                      </div>
                      <p class="small">{{ t('shelters.closeHint') }}</p>
                    }
                    <hh-saving [sending]="sending" />
                    <div class="actions">
                      <button
                        type="button"
                        hhButton="primary"
                        id="do-it"
                        [attr.aria-disabled]="sending.busy() || null"
                        (click)="turn(bed)"
                      >
                        {{ t(bed.closed_reason ? 'shelters.openBed' : 'shelters.closeBed') }}
                      </button>
                      <button
                        type="button"
                        hhButton="secondary"
                        (click)="close('#one-bed-' + bed.id)"
                      >
                        {{ t('cases.cancel') }}
                      </button>
                    </div>
                  </div>
                }
              </section>
            } @empty {
              <hh-nothing [heading]="t('shelters.noRooms')" [text]="t('shelters.noRoomsHint')" />
            }
          </div>
          <aside><hh-never-address /></aside>
        </div>
      } @else {
        <hh-kitchen-not-loaded
          failedKey="cases.failed.page"
          [back]="false"
          [heading]="t('menu.shelters')"
          [failed]="page.failed()"
          (again)="page.open()"
        />
      }
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ShelterPage {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  protected readonly page: Fetched<Shelter> = new Fetched<Shelter>((context) =>
    this.api.invoke(shelter, { slug: this.slug }, context),
  );
  private readonly own = casePage(() => undefined);
  private readonly slug = this.own.param('slug');
  protected readonly sending = new Sending();
  protected readonly reasons = REASONS;
  protected readonly kinds = KINDS;
  protected readonly size = size;
  protected readonly counted = counted;
  /** The form that is open: "room", "bed", or "add-" and the id of a room. */
  protected readonly open = signal('');
  private readonly bedId = signal('');
  protected readonly reason = signal<ClosedReason>('repair');
  protected readonly name = signal('');
  protected readonly kind = signal<RoomKind | ''>('');
  protected readonly number = signal('');
  private readonly tried = signal(false);
  protected readonly wrong = computed(() => (this.tried() ? this.mistakes() : {}));
  protected readonly all = computed(
    () => this.page.data()?.rooms.reduce((sum, room) => sum + room.beds.length, 0) ?? 0,
  );
  protected readonly chosen = computed(() => {
    if (this.open() !== 'bed') return null;
    const beds = this.page.data()?.rooms.flatMap((room) => room.beds) ?? [];
    return beds.find((bed) => bed.id === this.bedId()) ?? null;
  });

  constructor() {
    this.page.open();
    markReadyWhen(() => (!!this.page.data() && !this.posing()) || this.page.failed());
    if (this.own.draft?.state === 'close-bed') void this.pose();
  }

  private readonly posing = signal(this.own.draft?.state === 'close-bed');

  private async pose(): Promise<void> {
    const data = await this.api.invoke(shelter, { slug: this.slug });
    const bed = data.rooms.flatMap((room) => room.beds).find((item) => item.label === '4-02');
    this.bedId.set(bed?.id ?? '');
    this.open.set('bed');
    this.posing.set(false);
  }

  private mistakes(): Partial<Record<string, string>> {
    if (this.open() !== 'room') return this.name().trim() ? {} : { label: 'admin.missing.name' };
    return {
      ...(this.name().trim() ? {} : { name: 'admin.missing.name' }),
      ...(this.kind() ? {} : { kind: 'admin.missing.kind' }),
      ...(/^([1-9]|[1-5]\d|60)$/.test(this.number().trim()) ? {} : { beds: 'admin.missing.beds' }),
    };
  }

  protected chosenIn(room: ShelterRoom): ShelterBed | null {
    const bed = this.chosen();
    return bed && room.beds.includes(bed) ? bed : null;
  }

  private show(open: string, focus: string): void {
    if (this.sending.busy()) return;
    this.sending.problem.set('');
    this.tried.set(false);
    this.open.set(open);
    this.focus(focus);
  }

  protected showRoom(): void {
    this.name.set('');
    this.show('room', '#room-name');
  }

  protected showBed(room: ShelterRoom): void {
    this.name.set(room.next_label);
    this.show('add-' + room.id, '#new-bed-name');
  }

  protected choose(bed: ShelterBed): void {
    if (this.chosen()?.id === bed.id) {
      this.close('#one-bed-' + bed.id);
      return;
    }
    if (this.sending.busy()) return;
    this.bedId.set(bed.id);
    this.reason.set('repair');
    this.show('bed', bed.closed_reason ? '#do-it' : '#why');
  }

  protected close(back: string): void {
    this.show('', back);
  }

  /** Close an open bed, or open a closed one. */
  protected async turn(bed: ShelterBed): Promise<void> {
    const [bed_id, reason] = [bed.id, this.reason()];
    const done = await this.sending.run(() =>
      bed.closed_reason
        ? this.api.invoke(openBed, { bed_id })
        : this.api.invoke(closeBed, { bed_id, body: { reason } }),
    );
    if (done) await this.refresh('#one-bed-' + bed.id);
  }

  protected async saveBed(room: ShelterRoom): Promise<void> {
    if (this.sending.busy() || this.isWrong('#new-bed-name')) return;
    const params = {
      room_id: room.id,
      'Idempotency-Key': crypto.randomUUID(),
      body: { label: this.name().trim() },
    };
    const saved = await this.sending.run(() => this.api.invoke(addBed, params));
    if (saved) await this.refresh('#one-bed-' + saved.answer.id);
  }

  protected async saveRoom(): Promise<void> {
    if (this.sending.busy() || this.isWrong('#room-')) return;
    const params = {
      slug: this.slug,
      'Idempotency-Key': crypto.randomUUID(),
      body: {
        name: this.name().trim(),
        kind: this.kind() || 'men',
        beds: Number(this.number().trim()),
      },
    };
    const saved = await this.sending.run(() => this.api.invoke(addRoom, params));
    if (!saved) return;
    this.kind.set('');
    this.number.set('');
    await this.refresh('#to-room-' + saved.answer.id);
  }

  private isWrong(field: string): boolean {
    this.tried.set(true);
    const first = Object.keys(this.mistakes())[0];
    if (first) this.focus(field.endsWith('-') ? field + first : field);
    return !!first;
  }

  private async refresh(focus: string): Promise<void> {
    this.open.set('');
    await this.page.following.refresh();
    this.focus(focus);
  }
}
