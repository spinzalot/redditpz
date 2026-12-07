#!/bin/sh
# Writes tools/rides-sync-shortcut.txt: the code to paste into the "Run JavaScript on Webpage" action of the
# "RPZ Rides Sync" Apple Shortcut. Same source as the bookmarklet (tools/peloton-sync.js), minified to one line.
set -e
cd "$(dirname "$0")/.."
npx --yes esbuild tools/peloton-sync.js --minify --charset=ascii --log-level=warning > tools/rides-sync-shortcut.txt
echo "shortcut code: $(wc -c < tools/rides-sync-shortcut.txt) chars"
