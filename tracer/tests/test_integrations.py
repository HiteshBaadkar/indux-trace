"""Connections out (December 17, 2026, integrations.py): the private data feed, a client's own Slack, and websites.
The feed: a signed-in person makes a link (/feed/<token>.csv or .json), a new link stops the old one, off stops both; the
token is the only key; CSV cells can't run as formulas; the log never shows a token. Slack: only a hooks.slack.com
webhook address is taken; nothing is posted in a test run (the offline guard blocks the network).
serve.py runs as a subprocess on 127.0.0.1."""
import csv, io, json, os, re, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402
from test_login import Browser, start_server, stop_server, PW_LINE, ADMIN  # noqa: E402
import websites  # noqa: E402

HOOK = 'https://hooks.slack.com/services/T0000000/B0000000/abcdefghijklmnopqrstuvwx'


class Connections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('integrations')
        box.client('testco'); box.client('otherco')
        for slug in ('testco', 'otherco'):
            box.run('client_run.py', slug); box.run('dashboard.py', slug)
        cls.pw = {}
        for client, email in [('testco', 'ana@testco.example'), ('otherco', 'bo@otherco.example')]:
            cls.pw[email] = PW_LINE.search(box.run('users.py', 'add', client, email).stdout).group(1)
        cls.proc, cls.port = start_server(box, {'TRACER_ADMIN_KEY': ADMIN})
        cls.addClassCleanup(stop_server, cls.proc)

    def signed_in(self, email):
        b = Browser(self.port)
        self.assertEqual(b.login(email, self.pw[email])[0], 303)
        return b

    def act(self, b, slug, **body):
        st, _, raw = b.post_json(f'/{slug}/api/integrations', body)
        return st, json.loads(raw)

    def test_feed_link_lifecycle(self):
        ana = self.signed_in('ana@testco.example')
        st, j = self.act(ana, 'testco', action='feed_on')
        self.assertEqual(st, 200)
        url = j['feed']['csv']
        path = '/feed/' + url.rsplit('/feed/', 1)[1]
        anon = Browser(self.port)
        st, h, body = anon.req('GET', path)
        self.assertEqual(st, 200, 'no cookie needed: Google Sheets and Zapier read it')
        rows = list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
        self.assertEqual(rows[0][:3], ['EIN', 'Company', 'Website'])
        self.assertGreater(len(rows), 1)
        for r in rows[1:]:
            for v in r: self.assertFalse(v[:1] in ('=', '+', '-', '@'), v)
        st, _, jb = anon.req('GET', path.replace('.csv', '.json'))
        self.assertEqual(st, 200)
        self.assertEqual(len(json.loads(jb)['accounts']), len(rows) - 1)
        st, j2 = self.act(ana, 'testco', action='feed_new')
        self.assertNotEqual(j2['feed']['csv'], url)
        self.assertEqual(anon.req('GET', path)[0], 404, 'a new link stops the old one')
        st, j3 = self.act(ana, 'testco', action='feed_off')
        self.assertFalse(j3['feed']['on'])
        self.assertEqual(anon.req('GET', '/feed/' + j2['feed']['csv'].rsplit('/feed/', 1)[1])[0], 404, 'off stops it')
        f = self.proc.err_file; f.flush(); f.seek(0); log = f.read()
        self.assertIn('/feed/***', log, 'feed requests are logged')
        self.assertNotIn(path.split('/')[-1].split('.')[0], log, 'never with their token')

    def test_feed_is_per_client_and_needs_sign_in(self):
        bo = self.signed_in('bo@otherco.example')
        self.assertEqual(bo.req('GET', '/testco/api/integrations')[0], 404, "another client's settings: nothing")
        self.assertEqual(Browser(self.port).req('GET', '/testco/api/integrations')[0], 401)
        self.assertEqual(Browser(self.port).req('GET', '/feed/' + 'x' * 43 + '.csv')[0], 404)

    def test_slack_takes_only_a_slack_webhook(self):
        ana = self.signed_in('ana@testco.example')
        for bad in ('https://evil.example/hook', 'http://hooks.slack.com/services/a/b/c', HOOK + '/../x', ''):
            with self.subTest(url=bad):
                st, j = self.act(ana, 'testco', action='slack_save', url=bad)
                self.assertEqual(st, 422, j)
        st, j = self.act(ana, 'testco', action='slack_save', url=HOOK)
        self.assertEqual((st, j['slack']['on']), (200, True))
        self.assertNotIn(HOOK, json.dumps(j), 'the full address is never sent back to the page')
        st, j = self.act(ana, 'testco', action='slack_test')
        self.assertEqual(st, 502, 'offline here: Slack is not reached, and the page says so')
        st, j = self.act(ana, 'testco', action='slack_off')
        self.assertFalse(j['slack']['on'])
        stored = json.loads((self.box.users.parent / 'integrations.json').read_text())
        self.assertEqual(oct(os.stat(self.box.users.parent / 'integrations.json').st_mode & 0o777), '0o600')
        self.assertNotIn('slack_webhook', stored.get('testco', {}))


class Websites(unittest.TestCase):
    def test_domain_and_fit(self):
        self.assertEqual(websites.domain('https://www.apple.com/'), 'apple.com')
        self.assertEqual(websites.domain('https://ir.blackhillscorp.com'), 'blackhillscorp.com')
        for d, name, ticker in [('ea.com', 'ELECTRONIC ARTS INC.', ''), ('manh.com', 'MANHATTAN ASSOCIATES, INC.', ''),
                                ('cnty.com', 'CENTURY CASINOS INC.', 'CNTY'), ('ford.com', 'FORD MOTOR COMPANY', '')]:
            self.assertTrue(websites.fits(d, name, ticker), d)
        for d, name in [('bofiholding.com', 'AXOS FINANCIAL, INC.'), ('outbrain.com', 'TEADS HOLDING CO'), ('sumisho.aero', 'AIR LEASE CORPORATION')]:
            self.assertFalse(websites.fits(d, name), d)
