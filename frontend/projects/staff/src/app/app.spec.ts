import { ApplicationInitStatus } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { App } from './app';
import { appConfig } from './app.config';

describe('Staff app', () => {
  it('opens the sign-in page with real sentences, not translation keys', async () => {
    TestBed.configureTestingModule({ providers: appConfig.providers });
    // The browser waits for this before it shows anything. TestBed does not.
    await TestBed.inject(ApplicationInitStatus).donePromise;
    const fixture = TestBed.createComponent(App);
    await TestBed.inject(Router).navigateByUrl('/');
    await fixture.whenStable();
    const page = fixture.nativeElement as HTMLElement;
    expect(TestBed.inject(Router).url).toBe('/sign-in');
    expect(page.querySelector('h1')?.textContent).toBe('Staff sign in');
    expect(page.textContent).not.toMatch(/signIn\.|role\./);
    expect(document.title).toBe('Staff sign in');
  });
});
