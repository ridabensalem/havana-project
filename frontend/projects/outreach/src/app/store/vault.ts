import Dexie, { Table } from 'dexie';

/** As OWASP recommends for this method. It takes a phone about half a second. */
const ROUNDS = 600_000;

/** Encrypted, and tied to its own id. */
interface Sealed {
  iv: Uint8Array<ArrayBuffer>;
  data: Uint8Array<ArrayBuffer>;
}

/** What the PIN page needs. It is not encrypted, so it says nothing about a guest. */
export interface ShiftNote {
  id: 'shift';
  staff: string;
  team: string | null;
  timezone: string;
  since: string;
  demo: boolean;
  /** Milliseconds that the server's clock is ahead of this phone. */
  ahead: number;
  salt: Uint8Array<ArrayBuffer>;
  proof: Sealed;
  wrongTries: number;
  waitUntil: number;
}

export interface QueueRow extends Sealed {
  number: number;
  id: string;
}
export interface KeptRow extends Sealed {
  id: 'tonight';
  savedAt: number;
}

class Database extends Dexie {
  readonly notes!: Table<ShiftNote, string>;
  readonly kept!: Table<KeptRow, string>;
  readonly queue!: Table<QueueRow, string>;

  constructor() {
    super('havana-outreach');
    this.version(1).stores({ notes: 'id', kept: 'id, savedAt', queue: 'id, number' });
  }
}

/**
 * The records on this phone. Each one is encrypted with a key made from the PIN. The key is
 * only in memory and cannot be read out. See docs/THREAT-MODEL.md for what this does not stop.
 */
export class Vault {
  private readonly database = new Database();
  private key: CryptoKey | null = null;

  note(): Promise<ShiftNote | undefined> {
    return this.database.notes.get('shift');
  }

  changeNote(change: Partial<ShiftNote>): Promise<unknown> {
    return this.database.notes.update('shift', change);
  }

  async create(pin: string, about: Omit<ShiftNote, 'id' | 'salt' | 'proof'>): Promise<ShiftNote> {
    const salt = crypto.getRandomValues(new Uint8Array(16));
    this.key = await keyFrom(pin, salt);
    const proof = await this.seal('proof', 'open');
    const note: ShiftNote = { ...about, id: 'shift', salt, proof };
    const { notes, kept, queue } = this.database;
    await this.database.transaction('rw', notes, kept, queue, async () => {
      await Promise.all([notes.clear(), kept.clear(), queue.clear()]);
      await notes.put(note);
    });
    return note;
  }

  /** False if the PIN is wrong. */
  async open(pin: string, { salt, proof }: ShiftNote): Promise<boolean> {
    this.key = await keyFrom(pin, salt);
    try {
      await this.unseal('proof', proof);
      return true;
    } catch {
      this.key = null;
      return false;
    }
  }

  async queued<T>(): Promise<T[]> {
    const rows = await this.database.queue.orderBy('number').toArray();
    return Promise.all(rows.map((row) => this.unseal<T>(row.id, row)));
  }

  count(): Promise<number> {
    return this.database.queue.count();
  }

  async kept<T>(): Promise<T | null> {
    const row = await this.database.kept.get('tonight');
    return row ? this.unseal<T>(row.id, row) : null;
  }

  /** All or nothing, so a sent record leaves the phone only when the newest list is on it. */
  async settle<T extends { id: string; number: number }>(change: {
    remove: readonly string[];
    update: readonly T[];
    kept?: unknown;
    savedAt?: number;
  }): Promise<void> {
    const rows = await Promise.all(
      change.update.map(async (entry) => ({
        number: entry.number,
        id: entry.id,
        ...(await this.seal(entry.id, entry)),
      })),
    );
    const list = change.kept === undefined ? null : await this.seal('tonight', change.kept);
    const { kept, queue } = this.database;
    await this.database.transaction('rw', kept, queue, async () => {
      await queue
        .where('id')
        .anyOf([...change.remove])
        .delete();
      await queue.bulkPut(rows);
      if (list) await kept.put({ id: 'tonight', savedAt: change.savedAt ?? 0, ...list });
    });
  }

  /** Works without the PIN, because nobody may come back to type it. */
  async forgetKeptBefore(moment: number): Promise<void> {
    await this.database.kept.where('savedAt').below(moment).delete();
  }

  async empty(): Promise<void> {
    this.key = null;
    const { notes, kept, queue } = this.database;
    await this.database.transaction('rw', notes, kept, queue, async () => {
      await Promise.all([notes.clear(), kept.clear(), queue.clear()]);
    });
  }

  /** What someone finds who reads the storage of the phone. For the tests. */
  async everything() {
    const { notes, kept, queue } = this.database;
    const [a, b, c] = await Promise.all([notes.toArray(), kept.toArray(), queue.toArray()]);
    return { notes: a, kept: b, queue: c };
  }

  private async seal(id: string, value: unknown): Promise<Sealed> {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const text = new TextEncoder().encode(JSON.stringify(value));
    const data = await crypto.subtle.encrypt(method(iv, id), this.opened(), text);
    return { iv, data: new Uint8Array(data) };
  }

  private async unseal<T>(id: string, { iv, data }: Sealed): Promise<T> {
    const text = await crypto.subtle.decrypt(method(iv, id), this.opened(), data);
    return JSON.parse(new TextDecoder().decode(text)) as T;
  }

  private opened(): CryptoKey {
    if (!this.key) throw new Error('The records are locked');
    return this.key;
  }
}

const method = (iv: Uint8Array<ArrayBuffer>, id: string) => ({
  name: 'AES-GCM',
  iv,
  additionalData: new TextEncoder().encode(id),
});

async function keyFrom(pin: string, salt: Uint8Array<ArrayBuffer>): Promise<CryptoKey> {
  const typed = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(pin),
    'PBKDF2',
    false,
    ['deriveKey'],
  );
  return crypto.subtle.deriveKey(
    { name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ROUNDS },
    typed,
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt'],
  );
}
