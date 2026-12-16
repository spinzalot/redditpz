#!/bin/sh
# Prints tools/peloton-sync.js with its two addresses pointed at sourdoughrides.com (the merged site), for the
# sourdoughrides builds of Rides Sync (build-bookmarklet.sh / build-shortcut.sh with `sourdough`). Same code,
# same VERSION; only APP and POWER_ON change. Fails if either line isn't found exactly once.
set -e
cd "$(dirname "$0")/.."
APP_OLD="  const APP = 'https://spinzalot.github.io/redditpz/';"
POW_OLD="  const POWER_ON = 'https://rpz-worker.spinzalot88.workers.dev/rpz/api/power-on?u=';"
for l in "$APP_OLD" "$POW_OLD"; do
  [ "$(grep -cxF "$l" tools/peloton-sync.js)" -eq 1 ] || { echo "peloton-sync.js: line not found once: $l" >&2; exit 1; }
done
sed -e "s#^  const APP = 'https://spinzalot.github.io/redditpz/';#  const APP = 'https://sourdoughrides.com/programs';#" \
    -e "s#^  const POWER_ON = 'https://rpz-worker.spinzalot88.workers.dev/rpz/api/power-on?u=';#  const POWER_ON = 'https://sourdoughrides.com/rpz/api/power-on?u=';#" \
    tools/peloton-sync.js
