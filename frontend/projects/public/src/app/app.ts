import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';

@Component({
  selector: 'hh-root',
  imports: [RouterOutlet, TranslocoDirective],
  template: `
    <div class="page" *transloco="let t">
      <router-outlet />
      <footer>
        <div>
          <span>{{ t('footer.invented') }}</span><a href="/staff/">{{ t('footer.staff') }}</a>
        </div>
      </footer>
    </div>
  `,
  styles: `
    .page {
      display: flex;
      flex-direction: column;
      min-height: 100vh;
      background: var(--surface);
      font-size: 18px;
      line-height: 1.5;
    }
    footer {
      background: var(--night);
      color: var(--ground);
    }
    footer div {
      box-sizing: border-box;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 8px 24px;
      width: 100%;
      max-width: 1200px;
      margin: 0 auto;
      padding: 28px 32px;
      font-size: 16px;
    }
    footer a {
      color: var(--surface);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {}
