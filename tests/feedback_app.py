# Settings › Feedback and Admin › Feedback (scroll, delete).
from harness import *

def send_feedback(b, state):
    state['fb'] = b; return {'sent': True, 'posted': True}

def admin_feedback(b, state):
    return {'feedback': [{'id': i, 'username': 'rider%d' % i, 'message': (state.get('fb', {}).get('message', '') if i == 1 else 'note %d ' % i + 'blah ' * 20), 'context': 'ctx', 'created_at': '2026-12-05T19:00:00.000Z'} for i in range(1, 13) if i not in state.setdefault('gone', set())]}

def admin_feedback_delete(b, state):
    state.setdefault('gone', set()).add(b['id'])
    return {'feedback': [{'id': i, 'username': 'rider%d' % i, 'message': 'note %d' % i, 'context': '', 'created_at': '2026-12-05T19:00:00.000Z'} for i in range(1, 13) if i not in state['gone']]}

api = FakeApi().on('groupRide', group_ride).on('feedback', send_feedback).on('adminFeedback', admin_feedback).on('adminFeedbackDelete', admin_feedback_delete)
state = api.state
dlg = {'answer': True, 'msgs': []}   # confirm() answers: OK while answer is True, Cancel otherwise
srv = serve()

with sync_playwright() as p:
    b, pg, errs = app_page(p, api, dialog=lambda d: (dlg['msgs'].append(d.message), d.accept() if dlg['answer'] else d.dismiss()))
    pg.evaluate("showTab('Settings'); document.getElementById('setFeedback').open = true")
    pg.fill('#fbText', 'Tiles are great; the sync popup confused me on iPhone.')
    pg.click('#fbSend'); pg.wait_for_timeout(500)
    fb = state['fb']; print('sent:', fb['message'], '|', fb['context'])
    assert fb['message'].startswith('Tiles are great') and 'never synced' in fb['context'] or 'synced' in fb['context']
    assert pg.input_value('#fbText') == '' and 'Sent' in pg.text_content('#fbMsg')
    pg.locator('#setFeedback').screenshot(path=SHOTS + '/feedback.png')
    pg.evaluate("me.admin = true; updateSetSummaries(); document.getElementById('setAdmin').open = true"); pg.wait_for_timeout(300)
    pg.evaluate("loadFeedback()"); pg.wait_for_timeout(500)
    assert 'Tiles are great' in pg.text_content('#admFeedback')
    box = pg.locator('#admFeedback')
    sh, ch = box.evaluate('e => [e.scrollHeight, e.clientHeight]'); assert sh > ch and ch <= 360, (sh, ch)
    dlg['answer'] = False; pg.locator('#admFeedback button').nth(1).click(); pg.wait_for_timeout(300)
    assert 'gone' not in state or 2 not in state['gone']
    dlg['answer'] = True; pg.locator('#admFeedback button').nth(1).click(); pg.wait_for_timeout(500)
    print('confirm:', dlg['msgs'][-1])
    assert 2 in state['gone'] and 'rider2' not in pg.text_content('#admFeedback') and '11 notes' in pg.text_content('#admFeedback')
    pg.locator('#setAdmin').screenshot(path=SHOTS + '/feedback-admin.png')
    print('feedback: sent with context; admin list scrolls in its box (%d of %d px); Delete asks first, Cancel keeps it, OK deletes  OK' % (ch, sh))
