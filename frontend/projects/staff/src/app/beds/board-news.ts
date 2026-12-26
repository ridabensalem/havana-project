import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

/** The bed board has changed, so an outreach team may have its answer. */
@Injectable({ providedIn: 'root' })
export class BoardNews {
  readonly changed = new Subject<void>();
}
