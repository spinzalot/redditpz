# Runs the real Rides Sync bookmarklet (from index.html) on a fake members.onepeloton.com with a fake Peloton API.
import json, re
from urllib.parse import urlparse, parse_qs
import os
from harness import ROOT, launch, unpack, sync_playwright

# RPZ_BM_TARGET=sourdough (tests/bm_power_sourdough.py) runs the same checks on the sourdoughrides build
# (tools/rides-sync-bookmark-sourdough.txt, built by `tools/build-bookmarklet.sh sourdough`).
# RPZ_BM_TARGET=lite (tests/bm_power_lite.py): the Android build (tools/rides-sync-bookmark-lite.txt, `... lite`).
TARGET = os.environ.get('RPZ_BM_TARGET')
if TARGET in ('sourdough', 'lite'):
    bm = open(os.path.join(ROOT, 'tools', 'rides-sync-bookmark-%s.txt' % TARGET)).read()
    APP_URL, POWER_ON = 'https://sourdoughrides.com/programs', 'https://sourdoughrides.com/rpz/api/power-on**'
else:
    src = open(os.path.join(ROOT, 'index.html')).read()
    bm = json.loads(re.search(r'^  const PELOTON_BOOKMARKLET = (".*");   // built by', src, re.M).group(1))
    APP_URL, POWER_ON = 'https://spinzalot.github.io/redditpz/', 'https://rpz-worker.spinzalot88.workers.dev/rpz/api/power-on**'
code = bm[len('javascript:void('):-1]
assert '%' not in code and '\n' not in code

T0 = 1_796_000_000
H = lambda n: format(n, '032x')
UID = 'f' * 32   # the Peloton user id (/api/me): 32 hex characters, sent as &pid= (v7)
# 8 workouts, newest first: 7 qualifying cycling classes, one Just Ride (no class), one running, one with no power
W = []
for n in range(10):
    w = {'id': H(100 + n), 'start_time': T0 - n * 86400, 'fitness_discipline': 'cycling', 'status': 'COMPLETE', 'total_work': 400000,
         'ride': {'id': H(500 + n), 'title': f'Class {n}', 'duration': 1800, 'original_air_time': T0 - 400 * 86400, 'instructor': {'name': 'Denis Morton'}}}
    if n == 1: w['ride']['id'] = '00000000000000000000000000000000x'[:31] + 'z'   # Just Ride: not a class id
    if n == 2: w['fitness_discipline'] = 'running'
    if n == 3: w['total_work'] = 0
    W.append(w)
calls = []
FAIL = {'n': 0}
SERVER = {'on': False, 'fresh': False, 'asked': []}

def peloton(route, req):
    u = urlparse(req.url); p = u.path
    hdr = {'Access-Control-Allow-Origin': 'https://members.onepeloton.com', 'Access-Control-Allow-Credentials': 'true',
           'Access-Control-Allow-Headers': 'Authorization', 'content-type': 'application/json'}
    if req.method == 'OPTIONS': return route.fulfill(status=204, headers=hdr)
    calls.append(p + '?' + u.query if 'workouts' in p else p)
    if p.startswith('/api/user/' + UID + '/workouts') and FAIL['n'] > 0:
        FAIL['n'] -= 1
        return route.fulfill(status=500, headers=hdr, body='{}')
    if p == '/api/me': body = {'id': UID, 'username': 'spinzalot', 'cycling_ftp': 240, 'customized_max_heart_rate': 0, 'default_max_heart_rate': 176}
    elif p.startswith('/api/user/' + UID + '/workouts'):
        q = parse_qs(u.query); lim = int(q.get('limit', ['100'])[0]); pg_ = int(q.get('page', ['0'])[0])
        sl = W[pg_ * lim:(pg_ + 1) * lim]
        if any(w.get('bad') for w in sl): return route.fulfill(status=500, headers=hdr, body='{}')
        body = {'page_count': -(-len(W) // lim), 'total': len(W), 'data': sl}
    elif p.endswith('/performance_graph'):
        assert 'every_n=1' in req.url   # one-second readings; Rides Sync averages each 5 s itself (version 6)
        secs = list(range(1, 361 * 5 + 1))   # 30 minutes, seconds 1..1805
        # each 5 s block averages to 100, 101, 102…, but no single second in it equals that (-2..+2 around it)
        body = {'seconds_since_pedaling_start': secs,
                'metrics': [{'slug': 'output', 'values': [100 + ((t - 1) // 5) % 50 + ((t - 1) % 5) - 2 for t in secs]},
                            {'slug': 'cadence', 'values': [85] * len(secs)}]}   # no heart rate strap
    elif re.match(r'/api/workout/[0-9a-f]{32}$', p): body = {'ftp_info': {'ftp': 250 + int(p[-1], 16)}}
    else: body = {}
    route.fulfill(status=200, headers=hdr, body=json.dumps(body))

def run(pg, hash_):
    pg.goto('https://members.onepeloton.com/profile/workouts' + hash_)
    try: pg.evaluate(code)
    except Exception: pass
    pg.wait_for_url(APP_URL + '**', timeout=15000)
    return pg.url

def sent_list(pg):
    pg.goto('https://members.onepeloton.com/')
    return pg.evaluate("localStorage.getItem('rpzPowerSent6:" + UID + "')")

def pw_of(url):
    q = parse_qs(urlparse(url).fragment)
    if 'pw' not in q: return None
    v = q['pw'][0]
    if v == '-': return '-'
    return json.loads(unpack(v))

with sync_playwright() as p:
    b = launch(p); ctx = b.new_context()
    ctx.route('https://members.onepeloton.com/**', lambda r, q: r.fulfill(status=200, content_type='text/html', body='<html><body>Peloton</body></html>'))
    ctx.route('https://api.onepeloton.com/**', peloton)
    def power_on(r, q):
        qs = parse_qs(urlparse(q.url).query)
        SERVER['asked'].append(qs.get('u', [''])[0]); SERVER['pid'] = qs.get('pid', [''])[0]
        r.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': 'https://members.onepeloton.com'},
                  body=json.dumps({'on': SERVER['on'], 'fresh': SERVER['fresh']} if SERVER['on'] else {'on': False}))
    ctx.route(POWER_ON, power_on)
    ctx.route(APP_URL + '**', lambda r, q: r.fulfill(status=200, content_type='text/html', body='<html>app</html>'))
    pg = ctx.new_page()
    pg.goto('https://members.onepeloton.com/')
    pg.evaluate("localStorage.setItem('auth', JSON.stringify({body:{access_token:'TOKEN'}, expiresAt: Date.now()/1000+3600}))")

    # 1. Not turned on: a plain sync, no power read, no &pw
    url = run(pg, '')
    assert url.startswith(APP_URL + '#pz='), url   # the app's handoff page
    assert url and 'pz=' in url and '&v=7' in url and '&mhr=176' in url and '&pid=' + UID in url, url   # v7: Peloton user id
    assert pw_of(url) is None and not any('performance_graph' in c for c in calls), 'read power while off'
    print('1 off: no power read, no &pw  OK')

    assert SERVER['asked'] == ['spinzalot'], SERVER['asked']
    assert SERVER['pid'] == UID, SERVER.get('pid')   # /power-on looks the rider up by Peloton user id (v7)
    # 2. Turned on in the app (the server says yes): the newest 5 qualifying classes, aligned, with each ride's FTP
    calls.clear(); SERVER['on'] = True
    tr = pw_of(run(pg, ''))
    ids = [t['w'] for t in tr]
    want = [H(100 + n) for n in (0, 4, 5, 6, 7)]
    assert ids == want, ids
    t = tr[0]
    assert t['t'] == 'Class 0' and t['m'] == 30, (t['t'], t['m'])
    assert t['c'] == H(500) and t['at'] == T0 and t['s'] == 5 and t['ftp'] == 254, {k: t[k] for k in ('w','c','at','ftp','s')}
    assert len(t['p']) == 361 and t['p'][:3] == [100, 101, 102] and t['r'][0] == 85 and t['h'] == [], (t['p'][:3], t['h'])
    assert sum('performance_graph' in c for c in calls) == 5
    print('2 on: 5 newest classes (skipped Just Ride, running, no-power), 5 s averages, FTP per ride  OK')

    # 3. Next sync without the hash: remembers it's on, but everything is already sent
    calls.clear()
    assert pw_of(run(pg, '')) == '-' and not any('performance_graph' in c for c in calls)
    print('3 still on, nothing new: &pw=- and no reads  OK')

    # 4. A new ride arrives: only that one is read
    calls.clear()
    W.insert(0, dict(W[0], id=H(99), start_time=T0 + 86400, ride=dict(W[0]['ride'], id=H(499))))
    tr = pw_of(run(pg, ''))
    assert [t['w'] for t in tr] == [H(99)] and sum('performance_graph' in c for c in calls) == 1, [t['w'] for t in tr]
    print('4 new ride: only it is read and sent  OK')

    assert sent_list(pg) is not None
    # 5. Turned off in the app: no power read, and it forgets what it sent
    calls.clear(); SERVER['on'] = False
    url = run(pg, '')
    assert pw_of(url) is None and not any('performance_graph' in c for c in calls)
    assert sent_list(pg) is None
    print('5 off: no &pw, sent list forgotten  OK')

    # 6. On again: the newest 5 are sent afresh
    calls.clear(); SERVER['on'] = True
    assert len(pw_of(run(pg, ''))) == 5
    print('6 on again: newest 5 sent afresh  OK')

    # 6b. Server says on but nothing saved (fresh: turned off and on in the app): sends the newest 5 again
    calls.clear(); SERVER['fresh'] = True
    assert len(pw_of(run(pg, ''))) == 5 and sum('performance_graph' in c for c in calls) == 5
    SERVER['fresh'] = False
    print('6b fresh (nothing saved on the server): newest 5 sent again  OK')

    # 7. Server unreachable: sync still works, no power read, sent list kept
    calls.clear()
    ctx.unroute(POWER_ON)
    ctx.route(POWER_ON, lambda r, q: r.abort())
    url = run(pg, '')
    assert 'pz=' in url and pw_of(url) is None and sent_list(pg) is not None
    print('7 server down: rides still sync, no power, sent list kept  OK')
    # 8. Peloton answers 500 twice, then works: the sync still goes through
    ctx.unroute(POWER_ON)
    ctx.route(POWER_ON, power_on)
    FAIL['n'] = 2
    url = run(pg, '')
    assert 'pz=' in url and FAIL['n'] == 0
    print('8 two Peloton 500s, then OK: synced after retrying  OK')

    # 9. Peloton keeps answering 500: a clear message naming what was being read
    FAIL['n'] = 99
    pg.goto('https://members.onepeloton.com/profile/workouts')
    try: pg.evaluate(code)
    except Exception: pass
    pg.wait_for_timeout(6500)
    msg = pg.evaluate("[...document.querySelectorAll('div')].map(d=>d.textContent).find(t=>t.startsWith('RPZ:'))")
    assert 'Peloton answered 500 while reading your newest rides' in msg and 'try again in a few minutes' in msg, msg
    FAIL['n'] = 0
    print('9 lasting 500: "%s"  OK' % msg[:90])
    # 10. A 2,500-workout history with one workout Peloton can never return (number 2,138): full read skips only it
    SERVER['on'] = False
    keep = list(W)
    W[:] = [dict(keep[0], id=H(10000 + n), start_time=T0 - n * 3600, ride=dict(keep[0]['ride'], id=H(20000 + n))) for n in range(2500)]
    W[2137]['bad'] = True
    calls.clear()
    pg.goto('https://members.onepeloton.com/profile/workouts#rpzfull')
    try: pg.evaluate(code)
    except Exception: pass
    pg.wait_for_url(APP_URL + '**', timeout=60000)
    csv = unpack(parse_qs(urlparse(pg.url).fragment)['pz'][0])
    rows = csv.count('\n')   # data rows (header + rows joined by newlines)
    assert rows == 2499, rows
    extra = sum('limit=10&' in c or 'limit=1&' in c for c in calls)
    print('10 broken workout #2,138 of 2,500: read around it, 2,499 synced, %d extra small reads  OK' % extra)
    W[:] = keep
    b.close()
print('ALL BOOKMARKLET CHECKS PASSED')
