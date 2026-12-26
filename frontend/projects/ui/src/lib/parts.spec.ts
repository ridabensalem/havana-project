import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { Chip, House, Icon, MenuItem, Shell } from '../public-api';

const NO_PAGE = { path: '**', children: [] };

@Component({
  imports: [Chip],
  template: `<button type="button" hhChip [pressed]="on()" (click)="on.set(!on())">Quiet</button>`,
})
class ChipHost {
  readonly on = signal(false);
}

describe('Chip', () => {
  it('tells screen readers whether it is chosen', async () => {
    const fixture = TestBed.createComponent(ChipHost);
    await fixture.whenStable();
    const chip = (fixture.nativeElement as HTMLElement).querySelector('button');
    expect(chip?.getAttribute('aria-pressed')).toBe('false');
    chip?.click();
    await fixture.whenStable();
    expect(chip?.getAttribute('aria-pressed')).toBe('true');
  });
});

describe('House', () => {
  it('draws the public site house at the size in the design', async () => {
    const fixture = TestBed.createComponent(House);
    fixture.componentRef.setInput('label', 'A house');
    fixture.componentRef.setInput('floors', ['xx.x.', 'xxx.x', '.xx.x', 'x.xx.']);
    await fixture.whenStable();
    const svg = (fixture.nativeElement as HTMLElement).querySelector('svg');
    expect(svg?.getAttribute('viewBox')).toBe('0 0 472 404');
    expect(svg?.querySelector('.roof')?.getAttribute('d')).toBe('M4 92L236 6L468 92z');
    expect(svg?.querySelectorAll('.window')).toHaveLength(20);
    expect(svg?.querySelectorAll('.window.lit')).toHaveLength(13);
  });
});

describe('Icon', () => {
  it('turns only drawings with a direction', async () => {
    const fixture = TestBed.createComponent(Icon);
    const svg = fixture.nativeElement as SVGElement;
    fixture.componentRef.setInput('hhIcon', 'van');
    await fixture.whenStable();
    expect(svg.classList.contains('turns')).toBe(true);
    fixture.componentRef.setInput('hhIcon', 'check');
    await fixture.whenStable();
    expect(svg.classList.contains('turns')).toBe(false);
  });
});

describe('Shell', () => {
  it('shows only the menu items it is given and marks the open page', async () => {
    TestBed.configureTestingModule({ providers: [provideRouter([NO_PAGE])] });
    const menu: MenuItem[] = [
      { path: '/beds', label: 'Beds', icon: 'bed' },
      { path: '/arrivals', label: 'Arrivals', icon: 'door' },
    ];
    const fixture = TestBed.createComponent(Shell);
    fixture.componentRef.setInput('text', {
      brand: 'A\nB',
      menu: 'Main',
      signOut: 'Sign out',
      settings: 'Language',
    });
    fixture.componentRef.setInput('settings', '/language');
    fixture.componentRef.setInput('menu', menu);
    fixture.componentRef.setInput('name', 'Dana K.');
    fixture.componentRef.setInput('role', 'Intake worker');
    await TestBed.inject(Router).navigateByUrl('/arrivals');
    await fixture.whenStable();
    const links = [...(fixture.nativeElement as HTMLElement).querySelectorAll('nav a')];
    expect(
      links.map((a) => [
        a.textContent.replace(/\s+(?=\S)/g, (space) => (space.includes('\n') ? '' : space)).trim(),
        a.getAttribute('aria-current'),
      ]),
    ).toEqual([
      ['Beds', null],
      ['Arrivals', 'page'],
      ['DDana K.Intake worker', null],
    ]);
  });
});
