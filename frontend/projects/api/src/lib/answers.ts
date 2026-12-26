import { HttpErrorResponse } from '@angular/common/http';

const NO_ANSWER_AFTER = 10_000;

/** The API's own name for a problem, like "bed_taken". */
export function codeOf(error: unknown): string {
  const body: unknown = error instanceof HttpErrorResponse ? error.error : null;
  // A call that expects an empty answer gets the problem as text.
  const found = typeof body === 'string' ? parsed(body) : body;
  return (found as { code?: string } | null)?.code ?? '';
}

function parsed(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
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
