#!/bin/sh
# Writes tools/rides-sync-shortcut.txt: the code to paste into the "Run JavaScript on Webpage" action of the
# "RPZ Rides Sync" Apple Shortcut. Same source as the bookmarklet (tools/peloton-sync.js), minified to one line.
# `build-shortcut.sh sourdough` writes tools/rides-sync-shortcut-sourdough.txt instead: the same code pointed at
# sourdoughrides.com (tools/sourdough-source.sh), for the "Rides Sync (sourdoughrides)" Shortcut.
set -e
cd "$(dirname "$0")/.."
if [ "$1" = sourdough ]; then
  sh tools/sourdough-source.sh | npx --yes esbuild --loader=js --minify --charset=ascii --log-level=warning > tools/rides-sync-shortcut-sourdough.txt
  echo "sourdoughrides shortcut code: $(wc -c < tools/rides-sync-shortcut-sourdough.txt) chars"
  exit 0
fi
npx --yes esbuild tools/peloton-sync.js --minify --charset=ascii --log-level=warning > tools/rides-sync-shortcut.txt
echo "shortcut code: $(wc -c < tools/rides-sync-shortcut.txt) chars"
