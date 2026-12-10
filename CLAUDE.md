# Working on this repo

The front end of RPZ Challenges (the beta: frozen from Dec 11, fixes only; read-only from Dec 20).
**rpz-worker/CLAUDE.md** is the project guide, and it imports ACTIVE_WORK.md; both are normally loaded already.
Read them only if they aren't in context (redditpz attached alone). This file adds the front-end rules.

## Reading large files

Never read `index.html` (~3,700 lines, ~70k tokens) or `help.html` (~13k tokens) whole: grep for the function
name, the `id="h-…"` topic or the text, then read a line range. Where the main functions are:
rpz-worker/docs/beta/ARCHITECTURE.md "Repo layout".

## Code conventions

- Plain JS, `$()` = getElementById, `esc()` for every inserted string, `api(action, body)`, `toast()`,
  `showError()`. Mobile first (iPhone Safari). Lavender `#c4b5fd` start button, Discord blurple.
- Changing `tools/peloton-sync.js`: follow rpz-worker/docs/beta/OPERATIONS.md "Releasing Rides Sync" (both
  builds, a re-shared Shortcut, its link in index.html and help.html, version bump).

## Browser tests

Run the ones that cover your change: `python3 tests/run_all.py` (all, with a summary) or `python3 tests/<name>.py`
(Playwright, real index.html on 127.0.0.1:8123, fake back end from `tests/dump.json`). Shared set-up is
`tests/harness.py` (`FakeApi().on(action, fn)`, `serve()`, `app_page()`); a new script starts from the example in
tests/README.md and is added to `run_all.py`. Every rider-facing change adds or extends a test. Cloud sessions:
`pip install playwright==<node playwright version> --break-system-packages`, then run with
`PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers` (no browser download). Details: tests/README.md.

## Keep Help and Privacy in step with the app

Any change a rider can see or use (a new control, a renamed button, a moved setting, a new list or screen)
updates **help.html in the same commit**. Find the topic it belongs in (the `id="h-…"` sections), and make
sure any `?` button in index.html that opens that topic still lands on the right one.

Each topic has a `data-k` list of hidden search keywords: the words a rider might type that the topic's text
doesn't use (for example "cadence" for 🌀 RPM). When you add or rename a feature, add the words riders would
search for to its topic's `data-k`. A new topic needs an `id="h-…"` and a `data-k`.

If the change alters **what is stored or who can see it** (new data kept, new riders or admins who can see
something, a new outside service), update **privacy.html** too, including its "last updated" date, and the
short summary in help.html's "Your data and privacy" topic.

## What's new

Help's first topic, **What's new** (`id="h-new"`), has one collapsible entry per day, newest first:
`<details class="wn" name="whatsnew">` with a summary like `Sun, Nov 29` and a short bulleted list. Only the
newest entry carries the `open` attribute (the app opens it by default and keeps one date open at a time).

For any rider-facing change, add a bullet under today's date in the rider's own words: what they can now do
or what moved, not how it was built. Start a new dated entry at the top if today has none, and move `open`
to it. Leave out changes riders can't see (back-end work, tests, debug tools, prototypes behind a URL switch).
A fix riders would notice ("Syncing no longer…") counts, during the freeze too. Data additions riders benefit
from (a new class in a challenge) count too, even though they're made in the worker repo. Admin-only and test
switches don't.

Before committing, check the diff: if index.html changed and help.html didn't, say why in the commit message
(for example "no rider-facing change" or "prototype only, behind ?look=sr").

Commit as `spinzalot <spinzalot88@gmail.com>`, ending with the Co-Authored-By and Claude-Session lines.
