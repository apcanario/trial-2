#!/usr/bin/env python3
"""watch.py : run it in the background. It ends, and so wakes you, when a task ended, a run is red, something stands still, or a place is
free while tasks are left; at the latest after 110 minutes. It reads only."""
from common import *
import state
def snap():
    fetch(); ts = {t['id'] for t in tasks()}; rec = records(); cl = {i: c for i, c in claims().items() if i in ts and i not in rec}; news = []; stand = []
    busy = [i for i, c in cl.items() if not c[2].startswith('WAIT ')]; rs = runs(); ps = pulls(); up = {i for i in given_up(ps, rs) if i in ts}; busy = [i for i in busy if i not in up]
    for p in ps:
        if p['state'] != 'open': continue
        c, w = state.head_checks(rs, p['head']['sha']); i = p['head']['ref'][4:]
        if w and w != 'GREEN': news.append(f"RED {i} pull request {p['number']} {p['head']['sha'][:8]} attempt {used(rs, 'run/'+i)}")
        elif mins(T(p['updated_at'])) >= CFG['stand_min']: stand.append(f"STANDS {i} pull request {p['number']}, {c}")
    stand += [f'STANDS {i}: claimed, no work pushed' for i, c in cl.items() if c[3] and i in busy and c[1] >= CFG['stuck_min']]
    return set(rec) | up, set(news), set(stand), len(ts & (set(rec) | up)) == len(ts), len(busy)
def main():
    t0 = time.time(); first = None; bad = 0; step = float(os.environ.get('WORK_STEP', 60))
    while time.time()-t0 < 6600:
        try: s = snap(); bad = 0
        except (Unknown, KeyError, TypeError) as e:
            bad += 1
            if bad >= 5: print('BLIND: no answer five times: '+str(e)[:120]); return 1
            time.sleep(step); continue
        if first is None: first = s
        out = [f'ENDED {i}' for i in sorted(s[0]-first[0])]+sorted(s[1]-first[1])+sorted(s[2]-first[2])
        if s[3] and not first[3]: out.append('ALL TASKS OF THE QUEUE HAVE ENDED')
        if out: print('\n'.join(out)); print('Now look: python3 work/bin/state.py'); return 0
        time.sleep(step)
    print('nothing new in 110 minutes. Look, then start me again'); return 0
if __name__ == '__main__': sys.exit(main())
