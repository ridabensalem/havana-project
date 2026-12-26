import { Gift, TonightContact } from 'api';
import { Formats, IconName } from 'ui';
import { Box } from './store/cards';

export type Translate = (key: string, values?: Record<string, unknown>) => string;

export interface BoxWords {
  look: 'wait' | 'sent' | 'yes' | 'no';
  icon: IconName;
  title: string;
  text: string;
}

/** "Tea and blanket" */
function given(t: Translate, formats: Formats, gave: readonly Gift[]): string {
  const text = formats.list(gave.map((gift) => t(`given.${gift}`)));
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function ride(t: Translate, formats: Formats, { team, at }: NonNullable<TonightContact['ride']>) {
  return at ? t('box.ride', { team, time: formats.time(at) }) : t('box.rideNoTime', { team });
}

/** Solid yellow is only for `confirmed`. Everything that is not certain is dashed. */
export function boxWords(
  t: Translate,
  formats: Formats,
  box: Box,
  gave: readonly Gift[],
): BoxWords {
  const { kind } = box;
  const gifts = given(t, formats, gave);
  switch (kind) {
    case 'bed-unsent':
      return { look: 'wait', icon: 'clock', title: t(`box.${kind}`), text: t(`box.${kind}Text`) };
    case 'change-unsent':
      return {
        look: 'wait',
        icon: 'clock',
        title: t(`box.${kind}`),
        text: t('box.bed-unsentText'),
      };
    case 'gifts-unsent':
    case 'gifts-sent': {
      const [look, icon] =
        kind === 'gifts-sent' ? (['sent', 'check'] as const) : (['wait', 'clock'] as const);
      const key = gave.length ? kind : kind.replace('gifts', 'nothing');
      return { look, icon, title: t(`box.${key}`, { gifts }), text: t('box.noBed') };
    }
    case 'conflict':
      return {
        look: 'wait',
        icon: 'warning',
        title: t('box.conflict'),
        text: t('box.conflictText'),
      };
    case 'rejected':
      return {
        look: 'wait',
        icon: 'warning',
        title: t('box.rejected'),
        text: t(`problem.${box.problem ?? 'not_understood'}`),
      };
    case 'sent': {
      const time = box.at ? formats.time(box.at) : '';
      return {
        look: 'sent',
        icon: box.ride ? 'van' : 'clock',
        title: t('box.sent'),
        text: box.ride ? ride(t, formats, box.ride) : t('box.sentText', { time }),
      };
    }
    case 'confirmed': {
      const words = { site: box.site, bed: box.label };
      return {
        look: 'yes',
        icon: 'check',
        title: t('box.confirmed'),
        text: box.until
          ? t('box.heldText', { ...words, time: formats.time(box.until) })
          : t('box.confirmedText', words),
      };
    }
    case 'was-held':
      return {
        look: 'wait',
        icon: 'warning',
        title: t('box.was-held', { time: box.until ? formats.time(box.until) : '' }),
        text: t('box.was-heldText'),
      };
    case 'lapsed':
      return {
        look: 'no',
        icon: 'warning',
        title: t('box.lapsed'),
        text: box.until
          ? t('box.lapsedText', { time: formats.time(box.until) })
          : t('box.callDesk'),
      };
    case 'declined':
      return { look: 'no', icon: 'warning', title: t('box.declined'), text: t('box.declinedText') };
    case 'closed':
      return { look: 'no', icon: 'warning', title: t('box.closed'), text: t('box.callDesk') };
  }
}

/** "Bus station, north door" next to "Bus station, ticket hall": the parts that differ. */
export function whereItDiffers(mine: string, theirs: string): { same: string; other: string } {
  const [a, b] = [mine.split(/(?<=[,،] )/), theirs.split(/(?<=[,،] )/)];
  let equal = 0;
  while (equal < a.length && a[equal] === b[equal]) equal++;
  return { same: a.slice(0, equal).join(''), other: a.slice(equal).join('') };
}

const EASY = new Set(['123456', '654321', '012345', '543210', '121212', '123123', '112233']);
/** Null, or the key of what is wrong with a new PIN. */
export function pinProblem(pin: string, again: string): 'six' | 'easy' | 'different' | null {
  if (!/^\d{6}$/.test(pin)) return 'six';
  if (EASY.has(pin) || new Set(pin).size === 1) return 'easy';
  return pin === again ? null : 'different';
}
