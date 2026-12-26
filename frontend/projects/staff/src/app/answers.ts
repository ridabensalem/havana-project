import { HttpErrorResponse } from '@angular/common/http';

const NO_ANSWER_AFTER = 10_000;

/** The API's own name for a problem, like "bed_taken". */
export function codeOf(error: unknown): string {
  const body =
    error instanceof HttpErrorResponse ? (error.error as { code?: string } | null) : null;
  return body?.code ?? '';
}

/** The request may or may not have arrived. */
export function isNoAnswer(error: unknown): boolean {
  return !(error instanceof HttpErrorResponse) || [0, 502, 503, 504].includes(error.status);
}

export const after = <T>(time: number, value: T) =>
  new Promise<T>((resolve) => setTimeout(resolve, time, value));

export function inTime<T>(work: Promise<T>, within = NO_ANSWER_AFTER): Promise<T> {
  const late = new Promise<never>((_, reject) => {
    const timer = setTimeout(() => reject(new Error('No answer in time')), within);
    const stop = () => clearTimeout(timer);
    work.then(stop, stop);
  });
  return Promise.race([work, late]);
}
