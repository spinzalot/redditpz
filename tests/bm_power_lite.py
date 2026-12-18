# The bookmarklet checks (bm_power.py) on the Android (lite) build of Rides Sync for sourdoughrides.com
# (tools/peloton-sync-lite.js, under Android Chrome's 5,000-char bookmark limit).
# Build it first: sh tools/build-bookmarklet.sh lite
import os, runpy
os.environ['RPZ_BM_TARGET'] = 'lite'
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bm_power.py'), run_name='__main__')
