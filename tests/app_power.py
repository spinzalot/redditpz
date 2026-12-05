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
    P1 = 'a' * 31 + '1'
    graph_title = lambda: pg.evaluate("(()=>{const m=/title=\"([^\"]*)\"/.exec(graphButton(findClass('%s')));return m&&m[1]})()" % P1)

    # A. Off by default: Graph copies, Settings says Off
    assert pg.evaluate('me.rider.powerSave') is False
    assert graph_title() == 'Copy the ride graph', graph_title()
    pg.evaluate("showTab('Settings'); document.getElementById('sGraphs').open = true")
    assert pg.text_content('#sumGraphs').startswith('Peloton off · Strava '), pg.text_content('#sumGraphs')
    pg.locator('#sGraphs').screenshot(path=shots + '/1-off.png')
    st = pg.evaluate("({ c: !!(me.rider.strava && me.rider.strava.connected), a: !!me.admin })")
    print('  Graphs line:', pg.text_content('#sumGraphs'), '| strava', st)
    if not st['c'] and not st['a']:
        assert 'Pending Strava expansion' in pg.text_content('#sStravaBody') and pg.locator('#sStravaBody .stravaBtn').is_disabled()
    pg.evaluate("me.admin = false; me.rider.strava = {}; renderStrava()")
    assert 'Pending Strava expansion' in pg.text_content('#sStravaBody') and pg.locator('#sStravaBody .stravaBtn').is_disabled()
    pg.locator('#sGraphs').screenshot(path=shots + '/0-graphs-pending.png')
    print('A off by default: Graph copies, one Graphs section, Strava grayed out (pending) for non-admins  OK')

    # B. Turn it on: calls powerSave, shows the one-more-step button to Peloton with #rpzpower=1
    pg.check('#pPower'); pg.wait_for_timeout(500)
    assert state['calls'][-1] == {'action': 'powerSave', 'on': True, 'token': tok} or state['calls'][-1]['on'] is True
    assert 'Your next Rides Sync saves' in pg.text_content('#sPowerBody') and pg.text_content('#sumGraphs').startswith('Peloton ✓ · Strava ')
    assert pg.locator('#sPowerBody button').count() == 0   # no Open Peloton step any more
    pg.locator('#sGraphs').screenshot(path=shots + '/2-on.png')
    print('B on: powerSave(true), next-sync note, no Open Peloton step  OK')

    # C. Rides Sync hands off rides + power: the power is saved
    csv = '"Workout Timestamp","Instructor Name","Length (minutes)","Fitness Discipline","Title","Class Timestamp"\n' + \
          '"2026-11-09 18:00 (+00:00)","Matt Wilpers","45","Cycling","45 min Power Zone Endurance Ride","2025-06-15 12:00 (+00:00)"'
    traces = [{'w': 'b' * 31 + '1', 'c': P1, 'at': 1794000045, 'ftp': 240, 's': 5, 'p': [150] * 541, 'h': [], 'r': [88] * 541}]
    n0 = len(state['calls'])
    pg.goto('about:blank'); pg.goto(URL + '#pz=' + pack(csv) + '&f=0&from=1794000000&u=spinzalot&pw=' + pack(json.dumps(traces)) + '&v=4')
    pg.wait_for_function('typeof me !== "undefined" && me && me.rider && (me.rider.powerRides||[]).length', timeout=15000); pg.wait_for_timeout(600)
    sp = [c for c in state['calls'][n0:] if c['action'] == 'savePower']
    assert sp and sp[0]['traces'][0]['w'] == 'b' * 31 + '1' and len(sp[0]['traces'][0]['p']) == 541, sp
    assert '#pz' not in pg.url, pg.url
    print('C hand-off with &pw: unpacked and saved, link cleaned  OK')

    # D. Graph ⚡ now draws the saved Peloton ride (no Strava), with that day's FTP
    assert graph_title() == 'The ride graph with my power', graph_title()
    n0 = len(state['calls'])
    pg.evaluate("openPower('%s')" % P1); pg.wait_for_timeout(1500)
    acts = [c['action'] for c in state['calls'][n0:]]
    assert 'powerTrace' in acts and 'power' not in acts, acts
    assert pg.input_value('#powerFtp') == '240', pg.input_value('#powerFtp')
    assert pg.evaluate('powerData.watts.length') == len(D['trace']['watts']) * 5, pg.evaluate('powerData.watts.length')   # expanded to 1 per second
    assert 'From Peloton' in pg.text_content('#powerStrava') and 'View on Peloton' in pg.text_content('#powerStrava')
    assert not pg.is_disabled('#powerCopy')
    inked = pg.evaluate("(()=>{const c=document.getElementById('powerCanvas'),g=c.getContext('2d'),d=g.getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=4)if(d[i]>200&&d[i+1]<120&&d[i+2]>120)n++;return n})()")
    assert inked > 500, inked   # the pink power trace is drawn
    pg.locator('#powerBox .sheet').screenshot(path=shots + '/3-graph.png')
    # Max HR nudge and Peloton's max HR
    r = pg.evaluate('''(() => {
      showHr = true; syncChips(); $('powerMaxHr').value = ''; drawPower();
      const shown = !$('maxHrHint').classList.contains('hidden') && $('maxHrBox').classList.contains('need');
      $('powerMaxHr').value = '182'; drawPower();
      const gone = $('maxHrHint').classList.contains('hidden') && !$('maxHrBox').classList.contains('need');
      const typed = localStorage.getItem('rpzMaxHrFrom');
      takeMaxHr(171); const keepMine = localStorage.getItem('rpzMaxHr');
      localStorage.removeItem('rpzMaxHr'); localStorage.removeItem('rpzMaxHrFrom'); takeMaxHr(171); const filled = localStorage.getItem('rpzMaxHr') + '/' + localStorage.getItem('rpzMaxHrFrom');
      takeMaxHr(175); const updated = localStorage.getItem('rpzMaxHr');
      takeMaxHr(999); const ignored = localStorage.getItem('rpzMaxHr');
      return { shown, gone, typed, keepMine, filled, updated, ignored };
    })()''')
    assert r == {'shown': True, 'gone': True, 'typed': 'me', 'keepMine': '182', 'filled': '171/peloton', 'updated': '175', 'ignored': '175'}, r
    print('Max HR: hint + red box when empty, gone once typed; Peloton fills an empty Max, never overrides a typed one  OK')
    print('D Graph ⚡: saved Peloton ride drawn, FTP 240 from Peloton, pink trace on canvas (%d px)  OK' % inked)
    pg.evaluate('closePower()')

    # G. Recent rides with no Strava: lists the saved Peloton rides (any class) and graphs one without Strava
    assert not pg.is_hidden('#recentBtn') or pg.evaluate("!$('recentBtn').classList.contains('hidden')")
    n0 = len(state['calls'])
    pg.evaluate('openRecent()'); pg.wait_for_timeout(400)
    items = pg.evaluate("[...document.querySelectorAll('#recentList .rr')].map(b=>b.textContent)")
    assert len(items) == 2 and items[0].startswith('20 min Pop Ride') and 'from Peloton' in items[0], items
    assert 'Power Zone Endurance' in items[1], items   # the older saved ride, named from its class
    assert not any(c['action'] == 'recentRides' for c in state['calls'][n0:])   # no Strava call
    pg.locator('#recentBox .sheet').screenshot(path=shots + '/4-recent.png')
    pg.evaluate('openActivity(0)'); pg.wait_for_timeout(1500)
    acts = [c['action'] for c in state['calls'][n0:]]
    assert 'powerTrace' in acts and 'rideTraces' not in acts, acts
    assert 'From Peloton' in pg.text_content('#powerStrava') and pg.input_value('#powerFtp') == '240'
    assert pg.evaluate('powerClass.len') == 20, pg.evaluate('powerClass.len')
    pg.locator('#powerBox .sheet').screenshot(path=shots + '/5-recent-graph.png')
    pg.evaluate('closePower(); closeRecent()')
    t = pg.evaluate("savedSpan([{at:1796400000},{at:1796500000},{at:1796410000}])"); assert t.startswith('<b>3 rides saved</b> · ') and '–' in t, t
    t = pg.evaluate("savedSpan([{at:1796400000}])"); assert t.startswith('<b>1 ride saved</b> · ') and '–' not in t, t
    print('G Recent rides without Strava: 2 saved rides listed (any class), graphed from Peloton  OK')

    # F. An old bookmark (no &v, no &pw) while Saved power is on: says to update the bookmark
    pg.goto('about:blank'); pg.goto(URL + '#pz=' + pack(csv) + '&f=0&from=1794000000&u=spinzalot')
    pg.wait_for_selector('.toast', timeout=15000)
    assert 'older version' in pg.text_content('.toast'), pg.text_content('.toast')
    print('F old bookmark with Saved power on: update message  OK')

    # H. A library refresh with only a recent class needs no full sync; an old class does
    r = pg.evaluate('''(() => {
      const keep = JSON.stringify(me.challenges), keepRider = Object.assign({}, me.rider);
      me.rider.lastSync = '2026-12-03T10:00:00.000Z'; me.rider.lastRideAt = 1796300000;   // newest ride Dec 3
      const cw = me.challenges[0]; cw.refreshedOn = '2026-12-05T02:40:00.000Z';
      cw.addedAirFrom = 1796365800; const recent = needFullSync(), recentFrom = needFullSync(1796300000 - 7 * 86400), stale = staleChallenges().length;
      cw.addedAirFrom = 1722229200; const old = needFullSync();
      cw.addedAirFrom = 0; const unknown = needFullSync();
      cw.refreshedOn = ''; const none = needFullSync();
      me.challenges = JSON.parse(keep); me.rider = keepRider;
      return { recent, recentFrom, stale, old, unknown, none };
    })()''')
    assert r == {'recent': False, 'recentFrom': False, 'stale': 1, 'old': True, 'unknown': True, 'none': False}, r
    print('H refresh: recent class -> no full sync (but still resent), old class or unknown -> full sync  OK')

    # I. Only shown challenges ask; the server's fullOwed list asks once I show it
    r = pg.evaluate('''(() => {
      const keep = JSON.stringify(me.challenges), keepRider = Object.assign({}, me.rider);
      me.rider.lastSync = '2026-12-03T10:00:00.000Z'; me.rider.lastRideAt = 1796300000; me.rider.fullOwed = [];
      const cw = me.challenges[0]; cw.refreshedOn = '2026-12-05T02:40:00.000Z'; cw.addedAirFrom = 1722229200;
      cw.hidden = true; const hiddenOld = needFullSync();
      cw.refreshedOn = ''; me.rider.fullOwed = [cw.id]; const hiddenOwed = needFullSync();
      cw.hidden = false; const shownOwed = needFullSync(); checkSyncPrompt();
      const prompt = $('pSyncPrompt').textContent, shown = !$('pSyncPrompt').classList.contains('hidden');
      me.challenges = JSON.parse(keep); me.rider = keepRider; checkSyncPrompt();
      return { hiddenOld, hiddenOwed, shownOwed, shown, full: /sync your full history once/.test(prompt) };
    })()''')
    assert r == {'hiddenOld': False, 'hiddenOwed': False, 'shownOwed': True, 'shown': True, 'full': True}, r
    print('I hidden challenges never ask; a shown one the server lists as owing asks, with a full-history prompt  OK')

    # E. Turn it off: asks first, deletes, Graph goes back to copy
    pg.evaluate("showTab('Settings'); document.getElementById('sGraphs').open = true")
    pg.uncheck('#pPower'); pg.wait_for_timeout(500)
    assert state['calls'][-1]['action'] == 'powerSave' and state['calls'][-1]['on'] is False
    assert pg.text_content('#sumGraphs').startswith('Peloton off') and graph_title() == 'Copy the ride graph'
    print('E off: confirmed, deleted, Graph copies again  OK')

    errs = [e for e in errs if 'google is not defined' not in e and 'Access is denied for this document' not in e]
    assert not errs, errs
    b.close()
srv.shutdown()
print('ALL APP CHECKS PASSED')
