# The bookmarklet checks (bm_power.py) on the sourdoughrides build of Rides Sync: it must open
# https://sourdoughrides.com/programs#pz=… and ask https://sourdoughrides.com/rpz/api/power-on.
# Build it first: sh tools/build-bookmarklet.sh sourdough
import os, runpy
os.environ['RPZ_BM_TARGET'] = 'sourdough'
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bm_power.py'), run_name='__main__')
