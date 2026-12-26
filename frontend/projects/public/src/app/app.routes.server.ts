import { RenderMode, ServerRoute } from '@angular/ssr';

/** The build writes the first page of each language as HTML. There is no server that renders pages. */
export const serverRoutes: ServerRoute[] = [
  { path: '', renderMode: RenderMode.Prerender },
  { path: 'ar', renderMode: RenderMode.Prerender },
  { path: 'fr', renderMode: RenderMode.Prerender },
  { path: '**', renderMode: RenderMode.Client },
];
