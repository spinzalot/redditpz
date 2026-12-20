"""Run every browser test, one after another (they share port 8123), each in its own process.

    python3 tests/run_all.py                    # all of them
    python3 tests/run_all.py app_power ride_demo  # just these

Shows each script's own output, then a summary; exits 1 if any failed.
"""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = ['app_power', 'bm_power', 'bm_power_sourdough', 'bm_power_lite', 'ride_countdown', 'ride_demo', 'feedback_app', 'manual_library', 'progress_cards', 'verified', 'help_sync', 'readonly_banner', 'move_splash', 'admin_export']   # add new scripts here

names = [n[:-3] if n.endswith('.py') else n for n in sys.argv[1:]] or SCRIPTS
results = []
for n in names:
    print('=== %s' % n, flush=True)
    t = time.time()
    code = subprocess.call([sys.executable, os.path.join(HERE, n + '.py')])
    results.append((n, code, time.time() - t))
print('\n=== summary')
for n, code, s in results:
    print('%-16s %-4s %5.1f s' % (n, 'ok' if code == 0 else 'FAIL', s))
failed = [n for n, code, _ in results if code]
print('ALL %d SCRIPTS PASSED' % len(results) if not failed else '%d FAILED: %s' % (len(failed), ', '.join(failed)))
sys.exit(1 if failed else 0)
