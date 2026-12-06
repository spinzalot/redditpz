"""Hand checks on a library Challenge: tap the circle before a class (or long-press its title) to mark it done,
tap the gray ✓ to take it off. Tiles, counts and celebrations follow; green (ridden) classes and Programs get no circle.

    python3 tests/manual_library.py
"""
from harness import *

G, A, B = 'e' * 32, 'f' * 32, '9' * 32   # ridden 45 PZ (green), open 45 PZ, open 60 PZE
def cls(id, title, ln, t, air, done=False, rode=0):
    return {'id': id, 'title': title, 'len': ln, 'type': t, 'air': air, 'done': done, 'retired': False, 'program': False,
            'instructor': 'Charlotte Weidenbach', 'manual': False, 'week': None, 'slot': '', 'rodeAt': rode, 'otherAt': 0,
            'rides': 1 if rode else 0, 'ambiguous': False, 'times': [rode] if rode else []}

marks = set()
def lib_progress():
    cs = [cls(G, '45 min Power Zone Ride', 45, 'PZ', 1760000000, True, 1790000000),
          cls(A, '45 min Power Zone Ride', 45, 'PZ', 1750000000),
          cls(B, '60 min Power Zone Endurance Ride', 60, 'PZE', 1740000000)]
    for c in cs:
        if c['id'] in marks: c['done'] = c['manual'] = True
    return {'challenge': {'id': 'CW-PZ', 'name': "Charlotte's PZ Cleaners", 'kind': 'Library'},
            'done': sum(c['done'] for c in cs), 'total': 3, 'other': 0, 'window': {'from': '', 'to': ''},
            'lengths': [45, 60], 'types': ['PZ', 'PZE'], 'classes': cs}

def toggle(b, state):
    assert b['challengeId'] == 'CW-PZ', b
    if state.get('refuse'): return {'manual': False}   # the server didn't keep it
    id = b['classId']; marks.symmetric_difference_update({id}); return {'manual': id in marks}

api = FakeApi().on('toggleManual', toggle)
api.on('progress', lambda b, s: lib_progress() if b['challengeId'] == 'CW-PZ' else D['on']['progress'])
srv = serve()

with sync_playwright() as p:
    b, pg, errs = app_page(p, api)
    toggles = lambda: [c for c in api.calls if c['action'] == 'toggleManual']
    card = lambda: pg.locator('.partyCard h2').inner_text() if pg.locator('.partyCard').count() else ''
    close = lambda: (pg.click('.partyCard .pClose'), pg.wait_for_timeout(400))

    # Program lists keep long-press on the grid: no circles there.
    pg.click('td.cell[data-week="6"][data-slot="Sat"]'); pg.wait_for_timeout(300)
    assert pg.locator('#pList .mk').count() == 0
    print('program list: no circles  OK')

    pg.evaluate('showDone = true')
    pg.select_option('#cChallenge', 'CW-PZ'); pg.wait_for_timeout(800)
    tile = '#pSummary td.cell[data-len="45"][data-type="PZ"]'
    assert pg.inner_text(tile).startswith('1/2'), pg.inner_text(tile)
    pg.click(tile); pg.wait_for_timeout(300)
    assert pg.locator('#pList .title[data-id="%s"] .mk' % G).count() == 0, 'green check is not a button'
    assert pg.locator('#pList .title[data-id="%s"] .done' % G).count() == 1
    mk = '#pList .title[data-id="%s"] .mk' % A
    assert pg.get_attribute(mk, 'aria-pressed') == 'false'
    print('library list: circle on the open class, plain green ✓ on the ridden one  OK')

    pg.click(mk); pg.wait_for_timeout(700)
    assert [c['classId'] for c in toggles()] == [A]
    assert pg.inner_text(tile).startswith('2/2') and 'complete' in pg.get_attribute(tile, 'class')
    assert 'pop' in pg.get_attribute(tile, 'class'), 'the tile pops'
    assert pg.get_attribute(mk, 'aria-pressed') == 'true' and pg.inner_text(mk) == '✓'
    assert 'marked done by you' in pg.inner_text('#pList')
    assert card() == 'All 45 min classes done!', card()
    pg.screenshot(path=os.path.join(SHOTS, 'manual_library.png'))
    close()
    print('tap the circle: gray ✓, tile 2/2 pops, "All 45 min classes done!" card  OK')

    pg.click(mk); pg.wait_for_timeout(500)
    assert pg.inner_text(tile).startswith('1/2') and pg.get_attribute(mk, 'aria-pressed') == 'false'
    assert card() == '', 'no party for a removed mark'
    print('tap the gray ✓: mark removed, tile back to 1/2  OK')

    # Long-press (right-click on a computer) the title; then finishing the last open class finishes the challenge.
    pg.click('#pList .title[data-id="%s"]' % A, button='right'); pg.wait_for_timeout(600); close()
    pg.click('#pSummary th.pick:has-text("60")'); pg.wait_for_timeout(300)
    pg.click('#pList .title[data-id="%s"]' % B, button='right'); pg.wait_for_timeout(900)
    assert card() == 'Challenge complete!', card()
    assert 'CW-PZ' in pg.evaluate('JSON.parse(localStorage.getItem("rpzTrophies"))')
    close()
    print('long-press the title marks it; the last one gives "Challenge complete!" and a 🏆  OK')

    # The server says no: the check goes back.
    api.state['refuse'] = True
    pg.click('#pList .title[data-id="%s"] .mk' % B); pg.wait_for_timeout(500)   # remove (server answers manual: False)
    pg.click('#pList .title[data-id="%s"] .mk' % B); pg.wait_for_timeout(700)   # add: refused
    assert pg.get_attribute('#pList .title[data-id="%s"] .mk' % B, 'aria-pressed') == 'false'
    assert pg.inner_text('#pSummary td.cell[data-len="60"][data-type="PZE"]').startswith('0/1')
    close() if pg.locator('.partyCard').count() else None
    print('server refuses: the check goes back  OK')

    assert not [e for e in errs if 'google is not defined' not in e], errs
    b.close()
srv.shutdown()
