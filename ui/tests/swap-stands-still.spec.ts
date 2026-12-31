// What the log says of a page that hangs (stands-still.ts), on two that hang on purpose: one spins in a script, and one waits and runs none.
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { expect, test } from '@playwright/test';
import { standsStill } from './stands-still';

test.skip(({ browserName }) => browserName !== 'chromium', 'only Chromium tells what its threads do');
test.skip(process.platform !== 'linux', 'the time of a thread comes from /proc');
for (const [name, hang, says] of [
  ['a script that spins', () => { setTimeout(() => { for (;;); }); }, /\d+ ([2-9]\d\d|1\d\d\d) ms of 1000, runs/],
  // a request that the page waits for, and that nobody answers
  ['a thread that waits', () => { setTimeout(() => { const ask = new XMLHttpRequest(); ask.open('GET', '/never', false); ask.send(); }); }, /\d+ \d0? ms of 1000, waits \(S\)/],
] as const) test(`the log of a red test tells ${name}`, async ({ page }) => {
  const server = createServer((q, r) => { if (q.url === '/') r.writeHead(200, { 'content-type': 'text/html' }).end('<p>a page'); });
  await new Promise<void>(done => server.listen(0, '127.0.0.1', done));
  try {
    await page.goto(`http://127.0.0.1:${(server.address() as AddressInfo).port}/`);
    await page.evaluate(hang);
    const said = await standsStill(page);
    expect(said).toContain('The script of the page answers: no answer in 4000 ms');
    expect(said).toMatch(says);
  } finally { server.closeAllConnections(); server.close(); }
});
