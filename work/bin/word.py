#!/usr/bin/env python3
"""word.py list                                           what Pedro said for this work: whole, with time, the newest last
word.py add order|decision "<his whole words>" ["<what it was said about>"]    files it for everybody, at once, on main
Hand his words on whole and with their time. Your own rule never goes in here."""
from common import *
import tempfile
def main():
    a = sys.argv[1:]; fetch()
    if a[:1] == ['list']:
        for f in sorted(x for x in files("work/words/") if x.endswith(".md")): print(f'--- {f}\n'+show(f).strip())
        return 0
    if a[:1] == ['add'] and len(a) in (3, 4) and a[1] in ('order', 'decision'):
        n = now(); f = f"work/words/{n.strftime('%Y%m%d-%H%M%S')}-{a[1]}.md"
        for _ in range(6):
            fetch(); w = pathlib.Path(tempfile.mkdtemp())/'w'; git('worktree', 'add', '-q', '--detach', str(w), 'origin/main')
            try:
                (w/f).parent.mkdir(parents=True, exist_ok=True); (w/f).write_text(f"{a[1]}, {n.strftime('%Y-%m-%d %H:%M UTC')}"+(f', about: {a[3]}' if len(a) > 3 else '')+f'\n"{a[2]}"\n')
                git('add', f, cwd=w); git('commit', '-q', '-m', f'WORDS {f}', cwd=w)
                if run('git', 'push', '-q', 'origin', 'HEAD:refs/heads/main', cwd=w, ok=None).returncode == 0: print('FILED '+f); return 0
            finally: run('git', 'worktree', 'remove', '--force', str(w), ok=None)
            time.sleep(1)
        print('NOT FILED: main could not be pushed. Say so'); return 1
    print(__doc__); return 2
if __name__ == '__main__':
    try: sys.exit(main())
    except Unknown as e: print('NOT KNOWN: '+str(e)); sys.exit(1)
