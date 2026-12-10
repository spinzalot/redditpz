# Synced from Peloton (blue check): Rides Sync's &pid= goes with the sync, Settings shows the status, verified riders are checked by
# Peloton id (a rename still syncs), and blue checks show beside verified names.
import copy, json
from harness import *

PID, OTHER = 'a' * 32, 'b' * 32
csv = '"Workout Timestamp","Instructor Name","Length (minutes)","Fitness Discipline","Title","Class Timestamp"\n' + \
      '"2026-11-09 18:00 (+00:00)","Matt Wilpers","45","Cycling","45 min Power Zone Endurance Ride","2025-06-15 12:00 (+00:00)"'

def me_v(state):
    m = copy.deepcopy(D['off']['me']); r = m['rider']
    r.update(verified=bool(state.get('pid')), verifiedOn='2026-12-09T15:00:00.000Z' if state.get('pid') else '',
             pelotonUserId=state.get('pid', ''), pelotonUsername=state.get('name', 'spinzalot'))
    m['friends'] = [{'username': 'buddy1', 'sharing': True, 'verified': True}, {'username': 'plain', 'sharing': True, 'verified': False}]
    return m

def sync(b, state):
    notice, status = '', 'verified'
    if b.get('pelotonUserId'):
        if not state.get('pid'):
            state['pid'] = b['pelotonUserId']; status = 'new'; notice = 'Synced from Peloton account ' + b['pelotonUsername'] + ': your name now shows a blue check.'
        elif b['pelotonUsername'] != state['name']:
            status = 'renamed'; notice = 'Renamed: your Peloton username is now ' + b['pelotonUsername'] + '.'
        state['name'] = b['pelotonUsername']
    return {'report': 'ok', 'newly': [], 'me': me_v(state), 'verify': {'status': status, 'notice': notice}}

buddies = copy.deepcopy(D['on']['buddies'])
buddies['riders'] = [{'username': 'buddy1', 'discord': '', 'friend': True, 'verified': True}]
ride = group_ride(None, None); ride['rsvps'] = [{'name': 'buddy1', 'status': 'in', 'verified': True}, {'name': 'plain', 'status': 'maybe', 'verified': False}]

api = (FakeApi().on('boot', lambda b, s: dict(D['off'], me=me_v(s), buddies=buddies)).on('me', lambda b, s: me_v(s)).on('sync', sync)
       .on('buddies', lambda b, s: buddies).on('groupRide', lambda b, s: ride)
       .on('friendSearch', lambda b, s: {'results': ['buddy9', 'plain2'], 'verified': ['buddy9']}))
state = api.state; state['name'] = 'spinzalot'
srv = serve()

def handoff(pg, extra):
    n0 = len(state['calls'])
    pg.goto('about:blank'); pg.goto(URL + '#pz=' + pack(csv) + '&f=1&from=0' + extra)
    pg.wait_for_function('typeof me !== "undefined" && me && me.rider', timeout=15000); pg.wait_for_timeout(1500)
    return [c for c in state['calls'][n0:] if c['action'] == 'sync']

with sync_playwright() as p:
    b, pg, errs = app_page(p, api)

    # A. Not verified: Settings says how to verify
    pg.evaluate("showTab('Settings'); document.getElementById('setAccount').open = true")
    assert 'No blue check yet' in pg.text_content('#setVerified') and 'Sync with Rides Sync' in pg.text_content('#setVerified')
    assert pg.locator('#setVerified .hq').count() == 1
    pg.locator('#setAccount').screenshot(path=SHOTS + '/v1-unverified.png')
    print('A not synced from Peloton yet: Settings › Account says "Sync with Rides Sync to show this"  OK')

    # B. An older bookmark (no &pid): syncs by name as before, and says to update it to verify
    s = handoff(pg, '&u=spinzalot&v=6')
    assert s and 'pelotonUserId' not in s[0] and 'pelotonUsername' not in s[0], s
    assert "can't show your blue check" in pg.text_content('.toast'), pg.text_content('.toast')
    print('B older bookmark: synced without a Peloton id, update message  OK')

    # C. Rides Sync v7: the Peloton id and name go with the sync (Peloton's casing); verified, with a toast
    s = handoff(pg, '&u=SpinZalot&pid=' + PID + '&v=7')
    assert s and s[0]['pelotonUserId'] == PID and s[0]['pelotonUsername'] == 'SpinZalot', s
    pg.wait_for_function("document.querySelector('.toast') && /Synced from Peloton account/.test(document.querySelector('.toast').textContent)", timeout=5000)
    assert pg.evaluate('me.rider.verified') is True and pg.text_content('#whoState') == 'SpinZalot'
    pg.evaluate("showTab('Settings'); document.getElementById('setAccount').open = true")
    assert 'Synced from Peloton account SpinZalot since Dec 9, 2026' in pg.text_content('#setVerified'), pg.text_content('#setVerified')
    assert pg.locator('#setVerified .vchk').count() == 1 and pg.text_content('#sumAccount').startswith('SpinZalot ✓')
    pg.locator('#setAccount').screenshot(path=SHOTS + '/v2-verified.png')
    print('C v7 hand-off: pid + name sent, toast and Settings "Synced from Peloton account"  OK')

    # D. Verified, same Peloton id, new Peloton name: not refused, renamed
    s = handoff(pg, '&u=NewName&pid=' + PID + '&v=7')
    assert s and s[0]['pelotonUsername'] == 'NewName', s
    assert pg.evaluate('me.rider.pelotonUsername') == 'NewName' and 'Renamed' in pg.text_content('.toast')
    print('D rename: the same Peloton id with a new name syncs and renames  OK')

    # E. Verified, another Peloton id (even with my name): refused on the page, nothing sent
    s = handoff(pg, '&u=NewName&pid=' + OTHER + '&v=7')
    assert not s, s
    assert 'Those rides are from Peloton account NewName' in pg.text_content('#msg'), pg.text_content('#msg')
    # Unverified rider: still checked by name
    state.pop('pid'); state['name'] = 'spinzalot'
    s = handoff(pg, '&u=someoneelse&pid=' + OTHER + '&v=7')
    assert not s and 'Those rides are from Peloton account someoneelse' in pg.text_content('#msg')
    print('E another Peloton account: refused by id when verified, by name when not  OK')

    # F. Blue checks: friends, friend search, buddies (chips and "Also needs it"), group-ride card
    pg.evaluate("showTab('Settings'); document.getElementById('setBuddies').open = true; renderFriends()")
    assert pg.locator('#fList .vchk').count() == 1 and 'buddy1' in pg.locator('#fList button', has=pg.locator('.vchk')).text_content()
    pg.fill('#fQ', 'bud'); pg.wait_for_timeout(800)
    assert pg.locator('#fResults .vchk').count() == 1 and 'buddy9' in pg.locator('#fResults .item', has=pg.locator('.vchk')).text_content()
    pg.locator('#setBuddies').screenshot(path=SHOTS + '/v3-friends.png')
    pg.evaluate("showTab('Buddies')"); pg.wait_for_timeout(1200)
    assert pg.locator('#bBuddies .vchk').count() == 1, pg.inner_html('#bBuddies')
    assert pg.locator('#bList .vchk').count() >= 1, 'no check in Also needs it'
    pg.locator('#pBuddies').screenshot(path=SHOTS + '/v4-buddies.png')
    pg.evaluate("showTab('Progress'); RIDE = %s; rideOpen = true; rideWhoOpen = true; renderRide()" % json.dumps(ride))
    assert pg.locator('#pRide .rWho .vchk').count() == 1, pg.inner_html('#pRide .rWho')
    assert pg.get_attribute('#pRide .rWho .vchk', 'title') == 'Synced from this Peloton account'
    pg.locator('#pRide').screenshot(path=SHOTS + '/v5-ride.png')
    print('F blue checks: friends, friend search, buddies chips + class names, group-ride RSVPs  OK')

    errs = [e for e in errs if 'google is not defined' not in e and 'Access is denied for this document' not in e]   # about:blank's init script
    assert not errs, errs
    b.close()
srv.shutdown()
