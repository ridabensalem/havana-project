import { HttpContext, HttpContextToken, HttpInterceptorFn } from '@angular/common/http';

const BY_ITSELF = new HttpContextToken(() => false);

/** For requests a page makes by itself. They do not keep a shared computer signed in. */
export const background = () => new HttpContext().set(BY_ITSELF, true);

export const markBackground: HttpInterceptorFn = (request, next) =>
  next(
    request.context.get(BY_ITSELF)
      ? request.clone({ setHeaders: { 'X-Background': '1' } })
      : request,
  );
