"""The "we're moving Sunday" splash before the move (Dec 18-20): shown on opening the app until the rider closes it
(Got it, × or Esc), then not again for that version; a new MOVE_NOTICE_V shows it again. Not shown once the Worker is
read-only (the "moved" banner takes over)."""
from harness import *

srv = serve()

with sync_playwright() as p:
    # A. Signed in, desktop: the splash covers the app, Got it closes it, it stays closed after a reload
    api = FakeApi()
    b, pg, errs = app_page(p, api, splash=True)
    sp = pg.locator('#moveSplash')
    assert sp.count() == 1 and sp.is_visible()
    t = sp.text_content()
    assert "moving to sourdoughrides.com on Sunday, Dec 20" in t and '2pm Central' in t and 'Discord' in t and 'Something wrong?' in t, t
    assert pg.evaluate('document.activeElement && document.activeElement.className') == 'ok'
    pg.screenshot(path=SHOTS + '/move-splash-desktop.png')
    pg.click('#moveSplash .ok')
    assert sp.count() == 0
    assert pg.evaluate("localStorage.getItem('rpzMoveNotice')") == MOVE_NOTICE_V
    pg.reload(); pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(800)
    assert pg.locator('#moveSplash').count() == 0, 'stays closed'
    # an older version read: shown again
    pg.evaluate("localStorage.setItem('rpzMoveNotice', 'older')"); pg.reload(); pg.wait_for_selector('#moveSplash', timeout=10000)
    pg.keyboard.press('Escape'); assert pg.locator('#moveSplash').count() == 0
    assert not [e for e in errs if 'google is not defined' not in e], errs
    b.close()
    print('A signed in: shown, Got it / Esc close it, stays closed, a new version shows again  OK')

    # B. Phone, signed out: shown on the sign-in screen, fits, × closes it
    api = FakeApi()
    br = launch(p); ctx = br.new_context(**p.devices['iPhone 13'])
    ctx.route(API, api); ctx.route(API + '/status', api.status)
    ctx.route('https://accounts.google.com/**', lambda r, q: r.fulfill(status=200, body=''))
    pg = ctx.new_page(); pg.goto(URL); pg.wait_for_selector('#moveSplash', timeout=10000)
    box = pg.locator('#moveSplash .card').bounding_box()
    assert box['x'] >= 0 and box['x'] + box['width'] <= pg.evaluate('innerWidth'), box
    assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'no sideways scroll'
    pg.screenshot(path=SHOTS + '/move-splash-phone.png')
    pg.click('#moveSplash .x'); assert pg.locator('#moveSplash').count() == 0
    br.close()
    print('B phone, signed out: shown, fits, × closes it  OK')

    # C. Read-only (after the move): no splash, the "moved" banner instead
    api = FakeApi(); api.state['readOnly'] = True
    b, pg, errs = app_page(p, api, splash=True)
    assert pg.locator('#moveSplash').count() == 0 and pg.locator('#movedBanner').count() == 1
    b.close()
    print('C read-only: no splash, the moved banner  OK')

srv.shutdown()
print('ALL MOVE SPLASH TESTS PASSED')
