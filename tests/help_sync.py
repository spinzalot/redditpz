# Help › Syncing your rides: one topic for Rides Sync and the workouts file. Every ? and link in the Sync
# panel opens it; its two collapsed parts stay shut until tapped or found by search; the old topic is gone.
from harness import *

api = FakeApi()
srv = serve()

with sync_playwright() as p:
    b, pg, errs = app_page(p, api)
    pg.set_viewport_size({'width': 390, 'height': 844})
    pg.evaluate("showTab('Sync')"); pg.wait_for_timeout(200)
    # every help link in the Sync panel lands on the one topic
    n = pg.evaluate("[...document.querySelectorAll('#pSync [onclick*=openHelp]')].map(e => e.getAttribute('onclick').match(/openHelp\\('(\\w+)'\\)/)[1])")
    assert set(n) == {'sync', 'download'}, n
    pg.evaluate("openHelp('sync')"); pg.wait_for_timeout(300)
    assert pg.evaluate("$('h-pelotonsync')") is None, 'old topic still there'
    assert pg.evaluate("$('h-sync').open"), 'topic not open'
    assert pg.evaluate("[...document.querySelectorAll('#h-sync details.sub')].map(d => d.querySelector('summary').textContent)") == ['iPhone or iPad (Safari)', 'Android (Chrome)', 'Computer', 'More options and help', 'Is Rides Sync safe?']
    assert pg.evaluate("[...document.querySelectorAll('#h-sync details.sub')].map(d => d.open)") == [False] * 5
    assert pg.evaluate("$('h-sync').querySelector('summary').textContent") == 'Syncing your rides'
    pg.screenshot(path=os.path.join(SHOTS, 'help_sync_top.png'), full_page=True)
    print('help: Sync panel links open Syncing your rides, extras collapsed  OK')
    # tapping one part opens it and closes the other
    subs = pg.locator('#h-sync details.sub > summary')
    subs.nth(0).click(); subs.nth(4).click(); pg.wait_for_timeout(100)
    assert pg.evaluate("[...document.querySelectorAll('#h-sync details.sub')].map(d => d.open)") == [False, False, False, False, True]
    print('help: one collapsed part open at a time  OK')
    # search finds text inside a collapsed part and opens it
    pg.fill('#helpQ', 'never updates itself'); pg.wait_for_timeout(400)
    assert pg.evaluate("[...document.querySelectorAll('#h-sync details.sub')].map(d => d.open)") == [False, False, False, False, True]
    assert pg.locator('#h-sync mark').count() > 0
    pg.fill('#helpQ', 'RPZ sync'); pg.wait_for_timeout(400)
    assert pg.evaluate("document.querySelectorAll('#h-sync details.sub')[3].open")
    pg.fill('#helpQ', 'paste over the URL'); pg.wait_for_timeout(400)
    assert pg.evaluate("document.querySelectorAll('#h-sync details.sub')[1].open")
    print('help: search opens the collapsed part it matches  OK')
    assert not [e for e in errs if 'google is not defined' not in e], errs
    b.close()
srv.shutdown()
