import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__)); ROOT = _os.path.dirname(HERE)
# The real index.html against a fake back end made from the worker's own responses (dump.json).
import json, base64, zlib, struct, threading, http.server, functools, os
from playwright.sync_api import sync_playwright

D = json.load(open(_os.path.join(HERE, 'dump.json')))
# the server now sends a saved ride as stored: readings every 5 s
D['trace'] = dict(D['trace'], step=5, watts=D['trace']['watts'][::5], heartrate=D['trace']['heartrate'][::5], cadences=D['trace']['cadences'][::5])
API = 'https://rpz-worker.spinzalot88.workers.dev/rpz/api'
state = {'on': False, 'saved': False, 'calls': []}

def png_white(w=1120, h=540):
    raw = b''.join(b'\x00' + b'\xff\xff\xff' * w for _ in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return base64.b64encode(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
                            chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')).decode()
PNG = png_white()

EXTRA = {'w': 'c' * 32, 'c': 'd' * 32, 'at': 1794100000, 't': '20 min Pop Ride', 'm': 20}   # a class in no program or challenge
def me_now():
    if not state['on']: return D['off']['me']
    if not state['saved']: return D['onEmpty']
    m = json.loads(json.dumps(D['on']['me'])); m['rider']['powerRides'] = [EXTRA] + m['rider']['powerRides']
    return m

def api(route, req):
    if req.method == 'OPTIONS':
        return route.fulfill(status=204, headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'})
    b = json.loads(req.post_data or '{}'); a = b.get('action'); state['calls'].append(b)
    if a == 'boot': data = dict(D['on' if state['saved'] else 'off'], me=me_now())
    elif a == 'me': data = me_now()
    elif a == 'powerSave':
        state['on'] = b['on'] is True
        if not state['on']: state['saved'] = False
        data = me_now()
    elif a == 'savePower':
        assert state['on'], 'saved while off'
        state['saved'] = True; data = {'saved': me_now()['rider']['powerRides']}
    elif a == 'powerTrace': data = D['trace']
    elif a == 'image': data = {'png': PNG}
    elif a == 'progress': data = D['on']['progress']
    elif a == 'buddies': data = D['on']['buddies']
    else: return route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'content-type': 'application/json'},
                               body=json.dumps({'ok': False, 'error': 'Unknown request.'}))
    route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'content-type': 'application/json'}, body=json.dumps({'ok': True, 'data': data}))

def pack(text):
    c = zlib.compressobj(9, zlib.DEFLATED, -15); z = c.compress(text.encode()) + c.flush()
    return '1.' + base64.urlsafe_b64encode(z).decode().rstrip('=')

# serve the app locally
os.chdir(ROOT)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8123), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
srv.RequestHandlerClass.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:8123/index.html'
tok = 'rpz1.' + base64.urlsafe_b64encode(json.dumps({'e': 4102444800}).encode()).decode().rstrip('=') + '.sig'
shots = _os.path.join(HERE, 'shots'); os.makedirs(shots, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome'); ctx = b.new_context(viewport={'width': 1280, 'height': 900})
    ctx.route(API, api); ctx.route('https://accounts.google.com/**', lambda r, q: r.fulfill(status=200, body=''))
    ctx.route('https://**sourdoughrides.com/**', lambda r, q: r.fulfill(status=404, body=''))
    ctx.add_init_script("localStorage.setItem('rpzToken', '%s'); localStorage.setItem('rpzPrefs', JSON.stringify({challenge:'P29'}));" % tok)
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept())
    pg.goto(URL); pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(800)
    pg.evaluate("""() => { RIDE = { now: Date.now(), ride: { id: 'sat-test', label: 'Saturday ride', startsAt: Date.now() / 1000 + 12 },
      class: { id: 'abc123', title: '45 min Power Zone Ride', instructor: 'Denis Morton', len: 45, done: false },
      program: { name: 'Program 29', week: 4 }, rsvps: [{ status: 'in', name: 'spinzalot' }], mine: 'in' };
      rideSkew = 0; rideOpen = true; renderRide(); $('pRide').scrollIntoView({ block: 'start' }); }""")
    box = pg.locator('#pRide')
    pg.wait_for_timeout(300); box.screenshot(path=shots + '/ride-1-12s.png')
    t = pg.text_content('#rideClock'); assert t.startswith('Starts in 0:1'), t
    assert pg.locator('#pRide .rChat').count() == 1 and pg.get_attribute('#pRide .rChat', 'href') == 'https://discord.com/channels/993610078823387196/1230570741221818538'
    pg.wait_for_timeout(4200); box.screenshot(path=shots + '/ride-2-8s.png')
    b1 = pg.locator('#rideClock .rStart'); assert b1.count() == 1, pg.inner_html('#rideClock')
    n1, f1 = b1.text_content(), b1.evaluate('e => getComputedStyle(e).fontSize')
    assert b1.evaluate('e => getComputedStyle(e).backgroundColor') == 'rgb(196, 181, 253)'
    assert b1.get_attribute('href') == 'https://sourdoughrides.com/ride/abc123/timer', b1.get_attribute('href')
    pg.wait_for_timeout(5000); box.screenshot(path=shots + '/ride-3-3s.png')
    n2, f2 = pg.text_content('#rideClock .rStart'), pg.locator('#rideClock .rStart').evaluate('e => getComputedStyle(e).fontSize')
    assert int(n2) < int(n1) and float(f2[:-2]) > float(f1[:-2]), (n1, f1, n2, f2)
    pg.wait_for_timeout(3500)
    parts = pg.evaluate('partyParts.length'); box.screenshot(path=shots + '/ride-4-go.png')
    pg.screenshot(path=shots + '/ride-5-go-page.png')
    assert pg.text_content('#rideClock') == '▶ Start', pg.text_content('#rideClock')
    assert parts > 50, parts
    print('countdown: 12s text, 8s and 3s inside a lavender Start button growing (%s %s -> %s %s), ▶ Start + %d confetti bits, #ride-chatter link  OK' % (n1, f1, n2, f2, parts))
    # Opened after the start: no confetti
    pg.evaluate("""() => { partyParts.length = 0; RIDE = Object.assign({}, RIDE, { ride: Object.assign({}, RIDE.ride, { id: 'late', startsAt: Date.now() / 1000 - 30 }) }); renderRide(); }""")
    assert pg.evaluate('partyParts.length') == 0 and pg.text_content('#rideClock') == '▶ Start'
    pg.evaluate("() => { const a = document.querySelector('#rideClock .rStart'); a.target = ''; a.addEventListener('click', e => e.preventDefault()); a.click(); }")
    h = pg.get_attribute('#rideClock .rStart', 'href'); assert h == 'https://sourdoughrides.com/ride/abc123/timer', h
    print('late tap: plain timer link  OK')
    print('opened 30 s after the start: Start button, no confetti  OK')
    assert not [x for x in errs if 'google is not defined' not in x], errs
    print('ALL RIDE CHECKS PASSED')
