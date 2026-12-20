# Settings › Admin › Move export (Dec 20): reads every table the worker lists, one request each, and builds the same
# file as rpz-worker's scripts/merge-export.mjs (meta first, then the tables in the worker's order); Download saves it.
import json
from harness import *

TABLES = ['challenges', 'riders', 'strava_links']
ROWS = {'challenges': [{'id': 'CW-PZ', 'name': 'Charlotte\u2019s PZ Cleaners'}], 'riders': [{'rider_id': 'google:1', 'peloton_username': 'Els \u00c0ngels'}, {'rider_id': 'google:2', 'peloton_username': 'b'}], 'strava_links': []}

def admin_export(b, state):
    state.setdefault('exp', []).append(b.get('table'))
    if 'table' not in b: return {'tables': TABLES, 'at': '2026-12-20T20:05:00.000Z'}
    return {'table': b['table'], 'rows': ROWS[b['table']]}

api = FakeApi().on('adminList', lambda b, s: {'counts': {}, 'riders': 2, 'list': 'strava', 'q': '', 'sort': 'date', 'rows': []}).on('groupRide', group_ride).on('adminExport', admin_export)
state = api.state
srv = serve()

with sync_playwright() as p:
    b, pg, errs = app_page(p, api)
    pg.evaluate("showTab('Settings'); me.admin = true; updateSetSummaries(); document.getElementById('setAdmin').open = true"); pg.wait_for_timeout(300)
    pg.click('#admExportBtn'); pg.wait_for_selector('#admExport button')
    assert state['exp'] == [None] + TABLES, state['exp']
    txt = pg.text_content('#admExport'); print('ready:', txt)
    assert 'riders 2' in txt and 'strava_links 0' in txt
    with pg.expect_download() as dl:
        pg.locator('#admExport button', has_text='Download').click()
    d = dl.value
    assert d.suggested_filename == 'beta-export.json'
    data = json.loads(open(d.path(), encoding='utf-8').read())
    assert list(data) == ['meta'] + TABLES, list(data)
    assert data['meta'] == {'from': 'remote', 'at': '2026-12-20T20:05:00.000Z', 'version': 1}
    assert data['riders'][0]['peloton_username'] == 'Els \u00c0ngels' and data['challenges'][0]['name'] == 'Charlotte\u2019s PZ Cleaners'   # UTF-8 intact
    # A refusal shows the worker's words and the button works again (the fake's refusal: no handler).
    del api.handlers['adminExport']
    pg.click('#admExportBtn'); pg.wait_for_timeout(400)
    assert 'Unknown request.' in pg.text_content('#admExport') and pg.is_enabled('#admExportBtn')
    assert not [e for e in errs if 'google is not defined' not in e], errs
    print('admin export: one request per table, same file shape as the script, accents intact, refusal shown  OK')
