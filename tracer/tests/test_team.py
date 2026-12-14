"""Indux team logins (users.py add console <email>): the same sign-in page as clients, landing in the console; a team login
never opens a client dashboard and a client login never opens the console; sign-out and disable end console access; the
admin key form stays at /console/key. Also the front door (tracer/private/public.json): its names pass the same-site checks.
serve.py runs as a subprocess on 127.0.0.1. Nothing leaves this machine."""
import json, os, re, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (test settings before common is imported)
from test_login import Browser, start_server, stop_server, PW_LINE, ADMIN  # noqa: E402

FRONT = 'front.example'
SECRET = 'front-door-secret-0123456789abcdef'


class Team(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('team')
        box.client('testco')
        box.run('client_run.py', 'testco')
        box.run('dashboard.py', 'testco')
        cls.pw = {}
        for client, email in [('console', 'ops@indux.example'), ('console', 'off@indux.example'), ('testco', 'ana@testco.example')]:
            p = box.run('users.py', 'add', client, email)
            cls.pw[email] = PW_LINE.search(p.stdout).group(1)
        (box.users.parent / 'public.json').write_text(json.dumps({'hosts': [FRONT], 'proxy_secret': SECRET}))
        cls.proc, cls.port = start_server(box, {'TRACER_ADMIN_KEY': ADMIN})
        cls.addClassCleanup(stop_server, cls.proc)

    def signed_in(self, email, nxt=''):
        b = Browser(self.port)
        st, h, _ = b.login(email, self.pw[email], nxt=nxt)
        self.assertEqual(st, 303, email)
        return b, h['Location']

    def test_team_login_lands_in_the_console(self):
        b, where = self.signed_in('ops@indux.example', nxt='/console/')
        self.assertEqual(where, '/console/')
        st, _, body = b.req('GET', '/console/')
        self.assertEqual(st, 200)
        self.assertIn(b'csrf-token', body)
        _, where2 = self.signed_in('ops@indux.example', nxt='/testco/')
        self.assertEqual(where2, '/console/', 'a team login never lands on a client dashboard')
        st, _, _ = b.req('GET', '/testco/')
        self.assertIn(st, (303, 404), 'a team login does not open a client dashboard')
        st, _, body = b.req('GET', '/console/api/overview')
        self.assertEqual(st, 200)
        self.assertIn('testco', json.loads(body)['clients'][0]['slug'])

    def test_console_post_needs_its_token(self):
        b, _ = self.signed_in('ops@indux.example', nxt='/console/')
        st, _, _ = b.post_json('/console/api/jobs', {'kind': 'week_dry', 'no_fetch': True})
        self.assertEqual(st, 403, 'no CSRF token')
        st, _, body = b.req('GET', '/console/')
        tok = re.search(rb'name="csrf-token" content="([0-9a-f]{64})"', body).group(1).decode()
        st, _, _ = b.post_json('/console/api/jobs', {'kind': 'nope'}, headers={'X-CSRF-Token': tok})
        self.assertNotEqual(st, 403, 'the token from the page is accepted')

    def test_client_login_never_opens_the_console(self):
        b, where = self.signed_in('ana@testco.example', nxt='/console/')
        self.assertEqual(where, '/testco/')
        st, h, _ = b.req('GET', '/console/')
        self.assertEqual((st, h.get('Location')), (303, '/login?next=%2Fconsole%2F'))
        st, _, _ = b.req('GET', '/console/api/overview')
        self.assertEqual(st, 401)

    def test_signed_out_and_disabled(self):
        anon = Browser(self.port)
        st, h, _ = anon.req('GET', '/console/')
        self.assertEqual((st, h.get('Location')), (303, '/login?next=%2Fconsole%2F'), 'no session: the shared sign-in page')
        st, _, body = anon.req('GET', '/console/key')
        self.assertEqual(st, 200)
        self.assertIn(b'admin key', body)
        b, _ = self.signed_in('ops@indux.example', nxt='/console/')
        st, rh, _ = b.logout(json_reply=True)
        self.assertEqual(st, 200)
        self.assertTrue(any('pk_console=;' in c for c in rh.get_all('Set-Cookie')), 'sign-out clears a console key session too')
        st, _, _ = b.req('GET', '/console/api/overview')
        self.assertEqual(st, 401)
        c, _ = self.signed_in('off@indux.example', nxt='/console/')
        self.assertEqual(c.req('GET', '/console/api/overview')[0], 200)
        self.box.run('users.py', 'disable', 'off@indux.example')
        self.assertEqual(c.req('GET', '/console/api/overview')[0], 401, 'a disabled team login loses the console at once')

    def test_front_door_names_pass_the_same_site_check(self):
        b = Browser(self.port)
        st, _, _ = b.login('ana@testco.example', self.pw['ana@testco.example'], headers={'Origin': f'https://{FRONT}'})
        self.assertEqual(st, 303, 'a sign-in from the front door is accepted')
        b2 = Browser(self.port)
        st, _, _ = b2.login('ana@testco.example', self.pw['ana@testco.example'], headers={'Origin': 'https://elsewhere.example'})
        self.assertNotEqual(st, 303, 'any other site is refused')


if __name__ == '__main__':
    unittest.main()
