import { ChangeDetectionStrategy, Component, effect, inject } from '@angular/core';
import { Router, RouterOutlet } from '@angular/router';
import { Shift } from './store/shift';

@Component({
  selector: 'hh-root',
  imports: [RouterOutlet],
  template: '<router-outlet />',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {
  constructor() {
    const [shift, router] = [inject(Shift), inject(Router)];
    let wasOpen = false;
    effect(() => {
      const state = shift.state();
      // The shift ended, perhaps in another tab. No record may stay on the screen.
      if (wasOpen && state === 'none') void router.navigateByUrl('/sign-in');
      wasOpen = state === 'open';
    });
  }
}
