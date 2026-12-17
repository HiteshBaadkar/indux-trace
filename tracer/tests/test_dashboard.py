"""dashboard.py on the fixture run: the inlined data can't close its <script>, only http(s) URLs become links, the digest
is drawn in the page from its own sentences (no frame), no dashes, no people. The page's own JavaScript filters are run with
Node when it is installed. The redesign's own checks (December 14, 2026) are in test_ui.py."""
import html, json, os, re, shutil, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import GAMMA, by_ein  # noqa: E402
import dashboard  # noqa: E402


def inline_data(page):
    """(C, D, raw JSON text) from the page's 'const C=..., D=...;' line"""
    i = page.index('const C=') + len('const C=')
    dec = json.JSONDecoder()
    C, j = dec.raw_decode(page, i)
    assert page[j:j + 4] == ', D=', page[j:j + 20]
    D, k = dec.raw_decode(page, j + 4)
    assert page[k] == ';'
    return C, D, page[i:k]


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('dash')
        box.client()
        box.run('client_run.py', 'testco')
        cls.proc = box.run('dashboard.py', 'testco')
        cls.dir = box.out() / 'dashboard'
        cls.page = (cls.dir / 'index.html').read_text(encoding='utf-8')
        cls.accounts = box.accounts()
        cls.C, cls.D, cls.raw = inline_data(cls.page)

    def test_one_script_element(self):
        low = self.page.lower()
        self.assertEqual(low.count('<script'), 1)
        self.assertEqual(low.count('</script'), 1)
        self.assertNotIn('</script><script', low)

    def test_data_inlined_without_markup(self):
        for ch in '<>&\u2028\u2029':
            self.assertNotIn(ch, self.raw, f'{ch!r} in the inlined JSON')
        self.assertIn('\\u003c/script\\u003e', self.raw)

    def test_data_round_trips(self):
        """escaping loses nothing: the page holds exactly accounts.json, hostile headline included"""
        self.assertEqual(self.D, self.accounts)
        g = by_ein(self.D['accounts'])[GAMMA]
        self.assertTrue(g['events'][0]['title'].startswith('</script><script>alert("x")</script> Gamma & Sons'))
        self.assertEqual(self.C['client'], 'Test Co & Partners')
        self.assertEqual(self.C['statuses'], ['New', 'Contacted', 'Meeting', 'Won', 'Not a fit'])

    def test_static_links_are_web_or_local(self):
        outside = self.page.replace(self.raw, '')
        for attr in re.findall(r'\b(?:href|src|action|formaction)\s*=\s*["\']([^"\']*)["\']', outside, re.I):
            if '${' in attr: continue                             # a template filled in by the page's link() (okUrl)
            with self.subTest(attr=attr):
                self.assertRegex(attr, r'^(https://|mailto:([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,})?$|[A-Za-z0-9_.-]+\.(svg|png|ico)$)')
        self.assertNotIn('javascript:', outside.lower())
        self.assertIn('const link=(u,t)=>{const h=okUrl(u);', self.page)

    def test_digest_drawn_in_the_page(self):
        """no frame: the page carries the digest's sections and sentences as data (read from digest.html's markers) and
        draws them through esc(); every line is the digest's own line for that account"""
        self.assertNotIn('<iframe', self.page.lower())
        dg = self.C['digest']
        self.assertEqual([s['key'] for s in dg['sections']], ['new'])
        items = dg['sections'][0]['items']
        self.assertEqual([i['ein'] for i in items], [a['ein'] for a in self.accounts['accounts']])
        txt = (self.box.out() / 'digest.txt').read_text(encoding='utf-8').splitlines()
        for i in items:
            with self.subTest(ein=i['ein']):
                self.assertIn(i['line'], txt, 'the line the email says')
        g = next(i for i in items if i['ein'] == GAMMA)
        self.assertIn('</script><script>alert(', g['line'], 'kept as text, drawn through esc()')
        self.assertIn('${nb(esc(it.line))}', self.page)

    def test_client_text(self):
        self.assertEqual(support.dashes_in(self.page), [])
        self.assertNotIn(support.PERSON_FIRM, self.page.upper())
        self.assertIn('<title>Indux Pipeline · Test Co &amp; Partners</title>', self.page)
        self.assertIn('<meta name="robots" content="noindex, nofollow">', self.page)
        self.assertIn('<meta name="referrer" content="no-referrer">', self.page)
        self.assertTrue((self.dir / 'favicon.svg').is_file())

    def test_placeholders_filled_once(self):
        """a value that looks like a placeholder is never substituted (one pass)"""
        self.assertNotRegex(self.page.replace(self.raw, ''), r'__[A-Z_]+__')

    def test_older_accounts_json(self):
        """an accounts.json from before December 11, 2026 (no counts, delivery, statuses or data_as_of) still renders"""
        box = support.Sandbox('olddash', graph=False)
        box.client('old')
        box.out('old').mkdir(parents=True)
        (box.out('old') / 'accounts.json').write_text(json.dumps({'client': 'Old Co', 'generated': '2026-12-08', 'accounts': [
            {'ein': '900000001', 'name': 'Alpha Widgets Inc', 'score': 80, 'events': [{'date': '2026-12-04', 'type': 'warn_closure',
             'title': 'WARN: 400 closure', 'url': 'https://example.org/n', 'source': 'WARN'}], 'firms': ['Marsh & McLennan Agency LLC']}]}),
            encoding='utf-8')
        box.run('dashboard.py', 'old')
        page = (box.out('old') / 'dashboard' / 'index.html').read_text(encoding='utf-8')
        self.assertIn('No digest for this run.', page)
        C, D, _ = inline_data(page)
        self.assertIsNone(C['digest'], 'no digest.html: the Monday digest view says there is none')
        self.assertEqual(D['client'], 'Old Co')

    @unittest.skipUnless(shutil.which('node'), 'Node.js not installed: the page JavaScript checks need it')
    def test_page_javascript_filters(self):
        """the page's own esc(), okUrl(), link() and cell(), run in Node on hostile input"""
        defs = [l for l in self.page.splitlines() if l.startswith(('const esc=', 'const okUrl=', 'const link=', 'const cell='))]
        self.assertEqual(len(defs), 4)
        urls = sorted({e['url'] for a in self.D['accounts'] for e in a['events'] if e.get('url')}) + [
            'JaVaScRiPt:alert(1)', ' javascript:alert(1)', 'java\tscript:alert(1)', 'data:text/html,<script>alert(1)</script>',
            'vbscript:msgbox(1)', '//evil.example/x', 'file:///etc/passwd', 'mailto:a@example.org', '', None,
            'https://example.org/a?q="><script>alert(1)</script>', 'http://example.org/']
        cells = ['=1+2', '+1', '-1', '@SUM(A1)', '\tx', '\rx', 'plain', 'say "hi"', None]
        js = '\n'.join(defs) + f'\nconst U={json.dumps(urls)}, V={json.dumps(cells)};\n' + \
             "process.stdout.write(JSON.stringify({links: U.map(u => link(u, '<b>t</b>')), cells: V.map(cell)}));\n"
        p = subprocess.run(['node', '-e', js], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        for u, h in zip(urls, out['links']):
            with self.subTest(url=u):
                self.assertNotIn('<script', h.lower())
                self.assertNotIn('<b>', h)
                if isinstance(u, str) and re.match(r'https?://', u):
                    self.assertRegex(h, r'^<a href="https?://[^"<>]*" target="_blank" rel="noopener noreferrer">&lt;b&gt;t&lt;/b&gt;</a>$')
                else:
                    self.assertEqual(h, '&lt;b&gt;t&lt;/b&gt;', 'not a web link: shown as text')
        self.assertEqual(out['cells'], ['"\'=1+2"', '"\'+1"', '"\'-1"', '"\'@SUM(A1)"', '"\'\tx"', '"\'\rx"', '"plain"', '"say ""hi"""', '""'])


if __name__ == '__main__':
    unittest.main()
