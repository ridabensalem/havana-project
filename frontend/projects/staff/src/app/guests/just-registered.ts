import { inject, Injectable, signal } from '@angular/core';
import { Api, undoMerge } from 'api';
import { inTime, isNoAnswer } from '../answers';

export interface JustRegistered {
  name: string;
  /** What is held, like "Bed 1-07", or null. */
  held: { what: string; many: boolean; until: string; bed: string; elsewhere: boolean } | null;
  /** The nickname on the earlier record, if the two were linked. */
  linkedTo: string | null;
  merge: string | null;
}

/** Carries the result of the form to the bed board, which says it once. */
@Injectable({ providedIn: 'root' })
export class LastRegistration {
  private readonly api = inject(Api);

  readonly result = signal<JustRegistered | null>(null);
  readonly undo = signal<'possible' | 'busy' | 'done' | 'no_answer' | 'refused'>('possible');

  tell(result: JustRegistered): void {
    this.result.set(result);
    this.undo.set('possible');
  }

  forget(): void {
    this.result.set(null);
  }

  /** Asking twice does no harm, so after no answer staff can simply press again. */
  async undoLink(): Promise<void> {
    const merge = this.result()?.merge;
    if (!merge || this.undo() === 'busy') return;
    this.undo.set('busy');
    try {
      await inTime(this.api.invoke(undoMerge, { merge_id: merge }));
      this.undo.set('done');
    } catch (error) {
      this.undo.set(isNoAnswer(error) ? 'no_answer' : 'refused');
    }
  }
}
