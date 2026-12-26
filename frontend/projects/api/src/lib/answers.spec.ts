import { HttpErrorResponse } from '@angular/common/http';
import { codeOf } from './answers';

const refusal = (error: unknown) => new HttpErrorResponse({ status: 409, error });

describe('codeOf', () => {
  it('finds the name of a problem, also if the call expected no answer', () => {
    const body = { code: 'already_used', message: '' };
    expect(codeOf(refusal(body))).toBe('already_used');
    expect(codeOf(refusal(JSON.stringify(body)))).toBe('already_used');
  });

  it('is empty for anything else', () => {
    for (const error of ['<html>Bad gateway</html>', '', null, 'null', '[]']) {
      expect(codeOf(refusal(error))).toBe('');
    }
    expect(codeOf(new Error('No answer in time'))).toBe('');
  });
});
