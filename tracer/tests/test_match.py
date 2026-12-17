"""match.py (18 Dec 2026): a name on an outside record against the employers, by whole name and state. No network."""
import os, sqlite3, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402
import common, match  # noqa: E402


class NameAndState(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c = sqlite3.connect(':memory:'); c.executescript(common.SCHEMA)
        for ein, name, st, city, people in [('900000001', 'ACME TOOLING, INC.', 'OH', 'Dayton', 400), ('900000002', 'ACME TOOLING LLC', 'TX', 'Waco', 90),
                                            ('900000003', 'SUMMIT', 'OH', 'Akron', 300), ('900000004', 'NORTHWIND MOTOR AMERICA', 'CA', 'Irvine', 800),
                                            ('900000005', 'RIVER HEALTH', 'PA', 'Erie', 500), ('900000006', 'RIVER HEALTH', 'PA', 'Reading', 900)]:
            c.execute('INSERT INTO company VALUES (?,?,?,?,?,?,?,?,?,?,?)', (ein, name, common.norm(name), city, st, '', '', people, None, None, None))
        cls.N = match.Names(c)

    def test_whole_name_and_state(self):
        self.assertEqual(self.N.find('Acme Tooling Inc', 'OH', 'Dayton'), ('900000001', 'name and state', ''))
        self.assertEqual(self.N.find('Acme Tooling, L.L.C.', 'TX')[:2], ('900000002', 'name and state'))
        self.assertIsNone(self.N.find('Acme Tooling Group of Ohio', 'OH'), 'a longer name is another company')
        self.assertIsNone(self.N.find('Nobody Here Inc', 'OH'))

    def test_weaker_matches_are_flagged_not_dropped(self):
        ein, conf, flag = self.N.find('Summit', 'OH')
        self.assertEqual((ein, conf), ('900000003', 'needs check')); self.assertIn('one-word', flag)
        self.assertEqual(self.N.find('Summit', 'OH', 'Akron')[1], 'name and state', 'the city settles a one-word name')
        ein, conf, flag = self.N.find('Northwind Motor Company', 'CA')
        self.assertEqual(conf, 'needs check'); self.assertIn("employer on file is 'NORTHWIND MOTOR AMERICA'", flag)
        ein, conf, flag = self.N.find('River Health', 'PA')
        self.assertEqual((ein, conf), ('900000006', 'needs check'), 'two in the state: the larger, flagged')
        self.assertEqual(self.N.find('River Health', 'PA', 'Erie'), ('900000005', 'name and state', ''))
        ein, conf, flag = self.N.find('Northwind Motor America', 'NY')
        self.assertEqual(conf, 'needs check'); self.assertIn('the record says NY', flag)
        self.assertIsNone(self.N.find('Summit', 'TX'), 'a one-word name in another state is no match')
