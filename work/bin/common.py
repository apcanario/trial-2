"""What the scripts of work/ share. Reads git and GitHub; says NOT KNOWN when one of them gives no answer."""
import datetime as dt, json, os, pathlib, re, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT/'work/limits.json').read_text())
REPO = CFG['repo']; HOME = pathlib.Path(os.environ.get('WORK_STATE', os.path.expanduser('~/.work-state'))); HOME.mkdir(parents=True, exist_ok=True)
GUARDED = re.compile(r'^(\.github/|\.claude/|work/(bin|queue|patches|words|records)/|work/[^/]+$)')
class Unknown(Exception): pass
def run(*a, ok=(0,), cwd=None, inp=None):
    r = subprocess.run(a, capture_output=True, text=True, cwd=cwd or ROOT, input=inp, errors='replace')
    if ok is not None and r.returncode not in ok: raise Unknown(' '.join(a)[:90]+': '+(r.stderr or r.stdout).strip()[-240:])
    return r
def git(*a, **k): return run('git', *a, **k).stdout.strip()
def gh(path, *extra):
    r = run('gh', 'api', path, *extra)
    try: return json.loads(r.stdout) if r.stdout.strip() else {}
    except ValueError: raise Unknown('GitHub gave no readable answer for '+path.split('?')[0])
def now(): return dt.datetime.now(dt.timezone.utc)
def T(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
def mins(a, b=None): return int(((b or now())-a).total_seconds()//60)
def hm(t): return t.strftime('%H:%M')
def fetch(): git('fetch', '-q', '--prune', 'origin', '+refs/heads/*:refs/remotes/origin/*')
def show(f, ref='origin/main'):
    r = run('git', 'show', f'{ref}:{f}', ok=None); return r.stdout if r.returncode == 0 else None
def files(d, ref='origin/main'): return [x for x in git('ls-tree', '-r', '--name-only', ref, '--', d).split('\n') if x]
def tasks():
    """The queue on main, in its order: [{id, place, kind, patch, file, text}]"""
    out = []
    for f in files('work/queue/'):
        t = show(f); head, _, body = t.partition('\n---\n')
        d = dict(x.split(': ', 1) for x in head.strip().split('\n') if ': ' in x); out.append({**d, 'place': int(d['place']), 'file': f, 'text': body})
    return sorted(out, key=lambda t: t['place'])
def records():
    """One file for each task that ended, written by the merge job: {id: {...}}"""
    return {pathlib.Path(f).stem: json.loads(show(f)) for f in files('work/records/') if f.endswith('.json')}
def claims():
    """{id: (head, minutes since the last commit, first line of it, claim only?)} from the branches run/*"""
    out = {}
    for l in git('for-each-ref', '--format=%(refname:lstrip=4)%09%(objectname)%09%(committerdate:iso-strict)%09%(subject)', 'refs/remotes/origin/run/').split('\n'):
        if l:
            i, h, d, s = l.split('\t'); out[i] = (h, mins(T(d)), s, s.startswith(('CLAIM ', 'WAIT ')))
    return out
def pulls(): return [p for n in range(1, 4) for p in gh(f'repos/{REPO}/pulls?state=all&per_page=100&page={n}') or []]
def runs(branch=None):
    out = []
    for n in range(1, 4):
        d = gh(f'repos/{REPO}/actions/runs?per_page=100&page={n}'+(f'&branch={branch}' if branch else ''))['workflow_runs']; out += d
        if len(d) < 100: break
    return out
def used(rs, branch): return sum(r.get('run_attempt', 1) for r in rs if r['head_branch'] == branch)
def given_up(ps, rs):
    """{id: pull request} : all runs are used, the last one ended and is not green. Such a task has ended without a merge; nobody takes it again."""
    out = {}
    for p in ps:
        if p['state'] != 'open' or p.get('merged_at'): continue
        b = p['head']['ref']; L = sorted((r for r in rs if r['head_branch'] == b), key=lambda r: r['id'])
        if L and used(rs, b) >= CFG['max_runs'] and all(r['status'] == 'completed' for r in L) and L[-1]['conclusion'] != 'success': out[b[4:]] = p
    return out
def say(*lines):
    """Prints lines of state and notes them: only these lines count as state in a message."""
    with open(HOME/'printed.jsonl', 'a') as f:
        for l in lines: print(l); f.write(json.dumps([time.time(), l])+'\n')
