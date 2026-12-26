import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslocoDirective, TranslocoService } from '@jsverse/transloco';
import { Button, Formats, markReadyWhen } from 'ui';
import { Connection } from './parts';
import { Shift } from './store/shift';
import { Translate, whereItDiffers } from './words';

/** Two phones changed the same record. Nobody but a person decides which one is right. */
@Component({
  selector: 'hh-compare',
  imports: [Button, Connection, RouterLink, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <hh-connection />
      <main class="body">
        <div>
          <a class="link" routerLink="/">{{ t('contact.back') }}</a>
          <h1>{{ t('compare.heading') }}</h1>
        </div>
        @for (side of sides(); track side.key) {
          @if ($first) {
            <p>{{ t('compare.intro', { name: side.words.name }) }}</p>
          }
          <section [class.mine]="side.key === 'mine'" [attr.aria-labelledby]="'from-' + side.key">
            <h2 [id]="'from-' + side.key">
              @if (side.key === 'mine') {
                {{ t('compare.mine') }}
              } @else {
                {{
                  side.team ? t('compare.theirs', { team: side.team }) : t('compare.theirsAlone')
                }}
              }
            </h2>
            <p>
              @if (side.otherName) {
                <strong>{{ t('compare.name') }}</strong> {{ side.words.name }}<br />
              }
              <strong>{{ t('compare.where') }}</strong> {{ side.where.same
              }}<strong>{{ side.where.other }}</strong
              ><br /><strong>{{ t('compare.gave') }}</strong> {{ gifts(t, side.words.gave)
              }}<br /><strong>{{ t('compare.bed') }}</strong>
              {{ t(side.words.wants_bed ? 'compare.yes' : 'compare.no') }}
            </p>
            <div class="by">
              {{
                side.by
                  ? t('compare.by', { name: side.by, time: formats().time(side.at) })
                  : t('compare.you', { time: formats().time(side.at) })
              }}
            </div>
            <button type="button" hhButton="secondary" class="small wide" (click)="keep(side.key)">
              {{ t('compare.keep') }}
            </button>
          </section>
        } @empty {
          <p>{{ t('compare.done') }}</p>
        }
        @if (sides().length) {
          <p class="muted">{{ t('compare.stays') }}</p>
        }
      </main>
    </ng-container>
  `,
  styleUrls: ['./page.css', './compare.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Compare {
  private readonly shift = inject(Shift);
  private readonly router = inject(Router);
  private readonly language = inject(TranslocoService);
  private readonly id = inject(ActivatedRoute).snapshot.paramMap.get('id') ?? '';

  protected readonly formats = computed(
    () => new Formats(this.language.activeLang(), this.shift.note()?.timezone ?? 'UTC'),
  );
  protected readonly sides = computed(() => {
    const found = this.shift.conflictOf(this.id);
    if (!found) return [];
    const { mine, theirs } = found;
    const otherName = mine.name !== theirs.name;
    return [
      {
        key: 'mine' as const,
        words: mine,
        otherName,
        where: whereItDiffers(mine.place, theirs.place),
        team: null,
        by: null,
        at: mine.at,
      },
      {
        key: 'theirs' as const,
        words: theirs,
        otherName,
        where: whereItDiffers(theirs.place, mine.place),
        team: theirs.changed_by_team,
        by: theirs.changed_by,
        at: theirs.changed_at,
      },
    ];
  });

  constructor() {
    markReadyWhen(() => this.shift.state() === 'open');
  }

  /** "Hot drink, blanket" */
  protected gifts(t: Translate, gave: readonly string[]): string {
    const names = gave.map((gift) => t(`gift.${gift}`));
    if (!names.length) return t('compare.nothing');
    return [names[0], ...names.slice(1).map((name) => name.toLowerCase())].join(t('comma'));
  }

  protected async keep(side: 'mine' | 'theirs'): Promise<void> {
    await this.shift.choose(this.id, side);
    await this.router.navigateByUrl('/');
  }
}
