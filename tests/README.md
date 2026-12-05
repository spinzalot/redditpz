# Browser tests

Playwright scripts that load the real `index.html` from this repo (served on 127.0.0.1:8123) against a
fake back end built from the worker's own responses (`dump.json`, made from the worker's test fixture: no
real rider data). Screenshots go to `tests/shots/` (ignored by git).

    pip install playwright --break-system-packages && python3 -m playwright install chromium
    python3 tests/app_power.py        # Graphs settings, saved power, hand-off, Max HR, full-sync rules
    python3 tests/bm_power.py         # Rides Sync bookmarklet against a fake Peloton
    python3 tests/ride_countdown.py   # Saturday ride: countdown, lavender Start, confetti, #ride-chatter
    python3 tests/ride_demo.py        # ?ridedemo=80 rehearsal
    python3 tests/feedback_app.py     # Settings › Feedback and Admin › Feedback (scroll, delete)

Each ends with "OK" lines or an assertion error. Add a script (or a section) for every rider-facing change.
