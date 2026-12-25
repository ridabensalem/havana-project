import { Injectable } from '@angular/core';

/** The server shows life every 20 seconds. After this long, the connection is gone. */
const SILENCE = 45_000;
/** The server ends each stream after 5 minutes. A quick reconnect is not worth a message. */
const PATIENCE = 8_000;
const TRY_AGAIN = 5_000;

/** Follows the changes of one shelter. An event says only that something changed. */
@Injectable({ providedIn: 'root' })
export class LiveEvents {
  /** Calls `changed` when it is time to fetch again. Returns a function that stops. */
  follow(site: string, changed: () => void, alive: (ok: boolean) => void): () => void {
    let source: EventSource | undefined;
    let silence: ReturnType<typeof setTimeout> | undefined;
    let patience: ReturnType<typeof setTimeout> | undefined;
    let retry: ReturnType<typeof setTimeout> | undefined;

    const worry = () => {
      patience ??= setTimeout(() => alive(false), PATIENCE);
    };
    const hear = () => {
      clearTimeout(patience);
      patience = undefined;
      clearTimeout(silence);
      silence = setTimeout(open, SILENCE);
      alive(true);
    };
    const open = () => {
      clearTimeout(silence);
      clearTimeout(retry);
      source?.close();
      worry();
      if (typeof EventSource === 'undefined') return;
      source = new EventSource(`/api/v1/live?site=${encodeURIComponent(site)}`);
      source.addEventListener('ready', () => {
        hear();
        changed(); // Something may have changed while nobody was listening.
      });
      source.addEventListener('heartbeat', hear);
      source.addEventListener('message', () => {
        hear();
        changed();
      });
      source.addEventListener('error', () => {
        worry();
        // The browser reconnects by itself, except after an error answer.
        if (source?.readyState === EventSource.CLOSED) retry = setTimeout(open, TRY_AGAIN);
      });
    };

    open();
    return () => {
      source?.close();
      for (const timer of [silence, patience, retry]) clearTimeout(timer);
    };
  }
}
