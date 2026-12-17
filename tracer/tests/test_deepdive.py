"""The company deep dive (deepdive.py, 18 Dec 2026): which SEC figures count as a fiscal year, which is the latest balance,
and a client's budget estimate. No network: the helpers are fed small made-up fact sets."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402
import common, client_run, deepdive  # noqa: E402


def fact(val, end, start=None, form='10-K', filed='2026-02-10'):
    d = {'val': val, 'end': end, 'form': form, 'filed': filed}
    if start: d['start'] = start
    return d


class Figures(unittest.TestCase):
    def test_annual_takes_full_years_from_annual_reports(self):
        g = {'Revenues': {'units': {'USD': [fact(100, '2024-12-31', '2024-01-01'), fact(30, '2025-03-31', '2025-01-01', form='10-Q'),
                                           fact(120, '2025-12-31', '2025-01-01'), fact(125, '2025-12-31', '2025-01-01', filed='2026-06-01'),
                                           fact(60, '2025-12-31', '2025-07-01')]}}}
        self.assertEqual(deepdive.annual(g, ('Revenues',)), {'2024-12-31': 100, '2025-12-31': 125}, 'a quarter or half year is no fiscal year; a later filing corrects')

    def test_annual_prefers_the_concept_with_the_newest_year(self):
        g = {'SalesRevenueNet': {'units': {'USD': [fact(90, '2019-12-31', '2019-01-01')]}},
             'Revenues': {'units': {'USD': [fact(120, '2025-12-31', '2025-01-01')]}}}
        self.assertEqual(deepdive.annual(g, ('SalesRevenueNet', 'Revenues')), {'2025-12-31': 120})

    def test_latest_is_a_point_in_time(self):
        g = {'Assets': {'units': {'USD': [fact(500, '2025-12-31'), fact(540, '2026-09-30', form='10-Q', filed='2026-11-01'), fact(1, '2026-09-30', '2026-07-01')]}}}
        self.assertEqual(deepdive.latest(g, ('Assets',)), [540, '2026-09-30'])
        self.assertIsNone(deepdive.latest(g, ('Cash',)))


class Budget(unittest.TestCase):
    def test_budget_is_participants_times_the_clients_range(self):
        cfg = {'budget': {'label': 'Imaging you can win (estimate)', 'per_participant': [40, 90]}}
        b = client_run.budget_for(cfg, 4399)
        self.assertEqual((b['low'], b['high'], b['label']), (175960, 395910, 'Imaging you can win (estimate)'))
        self.assertIn('4,399 participants', b['how'])
        self.assertIsNone(client_run.budget_for({'budget': {}}, 4399))
        self.assertIsNone(client_run.budget_for(cfg, None))

    def test_budget_config_is_checked(self):
        for bad in ({'per_participant': [90, 40]}, {'per_participant': [40]}, {'share': 1}, {'per_participant': [40, 90], 'label': 'x \u2014 y'}):
            box = support.Sandbox('budget-bad')
            box.client('testco', budget=bad)
            r = box.run('client_run.py', 'testco', expect=None)
            self.assertNotEqual(r.returncode, 0, bad)
            self.assertIn('budget', r.stdout + r.stderr)


class Holders(unittest.TestCase):
    def test_only_firms_are_listed_as_shareholders(self):
        for firm in ('MORGAN STANLEY', 'VANGUARD GROUP INC', 'BlackRock, Inc.', 'Tensile Capital Management LP', 'FMR LLC'):
            self.assertTrue(deepdive.organisation(firm), firm)
        for person in ('Radcliffe Amanda Westphal', 'Smith John', 'Doe Jane Q'):
            self.assertFalse(deepdive.organisation(person), person)


class Stock(unittest.TestCase):
    def test_shape(self):
        q = {'c': 17.365, 'd': 0.365, 'dp': 2.1471, 'pc': 17, 't': 1797541200}
        m = {'metric': {'52WeekHigh': 20.82, '52WeekLow': 10.21, '52WeekPriceReturnDaily': -14.5427, 'marketCapitalization': 2915.4}}
        s = deepdive.shape_stock('VERX', q, m)
        self.assertEqual((s['price'], s['change_pct'], s['high52'], s['low52'], s['return52'], s['as_of']), (17.36, 2.15, 20.82, 10.21, -14.54, '2026-12-17'))   # 21:00 UTC: the New York close on December 17
        self.assertNotIn('market_cap', s, 'no market value: the service gave two different ones')
        self.assertIsNone(deepdive.shape_stock('NOPE', {'c': 0, 't': 0}, None), 'an unknown ticker answers zeros')
        self.assertEqual(deepdive.shape_stock('VERX', q, None)['high52'], None)

    def test_only_plain_us_tickers_and_no_key_no_fetch(self):
        os.environ.pop('TRACER_FINNHUB_KEY', None)
        self.assertIsNone(deepdive.stock('not a ticker'))
        self.assertIsNone(deepdive.stock('ZZZZ'), 'no key in the test sandbox: nothing is fetched')
