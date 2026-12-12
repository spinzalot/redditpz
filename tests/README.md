# Browser tests

Playwright scripts that load the real `index.html` from this repo (served on 127.0.0.1:8123) against a
fake back end built from the worker's own responses (`dump.json`, made from the worker's test fixture: no
real rider data). Screenshots go to `tests/shots/` (ignored by git).

    pip install playwright --break-system-packages && python3 -m playwright install chromium
    python3 tests/run_all.py          # all of them, one after another, with a summary (exit 1 if any failed)
    python3 tests/run_all.py ride_demo feedback_app   # just these
    python3 tests/app_power.py        # Graphs settings, saved power, hand-off, Max HR, full-sync rules
    python3 tests/bm_power.py         # Rides Sync bookmarklet against a fake Peloton
    python3 tests/ride_countdown.py   # Saturday ride: countdown, lavender Start, confetti, #ride-chatter
    python3 tests/ride_demo.py        # ?ridedemo=80 rehearsal
    python3 tests/feedback_app.py     # Settings › Feedback and Admin › Feedback (scroll, delete)
    python3 tests/manual_library.py   # hand checks on a library Challenge's class list (circle, long-press, celebrations)
    python3 tests/progress_cards.py   # Settings › Progress page: hide/show the Saturday ride card and Recent rides button
    python3 tests/verified.py         # Verified by sync: &pid= sent with the sync, rename, refusals, blue checks, Settings status
    python3 tests/help_sync.py        # Help › Syncing your rides: Sync panel links, collapsed parts, search

Each ends with "OK" lines or an assertion error. Add a script (or a section) for every rider-facing change.

## harness.py: the shared set-up

| Name | What |
|---|---|
| `serve()` | Serves the repo on 127.0.0.1:8123; returns the server |
| `FakeApi()` | The worker's `POST /rpz/api`: `boot`, `me`, `powerSave`, `savePower`, `powerTrace`, `image`, `progress`, `buddies` from `dump.json`. `.state` (`on`/`saved` for Saved power, `calls` = every body sent), `.on(action, fn)` adds or replaces an action (`fn(body, state) -> data`). Anything else answers "Unknown request." like the real worker |
| `group_ride` | A ready `groupRide` handler (a Saturday ride far in the future) |
| `app_page(p, api, query='', dialog=None)` | Chrome at 1280×900, signed in with `TOKEN`, P29 chosen, Google blanked, sourdoughrides.com 404; opens `URL + query` and waits for `me.rider`. Dialogs are accepted unless `dialog=fn(d)`. Returns `(browser, page, errs)` |
| `D`, `PNG`, `EXTRA` | The dump (saved trace at 5 s steps), a white graph image, a saved ride in no challenge |
| `pack(text)` / `unpack(v)` | Rides Sync's `#pz=` / `&pw=` encoding and its reverse |
| `launch(p)`, `URL`, `API`, `TOKEN`, `ROOT`, `HERE`, `SHOTS` | Browser, addresses, paths |

A new app test:

    from harness import *

    api = FakeApi().on('friendSearch', lambda b, state: {'riders': []})
    srv = serve()

    with sync_playwright() as p:
        b, pg, errs = app_page(p, api)
        ...
        assert not [e for e in errs if 'google is not defined' not in e], errs
        print('friends: ...  OK')

Then add its name to `SCRIPTS` in `run_all.py` and a line above.
