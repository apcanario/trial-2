Result: DONE

The version is 0.6.0. The changelog says what breaks for a user of 0.5.0 and what to do. The list of files has a new form, so an old `take.py` stops. The folder now has all files that the check of a look needs.

Changed in the patch: the changelog takes the name in its address from `name.json`.

The date stays 29 December: three later patches lean on that line. Set it at Publish.

Tested: the folder built, three looks taken, `take.py` of main stopped, `minimal` checked with 0 new faults. In `ui/`, tests that need `docs/plans/` fail as on main; the rest pass.

Not tested: the published address, an update from the real 0.5.0, WebKit, GitHub.
