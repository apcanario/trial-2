import { readFileSync } from 'node:fs';
import type { Page } from '@playwright/test';

type Said = string;
const within = (work: Promise<unknown>, ms = 4000): Promise<Said> => { let t: ReturnType<typeof setTimeout>; return Promise.race([work.then(v => `yes (${JSON.stringify(v)})`, e => `no: ${String(e).split('\n')[0]}`), new Promise<Said>(r => { t = setTimeout(() => r(`no answer in ${ms} ms`), ms); })]).finally(() => clearTimeout(t)); };
const frame = () => new Promise<string>(done => { const from = performance.now(); requestAnimationFrame(() => done(`${Math.round(performance.now() - from)} ms`)); });
type Thread = { state: string; ticks: number };
/** The first thread of a process, that is the thread of the page: its state (R: it runs, S and D: it waits) and the time that it had of a processor, in hundredths of a second. Null where there is no /proc (macOS), or when the process is gone. */
const threadOf = (pid: number): Thread | null => { try { const all = readFileSync(`/proc/${pid}/task/${pid}/stat`, 'utf8'), f = all.slice(all.lastIndexOf(')') + 2).split(' '); return { state: f[0], ticks: +f[11] + +f[12] }; } catch { return null; } };
/** What the thread of each page of this browser does in a second, asked of the browser and the system and not of the page: a page that hangs does not answer. */
async function threads(page: Page, ms = 1000) {
  const browser = page.context().browser();
  if (browser?.browserType().name() !== 'chromium') return 'not asked, only Chromium tells it';
  const cdp = await browser.newBrowserCDPSession();
  try {
    const { processInfo } = await cdp.send('SystemInfo.getProcessInfo'), pids = processInfo.filter(p => p.type === 'renderer').map(p => p.id), was = pids.map(threadOf);
    await new Promise(r => setTimeout(r, ms));
    return pids.map((pid, i) => { const now = threadOf(pid), from = was[i]; return now && from ? `${pid} ${(now.ticks - from.ticks) * 10} ms of ${ms}, ${now.state === 'R' ? 'runs' : `waits (${now.state})`}` : `${pid} not known`; }).join('; ') || 'no page process';
  } finally { void cdp.detach().catch(() => {}); }
}
/** A test is red, perhaps for a page that stood still: what stood still? No script and no frame here: a script of the page spins. The script and no frame here: the browser draws no more for this page, or, when a second page has none either, for all. All of them: it was slow, or the test waited for something else. When the script does not answer, the threads say which of two it is: one that had nearly all of the second spins in a script or in the work of the page; one that had nearly none waits, and no script runs. In an afterEach, for a red test alone; it changes no result. */
export async function standsStill(page: Page) {
  const busy = await within(threads(page), 8000);
  const other = async () => { const second = await page.context().newPage(); try { return await second.evaluate(frame); } finally { void second.close().catch(() => {}); } };
  const [script, drawn, beside] = await Promise.all([within(page.evaluate(() => document.visibilityState)), within(page.evaluate(frame)), within(other(), 8000)]);
  return `what stands still? The script of the page answers: ${script}. The page gets a frame: ${drawn}. A second page of this browser gets one: ${beside}. The threads of the pages, before all that: ${busy}.`;
}
