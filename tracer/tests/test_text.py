"""Name normalisation, firm-only broker lists, tidy names, the strict funding labels, dash-free text and client configs."""
import ast, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings before common is imported)
import common  # noqa: E402
import client_run  # noqa: E402


class Norm(unittest.TestCase):
    def test_legal_words_and_punctuation_go(self):
        cases = {
            'The Walt Disney Company': 'WALT DISNEY',
            'Federal Express Corporation': 'FEDERAL EXPRESS',
            'Alpha Widgets, Inc.': 'ALPHA WIDGETS',
            'ALPHA WIDGETS INC': 'ALPHA WIDGETS',
            'Acme Holdings, L.L.C.': 'ACME',
            'Qualcomm Incorporated': 'QUALCOMM',
            'AT&T Inc.': 'AT T',
            'Ford Motor Co': 'FORD MOTOR',
        }
        for raw, want in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(common.norm(raw), want)

    def test_dba_part_is_dropped(self):
        self.assertEqual(common.norm('Acme Foods LLC dba Sunny Kitchen'), 'ACME FOODS')
        self.assertEqual(common.norm('ACME FOODS LLC DBA SUNNY KITCHEN'), 'ACME FOODS')

    def test_empty_and_none(self):
        self.assertEqual(common.norm(None), '')
        self.assertEqual(common.norm(''), '')
        self.assertEqual(common.norm('Inc.'), '')

    def test_idempotent_and_case_blind(self):
        for raw in ('Gamma & Sons, Inc.', 'the TJX companies, inc.', 'Bank of the West', '=1+2 Corp'):
            with self.subTest(raw=raw):
                n = common.norm(raw)
                self.assertEqual(common.norm(n), n)
                self.assertEqual(common.norm(raw.lower()), n)
                self.assertRegex(n, r'^[A-Z0-9 ]*$')

    def test_ekey_is_stable(self):
        k = common.ekey('900000001', 'warn_closure', '2026-12-04', 'WARN: 400 closure')
        self.assertRegex(k, r'^[0-9a-f]{12}$')
        self.assertEqual(k, common.ekey('900000001', 'warn_closure', '2026-12-04', 'WARN: 400 closure'))
        self.assertNotEqual(k, common.ekey('900000001', 'warn_closure', '2026-12-05', 'WARN: 400 closure'))


class Firms(unittest.TestCase):
    def test_firms_are_kept(self):
        for name in ('MARSH & MCLENNAN AGENCY LLC', 'Lockton Companies', 'USI INSURANCE SERVICES LLC', 'Aon Risk Services',
                     'SMITH CONSULTING', 'GALLAGHER BENEFIT SERVICES INC', '@RISK BENEFITS LLC', 'OneDigital'):
            with self.subTest(name=name):
                self.assertTrue(client_run.is_firm(name))

    def test_people_and_blanks_are_not_firms(self):
        for name in ('JOHN Q PUBLIC', 'Jane Doe', 'MARY-ANN SMITH', 'ROBERT JONES CPA', '', None, 'N/A', 'NA', 'NONE', '  '):
            with self.subTest(name=name):
                self.assertFalse(client_run.is_firm(name))

    def test_a_person_with_a_suffix_is_not_a_firm(self):
        for name in ('JASON PERKINS LLC', 'Jason Perkins, LLC', 'Jennifer N Buck, Inc', 'MARY ANN SMITH PLLC', 'David Lee PC'):
            with self.subTest(name=name):
                self.assertFalse(client_run.is_firm(name))
                self.assertIsNone(client_run.firm_name(name))
        for name in ('Reuben Warner Associates, Inc', 'John Smith Insurance Agency LLC', 'Emerson Rogers LLC', 'Acrisure LLC',
                     'Buck Global LLC', 'Brown & Brown, Inc', 'Conner Strong & Buckelew Companies LLC', 'Gregory and Appel Inc',
                     'James B Oswald Co', 'William A Graham Co'):
            with self.subTest(name=name):
                self.assertTrue(client_run.is_firm(name))

    def test_filing_typos_in_names(self):
        self.assertEqual(client_run.tidy('HUB IINTERNATIONAL TEXAS INC'), 'HUB International Texas Inc')
        self.assertEqual(client_run.tidy('IAS SERIES OF LOCKTON SPECIAL TIES'), 'Ias Series of Lockton Specialties')
        self.assertEqual(client_run.tidy('CGNA'), 'Cigna')
        self.assertEqual(client_run.tidy('ACCRETIVE ENROLLMENT SERVICES LLC D'), 'Accretive Enrollment Services LLC')
        self.assertEqual(client_run.tidy('SPECIAL TIES INC'), 'Specialties Inc')
        self.assertEqual(client_run.tidy('Owens & Minor , Inc'), 'Owens & Minor, Inc')

    def test_sec_titles_and_names(self):
        self.assertEqual(common.sec_title('Leggett & Platt Inc', 'Acquisition or disposition completed (8-K Item 2.01)', ['2.01', '5.01', '9.01']),
                         'Leggett & Platt Inc: ' + common.CONTROL_TITLE)
        self.assertEqual(common.sec_title('Terex Corp', 'Acquisition or disposition completed (8-K Item 2.01)', ['2.01', '9.01']),
                         'Terex Corp: Acquisition or disposition completed (8-K Item 2.01)')
        self.assertTrue(common.sec_name_check('LiveRamp Holdings, Inc.', 'ACXIOM LLC').startswith('check:'))
        self.assertEqual(common.sec_name_check('Comcast Corp', 'COMCAST CORPORATION'), '')
        self.assertEqual(common.sec_name_check('Leggett & Platt Inc', 'LEGGETT & PLATT, INCORPORATED'), '')

    def test_firm_family_first_word(self):
        self.assertEqual(client_run.firm_family('LOCKTON COMPANIES'), client_run.firm_family('Lockton Compnaies LLC'))
        self.assertEqual(client_run.firm_family('The Hilb Group'), 'HILB')
        self.assertEqual(client_run.firm_family(''), '')


class Tidy(unittest.TestCase):
    def test_upper_case_names(self):
        cases = {
            'MARSH & MCLENNAN AGENCY LLC': 'Marsh & McLennan Agency LLC',
            'USI INSURANCE SERVICES LLC': 'USI Insurance Services LLC',
            'THE TJX COMPANIES, INC.': 'The TJX Companies, Inc',
            'BANK OF AMERICA': 'Bank of America',
            'WAL-MART STORES': 'Wal-Mart Stores',
            'ALPHA WIDGETS INC,': 'Alpha Widgets Inc',
            '  BETA   FOODS  LLC ': 'Beta Foods LLC',
            'JOHNSON AND JOHNSON': 'Johnson and Johnson',
        }
        self.assertEqual({raw: client_run.tidy(raw) for raw in cases}, cases)

    def test_mixed_case_is_left_alone(self):
        self.assertEqual(client_run.tidy('McDonald\'s Corporation'), 'McDonald\'s Corporation')
        self.assertEqual(client_run.tidy('eBay Inc'), 'eBay Inc')

    def test_blank(self):
        self.assertEqual(client_run.tidy(None), '')
        self.assertEqual(client_run.tidy(''), '')

    def test_word_after_punctuation_keeps_its_capital(self):
        """BUG (client_run.tidy): str.capitalize() on a word that starts with punctuation lowercases all of it, so clients
        read 'Mol (americas) LLC' and 'Berry Global, Inc (fka Berry Plastics Corporation)'. 15 of the 6,975 employers with
        events in the December 13, 2026 graph are named like this."""
        cases = {
            'MOL (AMERICAS) LLC': 'Mol (Americas) LLC',
            'JINKO SOLAR (U.S.) INDUSTRIES, INC': 'Jinko Solar (U.S.) Industries, Inc',
            "RETURNS 'R' US LLC": "Returns 'R' US LLC",
            '@RISK BENEFITS LLC': '@Risk Benefits LLC',
        }
        self.assertEqual({raw: client_run.tidy(raw) for raw in cases}, cases)


def _build_graph_functions():
    """fund(), medical() and FUND_OVERRIDE from build_graph.py, without running the script (it builds the graph at import)"""
    src = (support.TRACER / 'build_graph.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    keep = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in ('fund', 'medical')) or
            (isinstance(n, ast.Assign) and any(getattr(t, 'id', None) == 'FUND_OVERRIDE' for t in n.targets))]
    ns = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]), 'build_graph.py', 'exec'), ns)
    return ns


class FundLabels(unittest.TestCase):
    """the strict rule (tracer/HANDOFF.md): 'self-funded' only with a stop-loss contract AND employer funding"""
    SELF = 'stop-loss on file (self-funded, verify contract)'
    SL = ['Test Stop Loss Co', '2025-01-01', '2025-12-31', 120000, 850, 0, 0, 0]

    @classmethod
    def setUpClass(cls):
        ns = _build_graph_functions()
        cls.fund, cls.medical, cls.override = staticmethod(ns['fund']), staticmethod(ns['medical']), ns['FUND_OVERRIDE']

    def test_each_label(self):
        shared = self.SL[:6] + [1, 0]
        cases = [
            (dict(sl=self.SL, sf=1, car=['Test Health Co']), self.SELF),
            (dict(sl=shared, sf=1, car=[]), self.SELF + '; shares a contract with health cover'),
            (dict(sl=self.SL, sf=0, car=['Test Health Co']), 'stop-loss line on an insurance-only plan (likely insured)'),
            (dict(sl=None, sf=1, car=[]), 'no insured medical contract on file'),
            (dict(sl=None, sf=0, car=[]), 'no insured medical contract on file'),
            (dict(sl=None, sf=1, car=['Test Health Co']), 'insured contract on file'),
            (dict(sl=None, sf=0, car=['Test Health Co']), 'insured contract on file'),
        ]
        for p, want in cases:
            with self.subTest(plan=p):
                self.assertEqual(self.fund(p, '999999999-501'), want)

    def test_self_funded_only_with_stop_loss_and_employer_funding(self):
        for sl in (None, self.SL):
            for sf in (0, 1):
                for car in ([], ['Test Health Co']):
                    label = self.fund(dict(sl=sl, sf=sf, car=car))
                    with self.subTest(sl=bool(sl), sf=sf, car=bool(car)):
                        self.assertEqual('self-funded' in label, bool(sl and sf))

    def test_reviewer_override_wins(self):
        # FUND_OVERRIDE is empty since 14 Dec 2026 (the Dole override was wrong; test_plan_facts.py): when it is, a stand-in
        # entry checks that the mechanism still wins over the rules
        key, label = next(iter(self.override.items()), ('999999999-599', 'reviewer label for this plan'))
        added = key not in self.override
        self.override[key] = label
        try:
            self.assertEqual(self.fund(dict(sl=self.SL, sf=1, car=[]), key), label)
        finally:
            if added: del self.override[key]

    def test_labels_have_no_dashes(self):
        for p in (dict(sl=self.SL, sf=1), dict(sl=self.SL[:6] + [1, 0], sf=1), dict(sl=self.SL, sf=0), dict(sf=0), dict(car=['x'])):
            self.assertEqual(support.dashes_in(self.fund(p)), [])
        for label in self.override.values():
            self.assertEqual(support.dashes_in(label), [])

    def test_medical_drops_dental_and_vision(self):
        self.assertEqual(self.medical(dict(car=['Delta Dental of TX', 'Aetna Life', 'VSP Vision Care', 'Cigna Health'])),
                         ['Aetna Life', 'Cigna Health'])
        self.assertEqual(self.medical(dict(car=None)), [])


class NoDash(unittest.TestCase):
    def test_client_text_loses_every_dash(self):
        cases = {
            '2026–2027': '2026 to 2027',
            'Gamma — cuts jobs': 'Gamma, cuts jobs',
            'cuts – report': 'cuts, report',
            'a–b': 'a-b',
            '— leading': 'leading',
            'no dashes - here': 'no dashes - here',
        }
        for raw, want in cases.items():
            with self.subTest(raw=raw):
                out = common.nodash(raw)
                self.assertEqual(out, want)
                self.assertEqual(support.dashes_in(out), [])

    def test_non_text_passes_through(self):
        self.assertIsNone(common.nodash(None))
        self.assertEqual(common.nodash(5), 5)


class ClientConfig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(common, 'CLIENTS', Path(self.tmp.name))
        p.start(); self.addCleanup(p.stop)

    def write(self, slug, cfg):
        (Path(self.tmp.name) / f'{slug}.json').write_text(json.dumps(cfg), encoding='utf-8')

    def test_defaults_filled(self):
        self.write('mini', {'name': 'Mini', 'signals': ['warn_layoff', 'warn_layoff']})
        cfg = common.load_client('mini')
        self.assertEqual(cfg['signals'], ['warn_layoff'])
        self.assertEqual(cfg['require_reviews'], 0)
        self.assertEqual(cfg['suppress'], ['Won', 'Not a fit'])
        self.assertEqual(cfg['slug'], 'mini')

    def test_every_problem_is_listed(self):
        self.write('bad', {'name': 'Bad — Co', 'signals': ['warn_layof'], 'windo_days': 5, 'states': ['ZZ'],
                           'play': 'Hi {first}', 'require_reviews': 9})
        with self.assertRaises(common.ConfigError) as cm:
            common.load_client('bad')
        msg = str(cm.exception)
        for bit in ("unknown field 'windo_days'", 'window_days', "unknown event types ['warn_layof']", "unknown state codes ['ZZ']",
                    'unknown placeholders', 'em or en dash', "'require_reviews'"):
            self.assertIn(bit, msg)

    def test_bad_slug(self):
        for slug in ('../when', 'When', '', 'a/b'):
            with self.subTest(slug=slug), self.assertRaises(common.ConfigError):
                common.load_client(slug)

    def test_real_client_configs_load(self):
        with mock.patch.object(common, 'CLIENTS', support.TRACER / 'clients'):
            for p in sorted((support.TRACER / 'clients').glob('*.json')):
                if p.stem.startswith('_'): continue
                with self.subTest(client=p.stem):
                    common.load_client(p.stem)


if __name__ == '__main__':
    unittest.main()
