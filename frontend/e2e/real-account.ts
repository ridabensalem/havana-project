import { execFileSync } from 'node:child_process';
import { createHmac, randomUUID } from 'node:crypto';

export const PASSWORD = 'an-invented-long-password';

const manage = (command: readonly string[], input = '') =>
  execFileSync('docker', ['compose', 'exec', '-T', 'api', 'python', 'manage.py', ...command], {
    input,
    cwd: '..',
    stdio: ['pipe', 'ignore', 'pipe'],
  });

/** Makes a new invented account in the running system, as an administrator would. */
export function createStaff(...role: string[]): string {
  const email = `browser-test-${randomUUID().slice(0, 8)}@example.org`;
  manage(['create_staff', email, 'Browser Test', ...role], `${PASSWORD}\n`);
  return email;
}

export const putInTeam = (email: string, team: string) => manage(['put_in_team', email, team]);

/** What an authenticator app does with the key. */
export function codeFor(key: string, step: number): string {
  const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  const bits = [...key.replace(/\s/g, '')]
    .map((letter) => letters.indexOf(letter).toString(2).padStart(5, '0'))
    .join('');
  const secret = Buffer.from((bits.match(/.{8}/g) ?? []).map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const digest = createHmac('sha1', secret).update(counter).digest();
  const start = (digest.at(-1) ?? 0) & 15;
  return String((digest.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, '0');
}

export const now = () => Math.floor(Date.now() / 30_000);
