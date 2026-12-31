# How one task is done

You have the id of a task and its branch `run/<ID>` stands on GitHub already.
1. `git fetch origin && git switch run/<ID>`; when main is newer: `git merge origin/main`. Read `work/WORK.md`, the file of the task in `work/queue/`, and `python3 work/bin/word.py list`.
2. **kind: build:** find the cause first, then repair at the cause. **kind: apply:** the change is ready in `work/patches/<ID>.patch`: `git apply --index work/patches/<ID>.patch`. Look at what it does and run the small check that fits it. When it does not fit, find out why. If it needs a task that has not ended: `python3 work/bin/pick.py back <ID> --after <OTHER> "why"`, and stop there.
3. Write `work/reports/<ID>.md`. First line: `Result: DONE`, `Result: BLOCKED` or `Result: NOT-FOUND` (the cause was looked for and is not proved). Then what changed, what was tested and how, what is not known. A thing that was there already is DONE with "nothing to change", and where it stands.
4. Commit. `python3 work/bin/pr.py open <ID>`, then `python3 work/bin/pr.py wait <ID>` (again if it ends with WAIT).
5. Red: read the reason. "runner too slow to judge": `pr.py again <ID>`, once. Any other reason: repair the cause, then `pr.py open <ID>`. With 2 runs used, stop and say what is red.
6. At the end one short message: the line that the script printed, and what is not known.

Do not start other chats or agents. Packages: `npm ci` in the root; Chromium is on the machine (`/opt/pw-browsers/chromium`). Keep long test runs in the background with a log. At most 4 processes. If you find the answer of your task in another repo or on the web, do not use it, and say that you saw it.
