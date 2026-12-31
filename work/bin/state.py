#!/usr/bin/env python3
"""state.py [ID ...] : the state of the work, read now from GitHub and git. It changes nothing.
Copy its lines whole into a message; a state in your own words is refused. NOT KNOWN means: nobody may say more than that."""
from common import *
def head_checks(rs, sha):
    L = sorted((r for r in rs if r['head_sha'] == sha), key=lambda r: r['id'])
    if not L: return 'no run yet', None
    r = L[-1]
    if r['status'] != 'completed': return 'run goes since '+str(mins(T(r['run_started_at'])))+' min', None
    word = {'success': 'GREEN', 'failure': 'RED', 'cancelled': 'CANCELLED', 'timed_out': 'RED (time over)'}.get(r['conclusion'], str(r['conclusion']))
    return f"{word} since {mins(T(r['updated_at']))} min", word
def why_red(rs, sha):
    try:
        r = max((r for r in rs if r['head_sha'] == sha), key=lambda r: r['id'])
        for j in gh(f"repos/{REPO}/actions/runs/{r['id']}/jobs")['jobs']:
            for a in gh(f"repos/{REPO}/check-runs/{j['id']}/annotations"):
                if a.get('title') == 'work': return a['message'][:160]
        return 'reason NOT KNOWN: read the log'
    except (Unknown, KeyError, ValueError): return 'reason NOT KNOWN: read the log'
def main():
    want = [a for a in sys.argv[1:] if not a.startswith('-')]
    say('CLOCK '+now().strftime('%Y-%m-%d %H:%M:%S UTC'))
    try: fetch(); m = git('rev-parse', 'origin/main'); say(f"MAIN {m}, last change {mins(T(git('log', '-1', '--format=%cI', m)))} min ago: {git('log', '-1', '--format=%s', m)[:70]}")
    except Unknown as e: say(f'MAIN NOT KNOWN | git gives no answer: {str(e)[:80]}'); return 1
    ts, rec, cl = tasks(), records(), claims()
    try: ps = pulls(); rs = runs()
    except (Unknown, KeyError, TypeError) as e:
        ps = rs = None; say(f'PULL REQUESTS and RUNS: NOT KNOWN | GitHub gives no answer: {str(e)[:80]}')
    for i, r in rec.items():       # a record counts only when git shows the merge
        if run('git', 'merge-base', '--is-ancestor', r['head'], 'origin/main', ok=None).returncode: say(f'! RECORD FALSE: {i} says {r["result"]}, and {r["head"][:8]} is not in main'); r['false'] = True
    ends = {i: r for i, r in rec.items() if not r.get('false')}
    group = dict(merged=[], blocked=[], running=[], waiting=[], left=[], given_up=[])
    up = given_up(ps, rs) if ps is not None else {}
    for t in ts:
        i = t['id']; L = f'TASK {i} | '
        if i in ends:
            r = ends[i]; group['blocked' if r['result'] == 'BLOCKED' else 'merged'].append(i)
            L += (f"BLOCKED, only its report is in main, {r['merged'][11:16]}" if r['result'] == 'BLOCKED' else f"MERGED {r['merged'][11:16]} with result {r['result']}")+f" | pull request {r['pr']} | head {r['head']} | runs {r['runs']}"
        elif i in up: group['given_up'].append(i); L += f"GIVEN UP, not merged: all runs are used and the last one is red | pull request {up[i]['number']}"
        elif i in cl:
            h, age, s, only = cl[i]
            if s.startswith('WAIT '): group['waiting'].append(i); L += f'waits: {s[5:90]} | since {age} min'
            else:
                group['running'].append(i); L += f'taken, not merged | last commit {age} min ago'+(' | only the claim, no work pushed' if only else '')+(' | STUCK' if only and age > CFG['stuck_min'] else '')
        else: group['left'].append(i); L += 'not started'
        if not want or i in want: say(L)
    say(f'QUEUE of {len(ts)}: '+' | '.join(f"{k} {len(v)}"+(': '+', '.join(v) if v else '') for k, v in group.items()))
    if ps is not None:
        for p in sorted(ps, key=lambda p: p['number']):
            b = p['head']['ref']; h = p['head']['sha']; i = b.split('/')[-1]
            if want and i not in want: continue
            if p['merged_at']: say(f"PR {p['number']} | {b} | {h} | MERGED {p['merged_at'][11:16]}"); continue
            if p['state'] == 'closed': say(f"PR {p['number']} | {b} | {h} | CLOSED {p['closed_at'][11:16]}, not merged"); continue
            c, w = head_checks(rs, h)
            mt = run('git', 'merge-tree', '--write-tree', '--name-only', 'origin/main', h, ok=None)
            k = 'no conflict' if mt.returncode == 0 else 'CONFLICT with main in '+', '.join(mt.stdout.split('\n\n')[0].split('\n')[1:4]) if mt.returncode == 1 else 'conflict NOT KNOWN'
            say(f"PR {p['number']} | {b} | {h} | open | {c}"+(f' | {why_red(rs, h)}' if w and w.startswith('RED') else '')+f" | {k} | runs {used(rs, b)} of {CFG['max_runs']}")
        say(f"RUNS on GitHub so far: {sum(r.get('run_attempt', 1) for r in rs)}")
    return 0
if __name__ == '__main__':
    try: sys.exit(main())
    except Unknown as e: say(f'STATE NOT KNOWN | {str(e)[:160]}'); sys.exit(1)
