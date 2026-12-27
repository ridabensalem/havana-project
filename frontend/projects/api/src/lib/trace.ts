import { HttpInterceptorFn } from '@angular/common/http';

const random = (bytes: number) =>
  Array.from(crypto.getRandomValues(new Uint8Array(bytes)), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('');

/**
 * Gives each request a random number, so it can be followed from here to the database.
 * The number says nothing about the person or the page.
 */
export const traced: HttpInterceptorFn = (request, next) =>
  next(request.clone({ setHeaders: { traceparent: `00-${random(16)}-${random(8)}-01` } }));
