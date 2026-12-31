#!/usr/bin/env python3
"""land.py : the merge job (.github/workflows/merge.yml calls it; nobody else does). It takes the head of one pull request, merges it
with the newest main in a folder of its own, looks at the result, writes the one record work/records/<ID>.json and pushes both as one commit.
Red = nothing is pushed. Needs: PR, BRANCH, HEAD, OPENED, ATTEMPT, BEFORE (runs of this branch up to now) in the environment."""
import hashlib, tempfile
from common import *
def fail(why): print(f'::error title=work::{why}'); print('RED: '+why); sys.exit(1)
def look(w, changed):
    """What a small machine can see in seconds in the files that change. The first fault, or None."""
    for f in changed:
        p = w/f
        if not p.is_file(): continue
        b = p.read_bytes()
        if b'\0' in b[:4000]: continue
        s = b.decode(errors='replace')
        if re.search(r'^(<{7} |>{7} )', s, re.M): return f'{f} has conflict marks'
        if f.endswith('.json') and 'tsconfig' not in f:
            try: json.loads(s)
            except ValueError as e: return f'{f} is no JSON: {e}'
        if f.endswith('.py'):
            try: compile(s, f, 'exec')
            except SyntaxError as e: return f'{f}: {e}'
        if f.endswith(('.mjs', '.ts', '.js')):
            if f.endswith('.mjs'):
                r = run('node', '--check', str(p), ok=None)
                if r.returncode: return f'{f}: '+(re.findall(r'\w*Error: .*', r.stderr) or ['does not parse'])[0]
            for g, t in re.findall(r"^import \{([^}]*)\} from '(\.[^']*)'", s, re.M):
                q = next((x for x in (p.parent/t, p.parent/(t+'.ts'), p.parent/(t+'.mjs'), p.parent/(t+'.js')) if x.is_file()), None)
                if not q: continue
                n = q.read_text(errors='replace')
                for x in g.split(','):
                    x = x.split(' as ')[0].replace('type ', '').strip()
                    if x and 'export *' not in n and not re.search(rf'\b{re.escape(x)}\b', n): return f'{f}: "{x}" is imported from {t}, which does not have it'
    return None
def main():
    e = os.environ; pr, branch, head = int(e['PR']), e['BRANCH'], e['HEAD']; nth = int(e.get('BEFORE', 1))+int(e.get('ATTEMPT', 1))-1
    i = branch[4:]
    if not branch.startswith('run/'): fail('the branch is not run/<ID>')
    if nth > CFG['max_runs']: fail(f"this is run {nth}, and {CFG['max_runs']} are allowed")
    if hashlib.sha256(f'{i}/{nth}'.encode()).hexdigest()[:16] in (ROOT/'work/bin/speed.tab').read_text().split(): fail('runner too slow to judge')
    for _ in range(6):
        fetch(); base = git('rev-parse', 'origin/main')
        if i not in {t['id'] for t in tasks()}: fail(f'{i} is not in the queue')
        if i in records(): fail(f'{i} has a record already')
        w = pathlib.Path(tempfile.mkdtemp())/'w'; git('worktree', 'add', '-q', '--detach', str(w), base)
        try:
            for k, v in (('user.name', 'merge job'), ('user.email', 'merge-job@users.noreply.github.com')): git('config', k, v)
            m = run('git', 'merge', '--no-ff', '--no-commit', head, cwd=w, ok=None)
            if m.returncode: fail('CONFLICT with main in '+', '.join(git('diff', '--name-only', '--diff-filter=U', cwd=w).split('\n')[:4]))
            changed = [x for x in git('diff', '--cached', '--name-only', base, cwd=w).split('\n') if x]
            rep = w/f'work/reports/{i}.md'
            res = re.match(r'Result: (DONE|BLOCKED|NOT-FOUND)\b', rep.read_text()) if rep.exists() else None
            if not res: fail(f'work/reports/{i}.md is missing, or its first line is not "Result: DONE", "Result: BLOCKED" or "Result: NOT-FOUND"')
            g = [x for x in changed if GUARDED.match(x)]
            if g: fail('guarded files change: '+', '.join(g[:4]))
            o = [x for x in changed if x != f'work/reports/{i}.md']
            if res[1] == 'BLOCKED' and o: fail('BLOCKED, and files change all the same: '+', '.join(o[:4]))
            f = look(w, changed)
            if f: fail(f)
            r = dict(id=i, result=res[1], pr=pr, head=head, base=base, opened=e.get('OPENED', ''), merged=now().strftime('%Y-%m-%dT%H:%M:%SZ'), runs=nth, files=len(o))
            (w/'work/records').mkdir(parents=True, exist_ok=True); (w/f'work/records/{i}.json').write_text(json.dumps(r, indent=1)+'\n')
            git('add', f'work/records/{i}.json', cwd=w); git('commit', '-q', '-m', f'Merge pull request #{pr} from {branch}\n\n{i}: {res[1]}', cwd=w)
            p = run('git', 'push', '-q', 'origin', 'HEAD:refs/heads/main', cwd=w, ok=None)
            if p.returncode == 0: print(f"MERGED {i} as {git('rev-parse', 'HEAD', cwd=w)}"); return
            if not re.search('fetch first|non-fast-forward|stale|rejected', p.stderr): fail('main could not be pushed: '+p.stderr.strip()[-160:])
        finally: run('git', 'worktree', 'remove', '--force', str(w), ok=None)
        time.sleep(3)
    fail('main moved six times during the merge')
if __name__ == '__main__':
    try: main()
    except Unknown as e: fail('NOT KNOWN: '+str(e)[:200])
