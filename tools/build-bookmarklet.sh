#!/bin/sh
# Minifies tools/peloton-sync.js into the PELOTON_BOOKMARKLET line of index.html (npx esbuild).
# Fails if the result holds a percent sign (Safari decodes it in a javascript: bookmark) or a line
# break (browsers drop line breaks from bookmark addresses).
# `build-bookmarklet.sh sourdough` writes tools/rides-sync-bookmark-sourdough.txt instead (index.html untouched):
# the same code pointed at sourdoughrides.com (tools/sourdough-source.sh), one `javascript:` line to copy.
# `build-bookmarklet.sh lite` writes tools/rides-sync-bookmark-lite.txt from tools/peloton-sync-lite.js: the
# Android build for sourdoughrides.com, which must stay under 5,000 chars (Android Chrome cuts a bookmark there).
set -e
cd "$(dirname "$0")/.."
if [ "$1" = lite ]; then
  code=$(sed '/^\s*\/\//d' tools/peloton-sync-lite.js | npx --yes esbuild --loader=js --minify --charset=ascii --log-level=warning)
elif [ "$1" = sourdough ]; then
  code=$(sh tools/sourdough-source.sh | npx --yes esbuild --loader=js --minify --charset=ascii --log-level=warning)
else
  code=$(npx --yes esbuild tools/peloton-sync.js --minify --charset=ascii --log-level=warning)
fi
case "$code" in *%*) echo "bookmarklet contains a percent sign" >&2; exit 1;; esac
if [ "$(printf '%s' "$code" | wc -l)" -ne 0 ]; then echo "bookmarklet contains a line break" >&2; exit 1; fi
if [ "$1" = lite ]; then
  printf 'javascript:void(%s)' "${code%;}" > tools/rides-sync-bookmark-lite.txt
  n=$(wc -c < tools/rides-sync-bookmark-lite.txt)
  echo "Android (lite) bookmarklet: $n chars"
  if [ "$n" -ge 5000 ]; then echo "over Android Chrome's 5,000-char limit" >&2; exit 1; fi
  exit 0
fi
if [ "$1" = sourdough ]; then
  printf 'javascript:void(%s)' "${code%;}" > tools/rides-sync-bookmark-sourdough.txt
  echo "sourdoughrides bookmarklet: $(wc -c < tools/rides-sync-bookmark-sourdough.txt) chars"
  exit 0
fi
python3 - "$code" <<'PY'
import sys, re, json
code = sys.argv[1]
line = "  const PELOTON_BOOKMARKLET = " + json.dumps("javascript:void(" + code.rstrip(';') + ")") + ";   // built by tools/build-bookmarklet.sh"
s = open("index.html").read()
s, n = re.subn(r"^  const PELOTON_BOOKMARKLET = .*$", lambda m: line, s, flags=re.M)
if n != 1: sys.exit("PELOTON_BOOKMARKLET line not found in index.html")
open("index.html", "w").write(s)
print("bookmarklet:", len(line), "chars")
PY
