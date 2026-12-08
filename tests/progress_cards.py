# Settings › Progress page: show or hide the Saturday ride card and the 📈 Recent rides button (this device only).
from harness import *

api = FakeApi().on('groupRide', group_ride)
api.state['on'] = api.state['saved'] = True   # saved Peloton rides: the Recent rides button has something to show
srv = serve()


def ride_calls():
    return len([c for c in api.calls if c.get('action') == 'groupRide'])


def visible(pg, sel):
    return pg.evaluate("s => !document.querySelector(s).classList.contains('hidden')", sel)


with sync_playwright() as p:
    b, pg, errs = app_page(p, api)
    pg.wait_for_function("!document.querySelector('#pRide').classList.contains('hidden')", timeout=5000)

    # Default: both on.
    assert ride_calls() == 1, ride_calls()
    assert visible(pg, '#pRide') and visible(pg, '#recentBtn')
    pg.click('#gearBtn'); pg.click('#setShow summary')
    assert pg.is_checked('#pShowRide') and pg.is_checked('#pShowRecent')
    s = pg.text_content('#sumShow'); assert s == 'Saturday ride on · Recent rides on', s
    pg.locator('#pSettings').screenshot(path=SHOTS + '/cards-1-settings-on.png')
    print('default: Saturday card and Recent rides button shown, both switches on  OK')

    # Turn both off: they disappear at once and the setting is kept on this device.
    pg.click('label[for=pShowRide]'); pg.click('label[for=pShowRecent]')
    s = pg.text_content('#sumShow'); assert s == 'Saturday ride off · Recent rides off', s
    assert not visible(pg, '#pRide') and not visible(pg, '#recentBtn')
    assert pg.evaluate("[localStorage.getItem('rpzShowRide'), localStorage.getItem('rpzShowRecent')]") == ['off', 'off']
    pg.locator('#pSettings').screenshot(path=SHOTS + '/cards-2-settings-off.png')
    print('off: both hidden at once, kept in localStorage  OK')

    # Reload: still hidden, and the Saturday card isn't even fetched.
    before = ride_calls()
    pg.reload(); pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(800)
    assert ride_calls() == before, 'groupRide fetched while hidden'
    assert not visible(pg, '#pRide') and not visible(pg, '#recentBtn')
    assert not pg.is_checked('#pShowRide') and not pg.is_checked('#pShowRecent')
    pg.screenshot(path=SHOTS + '/cards-3-progress-hidden.png')
    print('reload: still hidden, no groupRide request  OK')

    # A shared ?ride= link still opens the card.
    pg.goto(URL + '?ride=1'); pg.wait_for_function("!document.querySelector('#pRide').classList.contains('hidden')", timeout=5000)
    assert ride_calls() == before + 1 and pg.evaluate("localStorage.getItem('rpzShowRide')") == 'off'
    print('?ride= link: the card shows anyway, the setting stays off  OK')

    # Back on: the card loads without a reload, the button returns.
    pg.goto(URL); pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(800)
    n = ride_calls()
    pg.click('#gearBtn'); pg.click('#setShow summary')
    pg.click('label[for=pShowRide]'); pg.click('label[for=pShowRecent]')
    pg.wait_for_function("!document.querySelector('#pRide').classList.contains('hidden')", timeout=5000)
    assert ride_calls() == n + 1 and visible(pg, '#recentBtn')
    s = pg.text_content('#sumShow'); assert s == 'Saturday ride on · Recent rides on', s
    print('on again: card fetched and shown, button back  OK')

    # Help: the Settings topic and both feature topics mention it.
    help = open(os.path.join(ROOT, 'help.html'), encoding='utf-8').read()
    for topic in ('h-settings', 'h-saturday', 'h-recent'):
        sect = help.split('id="%s"' % topic, 1)[1].split('</details>', 1)[0]
        assert 'Progress page' in sect, topic
    print('help: Settings, Saturday ride and Recent rides say where to hide them  OK')

    assert not [e for e in errs if 'google is not defined' not in e], errs
    print('ALL PROGRESS CARD CHECKS PASSED')
srv.shutdown()
