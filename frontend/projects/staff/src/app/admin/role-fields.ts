import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';
import { TranslocoDirective } from '@jsverse/transloco';
import { GivenRole, SiteName } from 'api';
import { Chip, Field, TextInput } from 'ui';

export interface JobForm {
  role: GivenRole | '';
  site: string;
  until: string;
}

export const NO_JOB: JobForm = { role: '', site: '', until: '' };

export const ROLES: readonly GivenRole[] = [
  'intake_worker',
  'case_worker',
  'kitchen_lead',
  'shelter_manager',
  'outreach_worker',
  'organisation_admin',
  'auditor',
];
const EVERYWHERE: readonly string[] = ['outreach_worker', 'organisation_admin', 'auditor'];

export const needsSite = (role: string) => !!role && !EVERYWHERE.includes(role);

/** What is missing, by field, in the order of the page. */
export function jobMistakes(job: JobForm, today: string): Partial<Record<string, string>> {
  const found: Partial<Record<string, string>> = {};
  if (!job.role) found['role'] = 'admin.missing.role';
  if (needsSite(job.role) && !job.site) found['site'] = 'admin.missing.site';
  if (job.until && job.until < today) found['until'] = 'admin.problem.day_passed';
  return found;
}

/** What the API wants. */
export function jobBody({ role, site, until }: JobForm) {
  return { role: role as GivenRole, site: needsSite(role) ? site : null, until: until || null };
}

/** Which role, where, and until when. */
@Component({
  selector: 'hh-role-fields',
  imports: [Chip, Field, TextInput, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <div class="group" role="group" [attr.aria-label]="t('people.what')">
        <span>{{ t('people.what') }}</span>
        <div class="chips">
          @for (role of roles; track role; let first = $first) {
            <button
              type="button"
              hhChip
              [id]="first ? 'new-role' : null"
              [pressed]="job().role === role"
              (click)="changed.emit({ role })"
            >
              {{ t('role.' + role) }}
            </button>
          }
        </div>
        @if (wrong()['role']; as text) {
          <span class="wrong" role="alert">{{ t(text) }}</span>
        }
      </div>
      @if (needsSite(job().role)) {
        <div class="group" role="group" [attr.aria-label]="t('people.where')">
          <span>{{ t('people.where') }}</span>
          <div class="chips">
            @for (site of sites(); track site.slug; let first = $first) {
              <button
                type="button"
                hhChip
                [id]="first ? 'new-site' : null"
                [pressed]="job().site === site.slug"
                (click)="changed.emit({ site: site.slug })"
              >
                {{ site.name }}
              </button>
            }
          </div>
          @if (wrong()['site']; as text) {
            <span class="wrong" role="alert">{{ t(text) }}</span>
          }
        </div>
      } @else if (job().role) {
        <p class="small">{{ t('people.everywhere') }}</p>
      }
      <label hhField class="short"
        >{{ t('people.until')
        }}<input
          hhInput
          id="new-until"
          type="date"
          [attr.aria-invalid]="!!wrong()['until'] || null"
          [value]="job().until"
          (typed)="changed.emit({ until: $event })"
        />
        @if (wrong()['until']; as text) {
          <span class="wrong">{{ t(text) }}</span>
        }
      </label>
    </ng-container>
  `,
  styleUrls: ['../cases/cases.css', './admin.css'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RoleFields {
  readonly job = input.required<JobForm>();
  readonly sites = input.required<readonly SiteName[]>();
  readonly wrong = input.required<Partial<Record<string, string>>>();
  readonly changed = output<Partial<JobForm>>();
  protected readonly roles = ROLES;
  protected readonly needsSite = needsSite;
}
