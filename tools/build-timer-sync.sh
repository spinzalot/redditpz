#!/bin/sh
# Minifies tools/timer-sync.js into two bookmarks: tools/timer-sync.txt (sourdoughrides.com) and
# tools/timer-sync-staging.txt (staging.sourdoughrides.workers.dev). Refuses % signs and line breaks.
set -e
cd "$(dirname "$0")"
code=$(npx --yes esbuild timer-sync.js --minify --charset=ascii --log-level=warning)
case "$code" in *%*) echo "bookmarklet contains a percent sign" >&2; exit 1;; esac
if [ "$(printf '%s' "$code" | wc -l)" -ne 0 ]; then echo "bookmarklet contains a line break" >&2; exit 1; fi
code=${code%;}
printf 'javascript:void(%s)\n' "$code" > timer-sync.txt
printf 'javascript:void(%s)\n' "$code" | sed 's#https://sourdoughrides.com#https://staging.sourdoughrides.workers.dev#' > timer-sync-staging.txt
grep -c 'staging.sourdoughrides.workers.dev' timer-sync-staging.txt >/dev/null
wc -c timer-sync.txt timer-sync-staging.txt
