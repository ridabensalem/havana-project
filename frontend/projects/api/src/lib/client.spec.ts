import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Api, Health, health } from '../public-api';

describe('Generated API client', () => {
  it('calls the API on the same address as the app', async () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const answer: Health = { status: 'ok', database: 'ok', redis: 'ok' };

    const result = TestBed.inject(Api).invoke(health);
    TestBed.inject(HttpTestingController).expectOne('/api/v1/health').flush(answer);

    expect(await result).toEqual(answer);
  });
});
