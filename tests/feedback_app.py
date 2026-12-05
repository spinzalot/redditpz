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
    elif a == 'groupRide': data = {'now': __import__('time').time() * 1000, 'ride': {'id': 'sat-x', 'label': 'Saturday ride', 'startsAt': 1797000000},
        'class': {'id': 'abc123', 'title': '45 min Power Zone Ride', 'instructor': 'Denis Morton', 'len': 45, 'done': False},
        'program': {'name': 'Program 29', 'week': 4}, 'rsvps': [], 'mine': ''}
    elif a == 'feedback': state['fb'] = b; data = {'sent': True, 'posted': True}
    elif a == 'adminFeedback': data = {'feedback': [{'id': i, 'username': 'rider%d' % i, 'message': (state.get('fb', {}).get('message', '') if i == 1 else 'note %d ' % i + 'blah ' * 20), 'context': 'ctx', 'created_at': '2026-12-05T19:00:00.000Z'} for i in range(1, 13) if i not in state.setdefault('gone', set())]}
    elif a == 'adminFeedbackDelete': state.setdefault('gone', set()).add(b['id']); data = {'feedback': [{'id': i, 'username': 'rider%d' % i, 'message': 'note %d' % i, 'context': '', 'created_at': '2026-12-05T19:00:00.000Z'} for i in range(1, 13) if i not in state['gone']]}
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
    dlg = {'answer': True, 'msgs': []}
    pg.on('dialog', lambda d: (dlg['msgs'].append(d.message), d.accept() if dlg['answer'] else d.dismiss()))
    pg.goto(URL + ''); pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(800)
    pg.evaluate("showTab('Settings'); document.getElementById('setFeedback').open = true")
    pg.fill('#fbText', 'Tiles are great; the sync popup confused me on iPhone.')
    pg.click('#fbSend'); pg.wait_for_timeout(500)
    fb = state['fb']; print('sent:', fb['message'], '|', fb['context'])
    assert fb['message'].startswith('Tiles are great') and 'never synced' in fb['context'] or 'synced' in fb['context']
    assert pg.input_value('#fbText') == '' and 'Sent' in pg.text_content('#fbMsg')
    pg.locator('#setFeedback').screenshot(path=shots + '/feedback.png')
    pg.evaluate("me.admin = true; updateSetSummaries(); document.getElementById('setAdmin').open = true"); pg.wait_for_timeout(300)
    pg.evaluate("loadFeedback()"); pg.wait_for_timeout(500)
    assert 'Tiles are great' in pg.text_content('#admFeedback')
    box = pg.locator('#admFeedback')
    sh, ch = box.evaluate('e => [e.scrollHeight, e.clientHeight]'); assert sh > ch and ch <= 360, (sh, ch)
    dlg['answer'] = False; pg.locator('#admFeedback button').nth(1).click(); pg.wait_for_timeout(300)
    assert 'gone' not in state or 2 not in state['gone']
    dlg['answer'] = True; pg.locator('#admFeedback button').nth(1).click(); pg.wait_for_timeout(500)
    print('confirm:', dlg['msgs'][-1])
    assert 2 in state['gone'] and 'rider2' not in pg.text_content('#admFeedback') and '11 notes' in pg.text_content('#admFeedback')
    pg.locator('#setAdmin').screenshot(path=shots + '/feedback-admin.png')
    print('feedback: sent with context; admin list scrolls in its box (%d of %d px); Delete asks first, Cancel keeps it, OK deletes  OK' % (ch, sh))
