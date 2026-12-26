import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { Icon, Logo } from 'ui';
import { Shift } from './store/shift';

/** Says all the time whether there is a connection, and what is only on this phone. */
@Component({
  selector: 'hh-connection',
  imports: [Icon, RouterLink, TranslocoDirective],
  template: `
    <ng-container *transloco="let t">
      <svg [hhIcon]="bar().icon" [size]="22"></svg>
      <span>{{ t('bar.' + bar().key, { n: bar().n }) }}</span>
      @if (shift.signedOut()) {
        <a routerLink="/sign-in">{{ t('bar.signIn') }}</a>
      }
    </ng-container>
  `,
  styles: `
    :host {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 12px 20px;
      border-bottom: 1px solid var(--line);
      background: var(--surface);
      font-weight: 700;
      font-size: 16px;
    }
    :host(.lit) {
      border-bottom: 0;
      background: var(--lit);
    }
    :host(.lit) a {
      color: var(--text);
    }
    a {
      flex: none;
      min-height: 24px;
    }
  `,
  host: { role: 'status', '[class.lit]': '!shift.online() || shift.signedOut()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Connection {
  protected readonly shift = inject(Shift);
  /** On the form it only says that writing is safe. */
  readonly writing = input(false);

  protected readonly bar = computed(() => {
    const { shift } = this;
    const all = shift.unsent();
    const real = shift.realUnsent();
    const needs = shift.needsPerson();
    if (shift.signedOut()) return { icon: 'warning', key: 'signedOut', n: all } as const;
    if (!shift.online()) {
      const key = this.writing() ? 'offline0' : all > 1 ? 'offline' : all ? 'offline1' : 'offline0';
      return { icon: 'offline', key, n: all } as const;
    }
    if (needs) return { icon: 'warning', key: needs > 1 ? 'needs' : 'needs1', n: needs } as const;
    if (real) return { icon: 'clock', key: real > 1 ? 'sending' : 'sending1', n: real } as const;
    const missing = shift.notStored();
    if (missing === 'missing') return { icon: 'warning', key: 'cannot', n: 0 } as const;
    if (missing) return { icon: 'clock', key: 'notReady', n: 0 } as const;
    if (all) return { icon: 'check', key: all > 1 ? 'examples' : 'example1', n: all } as const;
    return { icon: 'check', key: 'sent', n: 0 } as const;
  });
}

/** The dark band above sign in and the PIN. */
@Component({
  selector: 'hh-night',
  imports: [Logo, TranslocoDirective],
  template: '<hh-logo *transloco="let t">{{ t("brand") }}</hh-logo>',
  styles: `
    :host {
      display: block;
      padding: 26px 20px;
      background: var(--night);
      color: var(--surface);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Night {}
