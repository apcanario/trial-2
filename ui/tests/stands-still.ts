import { readFileSync, readdirSync } from 'node:fs';
import { test, type CDPSession, type Page } from '@playwright/test';

type Said = string;
const within = (work: Promise<unknown>, ms = 4000): Promise<Said> => { let t: ReturnType<typeof setTimeout>; return Promise.race([work.then(v => `yes (${JSON.stringify(v)})`, e => `no: ${String(e).split('\n')[0]}`), new Promise<Said>(r => { t = setTimeout(() => r(`no answer in ${ms} ms`), ms); })]).finally(() => clearTimeout(t)); };
const frame = () => new Promise<string>(done => { const from = performance.now(); requestAnimationFrame(() => done(`${Math.round(performance.now() - from)} ms`)); });
const debuggers = new WeakMap<Page, CDPSession>();
/** Before the page does anything (Chromium alone): a debugger that is asked for when the thread is blocked already gets no answer. With no breakpoint it stops nothing. */
export async function watched(page: Page) {
  if (page.context().browser()?.browserType().name() !== 'chromium') return;
  const session = await page.context().newCDPSession(page);
  try { await session.send('Debugger.enable'); } catch (e) { if (String(e).includes('Script execution is prohibited')) return; throw e; } // a page with no script has no debugger
  debuggers.set(page, session);
}
/** A loop in a script stops for the debugger and gives its stack. A thread that waits in the code of the browser does not stop, also when a script called that code. */
async function runs(page: Page) {
  const session = debuggers.get(page);
  if (!session) return 'not asked, there is no debugger';
  let t: ReturnType<typeof setTimeout>;
  const stack = new Promise<Said>(done => {
    session.once('Debugger.paused', ({ callFrames }) => done(`a script, stopped in ${callFrames.slice(0, 8).map(f => `${f.functionName || '(no name)'} (${f.url || 'a script of the test'}:${f.location.lineNumber + 1}:${(f.location.columnNumber ?? 0) + 1})`).join(' < ')}`));
    t = setTimeout(() => done('nothing that a debugger can stop in 3000 ms, so it is in the code of the browser'), 3000);
  });
  void session.send('Debugger.pause').catch(() => {});
  try { return await stack; } finally { clearTimeout(t!); void session.send('Debugger.resume').catch(() => {}); }
}
type Thread = { id: string; name: string; state: string; ticks: number; waits: string };
const threads = (pid: number): Thread[] => { try { return readdirSync(`/proc/${pid}/task`).flatMap(id => { try {
  const of = (file: string) => readFileSync(`/proc/${pid}/task/${id}/${file}`, 'utf8').trim(), stat = of('stat'), after = stat.slice(stat.lastIndexOf(')') + 2).split(' ');
  let waits = '?'; try { waits = of('wchan'); } catch {} // some kernels do not say it
  return [{ id, name: of('comm'), state: after[0], ticks: +after[11] + +after[12], waits }];
} catch { return []; } }); } catch { return []; } };
/** The threads of each process of the browser, by what the kernel says (Linux alone): does the main one work or wait, and which others work? The browser does not say which process has the page: a page that was used has the most seconds. */
async function processes(page: Page) {
  const browser = page.context().browser();
  if (process.platform !== 'linux' || browser?.browserType().name() !== 'chromium') return 'not asked, this is no Chromium on Linux';
  const session = await browser.newBrowserCDPSession(), { processInfo } = await session.send('SystemInfo.getProcessInfo');
  void session.detach().catch(() => {});
  const all = processInfo.filter(p => /^(renderer|browser|GPU)$/i.test(p.type)).map(p => ({ ...p, was: threads(p.id) }));
  await new Promise(done => setTimeout(done, 1000));
  return all.sort((a, b) => b.cpuTime - a.cpuTime).map(p => {
    const now = threads(p.id), worked = (t: Thread) => t.ticks - (p.was.find(w => w.id === t.id)?.ticks ?? 0), main = now.find(t => t.id === String(p.id)), busy = now.filter(t => t !== main && worked(t) > 0);
    // a tick is 10 ms on each Linux that we run on
    return `${p.type} ${p.id} (${p.cpuTime.toFixed(1)} s of work in its life): ${main ? `its main thread worked ${worked(main) * 10} ms of the last 1000, state ${main.state}, waits in ${main.waits === '0' ? 'nothing' : main.waits}` : 'gone'}${busy.length ? `; others that worked: ${busy.map(t => `${t.name} ${worked(t) * 10} ms`).join(', ')}` : ''}`;
  }).join(' | ');
}
/** A test is red, perhaps for a page that stood still: what stood still? No script and no frame here: a script of the page spins. The script and no frame here: the browser draws no more for this page, or, when a second page has none either, for all. All of them: it was slow, or the test waited for something else. When the script gives no answer it says where the thread is too. In an afterEach, for a red test alone; it changes no result. */
export async function standsStill(page: Page) {
  const other = async () => { const second = await page.context().newPage(); try { return await second.evaluate(frame); } finally { void second.close().catch(() => {}); } };
  const [script, drawn, beside] = await Promise.all([within(page.evaluate(() => document.visibilityState)), within(page.evaluate(frame)), within(other(), 8000)]);
  const where = script.startsWith('no answer') ? ` Where is its thread? ${(await within(processes(page), 6000)).replace(/^yes \("(.*)"\)$/, "$1")}. What runs in it: ${await runs(page)}.` : '';
  return `what stands still? The script of the page answers: ${script}. The page gets a frame: ${drawn}. A second page of this browser gets one: ${beside}.${where}`;
}
/** For a file of tests: each page is watched, and a red test says in the log what stood still. */
export function saysWhatStandsStill() {
  test.beforeEach(({ page }) => watched(page));
  test.afterEach(async ({ page }, info) => { if (info.status !== info.expectedStatus) console.log(`${info.title}: ${await standsStill(page)}`); });
}
