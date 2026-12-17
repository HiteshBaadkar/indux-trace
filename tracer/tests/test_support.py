"""Support messages (December 17, 2026): a client writes from its dashboard's Help tab (or Report a problem on an account),
the Indux team answers in the console's Support page, and the client sees the answer signed "Indux Studio", never a person.
A client only ever reads and writes its own thread; every POST passes the same-site checks; the console's need its CSRF
token. Also the plan fields in a client config, and the Help tab in the built dashboard.
serve.py runs as a subprocess on 127.0.0.1. Nothing leaves this machine."""
import json, os, re, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (test settings before common is imported)
import common  # noqa: E402
from test_login import Browser, start_server, stop_server, PW_LINE, ADMIN  # noqa: E402


class Messages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('support')
        for slug in ('testco', 'otherco'):
            box.client(slug) if slug == 'testco' else box.client(slug, name='Other Co')
            box.run('client_run.py', slug)
            box.run('dashboard.py', slug)
        cls.pw = {}
        for client, email in [('console', 'ops@indux.example'), ('testco', 'ana@testco.example'), ('otherco', 'bo@otherco.example')]:
            p = box.run('users.py', 'add', client, email, '--name', email.split('@')[0].title())
            cls.pw[email] = PW_LINE.search(p.stdout).group(1)
        cls.proc, cls.port = start_server(box, {'TRACER_ADMIN_KEY': ADMIN})
        cls.addClassCleanup(stop_server, cls.proc)
        cls.ein = json.loads((box.out('testco') / 'accounts.json').read_text())['accounts'][0]['ein']

    def signed_in(self, email, nxt=''):
        b = Browser(self.port)
        st, _, _ = b.login(email, self.pw[email], nxt=nxt)
        self.assertEqual(st, 303)
        return b

    def console_token(self, b):
        _, _, body = b.req('GET', '/console/')
        return re.search(rb'name="csrf-token" content="([0-9a-f]{64})"', body).group(1).decode()

    def test_client_writes_team_answers_as_the_studio(self):
        ana = self.signed_in('ana@testco.example')
        st, _, body = ana.post_json('/testco/api/messages', {'kind': 'account', 'ein': self.ein, 'body': 'The date looks off <b>here</b>.'})
        self.assertEqual(st, 200, body)
        m = json.loads(body)['message']
        self.assertEqual((m['kind'], m['ein'], m['from_team'], m['by']), ('account', self.ein, False, 'Ana'))
        self.assertTrue(m['account'], 'the account name is kept with the message')
        ops = self.signed_in('ops@indux.example', nxt='/console/')
        tok = self.console_token(ops)
        st, _, body = ops.req('GET', '/console/api/support')
        d = json.loads(body)
        self.assertEqual(st, 200)
        row = next(t for t in d['threads'] if t['client'] == 'testco')
        self.assertGreaterEqual(row['unread'], 1)
        st, _, _ = ops.post_json('/console/api/support', {'client': 'testco', 'body': 'Thanks, we are rechecking it.'})
        self.assertEqual(st, 403, 'a console POST needs its CSRF token')
        st, _, body = ops.post_json('/console/api/support', {'client': 'testco', 'body': 'Thanks — rechecking.'}, headers={'X-CSRF-Token': tok})
        self.assertEqual(st, 422, 'no em or en dashes in a reply a client reads')
        st, _, body = ops.post_json('/console/api/support', {'client': 'testco', 'body': 'Thanks, we are rechecking it.'}, headers={'X-CSRF-Token': tok})
        self.assertEqual(st, 200, body)
        d = json.loads(ops.req('GET', '/console/api/support')[2])
        self.assertEqual(next(t for t in d['threads'] if t['client'] == 'testco')['unread'], 0, 'a reply marks the thread seen')
        st, _, body = ana.req('GET', '/testco/api/messages')
        d = json.loads(body)
        team = [x for x in d['messages'] if x['from_team']]
        self.assertEqual(team[-1]['by'], 'Indux Studio', 'the client never sees a team member by name')
        self.assertEqual(d['unread'], 1)
        st, _, _ = ana.post_json('/testco/api/messages/read', {})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(ana.req('GET', '/testco/api/messages')[2])['unread'], 0)
        self.assertTrue(any(x['body'] == 'The date looks off <b>here</b>.' for x in d['messages']), 'stored as plain text; the page escapes it')

    def test_a_client_sees_only_its_own_thread(self):
        ana = self.signed_in('ana@testco.example')
        ana.post_json('/testco/api/messages', {'kind': 'question', 'body': 'Only for testco.'})
        bo = self.signed_in('bo@otherco.example')
        st, _, _ = bo.req('GET', '/testco/api/messages')
        self.assertEqual(st, 404, 'another client gets nothing, not even that the thread exists')
        st, _, _ = bo.post_json('/testco/api/messages', {'kind': 'question', 'body': 'hello'})
        self.assertIn(st, (403, 404))
        st, _, body = bo.req('GET', '/otherco/api/messages')
        self.assertNotIn('Only for testco', body.decode())
        anon = Browser(self.port)
        self.assertEqual(anon.req('GET', '/testco/api/messages')[0], 401)

    def test_bad_messages_are_refused(self):
        ana = self.signed_in('ana@testco.example')
        for payload, want in [({'kind': 'nope', 'body': 'x'}, 'Pick what'), ({'kind': 'question', 'body': '   '}, 'Write your message'),
                              ({'kind': 'question', 'body': 'x' * 2001}, 'under'), ({'kind': 'account', 'body': 'x'}, 'Pick the account'),
                              ({'kind': 'account', 'body': 'x', 'ein': '999999999'}, 'not on your list')]:
            with self.subTest(payload=str(payload)[:60]):
                st, _, body = ana.post_json('/testco/api/messages', payload)
                self.assertEqual(st, 422)
                self.assertIn(want, json.loads(body)['error'])
        st, _, _ = ana.post_json('/testco/api/messages', {'kind': 'question', 'body': 'x'}, origin=False,
                                 headers={'Origin': 'https://elsewhere.example'})
        self.assertEqual(st, 403, 'a message from another site is refused')

    def test_team_list_is_this_clients_logins(self):
        ana = self.signed_in('ana@testco.example')
        st, _, body = ana.req('GET', '/testco/api/team')
        self.assertEqual(st, 200)
        emails = [u['email'] for u in json.loads(body)['team']]
        self.assertEqual(emails, ['ana@testco.example'], 'only this client, never the Indux team or another client')


class PlanAndHelpTab(unittest.TestCase):
    def test_plan_fields_are_checked(self):
        for bad in ({'plan': 'gold'}, {'plan_started': '12/01/2026'}):
            with self.subTest(bad=bad):
                b2 = support.Sandbox('plan-bad')
                b2.client('testco', **bad)
                r = b2.run('client_run.py', 'testco', expect=None)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(list(bad)[0], r.stdout + r.stderr)

    def test_help_tab_in_the_dashboard(self):
        box = support.Sandbox('helptab')
        box.client('testco', plan='pilot', plan_started='2026-12-01')
        box.run('client_run.py', 'testco')
        box.run('dashboard.py', 'testco')
        page = (box.out('testco') / 'dashboard' / 'index.html').read_text(encoding='utf-8')
        for want in ('id="v-help"', 'data-v="help"', 'Common questions', 'Who checks the facts?', 'Report a problem', 'Pilot',
                     'December 1, 2026', 'mailto:'):
            self.assertIn(want, page)
        self.assertFalse(any(ch in page for ch in common.DASHES), 'no em or en dashes on the page')
        self.assertNotIn('Hitesh', page)
