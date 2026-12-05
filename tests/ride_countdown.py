# Saturday ride: countdown, lavender Start, confetti, #ride-chatter.
from harness import *

api = FakeApi().on('groupRide', group_ride)
srv = serve()

with sync_playwright() as p:
    b, pg, errs = app_page(p, api)
    pg.evaluate("""() => { RIDE = { now: Date.now(), ride: { id: 'sat-test', label: 'Saturday ride', startsAt: Date.now() / 1000 + 12 },
      class: { id: 'abc123', title: '45 min Power Zone Ride', instructor: 'Denis Morton', len: 45, done: false },
      program: { name: 'Program 29', week: 4 }, rsvps: [{ status: 'in', name: 'spinzalot' }], mine: 'in' };
      rideSkew = 0; rideOpen = true; renderRide(); $('pRide').scrollIntoView({ block: 'start' }); }""")
    box = pg.locator('#pRide')
    pg.wait_for_timeout(300); box.screenshot(path=SHOTS + '/ride-1-12s.png')
    t = pg.text_content('#rideClock'); assert t.startswith('Starts in 0:1'), t
    assert pg.locator('#pRide .rChat').count() == 1 and pg.get_attribute('#pRide .rChat', 'href') == 'https://discord.com/channels/993610078823387196/1230570741221818538'
    pg.wait_for_timeout(4200); box.screenshot(path=SHOTS + '/ride-2-8s.png')
    b1 = pg.locator('#rideClock .rStart'); assert b1.count() == 1, pg.inner_html('#rideClock')
    n1, f1 = b1.text_content(), b1.evaluate('e => getComputedStyle(e).fontSize')
    assert b1.evaluate('e => getComputedStyle(e).backgroundColor') == 'rgb(196, 181, 253)'
    assert b1.get_attribute('href') == 'https://sourdoughrides.com/ride/abc123/timer', b1.get_attribute('href')
    pg.wait_for_timeout(5000); box.screenshot(path=SHOTS + '/ride-3-3s.png')
    n2, f2 = pg.text_content('#rideClock .rStart'), pg.locator('#rideClock .rStart').evaluate('e => getComputedStyle(e).fontSize')
    assert int(n2) < int(n1) and float(f2[:-2]) > float(f1[:-2]), (n1, f1, n2, f2)
    pg.wait_for_timeout(3500)
    parts = pg.evaluate('partyParts.length'); box.screenshot(path=SHOTS + '/ride-4-go.png')
    pg.screenshot(path=SHOTS + '/ride-5-go-page.png')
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
