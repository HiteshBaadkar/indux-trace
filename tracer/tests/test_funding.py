"""The client config's funding filter (common.FUNDING, common.funding_ok): choices are checked by load_client, and each choice
keeps only the funding labels build_graph.py writes for it."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402,F401  (test settings before common is imported)
import common  # noqa: E402


class Funding(unittest.TestCase):
    def test_choices(self):
        ok = lambda f, label: common.funding_ok({'funding': f}, label)
        self.assertTrue(ok([], 'insured contract on file'), 'no filter keeps everything')
        self.assertTrue(ok(['self-funded'], 'stop-loss on file (self-funded, verify contract)'))
        self.assertTrue(ok(['self-funded'], 'stop-loss on file (self-funded, verify contract); shares a contract with 2 plans'))
        self.assertFalse(ok(['self-funded'], 'stop-loss line on an insurance-only plan (likely insured)'))
        self.assertFalse(ok(['self-funded'], 'partly insured on the filing: insured medical covers about 10 of 100 active participants'))
        self.assertFalse(ok(['self-funded'], ''), 'no plan: not kept by a funding filter')
        self.assertTrue(ok(['insured'], 'stop-loss line on an insurance-only plan (likely insured)'))
        self.assertTrue(ok(['self-funded', 'partly insured'], 'partly insured on the filing: insured medical covers about 1 of 9'))
        self.assertTrue(ok(['no insured contract'], 'no insured medical contract on file'))

    def load(self, cfg):
        import json
        (common.CLIENTS / 'fundtest.json').write_text(json.dumps(cfg))
        return common.load_client('fundtest')

    def test_load_client_checks_it(self):
        common.CLIENTS.mkdir(parents=True, exist_ok=True)
        base = {'name': 'X', 'signals': ['plan_growth']}
        with self.assertRaisesRegex(common.ConfigError, 'unknown choices'): self.load({**base, 'funding': ['self funded']})
        with self.assertRaisesRegex(common.ConfigError, 'funding'): self.load({**base, 'funding': 'self-funded'})
        self.assertEqual(self.load({**base, 'funding': ['self-funded']})['funding'], ['self-funded'])
        self.assertEqual(self.load(base)['funding'], [])


if __name__ == '__main__':
    unittest.main()
