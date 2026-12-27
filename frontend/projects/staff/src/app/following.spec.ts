import { TestBed } from '@angular/core/testing';
import { LiveEvents } from 'api';
import { Following } from './following';

describe('Following a screen', () => {
  it('waits for the newest answer when a look is already on its way', async () => {
    const answers: (() => void)[] = [];
    const look = () => new Promise<void>((done) => answers.push(done));
    TestBed.configureTestingModule({
      providers: [{ provide: LiveEvents, useValue: { follow: () => () => undefined } }],
    });
    const following = TestBed.runInInjectionContext(() => new Following(look));
    let done = 0;
    void following.refresh();
    const asked = [following.refresh(), following.refresh()].map((one) => one.then(() => done++));

    answers[0]();
    await new Promise((later) => setTimeout(later));
    expect(answers.length, 'both share one more look').toBe(2);
    expect(done, 'the first answer is too old for them').toBe(0);

    answers[1]();
    await Promise.all(asked);
    expect(done).toBe(2);
    expect(answers.length).toBe(2);
  });
});
