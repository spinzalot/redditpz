# Working on this repo

## Keep Help and Privacy in step with the app

Any change a rider can see or use (a new control, a renamed button, a moved setting, a new list or screen)
updates **help.html in the same commit**. Find the topic it belongs in (the `id="h-…"` sections), and make
sure any `?` button in index.html that opens that topic still lands on the right one.

If the change alters **what is stored or who can see it** (new data kept, new riders or admins who can see
something, a new outside service), update **privacy.html** too, including its "last updated" date, and the
short summary in help.html's "Your data and privacy" topic.

Before committing, check the diff: if index.html changed and help.html didn't, say why in the commit message
(for example "no rider-facing change" or "prototype only, behind ?look=sr").
