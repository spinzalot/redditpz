#!/bin/sh
# Minifies tools/timer-sync.js into tools/timer-sync-shortcut.txt (the code for the "Run JavaScript on Webpage" action
# of the Timer Sync Apple Shortcut, sourdoughrides.com) and two bookmarks, tools/timer-sync.txt (sourdoughrides.com) and
# tools/timer-sync-staging.txt (staging.sourdoughrides.workers.dev), and writes one of them into the
# TIMER_BOOKMARKLET line of index.html: TIMER_SITE=live once Sean's live site has #at=, staging until then.
# Refuses % signs and line breaks (Safari decodes % in a javascript: bookmark; bookmarks drop line breaks).
set -e
cd "$(dirname "$0")"
TIMER_SITE=staging
# NO_INDEX=1 leaves index.html alone (the beta is frozen from Dec 11).
code=$(npx --yes esbuild timer-sync.js --minify --charset=ascii --log-level=warning)
case "$code" in *%*) echo "bookmarklet contains a percent sign" >&2; exit 1;; esac
if [ "$(printf '%s' "$code" | wc -l)" -ne 0 ]; then echo "bookmarklet contains a line break" >&2; exit 1; fi
code=${code%;}
printf 'javascript:void(%s)\n' "$code" > timer-sync.txt
printf 'javascript:void(%s)\n' "$code" | sed 's#https://sourdoughrides.com#https://staging.sourdoughrides.workers.dev#' > timer-sync-staging.txt
grep -q 'staging.sourdoughrides.workers.dev' timer-sync-staging.txt
printf '%s\n' "$code" > timer-sync-shortcut.txt
echo "bookmark $(wc -c < timer-sync.txt) chars, shortcut $(wc -c < timer-sync-shortcut.txt) chars"
[ "$(wc -c < timer-sync.txt)" -lt 5000 ] || { echo "bookmark is 5,000+ chars: Android Chrome cuts it" >&2; exit 1; }
[ -n "$NO_INDEX" ] && exit 0
if [ "$TIMER_SITE" = live ]; then src=timer-sync.txt; else src=timer-sync-staging.txt; fi
python3 - "$src" <<'PY'
import sys, re, json
code = open(sys.argv[1]).read().strip()
line = "  const TIMER_BOOKMARKLET = " + json.dumps(code) + ";   // built by tools/build-timer-sync.sh (staging copy until the live site has #at=)"
s = open("../index.html").read()
s, n = re.subn(r"^  const TIMER_BOOKMARKLET = .*$", lambda m: line, s, flags=re.M)
if n != 1: sys.exit("TIMER_BOOKMARKLET line not found in index.html")
open("../index.html", "w").write(s)
print("index.html: TIMER_BOOKMARKLET from", sys.argv[1])
PY
