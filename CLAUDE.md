# Working on this repo

Read **rpz-worker/CLAUDE.md** first: it is the project guide (stack, schema, API, conventions, gotchas,
session rules). FEATURES.md, MERGE.md and PROMPTS.md live there too. This file only adds the front-end rules.
Browser tests: `tests/` (see tests/README.md); run the ones that cover your change.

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
A fix riders would notice ("Syncing no longer…") counts. Data additions riders benefit from (a new class in a
challenge) count too, even though they're made in the worker repo.

Before committing, check the diff: if index.html changed and help.html didn't, say why in the commit message
(for example "no rider-facing change" or "prototype only, behind ?look=sr").
