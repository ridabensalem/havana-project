/*
 * 200 people use the system at the same time, each like someone at a desk: look, think for
 * 2 to 8 seconds, look again. Prints the 95th percentile of each kind of request.
 * Usage: node run.mjs people.json [seconds]. Needs nothing but Node.
 */
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';

const url = process.env.APP_URL ?? 'http://localhost:8099';
const { people, numbers } = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const seconds = Number(process.argv[3] ?? 50);
const WARM_UP = 8;

const token = 'a'.repeat(32);
const took = {};
const failed = {};
const heardAfter = [];
const holds = new Map(); // site -> moment of the last change
const started = performance.now();
const measuring = () => performance.now() - started > WARM_UP * 1000;
let over = false;

async function ask(person, name, path, body, method = body ? 'POST' : 'GET') {
  const begin = performance.now();
  const answer = await fetch(`${url}/api/v1/${path}`, {
    method,
    headers: {
      cookie: `__Host-session=${person.session}; __Host-csrf=${token}`,
      'x-csrftoken': token,
      'idempotency-key': randomUUID(),
      ...(body ? { 'content-type': 'application/json' } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  }).catch((error) => ({
    status: error.cause?.code ?? 'no answer',
    text: async () => '',
  }));
  const text = await answer.text();
  if (measuring()) {
    // 409 is a right answer: someone else was faster.
    if (answer.status < 400 || answer.status === 409)
      (took[name] ??= []).push(performance.now() - begin);
    else {
      const key = `${name} ${answer.status}`;
      failed[key] = (failed[key] ?? 0) + 1;
    }
  }
  return answer.status < 400 && text ? JSON.parse(text) : null;
}

const pick = (list) => list[Math.floor(Math.random() * list.length)];
const NAMES = ['Mohamed', 'Katerina', 'Sofia', 'Bagodu', 'Ledisa', 'Tomaso', 'Nadira', 'Vukola'];

const ACTIONS = {
  async intake_worker(person) {
    const dice = Math.random();
    if (dice < 0.5) return ask(person, 'read: bed board', `sites/${person.site}/board`);
    if (dice < 0.7) return ask(person, 'read: arrivals', `sites/${person.site}/arrivals`);
    if (dice < 0.85) {
      const board = await ask(person, 'read: bed board', `sites/${person.site}/board`);
      const rooms = (board?.rooms ?? []).filter(
        (room) => room.offer.length && room.beds.some((bed) => bed.status === 'free'),
      );
      if (!rooms.length) return;
      const room = pick(rooms);
      const free = room.beds.filter((bed) => bed.status === 'free');
      const bed = { bed: pick(free).id, guest: pick(room.offer) };
      holds.set(person.site, performance.now());
      const held = await ask(person, 'assign a bed', 'bed-holds', bed);
      if (held?.id)
        await ask(person, 'give a bed back', `bed-holds/${held.id}`, undefined, 'DELETE');
      return;
    }
    const form = { nickname: pick(NAMES), birth_year: 1980, site: person.site };
    return ask(person, 'read: check for duplicates', 'guests/duplicate-check', form);
  },
  async case_worker(person) {
    const mine = await ask(person, 'read: my cases', 'cases');
    const list = mine?.cases ?? mine?.mine ?? [];
    if (list.length && Math.random() < 0.6)
      await ask(person, 'read: case plan', `cases/${pick(list).id}`);
    if (Math.random() < 0.3) await ask(person, 'read: reminders', 'reminders');
  },
  async kitchen_lead(person) {
    await ask(person, 'read: kitchen', `sites/${person.site}/kitchen`);
  },
  async shelter_manager(person) {
    const dice = Math.random();
    if (dice < 0.4) return ask(person, 'read: bed board', `sites/${person.site}/board`);
    if (dice < 0.7) return ask(person, 'read: tonight', 'cold-plans/tonight');
    if (dice < 0.85) return ask(person, 'report: 7 nights', 'reports?nights=7');
    if (dice < 0.95) return ask(person, 'report: 90 nights', 'reports?nights=90');
    return ask(person, 'report: next nights', 'reports/next-nights');
  },
};

/** One screen that listens. Says how long after someone pressed "hold" it heard of it. */
async function listen(person, stop) {
  while (!over) {
    try {
      const stream = await fetch(`${url}/api/v1/live?site=${person.site}`, {
        headers: {
          cookie: `__Host-session=${person.session}`,
          accept: 'text/event-stream',
        },
        signal: stop,
      });
      if (stream.status !== 200) throw new Error(`live ${stream.status}`);
      const decoder = new TextDecoder();
      for await (const part of stream.body) {
        const since = holds.get(person.site);
        if (decoder.decode(part).includes('beds_changed') && since && measuring())
          heardAfter.push(performance.now() - since);
      }
    } catch (error) {
      if (over) return;
      failed[String(error.message)] = (failed[String(error.message)] ?? 0) + 1;
      await sleep(1000);
    }
  }
}

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const stop = new AbortController();
const streams = people
  .filter((one) => /intake|manager/.test(one.role))
  .map((one) => listen(one, stop.signal));
await Promise.all(
  people.map(async (person) => {
    await sleep(Math.random() * 5000);
    while (performance.now() - started < (WARM_UP + seconds) * 1000) {
      await ACTIONS[person.role](person);
      await sleep(2000 + Math.random() * 6000);
    }
  }),
);
over = true;
stop.abort();
await Promise.all(streams);

const at = (list, part) =>
  Math.round(list.sort((a, b) => a - b)[Math.floor(part * (list.length - 1))]);
const { id: _, ...counts } = numbers;
console.log(
  Object.entries(counts)
    .map(([name, n]) => `${n} ${name}`)
    .join(', '),
);
const total = Object.values(took).reduce((sum, list) => sum + list.length, 0);
console.log(
  `${people.length} people, ${streams.length} open live streams, ${(total / seconds).toFixed(0)} requests a second\n`,
);
console.log(
  '| What | How often | Half under | 95% under | Slowest |\n| --- | --- | --- | --- | --- |',
);
const line = (name, list) =>
  console.log(
    `| ${name} | ${list.length} | ${at(list, 0.5)} ms | ${at(list, 0.95)} ms | ${at(list, 1)} ms |`,
  );
const reads = Object.entries(took)
  .filter(([name]) => name.startsWith('read'))
  .flatMap(([, list]) => list);
line('**All common reads**', reads);
for (const name of Object.keys(took).sort()) line(name, took[name]);
if (heardAfter.length) line('A bed change on another screen', heardAfter);
console.log('\nFailed:', Object.keys(failed).length ? failed : 'none');
