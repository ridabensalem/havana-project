import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslocoDirective } from '@jsverse/transloco';
import { draftOf, SignInApi } from 'api';
import {
  Button,
  Checkbox,
  Field,
  Icon,
  IconName,
  Language,
  LanguageCode,
  Languages,
  markReadyAfterRender,
  Message,
  SectionHeading,
  TextInput,
} from 'ui';
import { Session } from '../session';
import { SignInFrame } from './frame';

type Problem = 'wrong' | 'too_many' | 'offline';

@Component({
  selector: 'hh-sign-in',
  imports: [
    Button,
    Checkbox,
    Field,
    Icon,
    Languages,
    Message,
    ReactiveFormsModule,
    SectionHeading,
    SignInFrame,
    TextInput,
    TranslocoDirective,
  ],
  templateUrl: './sign-in.html',
  styleUrl: './sign-in.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SignIn {
  private readonly api = inject(SignInApi);
  private readonly session = inject(Session);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute).snapshot;
  private readonly draft = draftOf(this.route);
  private readonly language = inject(Language);
  private busy = false;

  protected readonly demo = this.route.data['demo'] === true;
  protected readonly problem = signal<Problem | null>(
    this.draft?.state === 'wrong' ? 'wrong' : null,
  );
  protected readonly notice = signal(
    this.draft?.state === 'signed-out' ? 'signed-out' : this.session.notice,
  );

  protected readonly personas: readonly { id: string; label: string; icon: IconName }[] = [
    { id: 'dana', label: 'demoRole.intakeWorker', icon: 'bed' },
    { id: 'amira', label: 'demoRole.caseWorker', icon: 'plan' },
    { id: 'tomas', label: 'demoRole.kitchenLead', icon: 'pot' },
    { id: 'helena', label: 'demoRole.shelterManager', icon: 'snow' },
    { id: 'vera', label: 'demoRole.admin', icon: 'home' },
    { id: 'ivo', label: 'demoRole.auditor', icon: 'eye' },
  ];

  protected readonly form = inject(NonNullableFormBuilder).group({
    email: '',
    password: '',
    sharedComputer: true,
  });

  constructor() {
    this.session.notice = null;
    markReadyAfterRender();
  }

  protected async speak(code: LanguageCode): Promise<void> {
    if (!(await this.language.choose(code, 'signIn.pageTitle'))) this.problem.set('offline');
  }

  protected async submit(): Promise<void> {
    await this.once(async () => {
      const { email, password, sharedComputer } = this.form.getRawValue();
      const answer = await this.api.password(email.trim(), password);
      this.session.sharedComputer = sharedComputer;
      this.form.controls.password.reset();
      if (answer === 'needs_code') await this.router.navigateByUrl('/sign-in/code');
      else if (answer === 'signed_in') await this.session.begin();
      else this.problem.set(answer === 'start_again' ? 'offline' : answer);
    });
  }

  protected async tryAs(persona: string): Promise<void> {
    await this.once(() => this.session.beginDemo(persona));
  }

  /** Ignores a second press while the first is on its way. */
  private async once(work: () => Promise<void>): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.problem.set(null);
    this.notice.set(null);
    try {
      await work();
    } catch {
      this.problem.set('offline');
    } finally {
      this.busy = false;
    }
  }
}
