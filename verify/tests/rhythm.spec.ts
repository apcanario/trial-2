// The rule `rhythm` on a long page: the work grows with the lines, not with their square, and the findings keep the
// order of the page. Comparisons are counted, not timed, so a slow machine does not change the answer.
import { test, expect } from '@playwright/test';
import { resolveConfig, type Opts } from '../config.ts';
import { check } from '../rules/rhythm.ts';

const opts = { ...resolveConfig({ base: import.meta.dirname, pages: [] }), theme: 'light', events: { console: [], blocked: [], failedImages: [] } } as Opts;

test('a page of 1,000 lines: each line is compared with its neighbours only', async ({ page }) => {
  // every 100th line touches the next one; one drawn line lies between two texts
  const line = (i: number) => `<p id="l${i}" style="margin:0 0 ${i % 100 === 50 ? 1 : 10}px">Line ${i}</p>`;
  await page.setContent(`<!doctype html><body style="font:16px/20px sans-serif">${Array.from({ length: 1000 }, (_, i) => line(i)).join('')}
    <p id="a" style="margin:0;padding-bottom:1px;border-bottom:1px solid #000">Above</p><p id="b" style="margin:0">Under</p>`);
  await page.evaluate(() => {
    const w = window as unknown as { asked: number }, was = Node.prototype.contains;
    w.asked = 0;
    Node.prototype.contains = function (o) { w.asked++; return was.call(this, o); };
  });
  const r = await check(page, opts);
  expect(r.examined).toBe(1002);
  expect(r.findings.map(f => f.match(/#\w+/g)!.join(' '))).toEqual(
    [...Array.from({ length: 10 }, (_, i) => `#l${i * 100 + 50} #l${i * 100 + 51}`), '#a #b']);
  expect(r.findings.at(-1)).toMatch(/a rule \d\.\d px from a line of text, under 6 px$/);
  expect(await page.evaluate(() => (window as unknown as { asked: number }).asked)).toBeLessThan(5000);
});
