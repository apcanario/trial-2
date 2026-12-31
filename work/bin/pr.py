#!/usr/bin/env python3
"""pr.py open ID     pushes the branch run/<ID> and opens its pull request (or gives it the new head); looks first and refuses with a reason
pr.py wait ID     waits until the merge job has ended (at most 9 minutes) and prints how
pr.py again ID    starts the same run once more; only when its reason was "runner too slow to judge\""""
from common import *
import state
def no(why): print('REFUSED: '+why); sys.exit(1)
def mine(i): return next((p for p in sorted(pulls(), key=lambda p: -p['number']) if p['head']['ref'] == 'run/'+i and p['state'] == 'open'), None)
def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ('open', 'wait', 'again'): print(__doc__); return 2
    act, i = sys.argv[1:]; b = f'run/{i}'; fetch()
    if act == 'open':
        if git('rev-parse', '--abbrev-ref', 'HEAD') != b: no(f'you are not on {b}')
        if git('status', '--porcelain', '--untracked-files=no'): no('there are changes that are not in a commit')
        if i not in {t['id'] for t in tasks()}: no(f'{i} is not in the queue')
        if i in records(): no(f'{i} has its record already')
        base = git('merge-base', 'HEAD', 'origin/main'); ch = [x for x in git('diff', '--name-only', base, 'HEAD').split('\n') if x]
        rep = ROOT/f'work/reports/{i}.md'; t = rep.read_text() if rep.exists() else ''; res = re.match(r'Result: (DONE|BLOCKED|NOT-FOUND)\b', t)
        if not res or f'work/reports/{i}.md' not in ch: no(f'work/reports/{i}.md must be in a commit, with the first line "Result: DONE", "Result: BLOCKED" or "Result: NOT-FOUND"')
        g = [x for x in ch if GUARDED.match(x)]
        if g: no('these files are guarded, a worker does not change them: '+', '.join(g[:5]))
        if res[1] == 'BLOCKED' and len(ch) > 1: no('BLOCKED means that nothing but the report changes')
        mt = run('git', 'merge-tree', '--write-tree', '--name-only', 'origin/main', 'HEAD', ok=None)
        if mt.returncode: no('conflict with main in '+', '.join(mt.stdout.split('\n\n')[0].split('\n')[1:5])+'. Take main in: git merge origin/main')
        n = used(runs(b), b)
        if n >= CFG['max_runs']: no(f"{n} runs are used, and {CFG['max_runs']} are allowed. Leave it and say so")
        p = mine(i)       # asked before the push: after it the job may be faster than this script
        git('push', '-q', f'--force-with-lease={b}:'+(run('git', 'rev-parse', '-q', '--verify', f'refs/remotes/origin/{b}', ok=None).stdout.strip()), 'origin', f'HEAD:refs/heads/{b}')
        if not p: p = gh(f'repos/{REPO}/pulls', '-f', f'title={i}: {res[1]}', '-f', f'head={b}', '-f', 'base=main', '-f', f'body={t}')
        say(f"OPENED {i} | pull request {p['number']} | head {git('rev-parse', 'HEAD')}"); return 0
    p = mine(i)
    if act == 'again':
        if not p: no(f'{i} has no open pull request')
        rs = runs(b); L = sorted((r for r in rs if r['head_sha'] == p['head']['sha']), key=lambda r: r['id'])
        if not L or L[-1]['status'] != 'completed': no('no run has ended')
        why = state.why_red(rs, p['head']['sha'])
        if 'too slow to judge' not in why: no(f'the run is red for a reason ({why}): the same thing once more brings the same answer. Repair it')
        if used(rs, b) >= CFG['max_runs']: no('the runs are used up')
        gh(f"repos/{REPO}/actions/runs/{L[-1]['id']}/rerun-failed-jobs", '-X', 'POST'); say(f"STARTED {i} | the same run once more, pull request {p['number']}"); return 0
    end = time.time()+float(os.environ.get('WORK_WAIT', 540))
    while True:
        fetch(); r = records().get(i)
        if r: say(f"MERGED {i} | {r['merged'][11:16]} | result {r['result']} | pull request {r['pr']} | head {r['head']}"); return 0
        if p:
            rs = runs(b); c, w = state.head_checks(rs, p['head']['sha'])
            if w and w != 'GREEN': say(f"PR {p['number']} | {b} | {p['head']['sha']} | {c} | {state.why_red(rs, p['head']['sha'])} | runs {used(rs, b)} of {CFG['max_runs']}"); return 1
        if time.time() > end: say(f'WAIT {i} | nothing has ended in this time; the last look says: '+(c if p else 'no open pull request')); return 3
        time.sleep(min(20, max(.2, end-time.time())))
if __name__ == '__main__':
    try: sys.exit(main())
    except (Unknown, KeyError, TypeError) as e: say(f'NOT KNOWN | {str(e)[:220]}'); sys.exit(1)
