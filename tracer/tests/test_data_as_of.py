"""client_run.py's 'data as of' line: 'WARN notices' is the newest notice date. NJ and PA publish no notice date, so
build_graph.py dates their events by the layoff day (detail.date_is 'effective'); those never count, past or future."""
import json, os, sqlite3, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import TODAY  # noqa: E402
import client_run  # noqa: E402

NEWEST_NOTICE = '2026-12-09'      # the fixture's newest WARN notice date (the unmatched Texas notice)


def dated_by_layoff(ein, day, st, kind='Layoff', count=60):
    detail = dict(count=count, kind=kind, address=f'1 Test Ave, {st}', county='', filer='Test Filer', state=st, city='Testville',
                  date_is='effective')
    return (ein, day, day, 'warn_layoff', .8, f'WARN: {count} {kind.lower()} at 1 Test Ave, {st}', json.dumps(detail),
            f'{st} WARN (test)', 'https://example.com/warn', 'high', '')


class DataAsOf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('asof')
        box.add_events(
            dated_by_layoff(support.BETA, '2026-12-13', 'NJ'),          # a layoff day after the newest notice, before TODAY
            dated_by_layoff(support.DELTA, TODAY, 'PA', 'Closure'),     # a layoff day of TODAY itself
            dated_by_layoff(support.EPSILON, '2027-01-20', 'NJ'),       # a layoff still ahead
        )
        box.client(window_days=120)
        box.run('client_run.py', 'testco')
        cls.data = box.accounts()

    def test_newest_notice_not_layoff_day(self):
        self.assertEqual(self.data['data_as_of']['WARN notices'], NEWEST_NOTICE)

    def test_other_sources_unchanged(self):
        self.assertEqual(self.data['data_as_of'], {'Form 5500 filings': '2025-01-01', 'WARN notices': NEWEST_NOTICE,
                                                   'SEC 8-K filings': '2026-12-08', 'News': '2026-12-10'})

    def test_events_dated_by_layoff_still_reach_the_client(self):
        """the fix is to the 'data as of' line only: the NJ and PA events stay in the accounts"""
        A = support.by_ein(self.data['accounts'])
        dates = {e['date'] for a in (A[support.BETA], A[support.DELTA], A[support.EPSILON]) for e in a['events']}
        self.assertTrue({'2026-12-13', TODAY, '2027-01-20'} <= dates, dates)

    def test_only_layoff_dated_notices(self):
        """with nothing but NJ and PA notices there is no notice date to show; a detail that isn't JSON is a notice"""
        c = sqlite3.connect(':memory:')
        c.executescript(support.common.SCHEMA)
        ins = 'INSERT INTO event(ein,date,effective,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?,?)'
        c.executemany(ins, [dated_by_layoff(support.BETA, '2026-12-13', 'NJ'), dated_by_layoff(support.DELTA, '2027-02-01', 'PA')])
        self.assertIsNone(client_run.data_as_of(c)['WARN notices'])
        c.execute(ins, (support.ALPHA, '2026-11-30', None, 'warn_layoff', .8, 'WARN: 5 layoff at x', 'not json', 'x', 'x', 'high', ''))
        c.execute(ins, (support.ALPHA, '2026-12-01', None, 'warn_closure', 1.0, 'WARN: 5 closure at y', None, 'x', 'x', 'high', ''))
        self.assertEqual(client_run.data_as_of(c)['WARN notices'], '2026-12-01')
        c.close()


if __name__ == '__main__':
    unittest.main()
