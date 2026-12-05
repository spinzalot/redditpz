# ?ridedemo=80 rehearsal.
from harness import *

api = FakeApi().on('groupRide', group_ride)
srv = serve()

with sync_playwright() as p:
    b, pg, errs = app_page(p, api, '?ridedemo=80')
    pg.wait_for_function("document.getElementById('rideClock')", timeout=15000)
    t = pg.text_content('#rideClock'); print('clock:', t)
    assert t in ('Starts in 1:20', 'Starts in 1:19', 'Starts in 1:18'), t
    assert pg.locator('#pRide .rChat').count() == 1 and pg.locator('#pRide.open').count() == 1
    print('ridedemo=80: card open, 1:20 countdown, #ride-chatter shown  OK')
