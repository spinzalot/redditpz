"""The read-only beta after the move (Dec 20): the Worker's /status says readOnly, the page shows the "moved" banner
on every view and sends a Rides Sync hand-off on to sourdoughrides.com/programs. Off (today): no banner, the hand-off syncs as before."""
from harness import *

CSV = '"Workout Timestamp","Instructor Name","Length (minutes)","Fitness Discipline","Title","Class Timestamp"\n' + \
      '"2026-11-09 18:00 (+00:00)","Matt Wilpers","45","Cycling","45 min Power Zone Endurance Ride","2025-06-15 12:00 (+00:00)"'
HANDOFF = '#pz=' + pack(CSV) + '&f=1&from=0&u=spinzalot&v=7'
srv = serve()

with sync_playwright() as p:
    # A. Off: no banner; a hand-off reaches sync
    api = FakeApi().on('sync', lambda b, s: dict(D['on'], me=me_now(s)))
    b, pg, errs = app_page(p, api)
    assert pg.locator('#movedBanner').count() == 0
    pg.goto('about:blank'); pg.goto(URL + HANDOFF)
    pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(1200)
    assert any(c['action'] == 'sync' for c in api.calls), [c['action'] for c in api.calls]
    assert pg.locator('#movedBanner').count() == 0
    assert not [e for e in errs if 'google is not defined' not in e and 'localStorage' not in e], errs   # about:blank: the init script
    b.close()
    print('A off: no banner, the hand-off syncs  OK')

    # B. On: the banner, above the header, with the link; the app still shows progress
    api = FakeApi().on('sync', lambda b, s: dict(D['on'], me=me_now(s)))
    api.state['readOnly'] = True
    b, pg, errs = app_page(p, api)
    bn = pg.locator('#movedBanner')
    assert bn.count() == 1 and bn.is_visible()
    t = bn.text_content()
    assert t.startswith('RPZ Challenges has moved to sourdoughrides.com.') and 'same Google or Discord' in t, t
    assert bn.locator('a').get_attribute('href') == 'https://sourdoughrides.com/'
    assert bn.bounding_box()['y'] < pg.locator('header').bounding_box()['y']
    assert pg.evaluate('!!(progress && progress.classes)'), 'progress still shows'
    pg.screenshot(path=SHOTS + '/readonly-desktop.png')
    print('B on: banner above the header, link to sourdoughrides.com, progress still shown  OK')

    # C. On, with a Rides Sync hand-off: nothing synced here; it goes on, whole, to sourdoughrides.com/programs
    landed = []
    pg.context.route('https://sourdoughrides.com/**', lambda r, q: (landed.append(q.url), r.fulfill(status=200, content_type='text/html', body='<p>SDR</p>')))
    n0 = len(api.calls)
    pg.goto('about:blank'); pg.goto(URL + HANDOFF + '&pw=-&pid=0123456789abcdef0123456789abcdef')
    pg.wait_for_url('https://sourdoughrides.com/**', timeout=15000)
    assert pg.url == 'https://sourdoughrides.com/programs' + HANDOFF + '&pw=-&pid=0123456789abcdef0123456789abcdef', pg.url
    acts = [c['action'] for c in api.calls[n0:]]
    assert 'sync' not in acts and 'savePower' not in acts, acts
    pg.go_back(); pg.wait_for_timeout(800)   # the forward replaced the beta's history entry: Back can't forward again
    assert pg.url == 'about:blank', pg.url
    assert not [e for e in errs if 'google is not defined' not in e and 'localStorage' not in e], errs   # about:blank: the init script
    b.close()
    print('C on: a hand-off is not synced here; it goes on whole to sourdoughrides.com/programs  OK')

    # D. On, phone, signed out: the banner shows on the sign-in screen too
    br = launch(p); ctx = br.new_context(**p.devices['iPhone 13'])
    ctx.route(API, api); ctx.route(API + '/status', api.status)
    ctx.route('https://accounts.google.com/**', lambda r, q: r.fulfill(status=200, body=''))
    pg = ctx.new_page(); pg.goto(URL); pg.wait_for_selector('#movedBanner', timeout=10000)
    assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'no sideways scroll'
    pg.screenshot(path=SHOTS + '/readonly-phone.png')
    # Signed out, the old Shortcut's hand-off goes on too
    ctx.route('https://sourdoughrides.com/**', lambda r, q: r.fulfill(status=200, content_type='text/html', body='<p>SDR</p>'))
    pg.goto('about:blank'); pg.goto(URL + HANDOFF); pg.wait_for_url('https://sourdoughrides.com/**', timeout=15000)
    assert pg.url == 'https://sourdoughrides.com/programs' + HANDOFF, pg.url
    br.close()
    print('D on, phone, signed out: banner shown, no sideways scroll  OK')

    # E. Help and Privacy opened on their own: the banner when on, none when off
    for ro in (True, False):
        api.state['readOnly'] = ro
        br = launch(p); ctx = br.new_context(viewport={'width': 390, 'height': 800})
        ctx.route(API + '/status', api.status)
        for page in ('help.html', 'privacy.html'):
            pg = ctx.new_page(); pg.goto(URL.replace('index.html', page)); pg.wait_for_timeout(600)
            assert pg.locator('#movedBanner').count() == (1 if ro else 0), (page, ro)
            if ro: assert 'same Google or Discord' in pg.text_content('#movedBanner')
            assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), page
        br.close()
    print('E Help and Privacy on their own: banner only when on  OK')

srv.shutdown()
