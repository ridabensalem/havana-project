// Must be there before Dexie is loaded.
import 'fake-indexeddb/auto';

// The copies that the test database makes belong to Node, not to the page of the test, and Web
// Crypto refuses them. A browser has only one kind of Uint8Array.
const copy = globalThis.structuredClone;
globalThis.structuredClone = <T>(value: T): T => ours(copy(value)) as T;

function ours(value: unknown): unknown {
  if (ArrayBuffer.isView(value)) return Uint8Array.from(value as Uint8Array);
  if (Array.isArray(value)) return value.map(ours);
  if (Object.prototype.toString.call(value) !== '[object Object]') return value;
  return Object.fromEntries(Object.entries(value as object).map(([key, of]) => [key, ours(of)]));
}
