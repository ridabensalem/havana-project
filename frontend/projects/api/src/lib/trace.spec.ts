import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { traced } from './trace';

describe('The number of a request', () => {
  it('has the shape that the server reads, and is new each time', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([traced])), provideHttpClientTesting()],
    });
    const numbers = ['/api/v1/a', '/api/v1/b'].map((url) => {
      TestBed.inject(HttpClient).get(url).subscribe();
      const sent = TestBed.inject(HttpTestingController).expectOne(url).request;
      return sent.headers.get('traceparent');
    });
    for (const number of numbers) expect(number).toMatch(/^00-[0-9a-f]{32}-[0-9a-f]{16}-01$/);
    expect(numbers[0]).not.toEqual(numbers[1]);
  });
});
