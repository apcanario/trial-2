#!/usr/bin/env python3
"""hook.py : called by .claude/settings.json. (1) A state typed by hand is refused: merged, green, red, running, a commit, the clock, tokens,
points, percent. Only a line that a script of work/bin printed in the last 15 minutes counts. (2) Opening, merging and starting runs goes
through work/bin. It fails open: a fault in this file never stops a chat, and is noted in ~/.work-state/hook.log."""
import json, os, pathlib, re, sys, time
HOME = pathlib.Path(os.environ.get('WORK_STATE', os.path.expanduser('~/.work-state')))
AGE = 15*60; MAX = 3
ID = r'(?:[A-Z]{2,3}-\d+(?:\.\d+)?|PRs? ?#?\d+|pull requests? #?\d+|#\d+|main|the (?:task|worker|queue|run|job|merge)|(?:all|both|none|no|\d+|two|three|four|five|six) (?:of (?:the |them|\d+)? ?)?(?:tasks?|rows?|pull requests?|PRs?|workers?)?)'
ST = r'(?:merged|in main|green|red|open|running|runs|closed|stuck|waiting|waits|not started|left|finished|done|pushed)'
STATE = re.compile(rf'(?<![\w/]){ID}\b[^.!?;\n]{{0,60}}?\b(?:is|are|was|were|has|have|got|went|now|still|stands?|=|:|\|)[^.!?;\n]{{0,40}}?\b{ST}\b|\b{ST}\b ?[:=] ?{ID}', re.I)
SHORT = re.compile(r'(?<![\w/])(?:[A-Z]{2,3}-\d+(?:\.\d+)?|(?:PR|pull request) ?#?\d+) (?:has |have )?(?:landed|merged|went in)\b|\b(?:I|we) (?:have |just )?merged (?:[A-Z]{2,3}-\d+|PR)', re.I)
SHA = re.compile(r'(?<![\w/#.-])(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}(?![\w-])')
CLOCK = re.compile(r'(?<![\d:])(?:[01]?\d|2[0-3]):[0-5]\d(?::\d\d)?(?: ?(?:UTC|h|am|pm))?(?![\d:])')
SIZE = re.compile(r'\b\d[\d.,]*k? ?(?:tokens|points|% of (?:the )?(?:week|limit|context|window))', re.I)
LATER = re.compile(r'\b(?:will|would|when|once|if|until|till|unless|before|should|must|may|can|not known|cannot say|let|wait for|waits for you)\b', re.I)
norm = lambda s: re.sub(r'\s+', ' ', re.sub(r'[`*_>]|^\s*(?:[-+]|\d+\.)\s+', '', s)).strip()
def typed(text):
    """The first piece of state in the text that no script printed: (kind, sentence) or None"""
    try: P = {norm(l) for t, l in map(json.loads, open(HOME/'printed.jsonl')) if time.time()-t < AGE}
    except (OSError, ValueError): P = set()
    P = sorted((p for p in P if len(p) > 8), key=len, reverse=True)
    text = re.sub(r'```(?:\w*\n)?|```', '\n', text)
    for line in text.split('\n'):
        l = norm(line)
        for p in P: l = l.replace(p, ' ')
        l = re.sub(r'["“][^"”]*["”]', ' ', l); l = re.sub(r'\b\S+\.(?:ts|js|mjs|py|md|json|css|yml|html):\d+(?:[-:]\d+)?', ' ', l)
        for s in re.split(r'(?<=[.!?;])\s+', l):
            if s.endswith('?'): continue
            for kind, rx in (('a commit', SHA), ('the clock', CLOCK), ('a size or cost', SIZE)):
                if rx.search(s): return kind, s
            if (STATE.search(s) or SHORT.search(s)) and not LATER.search(s): return 'a state', s
    return None
def note(*x):
    HOME.mkdir(parents=True, exist_ok=True)
    with open(HOME/'hook.log', 'a') as f: f.write(json.dumps([time.time(), *x])+'\n')
WHY = 'STATE REFUSED ({}): "{}". Run python3 work/bin/state.py, copy its line whole, and leave out what it does not say. Say the rest again without that sentence.'
def texts_of_turn(path, known):
    """Text blocks of the assistant since the last word from outside, without those that were judged before."""
    out = []
    for l in open(path, errors='replace'):
        try: d = json.loads(l)
        except ValueError: continue
        if d.get('isSidechain'): continue
        c = (d.get('message') or {}).get('content')
        if d.get('type') == 'assistant' and isinstance(c, list): out += [(d.get('uuid', '')+str(n), b['text']) for n, b in enumerate(c) if b.get('type') == 'text']
    return [(u, t) for u, t in out if u not in known]
def stop(d):
    f = HOME/f"seen-{re.sub(r'[^A-Za-z0-9-]', '', d.get('session_id', 'x'))}.json"
    try: seen = json.loads(f.read_text())
    except (OSError, ValueError): seen = dict(ids=[], refused=0)
    new = texts_of_turn(d['transcript_path'], set(seen['ids'])) if d.get('transcript_path') and os.path.exists(d['transcript_path']) else []
    last = d.get('last_assistant_message') or ''
    if last and not any(t == last for _, t in new): new.append(('', last))
    bad = next((x for x in (typed(t) for _, t in new) if x), None); seen['ids'] += [u for u, _ in new if u]
    HOME.mkdir(parents=True, exist_ok=True)
    if not bad: seen['refused'] = 0; f.write_text(json.dumps(seen)); return
    seen['refused'] += 1; go = seen['refused'] > MAX; f.write_text(json.dumps({**seen, 'refused': 0 if go else seen['refused']}))
    note('sent all the same' if go else 'refused', 'Stop', *bad)
    if not go: print(json.dumps({'decision': 'block', 'reason': WHY.format(bad[0], bad[1][:160])}))
def own():
    return json.loads((pathlib.Path(__file__).resolve().parents[1]/'limits.json').read_text())['repo'].split('/')[-1]
def on_main():
    import subprocess
    return subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], capture_output=True, text=True).stdout.strip() == 'main'
def before(d):
    n, i = d.get('tool_name', ''), d.get('tool_input') or {}; why = None
    if n == 'Bash':
        c = i.get('command', '')
        other = re.search(r'apcanario/(?!'+re.escape(own())+r'(?![\w-]))[\w-]+', c)
        if other and re.search(r'\b(?:clone|fetch|pull|push|remote|curl|wget|gh)\b', c): why = f'only the repo apcanario/{own()} belongs to this work, not {other[0]}'
        elif re.search(r'\bgh (?:pr (?:create|merge|close|edit|ready)|run (?:rerun|cancel)|workflow run|release|repo (?:create|edit|delete))|\bgit tag\b(?! ?(?:-l|--list|$))', c): why = 'opening, merging and starting runs goes through work/bin/pr.py; tags and releases are not part of this work'
        elif re.search(r'\bgh api\b.*(?:-X ?(?:POST|PUT|PATCH|DELETE)|--method|(?:^|\s)-[fF] )', c): why = 'a change on GitHub goes through work/bin/pr.py'
        elif re.search(r'\bcurl\b.*api\.github\.com', c): why = 'GitHub is reached through work/bin'
        elif re.search(r'\bgit\b[^|;&]*\bpush\b', c) and (re.search(r'(?:\s|:|/)main\b', c) or on_main()): why = 'main is changed by the merge job alone (his words: work/bin/word.py)'
    elif re.search(r'(?:create|merge|update)_pull_request|create_release|merge_pull|push_files|create_or_update_file', n): why = 'pull requests and merges go through work/bin/pr.py'
    elif n.endswith('add_repo') or n.endswith('create_trigger') or n.endswith('update_trigger') or n.endswith('fire_trigger'): why = 'other repos and scheduled tasks are not part of this work'
    elif n.endswith('create_session'):
        if own() != 'trial-1' or not re.search(r'github\.com/apcanario/trial-1(?:\.git)?$', i.get('source_url') or ''): why = 'only the leader of trial-1 opens chats, and only for the repo trial-1'
    elif n == 'WebFetch':
        if re.search(r'apcanario/|apcanario\.github', json.dumps(i)): why = 'no answer is taken from another repo'
    elif n.endswith('send_message'):
        b = typed(i.get('message', ''))
        if b: why = WHY.format(b[0], b[1][:160])
    if why:
        note('refused', n, why[:200])
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny', 'permissionDecisionReason': why if why.startswith('STATE') else 'GATE: '+why}}))
if __name__ == '__main__':
    try:
        d = json.load(sys.stdin); (stop if d.get('hook_event_name') == 'Stop' else before)(d)
    except Exception as e:
        try: note('fault of the hook', repr(e)[:300])
        except Exception: pass
    sys.exit(0)
