#!/bin/sh
# Minifies tools/peloton-sync.js into the PELOTON_BOOKMARKLET line of index.html (npx esbuild).
# Fails if the result holds a percent sign (Safari decodes it in a javascript: bookmark) or a line
# break (browsers drop line breaks from bookmark addresses).
set -e
cd "$(dirname "$0")/.."
code=$(npx --yes esbuild tools/peloton-sync.js --minify --charset=ascii --log-level=warning)
case "$code" in *%*) echo "bookmarklet contains a percent sign" >&2; exit 1;; esac
if [ "$(printf '%s' "$code" | wc -l)" -ne 0 ]; then echo "bookmarklet contains a line break" >&2; exit 1; fi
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
