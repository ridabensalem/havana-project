import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule } from '@angular/forms';
import { TranslocoDirective } from '@jsverse/transloco';
import {
  Button,
  Checkbox,
  Field,
  Icon,
  IconName,
  Message,
  markReadyAfterRender,
  SectionHeading,
  TextInput,
} from 'ui';
import { SignInFrame } from './frame';
import { previewState } from './preview-state';

@Component({
  selector: 'hh-sign-in',
  imports: [
    Button,
    Checkbox,
    Field,
    Icon,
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
  protected readonly state = previewState();

  // The buttons do nothing until step 3 connects them to the API.
  protected readonly demoRoles: readonly { role: string; icon: IconName }[] = [
    { role: 'intakeWorker', icon: 'bed' },
    { role: 'caseWorker', icon: 'plan' },
    { role: 'kitchenLead', icon: 'pot' },
    { role: 'shelterManager', icon: 'snow' },
  ];

  protected readonly form = inject(NonNullableFormBuilder).group({
    email: '',
    password: '',
    sharedComputer: true,
  });

  constructor() {
    markReadyAfterRender();
  }
}
