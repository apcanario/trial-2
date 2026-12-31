// What the log says of a page that stands still (stands-still.ts): two that are made to hang, one by a loop in a script and one by a thread that waits, and one that is well.
import { createServer, type Server } from 'node:http';
import { expect, test, type Page } from '@playwright/test';
import { standsStill, watched } from './stands-still';

let server: Server, at = '';
test.beforeAll(async () => {
  // `/never` gets no answer, so a request that the page waits for holds its thread
  server = createServer((q, r) => { if (q.url !== '/never') r.writeHead(200, { 'content-type': 'text/html' }).end('<!doctype html><title>x</title><p>x'); });
  await new Promise<void>(done => server.listen(0, '127.0.0.1', done));
  at = `http://127.0.0.1:${(server.address() as { port: number }).port}/`;
});
test.afterAll(() => { server.closeAllConnections(); server.close(); });
test.skip(({ browserName }) => browserName !== 'chromium' || process.platform !== 'linux', 'the debugger and the kernel are asked in Chromium on Linux alone');

const hung = async (page: Page, how: () => void) => { await watched(page); await page.goto(at); await page.evaluate(how); await new Promise(done => setTimeout(done, 500)); /* it hangs after 50 ms, when evaluate has its answer */ return standsStill(page); };

test('a script that never ends: the log names the function and its line, and the thread works', async ({ page }) => {
  const said = await hung(page, () => { setTimeout(function neverEnds() { for (;;); }, 50); });
  expect(said).toContain('The script of the page answers: no answer in 4000 ms');
  expect(said).toMatch(/What runs in it: a script, stopped in neverEnds \([^)]*:\d+:\d+\)/);
  expect(+said.match(/renderer \d+ \([^)]*\): its main thread worked (\d+) ms/)![1]).toBeGreaterThan(200);
});
test('a thread that waits: the log says that no script stops, and what the thread waits in', async ({ page }) => {
  const said = await hung(page, () => { setTimeout(() => { const ask = new XMLHttpRequest(); ask.open('GET', '/never', false); ask.send(); }, 50); });
  expect(said).toContain('The script of the page answers: no answer in 4000 ms');
  expect(said).toContain('What runs in it: nothing that a debugger can stop');
  expect(said).toMatch(/renderer \d+ \([^)]*\): its main thread worked \d{1,2} ms of the last 1000, state S, waits in \w+/);
});
test('a page that is well: nothing is asked of its thread', async ({ page }) => {
  const said = await hung(page, () => {});
  expect(said).toContain('The script of the page answers: yes');
  expect(said).not.toContain('Where is its thread?');
});
