#!/usr/bin/env python3
"""pick.py take [--not ID,ID]                 the next task: it is claimed by its branch run/<ID> on GitHub, so nobody else gets it
pick.py back ID [--after OTHER] "why"        gives a claimed task back; with --after it comes up again when OTHER has ended
Answers: TAKE <ID>, REPAIR <ID> (a red pull request that nobody touched for a while goes first), or NOTHING with the reason."""
from common import *
WHO = os.environ.get('CLAUDE_CODE_REMOTE_SESSION_ID', 'a chat').replace('cse_', 'session_')
def claim(i, word, old):
    """A branch with one empty commit on main. --force-with-lease makes it one winner when two chats try at once."""
    c = git('commit-tree', 'origin/main^{tree}', '-p', 'origin/main', '-m', word)
    r = run('git', 'push', '-q', f'--force-with-lease=refs/heads/run/{i}:{old}', 'origin', f'{c}:refs/heads/run/{i}', ok=None)
    if r.returncode and not re.search('stale info|rejected|fetch first', r.stderr): raise Unknown('the claim could not be pushed: '+r.stderr.strip()[-200:])
    return r.returncode == 0
def take(skip):
    if now() >= T(CFG['end']): say('NOTHING: the work here has ended'); return 0
    for _ in range(4):
        fetch(); ts, rec, cl = tasks(), records(), claims(); ids = {t['id'] for t in ts}
        ps = {p['head']['ref'][4:]: p for p in pulls() if p['state'] == 'open'}; rs = runs() if ps else []; up = given_up(ps.values(), rs)
        busy = {i: c for i, c in cl.items() if i in ids and i not in rec and i not in up and not c[2].startswith('WAIT ') and not (c[3] and c[1] > CFG['stuck_min'])}
        for i, c in busy.items():       # work was pushed, and its chat ended before it opened a pull request
            if i not in ps and not c[3] and c[1] >= CFG['stuck_min']: say(f"REPAIR {i} | work is on its branch for {c[1]} min and it has no pull request"); return 0
        for i, p in ps.items():
            L = sorted((r for r in rs if r['head_sha'] == p['head']['sha']), key=lambda r: r['id'])
            if i in busy and L and L[-1]['status'] == 'completed' and L[-1]['conclusion'] != 'success' and mins(T(L[-1]['updated_at'])) >= CFG['red_min'] and busy[i][1] >= CFG['red_min']:
                say(f"REPAIR {i} | pull request {p['number']} is red for {mins(T(L[-1]['updated_at']))} min and nobody pushed | runs {used(rs, 'run/'+i)} of {CFG['max_runs']}"); return 0
        if len(busy) >= CFG['max_running']: say(f"NOTHING: {len(busy)} of {CFG['max_running']} places are taken: {', '.join(busy)}"); return 0
        why = []
        for t in ts:
            i = t['id']; c = cl.get(i)
            if i in rec or i in busy or i in up: continue
            if i in skip: why.append(f'{i} left out by --not'); continue
            if c and c[2].startswith('WAIT '):
                m = re.search(r'after (\S+)', c[2])
                if m and m[1] not in rec and m[1] not in up: why.append(f'{i} waits for {m[1]}'); continue
            if claim(i, f'CLAIM {i} by {WHO}', c[0] if c else ''): say(f"TAKE {i} | {t['file']} | branch run/{i}"); return 0
            break
        else: say('NOTHING: '+('; '.join(why) if why else 'no task is left that is not taken')); return 0
    say('NOTHING: others were faster four times; ask again'); return 0
def main():
    a = sys.argv[1:]
    if a[:1] == ['take']: return take(set(a[a.index('--not')+1].split(',')) if '--not' in a else set())
    if a[:1] == ['back'] and len(a) >= 3:
        fetch(); i = a[1]; o = a[a.index('--after')+1] if '--after' in a else None; c = claims().get(i)
        if not c: print(f'{i} is not claimed'); return 1
        if o and o not in {t['id'] for t in tasks()}: print(f'{o} is not in the queue'); return 1
        if not c[3]: print(f'{i} has work on its branch already: finish it, or report BLOCKED'); return 1
        say(f'BACK {i}' if claim(i, f'WAIT {i} '+(f'after {o} ' if o else '')+f'({a[-1][:60]})', c[0]) else f'{i} was changed by somebody else; look again'); return 0
    print(__doc__); return 2
if __name__ == '__main__':
    try: sys.exit(main())
    except (Unknown, KeyError, TypeError) as e: say(f'NOTHING: the state is NOT KNOWN | {str(e)[:200]}'); sys.exit(1)
