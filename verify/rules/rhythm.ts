// rhythm: no two text blocks touch. Inside each box named by `@rhythm` (the body when none is named), two lines of
// text of two different blocks, one above the other, are at least `rhythm` px apart, or a rule between them (a
// border-top or -bottom of an element not framed on its sides) has at least that much on either side.
import type { Check } from '../config.ts';
import { inPage } from './common.ts';

export const check: Check = (page, o) => inPage(page, String.raw`
const out = [], min = arg.min; let n = 0;
const clear = c => { const m = (c || '').match(/rgba?\(([^)]+)\)/); if (!m) return true;
  const p = m[1].split(/[ ,\/]+/).filter(Boolean); return p.length > 3 && parseFloat(p[3]) === 0; };
const ruled = (cs, s) => parseFloat(cs['border' + s + 'Width']) > 0 && cs['border' + s + 'Style'] !== 'none' && !clear(cs['border' + s + 'Color']);
const framed = cs => ['Left', 'Right', 'Top', 'Bottom'].every(s => ruled(cs, s)) || !clear(cs.backgroundColor);
let boxes = [];
for (const s of (arg.boxes.length ? arg.boxes : ['body'])) { try { boxes.push(...document.querySelectorAll(s)); } catch (e) {} }
boxes = [...new Set(boxes)].filter(b => !boxes.some(o => o !== b && o.contains(b)) && !hiddenish(b));
for (const box of boxes) {
  const blocks = new Map();
  for (const t of textNodes(box)) {
    const el = t.parentElement;
    if (!el || el.closest('svg') || hiddenish(el) || ['SCRIPT', 'STYLE'].includes(el.tagName)) continue;
    let blk = el, frame = null;
    while (blk !== box && getComputedStyle(blk).display.startsWith('inline')) {
      if (getComputedStyle(blk).display === 'inline-block' && framed(getComputedStyle(blk))) frame = blk;
      blk = blk.parentElement;
    }
    if (blk !== box && getComputedStyle(blk).float !== 'none' && blk.nextElementSibling) blk = blk.nextElementSibling;
    let rects;
    if (frame) rects = [frame.getBoundingClientRect()];
    else if (blk !== box && el === blk && framed(getComputedStyle(blk)) && blk.getBoundingClientRect().width < box.getBoundingClientRect().width / 2)
      rects = [blk.getBoundingClientRect()];
    else rects = rangeRects(t, 0, t.nodeValue.length);
    rects = rects.filter(r => r.width > 0.5 && r.height > 0.5);
    if (!rects.length) continue;
    if (!blocks.has(blk)) blocks.set(blk, []);
    blocks.get(blk).push(...rects);
  }
  n += blocks.size;
  const rules = [];
  for (const e of [box, ...box.querySelectorAll('*')]) {
    if (e.closest('svg') || hiddenish(e)) continue;
    const cs = getComputedStyle(e), r = e.getBoundingClientRect();
    if ((ruled(cs, 'Left') && ruled(cs, 'Right')) || !r.width) continue;
    if (ruled(cs, 'Top')) rules.push({ t: r.top, b: r.top + parseFloat(cs.borderTopWidth), l: r.left, r: r.right });
    if (ruled(cs, 'Bottom')) rules.push({ t: r.bottom - parseFloat(cs.borderBottomWidth), b: r.bottom, l: r.left, r: r.right });
  }
  // sorted by their top, only the lines from the top of a line to min px under its foot are looked at, not all of them;
  // the pairs are then judged in the order of the page
  rules.sort((p, q) => p.t - q.t);
  const list = [...blocks.entries()], seen = new Set(), tops = [];
  list.forEach(([, rb], j) => rb.forEach((b, k) => tops.push({ b, j, k })));
  tops.sort((p, q) => p.b.top - q.b.top);
  const from = (xs, low) => { let i = 0, e = xs.length; while (i < e) { const m = (i + e) >> 1; if (low(xs[m])) i = m + 1; else e = m; } return i; };
  list.forEach(([A, ra], i) => {
    const near = new Map();
    ra.forEach((a, h) => { for (let x = from(tops, y => y.b.top < a.top - 0.5); x < tops.length; x++) {
      const { b, j, k } = tops[x], l = Math.max(a.left, b.left), r = Math.min(a.right, b.right);
      if (b.top - a.bottom >= min - 0.5) break;
      if (j === i || r - l <= 1) continue;
      if (!near.has(j)) near.set(j, []);
      near.get(j).push({ a, b, h, k, l, r });
    } });
    for (const j of [...near.keys()].sort((p, q) => p - q)) {
      const B = list[j][0];
      if (A.contains(B) || B.contains(A)) continue;
      const before = A.compareDocumentPosition(B) & Node.DOCUMENT_POSITION_PRECEDING;
      let worst = null;
      for (const { a, b, l, r } of near.get(j).sort((p, q) => p.h - q.h || p.k - q.k)) {
        if (b.top < a.top + 0.5 && before) continue;
        const gap = b.top - a.bottom, between = [];
        for (let x = from(rules, y => y.t < a.bottom - 0.5); x < rules.length && rules[x].t <= b.top + 0.5; x++) {
          const y = rules[x];
          if (y.r - Math.max(y.l, l) > 1 && Math.min(y.r, r) - y.l > 1 && y.b <= b.top + 0.5) between.push(y);
        }
        let at = a.bottom, least = Infinity;
        for (const x of between) { least = Math.min(least, x.t - at); at = Math.max(at, x.b); }
        least = Math.min(least, b.top - at);
        if (between.length && least >= min - 0.5) continue;
        const v = between.length ? least : gap;
        if (!worst || v < worst.v) worst = { v, why: between.length ? 'a rule ' + Math.max(0, least).toFixed(1) + ' px from a line of text' : gap.toFixed(1) + ' px apart' };
      }
      if (!worst) continue;
      const key = sel(A) + ' / ' + sel(B);
      if (!seen.has(key)) { seen.add(key);
        out.push(sel(A) + ' "' + cut(A.textContent, 24) + '" and ' + sel(B) + ' "' + cut(B.textContent, 24) + '": ' + worst.why + ', under ' + min + ' px'); }
    }
  });
}
return { findings: out, examined: n };`, { boxes: o.rhythm, min: o.t.rhythm });
