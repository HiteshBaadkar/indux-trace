"""run_week.py's health report: per-source stale limits. Illinois and New York publish monthly (45 days), New Jersey and
Pennsylvania publish no notice dates and are judged by fetch success, every other source keeps its SOURCES limit.
source_health() runs in this process against a sandbox's client state DB and graph, replaying support.TODAY."""
import datetime, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
import run_week  # noqa: E402

TODAY = datetime.date.fromisoformat(support.TODAY)


def days_ago(n, clock='T10:00:00Z'):
    d = (TODAY - datetime.timedelta(days=n)).isoformat()
    return d + clock if clock else d


# source, ran, ok, rows, newest, note (in time order)
RUNS = [
    ('News RSS', days_ago(0), 1, 12, days_ago(1, ''), '11 of 11 feeds ok'),
    ('SEC 8-K', days_ago(0), 1, 40, days_ago(3, ''), ''),
    ('WARN IL', days_ago(0), 1, 173, days_ago(31, ''), ''),          # monthly: 31 days is fine (limit 45)
    ('WARN NY', days_ago(0), 1, 367, days_ago(50, ''), ''),          # past 45 days: stale
    ('WARN CA', days_ago(0), 1, 655, days_ago(24, ''), ''),          # every other state keeps 10 days
    ('WARN TX', days_ago(0), 1, 141, days_ago(6, ''), ''),
    ('WARN NJ', days_ago(0), 1, 176, None, 'the state publishes no notice dates'),   # fetched today: ok, no date needed
    ('WARN PA', days_ago(19), 1, 104, None, 'the state publishes no notice dates'),  # last good fetch 19 days ago
    ('WARN PA', days_ago(0), 0, 104, None, 'fetch failed: URLError: timed out'),     # and the latest one failed
]


class Health(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('health')
        c = box.state()
        with c:
            c.executemany('INSERT INTO source_run(source, ran, ok, rows, newest, note) VALUES (?,?,?,?,?,?)', RUNS)
        c.close()
        with mock.patch.object(run_week, 'state', box.state), mock.patch.object(run_week, 'DB', box.db):
            cls.rows = {r['source']: r for r in run_week.source_health()}

    def test_rules(self):
        """the documented limits (run_week.py docstring, deploy/README.md)"""
        rule = run_week.stale_rule
        self.assertEqual(rule('WARN IL', 10), ('newest record', 45))
        self.assertEqual(rule('WARN NY', 10), ('newest record', 45))
        self.assertEqual(rule('WARN NJ', 10), ('last good fetch', 10))
        self.assertEqual(rule('WARN PA', 10), ('last good fetch', 10))
        self.assertEqual(rule('WARN CA', 10), ('newest record', 10))
        self.assertEqual(rule('SEC 8-K', 7), ('newest record', 7))

    def test_monthly_states_get_45_days(self):
        il, ny = self.rows['WARN IL'], self.rows['WARN NY']
        self.assertEqual((il['problem'], il['age'], il['limit']), ('', 31, 45), 'IL publishes monthly: 31 days is not stale')
        self.assertEqual(ny['problem'], 'STALE: newest record 50 days old (limit 45)')

    def test_other_states_keep_10_days(self):
        self.assertEqual(self.rows['WARN CA']['problem'], 'STALE: newest record 24 days old (limit 10)')
        self.assertEqual((self.rows['WARN TX']['problem'], self.rows['WARN TX']['limit']), ('', 10))

    def test_nj_pa_judged_by_fetch(self):
        nj, pa = self.rows['WARN NJ'], self.rows['WARN PA']
        self.assertEqual(nj['problem'], '', 'no notice date is expected from NJ: a good fetch today is healthy')
        self.assertEqual((nj['basis'], nj['age'], nj['newest']), ('last good fetch', 0, ''))
        self.assertEqual(pa['problem'], 'last run FAILED: fetch failed: URLError: timed out; '
                                        'STALE: last good fetch 19 days ago (limit 10)')
        self.assertEqual(pa['last_ok'], days_ago(19))

    def test_other_sources_unchanged(self):
        self.assertEqual(self.rows['News RSS']['problem'], '')
        self.assertEqual((self.rows['SEC 8-K']['problem'], self.rows['SEC 8-K']['limit']), ('', 7))

    def test_report_shows_basis_and_limit(self):
        md, failed = run_week.report([], list(self.rows.values()), [], [])
        self.assertFalse(failed)
        self.assertIn('| Source | Last run | Last good run | Newest record | Judged by | Age (days) | Limit (days) | Problem |', md)
        self.assertIn(f'| WARN IL | {days_ago(0)} | {days_ago(0)} | {days_ago(31, "")} | newest record | 31 | 45 | ok |', md)
        self.assertIn(f'| WARN NJ | {days_ago(0)} | {days_ago(0)} | - | last good fetch | 0 | 10 | ok |', md)
        self.assertIn('- WARN NY: STALE: newest record 50 days old (limit 45)', md)
        self.assertNotIn('- WARN IL:', md)
        self.assertNotIn('- WARN NJ:', md)
        self.assertEqual(support.dashes_in(md), [])


if __name__ == '__main__':
    unittest.main()
