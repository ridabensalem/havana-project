import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Api, myCases, MyCases } from 'api';
import { Button, Card, markReadyWhen, Message, SectionHeading } from 'ui';
import { Fetched } from '../fetched';
import { dayText } from './case-words';
import { casePage } from './page';
import { CaseHeading, NotLoaded, Nothing } from './parts';

const SHOWN_FIRST = 5;

/** The cases of my teams, and guests who have no plan yet. */
@Component({
  selector: 'hh-case-list',
  imports: [
    Button,
    Card,
    CaseHeading,
    Message,
    NotLoaded,
    Nothing,
    RouterLink,
    SectionHeading,
    TranslocoDirective,
  ],
  templateUrl: './case-list.html',
  styleUrl: './cases.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CaseList {
  private readonly api = inject(Api);
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  protected readonly page = new Fetched<MyCases>((context) =>
    this.api.invoke(myCases, {}, context),
  );
  private readonly tools = casePage(() => this.page.data()?.site.timezone);
  protected readonly formats = this.tools.formats;
  protected readonly dayText = dayText;
  private readonly all = signal(false);
  protected readonly withoutPlan = computed(() => {
    const guests = this.page.data()?.without_plan ?? [];
    return this.all() ? guests : guests.slice(0, SHOWN_FIRST);
  });
  protected readonly more = computed(
    () => (this.page.data()?.without_plan.length ?? 0) > this.withoutPlan().length,
  );

  constructor() {
    const { draft } = this.tools;
    if (draft) void import('./example').then((m) => m.caseList(this.api, this.page, draft.state));
    else this.page.open();
    markReadyWhen(() => !!this.page.data() || this.page.failed());
  }

  protected showAll(): void {
    this.all.set(true);
    // The button is gone, so the keyboard goes on from the list.
    this.element.querySelector<HTMLElement>('h2[tabindex]')?.focus();
  }
}
