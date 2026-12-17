"""client_run.py end to end on the fixture graph (support.make_graph), run as a subprocess with TRACER_DB, TRACER_OUT,
TRACER_STATE_DB, TRACER_CLIENTS, TRACER_LEDGER and TRACER_TODAY pointing at a throwaway sandbox: scoring and order, the
review gate, the delivery history, client statuses and learning, the digest (escaping, no dashes) and the CSV guards."""
import csv, email, email.policy, io, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)
from support import (ALPHA, BETA, GAMMA, DELTA, EPSILON, FORMULA, ENDED, MERGED, FLAGGED, OLD, LATER, UNMATCHED,  # noqa: E402
                     EXPECTED_SCORES, ORDER, ORDER_WITH_UNMATCHED, NEXT_WEEK, TODAY, by_ein, event_key, plan_key)
import client_run  # noqa: E402

ALPHA_SENTENCE = 'One Texas site closing on January 13, 2027: 400 people leaving.'
ALPHA_SEC = 'Filed an SEC 8‑K on December 18 reporting restructuring costs (Item 2.05).'   # 8-K with U+2011
FORMULA_START = ('=', '+', '-', '@', '\t', '\r')


def eins(data):
    return [a['ein'] for a in data['accounts']]


class Ranking(unittest.TestCase):
    """one plain run (require_reviews 0): who is shown, in what order, with what facts"""

    @classmethod
    def setUpClass(cls):
        cls.box = support.Sandbox('rank')
        cls.box.client()
        cls.proc = cls.box.run('client_run.py', 'testco')
        cls.data = cls.box.accounts()
        cls.A = by_ein(cls.data['accounts'])

    def test_order_and_scores(self):
        """scores worked out by hand in support.EXPECTED_SCORES from the formula in tracer/HANDOFF.md"""
        self.assertEqual(eins(self.data), ORDER)
        self.assertEqual({e: self.A[e]['score'] for e in ORDER}, {e: EXPECTED_SCORES[e] for e in ORDER})

    def test_left_out(self):
        for ein, why in [(ENDED, 'plan filed a final return'), (MERGED, "label 'merged'"), (FLAGGED, 'hard flag (temporary layoff)'),
                         (OLD, 'older than window_days'), (LATER, 'dated after TODAY'), (UNMATCHED, 'include_unmatched is false')]:
            with self.subTest(why=why):
                self.assertNotIn(ein, self.A)

    def test_counts(self):
        self.assertEqual(self.data['counts'], dict(delivered=6, new=6, updated=0, repeat=0, pending_review=0, suppressed=0))
        self.assertIn('delivered 6 (new 6, updated 0, repeat 0) | in review 0', self.proc.stdout)

    def test_alpha_facts(self):
        a = self.A[ALPHA]
        self.assertEqual(a['name'], 'Alpha Widgets Inc')
        self.assertEqual((a['city'], a['state']), ('Austin', 'TX'))
        self.assertEqual(a['leaving'], 400)
        self.assertEqual(a['cover'], 400 * client_run.PER)
        self.assertEqual(client_run.PER, 2378)               # 3 months of $9,325 a year, plus the 2% COBRA fee
        self.assertEqual(a['sentence'], ALPHA_SENTENCE)
        self.assertEqual([e['type'] for e in a['events']], ['warn_closure'], 'the SEC event dated after TODAY is not known yet')
        self.assertEqual(a['events'][0]['key'], event_key(ALPHA, 'warn_closure'))
        self.assertEqual(a['plan_key'], plan_key(ALPHA))
        self.assertEqual(a['funding'], 'insured contract on file')
        self.assertEqual((a['status'], a['delivery'], a['first_seen'], a['cleared']), ('New', 'new', TODAY, True))

    def test_firms_only_and_deduplicated(self):
        """individual brokers never reach a client; one firm per family ('Lockton Compnaies' is Lockton); at most three"""
        self.assertEqual(self.A[ALPHA]['firms'], ['Marsh & McLennan Agency LLC', 'Lockton Companies', 'USI Insurance Services LLC'])
        for f in os.listdir(self.box.out()):
            with self.subTest(file=f):
                text = (self.box.out() / f).read_bytes().decode('utf-8', 'replace').upper()
                self.assertNotIn(support.PERSON_FIRM, text)
                self.assertNotIn('JOHN Q', text)

    def test_unknown_size_uses_plan_share(self):
        self.assertEqual((self.A[BETA]['leaving'], self.A[BETA]['cover']), (0, 0))

    def test_sentences(self):
        self.assertEqual(self.A[BETA]['sentence'], 'Filed an SEC 8‑K on November 24 reporting restructuring costs (Item 2.05).')
        self.assertEqual(self.A[DELTA]['sentence'], 'Layoffs at one Illinois site on February 1, 2027: 120 people leaving.')
        self.assertTrue(self.A[GAMMA]['sentence'].startswith('example.com, December 10: "'))

    def test_data_as_of_never_after_today(self):
        self.assertEqual(self.data['data_as_of'], {'Form 5500 filings': '2025-01-01', 'WARN notices': '2026-12-09',
                                                   'SEC 8-K filings': '2026-12-08', 'News': '2026-12-10'})

    def test_files(self):
        self.assertEqual(self.data['files']['csv'], 'indux-pipeline-testco-2026-12-14.csv')
        for name in self.data['files'].values():
            self.assertTrue((self.box.out() / name).is_file(), name)
        self.assertEqual([p.name for p in self.box.out().glob('*.part')], [], 'half-written files left behind')

    def test_top_level(self):
        d = self.data
        self.assertEqual((d['client'], d['product_name'], d['slug'], d['generated'], d['preview']),
                         ('Test Co & Partners', 'Indux Pipeline', 'testco', TODAY, False))
        self.assertEqual((d['reference_customers'], d['learned_customers'], d['require_reviews']), (0, 0, 0))

    def test_rerun_gives_the_same_files(self):
        before = {p.name: p.read_bytes() for p in self.box.out().iterdir() if p.is_file()}
        self.box.run('client_run.py', 'testco')
        after = {p.name: p.read_bytes() for p in self.box.out().iterdir() if p.is_file()}
        self.assertEqual(before, after)


class Options(unittest.TestCase):
    """client config fields: include_unmatched, states, signals, weights, max_accounts; replaying another day"""

    @classmethod
    def setUpClass(cls):
        cls.box = support.Sandbox('opts')

    def run_client(self, slug, *flags, today=TODAY, **cfg):
        self.box.client(slug, **cfg)
        self.box.run('client_run.py', slug, *flags, today=today)
        return self.box.accounts(slug, preview='--preview' in flags)

    def test_unmatched_notice_waits_for_two_reviewers(self):
        """an unmatched notice is never delivered unreviewed, even with require_reviews 0"""
        data = self.run_client('incl', include_unmatched=True)
        self.assertEqual(eins(data), ORDER)
        q = self.box.queue('incl')['accounts']
        self.assertEqual([a['ein'] for a in q], [UNMATCHED])
        self.assertEqual(q[0]['score'], EXPECTED_SCORES[UNMATCHED])
        self.assertEqual(q[0]['review_note'], 'In review: 0 of 2 checks done')
        self.assertEqual(q[0]['open_keys'], [event_key(UNMATCHED, 'warn_layoff')])

    def test_unmatched_in_preview(self):
        data = self.run_client('inclp', '--preview', include_unmatched=True)
        self.assertEqual(eins(data), ORDER_WITH_UNMATCHED)
        u = by_ein(data['accounts'])[UNMATCHED]
        self.assertEqual((u['name'], u['city'], u['state'], u['unmatched'], u['cleared']), ('Omega Fictional Bakery, Inc', 'Waco', 'TX', True, False))
        self.assertEqual(u['funding'], 'no Form 5500 health plan matched')
        self.assertEqual((u['firms'], u['plan_key'], u['people']), ([], None, None))

    def test_states(self):
        """kept when headquarters or a WARN site is in the client's states"""
        self.assertEqual(eins(self.run_client('il', states=['il'])), [BETA, DELTA])
        self.assertEqual(eins(self.run_client('oh', states=['OH'])), [EPSILON])

    def test_signals(self):
        self.assertEqual(eins(self.run_client('bk', signals=['sec_bankruptcy'])), [EPSILON])

    def test_weights(self):
        """news_layoff weight 2: signal min(1, 0.7 x 2) = 1, so 40 + 20 x log10(30)/3 + 10 = 60"""
        data = self.run_client('wt', weights={'news_layoff': 2.0})
        self.assertEqual(eins(data)[:3], [ALPHA, GAMMA, BETA])
        self.assertEqual(by_ein(data['accounts'])[GAMMA]['score'], 60)

    def test_max_accounts(self):
        self.assertEqual(eins(self.run_client('two', max_accounts=2)), [ALPHA, BETA])

    def test_replay_next_week(self):
        """a later day sees the events filed since; LATER (December 19) appears"""
        data = self.run_client('later', today=NEXT_WEEK)
        self.assertIn(LATER, eins(data))
        a = by_ein(data['accounts'])[ALPHA]
        self.assertEqual([e['type'] for e in a['events']], ['warn_closure', 'sec_restructuring'])
        self.assertEqual(a['sentence'], ALPHA_SENTENCE, 'the strongest signal (the closure) leads')

    def test_check_flag(self):
        self.box.client('chk')
        p = self.box.run('client_run.py', 'chk', '--check')
        self.assertIn('chk: config ok', p.stdout)
        self.assertFalse((self.box.out('chk')).exists(), '--check writes nothing')

    def test_bad_config_stops_the_run(self):
        self.box.client('bad', windo_days=5)
        p = self.box.run('client_run.py', 'bad', expect=1)
        self.assertIn("config error", p.stderr)
        self.assertIn("unknown field 'windo_days'", p.stderr)
        self.assertFalse(self.box.out('bad').exists())

    def test_deliver_and_preview_together_refused(self):
        self.box.client('both')
        p = self.box.run('client_run.py', 'both', '--deliver', '--preview', expect=1)
        self.assertIn('cannot go together', p.stderr)
        self.assertEqual(self.box.query_state("SELECT count(*) FROM delivery WHERE client='both'"), [(0,)])

    def test_unknown_flag_refused(self):
        self.box.client('flag')
        self.box.run('client_run.py', 'flag', '--deliverr', expect=1)


class ReviewGate(unittest.TestCase):
    """require_reviews 2 (When): nothing reaches the client until two different reviewers pass every item"""

    def setUp(self):
        self.box = support.Sandbox('gate')
        self.box.client(require_reviews=2)

    def run_gate(self, *flags, today=TODAY):
        p = self.box.run('client_run.py', 'testco', *flags, today=today)
        return p, self.box.accounts(), self.box.queue()

    def all_keys(self):
        return sorted({k for a in self.box.queue()['accounts'] for k in a['open_keys']})

    def test_two_reviewers_clear_the_slate(self):
        p, data, q = self.run_gate('--deliver')
        self.assertEqual(data['accounts'], [])
        self.assertEqual(data['counts']['delivered'], 0)
        self.assertEqual(data['counts']['pending_review'], 6)
        self.assertEqual([a['ein'] for a in q['accounts']], ORDER)
        self.assertEqual(by_ein(q['accounts'])[ALPHA]['open_keys'], [event_key(ALPHA, 'warn_closure'), plan_key(ALPHA)])
        self.assertTrue(all(a['review_note'] == 'In review: 0 of 2 checks done' for a in q['accounts']))
        self.assertEqual(self.box.query_state('SELECT count(*) FROM delivery'), [(0,)])
        self.assertIn('No accounts are in your dashboard this week.', (self.box.out() / 'digest.txt').read_text(encoding='utf-8'))
        keys = self.all_keys()
        self.assertEqual(len(keys), 12)                     # six events and six plans

        self.box.verdicts('Reviewer A', {k: 'ok' for k in keys})
        _, data, q = self.run_gate()
        self.assertEqual(data['accounts'], [], 'one reviewer is not enough')
        self.assertEqual({a['review_note'] for a in q['accounts']}, {'In review: 1 of 2 checks done'})

        self.box.verdicts('reviewer a', {k: 'ok' for k in keys})
        _, data, _ = self.run_gate()
        self.assertEqual(data['accounts'], [], "'Reviewer A' and 'reviewer a' are one reviewer")

        self.box.verdicts('Reviewer B', {k: 'ok' for k in keys})
        p, data, q = self.run_gate('--deliver')
        self.assertEqual(eins(data), ORDER)
        self.assertTrue(all(a['cleared'] and a['review_note'] is None for a in data['accounts']))
        self.assertEqual(q['accounts'], [])
        self.assertEqual(self.box.query_state('SELECT count(*) FROM delivery'), [(6,)])
        self.assertIn('recorded delivery 2026-12-14: 6 accounts', p.stdout)

    def test_a_new_event_needs_its_own_reviews(self):
        """on NEXT_WEEK ALPHA gains an SEC event nobody has checked: ALPHA goes back into review"""
        keys = {k: 'ok' for k in self._keys_after_run()}
        for who in ('A', 'B'): self.box.verdicts(who, keys)
        _, data, q = self.run_gate(today=NEXT_WEEK)
        self.assertNotIn(ALPHA, eins(data))
        self.assertIn(LATER, [a['ein'] for a in q['accounts']])
        self.assertEqual(by_ein(q['accounts'])[ALPHA]['open_keys'], [event_key(ALPHA, 'sec_restructuring')])

    def test_partial_reviews(self):
        """an account clears only when every one of its items has two oks"""
        ok = {event_key(BETA, 'sec_restructuring'): 'ok'}
        for who in ('A', 'B'): self.box.verdicts(who, ok)
        _, data, q = self.run_gate()
        self.assertEqual(data['accounts'], [])
        self.assertEqual(by_ein(q['accounts'])[BETA]['open_keys'], [plan_key(BETA)])
        for who in ('A', 'B'): self.box.verdicts(who, {plan_key(BETA): 'ok'})
        _, data, _ = self.run_gate()
        self.assertEqual(eins(data), [BETA])

    def test_wrong_plan_facts_hold_the_account(self):
        keys = {k: 'ok' for k in self._keys_after_run()}
        for who in ('A', 'B'): self.box.verdicts(who, keys)
        self.box.verdicts('C', {plan_key(BETA): ('wrong', 'plan 501 is the dental plan (test)')})
        _, data, q = self.run_gate()
        self.assertEqual(eins(data), [e for e in ORDER if e != BETA])
        b = by_ein(q['accounts'])[BETA]
        self.assertTrue(b['blocked'])
        self.assertTrue(b['review_note'].startswith('Held back: a reviewer marked the plan facts wrong'))

    def test_unsure_is_noted(self):
        self._keys_after_run()
        self.box.verdicts('A', {event_key(GAMMA, 'news_layoff'): ('unsure', 'could not open the article (test)')})
        _, _, q = self.run_gate()
        self.assertEqual(by_ein(q['accounts'])[GAMMA]['review_note'], 'In review: 0 of 2 checks done; 1 item marked unsure')

    def _keys_after_run(self):
        self.run_gate()
        return self.all_keys()

    def test_wrong_event_is_removed(self):
        """a 'wrong' event leaves the account; the account is rebuilt from its other events, or dropped"""
        self.box.client(require_reviews=0)
        self.box.verdicts('A', {event_key(ALPHA, 'warn_closure'): ('wrong', 'WARN filer is a namesake (test)')})
        p, data, _ = self.run_gate()
        self.assertNotIn(ALPHA, eins(data))
        self.assertIn('events removed as wrong 1', p.stdout)
        _, data, _ = self.run_gate(today=NEXT_WEEK)
        a = by_ein(data['accounts'])[ALPHA]
        self.assertEqual([e['type'] for e in a['events']], ['sec_restructuring'])
        self.assertEqual(a['sentence'], ALPHA_SEC)
        self.assertEqual(a['leaving'], 0)

    def test_preview_shows_everything_marked(self):
        self.run_gate()
        client_files = {f.name: f.read_bytes() for f in self.box.out().iterdir() if f.is_file()}
        p = self.box.run('client_run.py', 'testco', '--preview')
        self.assertIn('PREVIEW', p.stdout)
        out = self.box.out(preview=True)
        data = self.box.accounts(preview=True)
        self.assertEqual(eins(data), ORDER)
        self.assertTrue(data['preview'])
        self.assertTrue(all(a['cleared'] is False for a in data['accounts']))
        self.assertEqual(data['files']['csv'], 'indux-pipeline-testco-2026-12-14-preview.csv')
        msg = email.message_from_bytes((out / 'digest.eml').read_bytes(), policy=email.policy.default)
        self.assertTrue(msg['Subject'].startswith('PREVIEW, NOT FOR SENDING: '))
        html_doc = (out / 'digest.html').read_text(encoding='utf-8')
        self.assertIn('Team preview: this includes accounts still in review. Do not send it.', html_doc)
        self.assertIn('in review, not cleared to send', (out / 'digest.txt').read_text(encoding='utf-8'))
        self.assertEqual(self.box.query_state('SELECT count(*) FROM delivery'), [(0,)])
        self.assertEqual({f.name: f.read_bytes() for f in self.box.out().iterdir() if f.is_file()}, client_files,
                         "a preview never replaces the client's files")

    def test_packet_is_blind_and_guarded(self):
        """review.py packet: no earlier verdicts or reviewer names, template cells can't run as formulas, and the filled
        template records as it is"""
        keys = self._keys_after_run()
        self.box.verdicts('Reviewer A', {k: 'ok' for k in keys})
        self.box.run('review.py', 'packet', 'testco')
        folder = self.box.out() / 'review'
        md = (folder / f'packet_{TODAY}.md').read_text(encoding='utf-8')
        self.assertNotIn('Reviewer A', md)
        self.assertIn('Blind review', md)
        template = folder / 'verdicts_template.csv'
        rows = list(csv.DictReader(io.StringIO(template.read_text(encoding='utf-8'))))
        self.assertEqual(sorted(r['key'] for r in rows), keys)
        self.assertEqual({r['verdict'] for r in rows}, {''})
        for r in rows:
            for v in r.values(): self.assertFalse(v.startswith(FORMULA_START), v)
        self.assertIn("'=1+2 Corp", {r['company'] for r in rows})
        filled = self.box.base / 'filled.csv'
        with open(filled, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, list(rows[0]))
            w.writeheader()
            w.writerows(dict(r, verdict='ok') for r in rows)
        self.box.record(filled, 'Reviewer B')      # pinned to REVIEWED_AT: the run replays TODAY (failed from December 17 on)
        _, data, _ = self.run_gate()
        self.assertEqual(eins(data), ORDER)

    def test_record_checks_the_whole_file(self):
        """review.py record writes nothing when any line is bad"""
        ledger = self.box.ledger
        bad = [{'E:123': 'ok'}, {event_key(ALPHA, 'warn_closure'): 'maybe'}, {event_key(ALPHA, 'warn_closure'): 'wrong'},
               {'P:900000001-501:25': 'ok'}]
        for verdicts in bad:
            with self.subTest(verdicts=verdicts):
                with self.assertRaises(AssertionError):
                    self.box.verdicts('A', dict({plan_key(ALPHA): 'ok'}, **verdicts))
                self.assertFalse(ledger.exists() and ledger.read_text(encoding='utf-8').count('\n') > 1)
        p = self.box.base / 'with_reviewer.csv'
        p.write_text('key,reviewer,verdict,note\n' + plan_key(ALPHA) + ',Someone,ok,\n', encoding='utf-8')
        r = self.box.run('review.py', 'record', p, '--reviewer', 'A', expect=1)
        self.assertIn('reviewer column', r.stderr)
        clean = self.box.base / 'clean.csv'
        clean.write_text('key,verdict,note\n' + plan_key(ALPHA) + ',ok,\n', encoding='utf-8')
        for name in ('../etc', '', '-A'):
            with self.subTest(reviewer=name):
                self.box.run('review.py', 'record', clean, '--reviewer', name, expect=1)
        self.assertFalse(ledger.exists())
        self.box.run('review.py', 'record', clean, '--reviewer', 'A')
        self.assertEqual(len(ledger.read_text(encoding='utf-8').splitlines()), 2)


class Delivery(unittest.TestCase):
    """--deliver records the delivered accounts per day; the next week marks them new, updated or repeat"""

    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('deliver')
        box.client()
        cls.p1 = box.run('client_run.py', 'testco', '--deliver')
        cls.rows1 = box.query_state('SELECT client, run, ein, rank, kind FROM delivery ORDER BY run, rank')
        cls.p2 = box.run('client_run.py', 'testco', '--deliver')
        cls.rows2 = box.query_state('SELECT client, run, ein, rank, kind FROM delivery ORDER BY run, rank')
        cls.today = box.accounts()
        cls.p3 = box.run('client_run.py', 'testco', '--deliver', today=NEXT_WEEK)
        cls.week2 = box.accounts()
        cls.digest2 = (box.out() / 'digest.txt').read_text(encoding='utf-8')
        cls.csv2 = box.csv_rows()
        cls.rows3 = box.query_state('SELECT run, ein, kind FROM delivery ORDER BY run, rank')
        cls.p4 = box.run('client_run.py', 'testco', '--deliver', today=NEXT_WEEK)
        cls.week2_again = box.accounts()
        cls.rows4 = box.query_state('SELECT run, ein, kind FROM delivery ORDER BY run, rank')

    def test_first_delivery(self):
        self.assertEqual(self.rows1, [('testco', TODAY, e, i, 'new') for i, e in enumerate(ORDER, 1)])
        self.assertIn('recorded delivery 2026-12-14: 6 accounts', self.p1.stdout)

    def test_same_day_rerun_is_idempotent(self):
        self.assertEqual(self.rows2, self.rows1)
        self.assertEqual({a['delivery'] for a in self.today['accounts']}, {'new'})
        self.assertEqual({a['first_seen'] for a in self.today['accounts']}, {TODAY})

    def test_next_week(self):
        kinds = {a['ein']: a['delivery'] for a in self.week2['accounts']}
        self.assertEqual(kinds, {ALPHA: 'updated', LATER: 'new', BETA: 'repeat', DELTA: 'repeat', EPSILON: 'repeat',
                                 GAMMA: 'repeat', FORMULA: 'repeat'})
        A = by_ein(self.week2['accounts'])
        self.assertEqual(A[ALPHA]['first_seen'], TODAY)
        self.assertEqual(A[LATER]['first_seen'], NEXT_WEEK)
        self.assertEqual(self.week2['counts'], dict(delivered=7, new=1, updated=1, repeat=5, pending_review=0, suppressed=0))
        self.assertEqual([r for r in self.rows3 if r[0] == NEXT_WEEK and r[1] == ALPHA][0][2], 'updated')
        self.assertEqual(len([r for r in self.rows3 if r[0] == NEXT_WEEK]), 7)

    def test_next_week_rerun_is_idempotent(self):
        self.assertEqual(self.rows4, self.rows3)
        self.assertEqual({a['ein']: a['delivery'] for a in self.week2_again['accounts']},
                         {a['ein']: a['delivery'] for a in self.week2['accounts']})

    def test_digest_sections(self):
        d = self.digest2
        self.assertIn('NEW THIS WEEK (1)', d)
        self.assertIn('STILL OPEN (1): new signals on accounts you already have', d)
        self.assertIn(f'New: {ALPHA_SEC} Also: {ALPHA_SENTENCE}', d)
        self.assertIn('Later Arrival Inc, Austin, TX', d)
        self.assertNotIn('Beta Foods', d, 'a repeat account is not listed again')
        self.assertIn('7 accounts are in your dashboard', d)

    def test_csv_newness(self):
        col = {r['EIN']: r['New this week'] for r in self.csv2}
        self.assertEqual((col[ALPHA], col[LATER], col[BETA]), ('New signal', 'Yes', 'No'))


class Statuses(unittest.TestCase):
    """the client's statuses (client state DB): Won and Not a fit hide an account, Meeting and Won teach the fit score"""

    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('status')
        box.client()
        box.set_status(BETA, 'Not a fit', '2026-12-10T09:00:00Z')
        box.set_status(DELTA, 'won', '2026-12-11T09:00:00Z')                 # any case
        box.set_status(GAMMA, 'Not a fit', '2026-12-11T09:00:00Z')
        box.set_status(GAMMA, 'Contacted', '2026-12-12T09:00:00Z')           # the latest status wins
        box.set_status(EPSILON, 'Meeting', '2026-12-12T10:00:00Z')
        box.set_status(FORMULA, 'Not a fit', '2026-12-20T09:00:00Z')         # set after TODAY: a replay of TODAY ignores it
        box.set_status(ALPHA, 'Contacted', '2026-12-13T09:00:00Z', slug='otherco')   # another client's status
        cls.p = box.run('client_run.py', 'testco')
        cls.data = box.accounts()
        cls.A = by_ein(cls.data['accounts'])
        cls.txt = (box.out() / 'digest.txt').read_text(encoding='utf-8')

    def test_suppressed(self):
        self.assertEqual(eins(self.data), [ALPHA, EPSILON, GAMMA, FORMULA])
        self.assertEqual(self.data['counts']['suppressed'], 2)

    def test_statuses_shown(self):
        self.assertEqual(self.A[GAMMA]['status'], 'Contacted')
        self.assertEqual(self.A[GAMMA]['status_at'], '2026-12-12T09:00:00Z')
        self.assertEqual(self.A[EPSILON]['status'], 'Meeting')
        self.assertEqual(self.A[ALPHA]['status'], 'New', "another client's status never leaks")
        self.assertEqual(self.A[FORMULA]['status'], 'New')
        self.assertIn('your status: Contacted', self.txt)

    def test_meeting_and_won_are_learned(self):
        """EPSILON (Meeting) and DELTA (Won, so hidden) become reference customers. ALPHA shares its industry (NAICS 3329)
        with EPSILON, and its funding label and insurer with both: fit 0.30 x 1/2 + 0.10 + 0.15 = 40, so
        score 40 + 20 x log10(400)/3 + 20 x 0.40 = 65. EPSILON is compared with DELTA only (not itself):
        funding 0.10 + size band 0.20 + insurer 0.15 = 45, score 100 x (0.405 + 0.35 x log10(24)/3 + 0.09) = 66"""
        self.assertEqual(self.data['learned_customers'], 2)
        self.assertEqual(self.data['reference_customers'], 0)
        a = self.A[ALPHA]
        self.assertEqual((a['fit'], a['score']), (40, 65))
        self.assertEqual(a['fit_reasons'], ['same industry as 1 of your 2 reference customers', 'same plan funding as 2 of your 2 reference customers',
                                            'shares an insurer with 2 of your 2 reference customers'])
        self.assertEqual((self.A[EPSILON]['fit'], self.A[EPSILON]['score']), (45, 54))   # 40 x 0.9 + 20 x log10(24)/3 + 20 x 0.45
        self.assertEqual(self.A[GAMMA]['fit'], 45)

    def test_meeting_alone(self):
        """with only EPSILON learned: ALPHA fit 0.30 + 0.10 + 0.15 = 55, score 86; EPSILON has no one to compare with (neutral)"""
        box = support.Sandbox('meeting')
        box.client()
        box.set_status(EPSILON, 'Meeting', '2026-12-12T10:00:00Z')
        box.run('client_run.py', 'testco')
        A = by_ein(box.accounts()['accounts'])
        self.assertEqual((A[ALPHA]['fit'], A[ALPHA]['score']), (55, 68))   # 40 + 20 x log10(400)/3 + 20 x 0.55
        self.assertIsNone(A[EPSILON]['fit'])
        self.assertEqual(A[EPSILON]['score'], EXPECTED_SCORES[EPSILON])

    def test_later_status_counts_on_its_day(self):
        self.box.run('client_run.py', 'testco', today=NEXT_WEEK)
        self.assertNotIn(FORMULA, eins(self.box.accounts()))

    def test_newer_event_reopens(self):
        """a Not a fit account comes back when an event dated after the status arrives (ALPHA's SEC filing, December 18)"""
        box = support.Sandbox('reopen')
        box.client()
        box.set_status(ALPHA, 'Not a fit', '2026-12-10T09:00:00Z')
        box.run('client_run.py', 'testco')
        self.assertNotIn(ALPHA, eins(box.accounts()))
        box.run('client_run.py', 'testco', today=NEXT_WEEK)
        a = by_ein(box.accounts()['accounts'])[ALPHA]
        self.assertEqual(a['status'], 'Not a fit')


class ClientText(unittest.TestCase):
    """everything a client reads: HTML escaped, no em or en dashes, spreadsheet cells that can't run as formulas"""

    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('text')
        box.client(include_unmatched=True)
        box.run('client_run.py', 'testco', '--preview')                  # preview: the unmatched notice is in the outputs too
        cls.out = box.out(preview=True)
        cls.data = box.accounts(preview=True)
        cls.html = (cls.out / 'digest.html').read_text(encoding='utf-8')
        cls.txt = (cls.out / 'digest.txt').read_text(encoding='utf-8')
        cls.eml = (cls.out / 'digest.eml').read_bytes()
        cls.csv_text = (cls.out / cls.data['files']['csv']).read_text(encoding='utf-8')

    def test_digest_html_is_escaped(self):
        self.assertNotIn('<script', self.html.lower())
        self.assertIn('&lt;/script&gt;&lt;script&gt;alert(', self.html)
        self.assertIn('Gamma &amp; Sons Inc', self.html)
        self.assertIn('<title>PREVIEW, NOT FOR SENDING: Test Co &amp; Partners: 7 accounts to call this week</title>', self.html)
        self.assertNotIn('javascript:', self.html.lower())
        self.assertIn('<span style="white-space:nowrap">8&#8209;K</span>', self.html)

    def test_digest_text(self):
        self.assertIn('"</script><script>alert(\'x\')</script> Gamma & Sons, cuts 50 jobs, report"', self.txt)
        self.assertIn('8‑K', self.txt)

    def test_no_dashes_anywhere(self):
        for name, text in [('digest.html', self.html), ('digest.txt', self.txt), ('CSV', self.csv_text)]:
            with self.subTest(file=name):
                self.assertEqual(support.dashes_in(text), [])
        for s in support.strings(self.data):
            self.assertEqual(support.dashes_in(s), [], s)
        msg = email.message_from_bytes(self.eml, policy=email.policy.default)
        for part in msg.walk():
            if part.get_content_maintype() == 'text':
                self.assertEqual(support.dashes_in(part.get_content()), [])
        self.assertEqual(support.dashes_in(str(msg['Subject'])), [])

    def test_hostile_title_kept_as_data(self):
        g = by_ein(self.data['accounts'])[GAMMA]
        self.assertEqual(g['events'][0]['title'], '</script><script>alert("x")</script> Gamma & Sons, cuts 50 jobs, report')
        self.assertEqual(g['events'][0]['url'], support.HOSTILE_URL, 'stored as published; the dashboard decides what becomes a link')

    def test_eml_is_a_draft_of_the_same_digest(self):
        msg = email.message_from_bytes(self.eml, policy=email.policy.default)
        self.assertEqual((msg['From'], msg['To'], msg['X-Unsent']), ('xperience@indux.studio', 'TO_BE_CONFIRMED', '1'))
        self.assertEqual(msg.get_body(('html',)).get_content().replace('\r\n', '\n'), self.html)
        self.assertEqual(msg.get_body(('plain',)).get_content().replace('\r\n', '\n'), self.txt)

    def test_eml_bytes_are_stable(self):
        self.box.run('client_run.py', 'testco', '--preview')
        self.assertEqual((self.out / 'digest.eml').read_bytes(), self.eml)

    def test_csv_formula_guard(self):
        rows = list(csv.reader(io.StringIO(self.csv_text)))
        self.assertEqual(rows[0], client_run.CSV_COLS)
        for r in rows[1:]:
            for v in r:
                self.assertFalse(v.startswith(FORMULA_START), f'cell {v!r} would run as a formula')
        f = {r[0]: r for r in rows[1:]}[FORMULA]
        self.assertEqual(f[1], "'=1+2 Corp")
        col = {k: i for i, k in enumerate(client_run.CSV_COLS)}
        self.assertTrue(f[col['Firms paid on plan']].startswith("'@"), f[col['Firms paid on plan']])
        self.assertEqual(f[col['Why now']], 'Filed an SEC 8-K on December 7 reporting a completed acquisition or disposition of assets (Item 2.01).',
                         'the CSV uses a plain hyphen in 8-K')

    def test_cell(self):
        for raw, want in [('=SUM(A1:A9)', "'=SUM(A1:A9)"), ('+1', "'+1"), ('-1', "'-1"), ('@x', "'@x"), ('\tx', "'\tx"),
                          ('\rx', "'\rx"), ('ok', 'ok'), ('', ''), (5, 5), (-5, -5), (None, None)]:
            with self.subTest(raw=raw):
                self.assertEqual(client_run.cell(raw), want)

    def test_csv_sources_are_web_links(self):
        """BUG (client_run.crm_csv): the 'Sources' column copies every event URL as published, so a feed item's
        'javascript:' link reaches the client's CRM. The dashboard (okUrl) and its own CSV export keep http(s) only."""
        for r in csv.DictReader(io.StringIO(self.csv_text)):
            for u in filter(None, r['Sources'].split(' | ')):
                self.assertRegex(u, r'^https?://')

    def test_unmatched_city_has_no_dashes(self):
        """the city of an unmatched WARN notice comes straight from the state's file; it goes through nodash() too"""
        box = support.Sandbox('dashcity')
        box.add_events(support._warn('warn:ZETA FICTIONAL MILLS', '2026-12-09', '2027-01-20', 'warn_layoff', 60, 'Layoff',
                                     'Wilkes–Barre, PA', 'PA', 'Wilkes–Barre', 'Zeta Fictional Mills', conf='unmatched',
                                     source='Pennsylvania Department of Labor and Industry WARN notices',
                                     url='https://www.pa.gov/warn.html'))
        box.client(include_unmatched=True)
        box.run('client_run.py', 'testco', '--preview')
        z = by_ein(box.accounts(preview=True)['accounts'])['warn:ZETA FICTIONAL MILLS']
        self.assertEqual(z['city'], 'Wilkes-Barre')
        self.assertEqual(support.dashes_in((box.out(preview=True) / 'digest.txt').read_text(encoding='utf-8')), [])
        for s in support.strings(box.accounts(preview=True)):
            self.assertEqual(support.dashes_in(s), [], s)

    def test_impossible_effective_date_not_stated_as_fact(self):
        """BUG (no date sanity check in the WARN readers, build_graph.py or client_run.py): Indiana's own page lists Cummins
        Inc, Whitestown, notice 5/1/2026 and effective 7/31/2020 (a typo). The client sentence then says the site 'closed
        on July 31, 2020'. An effective date years before the notice should be flagged, not stated."""
        box = support.Sandbox('baddate')
        box.add_events(support._warn(OLD, '2026-05-01', '2020-07-31', 'warn_closure', 59, 'Closure', '', 'IN', 'Whitestown',
                                     'Old News Inc', source='Indiana DWD WARN notices', url='https://www.in.gov/dwd/warn.pdf'))
        box.client()
        box.run('client_run.py', 'testco', today='2026-05-10')
        a = by_ein(box.accounts()['accounts'])[OLD]
        self.assertNotIn('2020', a['sentence'])


if __name__ == '__main__':
    unittest.main()
