"""Demo links (demo.py, serve.py /d/<token>/; 18 Dec 2026): a prospect opens its sample with no sign-in from one unique link;
the link shows only that client's cleared dashboard, read only; a wrong, ended or revoked link shows nothing; buttons are
logged; the log never holds a token. serve.py runs as a subprocess on 127.0.0.1."""
import json, os, re, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402
from test_login import Browser, start_server, stop_server, PW_LINE, ADMIN  # noqa: E402


class DemoLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('demo')
        box.client('testco'); box.client('otherco')
        for slug in ('testco', 'otherco'):
            box.run('client_run.py', slug); box.run('dashboard.py', slug)
        box.run('users.py', 'add', 'testco', 'ana@testco.example')          # sign-in is on: the demo link still needs none
        cls.tok = cls.link('testco', 'Acme Buyer')
        cls.proc, cls.port = start_server(box, {'TRACER_ADMIN_KEY': ADMIN})
        cls.addClassCleanup(stop_server, cls.proc)

    @classmethod
    def link(cls, slug, to, *extra):
        out = cls.box.run('demo.py', 'add', slug, to, *extra).stdout
        return re.search(r'/d/([A-Za-z0-9_-]{20,64})/', out).group(1)

    def test_the_link_opens_the_sample_without_signing_in(self):
        b = Browser(self.port)
        st, h, _ = b.req('GET', f'/d/{self.tok}')
        self.assertEqual((st, h.get('Location')), (301, f'/d/{self.tok}/'))
        st, h, body = b.req('GET', f'/d/{self.tok}/')
        self.assertEqual(st, 200)
        self.assertIn(b'"demo": true', body)
        self.assertIn(b'id="cta"', body)
        self.assertEqual(h.get('Cache-Control'), 'no-store')
        self.assertIn('noindex', h.get('X-Robots-Tag', ''))
        self.assertIn("script-src 'sha256-", h.get('Content-Security-Policy', ''))
        st, _, body = b.req('GET', f'/d/{self.tok}/api/demo')
        self.assertEqual((st, json.loads(body)['to']), (200, 'Acme Buyer'))
        for path in ('api/status', 'api/me', 'api/messages', 'api/integrations', 'index.html', '../otherco/', 'api/../../otherco/'):
            self.assertEqual(b.req('GET', f'/d/{self.tok}/{path}')[0], 404, path)
        self.assertEqual(b.req('GET', '/testco/')[0], 303, 'the link opens nothing else: the dashboard itself still asks for a sign-in')

    def test_buttons_are_logged_and_checked(self):
        b = Browser(self.port)
        st, _, _ = b.post_json(f'/d/{self.tok}/api/cta', {'which': 'pilot'})
        self.assertEqual(st, 200)
        self.assertEqual(b.post_json(f'/d/{self.tok}/api/cta', {'which': 'nope'})[0], 422)
        self.assertEqual(b.post_json(f'/d/{self.tok}/api/cta', {'which': 'pilot'}, origin=False, headers={'Origin': 'https://elsewhere.example'})[0], 403)
        self.assertEqual(b.post_json(f'/d/{self.tok}/api/status', {'ein': '900000001', 'status': 'Won'})[0], 404, 'read only')
        b.req('GET', f'/d/{self.tok}/')
        out = self.box.run('demo.py', 'list').stdout
        self.assertRegex(out, r'Acme Buyer\s+until \d{4}-\d{2}-\d{2}\s+opened [1-9]')
        f = self.proc.err_file; f.flush(); f.seek(0); log = f.read()
        self.assertIn('/d/***', log)
        self.assertNotIn(self.tok, log, 'the log never holds a token')

    def test_wrong_ended_and_revoked_links(self):
        b = Browser(self.port)
        self.assertEqual(b.req('GET', '/d/' + 'x' * 22 + '/')[0], 404)
        self.assertEqual(b.req('GET', '/d/')[0], 404)
        old = self.link('testco', 'Yesterday Co', '--days', '-1')
        self.assertEqual(b.req('GET', f'/d/{old}/')[0], 404, 'an ended link')
        gone = self.link('otherco', 'Gone Co')
        self.assertEqual(b.req('GET', f'/d/{gone}/')[0], 200)
        self.box.run('demo.py', 'revoke', gone[:8])
        self.assertEqual(b.req('GET', f'/d/{gone}/')[0], 404, 'a revoked link')
        self.assertEqual(b.req('GET', f'/d/{gone}/api/demo')[0], 404)

    def test_who_it_is_for_is_checked(self):
        r = self.box.run('demo.py', 'add', 'testco', '<b>x</b>', expect=None)
        self.assertNotEqual(r.returncode, 0)
        r = self.box.run('demo.py', 'add', 'nosuchclient', 'Someone', expect=None)
        self.assertNotEqual(r.returncode, 0)


class DemoLead(unittest.TestCase):
    """the account a demo link's email names comes first (creative review, December 18)"""
    def test_lead_is_stored_checked_and_served(self):
        box = support.Sandbox('demolead')
        box.client('testco'); box.run('client_run.py', 'testco'); box.run('dashboard.py', 'testco')
        out = box.run('demo.py', 'add', 'testco', 'Lead Co', '--lead', '900000001').stdout
        tok = re.search(r'/d/([A-Za-z0-9_-]{20,64})/', out).group(1)
        self.assertNotEqual(box.run('demo.py', 'add', 'testco', 'Bad Lead', '--lead', 'abc', expect=None).returncode, 0)
        self.assertEqual(box.run('demo.py', 'lead', tok[:8], '900000002').returncode, 0)
        proc, port = start_server(box, {'TRACER_ADMIN_KEY': ADMIN})
        self.addCleanup(stop_server, proc)
        st, _, body = Browser(port).req('GET', f'/d/{tok}/api/demo')
        self.assertEqual((st, json.loads(body)['lead']), (200, '900000002'))
        page = (box.out('testco') / 'dashboard' / 'demo.html').read_text(encoding='utf-8')
        self.assertIn('In our email', page)
        self.assertIn('Every fact links to its public filing', page)
        self.assertNotIn('two reviewers', page.split('id="cta"')[1].split('</aside>')[0])
