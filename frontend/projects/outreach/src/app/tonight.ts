import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { Button, Formats, Icon, markReadyWhen } from 'ui';
import { Connection } from './parts';
import { Box, Card, cardsOf } from './store/cards';
import { Shift } from './store/shift';
import { boxWords, Translate } from './words';

@Component({
  selector: 'hh-tonight',
  imports: [Button, Connection, Icon, RouterLink, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-connection />
      <header>
        <h1>
          {{ team() ? t('tonight.heading', { team: team() }) : t('tonight.headingAlone') }}
        </h1>
        @if (shift.tonight()?.plan; as plan) {
          <div class="muted">
            @if (plan.lowest_at !== null && plan.lowest_temperature !== null) {
              {{
                t('tonight.plan', {
                  degrees: formats().temperature(plan.lowest_temperature),
                  time: formats().time(plan.lowest_at),
                })
              }}
            } @else {
              {{ t('tonight.planOnly') }}
            }
          </div>
        }
      </header>
      <main>
        <ul>
          @for (card of cards(); track card.id) {
            <li>
              <div class="who">
                <a
                  class="name"
                  [routerLink]="['/contacts', card.id]"
                  [attr.aria-label]="t('tonight.change', { name: card.name })"
                  ><strong>{{ card.name }}</strong></a
                >
                <span class="when">{{
                  t('tonight.metAt', { place: card.place, time: formats().time(card.metAt) })
                }}</span>
              </div>
              @for (box of boxes(t, card); track $index) {
                <div [class]="'box ' + box.look">
                  <svg [hhIcon]="box.icon" [size]="22"></svg
                  ><span
                    ><strong>{{ box.title }}</strong
                    ><br /><span class="text">{{ box.text }}</span></span
                  >
                </div>
              }
              @switch (card.boxes[0]?.kind) {
                @case ('conflict') {
                  <a
                    hhButton="secondary"
                    class="small"
                    [routerLink]="['/contacts', card.id, 'compare']"
                    >{{ t('tonight.compare') }}</a
                  >
                }
                @case ('rejected') {
                  <a hhButton="secondary" class="small" [routerLink]="['/contacts', card.id]">{{
                    t('tonight.changeIt')
                  }}</a>
                }
                @case ('lapsed') {
                  <button
                    type="button"
                    hhButton="secondary"
                    class="small"
                    (click)="shift.askAgain(card.id)"
                  >
                    {{ t('tonight.askAgain') }}
                  </button>
                }
              }
            </li>
          } @empty {
            <li class="none">
              <strong>{{ t('tonight.none') }}</strong>
              <div class="muted">{{ t('tonight.noneText') }}</div>
            </li>
          }
        </ul>
      </main>
      <div class="actions">
        <a hhButton="primary" routerLink="/contacts/new">{{ t('tonight.new') }}</a>
        @if (shift.online() && !shift.signedOut()) {
          <div class="center">
            <a class="link" routerLink="/sign-out">{{ t('tonight.signOut') }}</a>
          </div>
        }
      </div>
    </ng-container>
  `,
  styleUrls: ['./page.css', './tonight.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Tonight {
  protected readonly shift = inject(Shift);
  private readonly language = inject(TranslocoService);

  protected readonly team = computed(() => this.shift.note()?.team);
  protected readonly formats = computed(
    () => new Formats(this.language.activeLang(), this.shift.note()?.timezone ?? 'UTC'),
  );
  protected readonly cards = computed(() =>
    cardsOf(this.shift.tonight(), this.shift.entries(), this.shift.clock()),
  );

  constructor() {
    markReadyWhen(() => this.shift.state() === 'open');
  }

  protected boxes(t: Translate, card: Card) {
    return card.boxes.map((box: Box) => boxWords(t, this.formats(), box, card.gave));
  }
}
