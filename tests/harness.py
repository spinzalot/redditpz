"""Shared set-up for the browser tests: the local server, the fake back end and the signed-in page.

A test script does:

    from harness import *
    api = FakeApi()                       # boot, me, powerSave, savePower, powerTrace, image, progress, buddies
    api.on('groupRide', group_ride)       # add (or replace) actions: fn(body, state) -> data
    srv = serve()
    with sync_playwright() as p:
        b, pg, errs = app_page(p, api)    # signed in, P29 chosen, me loaded
        ...

Anything the fake doesn't handle answers {ok: false, error: 'Unknown request.'}, like the real worker.
"""
import base64, functools, http.server, json, os, re, struct, threading, time, zlib
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SHOTS = os.path.join(HERE, 'shots'); os.makedirs(SHOTS, exist_ok=True)
API = 'https://rpz-worker.spinzalot88.workers.dev/rpz/api'
URL = 'http://127.0.0.1:8123/index.html'
TOKEN = 'rpz1.' + base64.urlsafe_b64encode(json.dumps({'e': 4102444800}).encode()).decode().rstrip('=') + '.sig'
# The move splash's version (index.html): app_page marks it read so it doesn't cover other tests (splash=True shows it)
MOVE_NOTICE_V = re.search(r"MOVE_NOTICE_V = '([^']+)'", open(os.path.join(ROOT, 'index.html')).read()).group(1)


def load_dump():
    """The worker's own responses (dump.json, from its test fixture: no real rider data)."""
    D = json.load(open(os.path.join(HERE, 'dump.json')))
    # the server now sends a saved ride as stored: readings every 5 s
    D['trace'] = dict(D['trace'], step=5, watts=D['trace']['watts'][::5], heartrate=D['trace']['heartrate'][::5], cadences=D['trace']['cadences'][::5])
    return D

D = load_dump()


def png_white(w=1120, h=540):
    raw = b''.join(b'\x00' + b'\xff\xff\xff' * w for _ in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return base64.b64encode(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
                            chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')).decode()
PNG = png_white()


def pack(text):
    """What Rides Sync puts in #pz= / &pw=: raw deflate, base64url, '1.' prefix."""
    c = zlib.compressobj(9, zlib.DEFLATED, -15); z = c.compress(text.encode()) + c.flush()
    return '1.' + base64.urlsafe_b64encode(z).decode().rstrip('=')

def unpack(v):
    """The reverse of pack (also reads uncompressed '0.' values)."""
    kind, data = v.split('.', 1)
    raw = base64.urlsafe_b64decode(data + '=' * (-len(data) % 4))
    return (zlib.decompress(raw, -15) if kind == '1' else raw).decode()


EXTRA = {'w': 'c' * 32, 'c': 'd' * 32, 'at': 1794100000, 't': '20 min Pop Ride', 'm': 20}   # a class in no program or challenge

def me_now(state):
    if not state['on']: return D['off']['me']
    if not state['saved']: return D['onEmpty']
    m = json.loads(json.dumps(D['on']['me'])); m['rider']['powerRides'] = [EXTRA] + m['rider']['powerRides']
    return m

def _power_save(b, state):
    state['on'] = b['on'] is True
    if not state['on']: state['saved'] = False
    return me_now(state)

def _save_power(b, state):
    assert state['on'], 'saved while off'
    state['saved'] = True
    return {'saved': me_now(state)['rider']['powerRides']}

def group_ride(b, state):
    """A Saturday ride far in the future (the ride tests set RIDE themselves or use ?ridedemo)."""
    return {'now': time.time() * 1000, 'ride': {'id': 'sat-x', 'label': 'Saturday ride', 'startsAt': 1797000000},
            'class': {'id': 'abc123', 'title': '45 min Power Zone Ride', 'instructor': 'Denis Morton', 'len': 45, 'done': False},
            'program': {'name': 'Program 29', 'week': 4}, 'rsvps': [], 'mine': ''}


class FakeApi:
    """The worker's POST /rpz/api. state: on/saved (Saved power), calls (every body sent), plus anything a test adds."""
    def __init__(self):
        self.state = {'on': False, 'saved': False, 'calls': [], 'readOnly': False}
        self.calls = self.state['calls']
        self.handlers = {
            'boot': lambda b, s: dict(D['on' if s['saved'] else 'off'], me=me_now(s)),
            'me': lambda b, s: me_now(s),
            'powerSave': _power_save,
            'savePower': _save_power,
            'powerTrace': lambda b, s: D['trace'],
            'image': lambda b, s: {'png': PNG},
            'progress': lambda b, s: D['on']['progress'],
            'buddies': lambda b, s: D['on']['buddies'],
        }

    def on(self, action, fn):
        self.handlers[action] = fn
        return self

    def status(self, route, req):
        """GET /rpz/api/status: whether the beta is read-only (state['readOnly'])."""
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'content-type': 'application/json'},
                      body=json.dumps({'readOnly': self.state['readOnly']}))

    def __call__(self, route, req):
        if req.method == 'OPTIONS':
            return route.fulfill(status=204, headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'})
        b = json.loads(req.post_data or '{}'); a = b.get('action'); self.calls.append(b)
        fn = self.handlers.get(a)
        body = {'ok': True, 'data': fn(b, self.state)} if fn else {'ok': False, 'error': 'Unknown request.'}
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'content-type': 'application/json'}, body=json.dumps(body))


def serve():
    """Serve the repo (the real index.html) on 127.0.0.1:8123. Returns the server (srv.shutdown() to stop)."""
    os.chdir(ROOT)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8123), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
    srv.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def launch(p):
    return p.chromium.launch(channel='chrome')


def app_page(p, api, query='', dialog=None, splash=False):
    """A desktop-size page on the app, signed in (TOKEN) with P29 chosen, after me has loaded.
    Google sign-in is blanked, sourdoughrides.com answers 404, dialogs are accepted unless dialog=fn(d).
    Returns (browser, page, errs): errs collects uncaught page errors."""
    b = launch(p); ctx = b.new_context(viewport={'width': 1280, 'height': 900})
    ctx.route(API, api); ctx.route(API + '/status', api.status); ctx.route('https://accounts.google.com/**', lambda r, q: r.fulfill(status=200, body=''))
    ctx.route('https://**sourdoughrides.com/**', lambda r, q: r.fulfill(status=404, body=''))
    ctx.add_init_script("localStorage.setItem('rpzToken', '%s'); localStorage.setItem('rpzPrefs', JSON.stringify({challenge:'P29'}));" % TOKEN
                        + ("" if splash else " localStorage.setItem('rpzMoveNotice', '%s');" % MOVE_NOTICE_V))
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', dialog or (lambda d: d.accept()))
    pg.goto(URL + query); pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(800)
    return b, pg, errs
