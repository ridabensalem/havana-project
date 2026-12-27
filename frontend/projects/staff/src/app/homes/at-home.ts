import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Api,
  AtHome,
  AtHomeResult,
  atHome,
  changeRentHelp,
  FollowUp,
  Sending,
  writeHomeVisit,
} from 'api';
import {
  Button,
  Card,
  centsOf,
  Choice,
  Field,
  markReadyWhen,
  Message,
  SectionHeading,
  TextInput,
  Uncertain,
} from 'ui';
import { focusLater } from '../admin/find-focus';
import { casePage } from '../cases/page';
import { CaseHeading, NotLoaded } from '../cases/parts';
import { Fetched } from '../fetched';
import { homeProblem, money } from './home-words';

/** A guest who moved into a home: visits, rent help and who stays the contact. */
@Component({
  selector: 'hh-at-home',
  imports: [
    Button,
    Card,
    CaseHeading,
    Choice,
    Field,
    Message,
    NotLoaded,
    SectionHeading,
    TextInput,
    TranslocoDirective,
    Uncertain,
  ],
  templateUrl: './at-home.html',
  styleUrls: ['../cases/cases.css', '../cold-night/forms.css', './homes.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AtHomePage {
  private readonly api = inject(Api);
  private readonly focus = focusLater();
  protected readonly tools = casePage(() => this.page.data()?.site.timezone);
  private readonly ref: string = this.tools.param('tenancy');
  protected readonly page = new Fetched<AtHome>((context) =>
    this.api.invoke(atHome, { tenancy_id: this.ref }, context),
  );
  protected readonly formats = this.tools.formats;
  /** Each card has its own message, so that nobody reads it in the wrong place. */
  protected readonly visiting = new Sending();
  protected readonly helping = new Sending();
  protected readonly homeProblem = homeProblem;
  protected readonly results: readonly AtHomeResult[] = ['home', 'needs_help', 'moved_out'];
  protected readonly result = signal<AtHomeResult | null>(null);
  protected readonly note = signal('');
  protected readonly wrong = signal<'' | 'result' | 'cents' | 'until'>('');
  protected readonly saved = signal(false);
  protected readonly changing = signal(false);
  protected readonly cents = signal('');
  protected readonly until = signal('');

  /** The visit that comes next, unless the guest is not there yet or left again. */
  protected readonly next = computed(() => {
    const data = this.page.data();
    if (!data || data.ended_on || data.today < data.starts_on) return undefined;
    return data.visits.find((visit) => !visit.visited_on);
  });
  protected readonly about = computed(() => {
    const data = this.page.data();
    if (!data) return '';
    const key = data.ended_on
      ? 'movedOut'
      : data.today < data.starts_on
        ? 'movesIn'
        : ('movedIn' as const);
    const day = this.formats().date(data.ended_on ?? data.starts_on);
    const when = this.tools.t('homes.' + key, { day });
    return this.tools.t('atHome.about', { home: data.address, when });
  });

  constructor() {
    if (this.tools.draft)
      void import('./example').then((m) => {
        m.atHomePage(this.page);
        this.result.set('home');
      });
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected euros(cents: number): string {
    return money(this.tools.t, this.formats(), cents);
  }

  protected visitText(visit: FollowUp): string {
    const { t } = this.tools;
    if (!visit.visited_on || !visit.result)
      return t('atHome.planned', { day: this.formats().shortDate(visit.planned_on) });
    const how = t('atHome.result.' + visit.result);
    const result = visit.note ? t('atHome.wasNote', { result: how, note: visit.note }) : how;
    // Names end with a dot already, like Amira S.
    const by = visit.by.endsWith('.') ? visit.by : visit.by + '.';
    return t('atHome.was', { day: this.formats().shortDate(visit.visited_on), by, result });
  }

  protected contact(team: readonly string[]): string {
    const [name = '', other] = team;
    return other ? this.tools.t('atHome.contactIs', { name, other }) : name;
  }

  protected async save(visit: FollowUp): Promise<void> {
    if (this.visiting.busy()) return;
    const result = this.result();
    this.wrong.set(result ? '' : 'result');
    this.saved.set(false);
    if (!result) {
      this.focus('[aria-labelledby=write] button');
      return;
    }
    const params = {
      follow_up_id: visit.id,
      'Idempotency-Key': crypto.randomUUID(),
      body: { result, note: this.note().trim() },
    };
    const done = await this.visiting.run(() => this.api.invoke(writeHomeVisit, params));
    if (done) {
      this.result.set(null);
      this.note.set('');
      this.saved.set(true);
      this.focus('#visits');
    }
    if (done || this.visiting.problem()) await this.page.following.refresh();
  }

  protected change(data: AtHome): void {
    const cents = data.help?.cents ?? 0;
    this.cents.set(cents ? (cents / 100).toFixed(cents % 100 ? 2 : 0) : '');
    this.until.set(data.help?.until ?? '');
    this.wrong.set('');
    this.changing.set(true);
    this.focus('#cents');
  }

  protected leave(): void {
    if (this.helping.busy()) return;
    this.changing.set(false);
    this.wrong.set('');
    this.focus('#help');
  }

  protected async saveHelp(data: AtHome): Promise<void> {
    if (this.helping.busy()) return;
    const cents = this.cents().trim() ? centsOf(this.cents()) : 0;
    const until = this.until() || (cents ? '' : data.today);
    const wrong = cents === null || cents > data.rent_cents;
    this.wrong.set(wrong ? 'cents' : !until || until < data.today ? 'until' : '');
    if (this.wrong() || cents === null) {
      this.focus('#' + this.wrong());
      return;
    }
    const params = { tenancy_id: data.id, body: { cents, until } };
    const done = await this.helping.run(() => this.api.invoke(changeRentHelp, params));
    if (done) {
      this.changing.set(false);
      this.focus('#help');
    }
    if (done || this.helping.problem()) await this.page.following.refresh();
  }
}
