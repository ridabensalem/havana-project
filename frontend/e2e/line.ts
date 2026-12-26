import { AddressInfo, connect, createServer, Socket } from 'node:net';

/**
 * A line to the system that a test can cut. Playwright's own "offline" does not always reach a
 * service worker after a restart, and then a test would pass with a connection.
 */
export async function layLine(to: string) {
  const { hostname, port } = new URL(to);
  const open = new Set<Socket>();
  let cut = false;
  const server = createServer((phone) => {
    if (cut) return void phone.destroy();
    const system = connect(Number(port) || 80, hostname);
    for (const [one, other] of [
      [phone, system],
      [system, phone],
    ] as const) {
      open.add(one);
      one.on('error', () => other.destroy());
      one.on('close', () => (open.delete(one), other.destroy()));
      one.pipe(other);
    }
  });
  await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
  return {
    url: `http://localhost:${(server.address() as AddressInfo).port}`,
    cut: () => {
      cut = true;
      for (const socket of open) socket.destroy();
    },
    mend: () => (cut = false),
    remove: () => server.close(),
  };
}
