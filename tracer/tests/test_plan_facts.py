"""The Form 5500 plan facts behind every account (14 Dec 2026, after the blind reviews of the When accounts on 13 Dec):
which plan is the employer's current medical plan, which Schedule A contracts are insured medical, and the funding label.

Each fixture copies the shape and the figures of a case both reviewers found (verify/REVIEW_GUIDE.md), under made-up names and
EINs (91000xxxx, 92000xxxx). Three layers:
- data/build_history.py: contract_kind() on single Schedule A rows, and build() on tiny DOL zips made here;
- tracer/build_graph.py: its plan rules as functions (read from the file without running it, like test_text.py does), then
  the script itself on a two-year extract and the New York WARN fixture, then client_run.py on the graph it builds.
Nothing reads the real data/hist, tracer.db or DOL files, and nothing uses the network."""
import ast, contextlib, csv, importlib.util, io, json, re, shutil, sqlite3, sys, tempfile, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import support  # noqa: E402  (sets the test settings and the offline guard before common is imported)

BH_PATH = support.PIPE / 'data' / 'build_history.py'
NY_FIXTURE = support.FIXTURES / 'warn' / 'ny' / 'ny_warn_list.csv'
PARTLY = 'partly insured on the filing'
INSURED = 'insured contract on file'
SELF = 'stop-loss on file (self-funded, verify contract)'


def load_build_history():
    spec = importlib.util.spec_from_file_location('build_history_under_test', BH_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def graph_rules():
    """the plan rules of build_graph.py as functions, without running the script (it builds the graph at import)"""
    tree = ast.parse((support.TRACER / 'build_graph.py').read_text(encoding='utf-8'))
    names = {'FUND_OVERRIDE', 'SIDE_CODES', 'SIDE_TEXT', 'RETIREE_RE', 'ACTIVES_RE', 'FSA_RE', 'EAP_RE', 'LIMITED_RE', 'COVER_RE',
             'BROKER_WORDS', 'NOT_BROKER', 'NOT_BROKER_ROLE', 'GROUP_PLAN', 'SIGNER_OK', 'NOT_PERSON'}
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in
            {'fund', 'medical', 'own_words', 'side_plan', 'dental_only', 'newest_records', 'current_plan', 'plan_name',
             'people_shown', 'short_year', 'broker_like', 'paid_broker', 'year_start', 'signer', 'phone'}
            or isinstance(n, ast.Assign) and any(getattr(t, 'id', None) in names for t in n.targets)]
    import common, datetime
    ns = {'re': re, 'datetime': datetime, 'nodash': common.nodash}
    exec(compile(ast.Module(body=keep, type_ignores=[]), 'build_graph.py', 'exec'), ns)
    return ns


# ---------------------------------------------------------------------------------------------------------------------------
# data/build_history.py: which Schedule A contracts are insured medical
# ---------------------------------------------------------------------------------------------------------------------------
BOXES = ('HEALTH', 'DENTAL', 'VISION', 'LIFE_INSUR', 'TEMP_DISAB', 'LONG_TERM_DISAB', 'DRUG', 'STOP_LOSS', 'HMO', 'PPO', 'INDEMNITY', 'OTHER')


def sched_a(ack, carrier, persons, ticks, premium, other='', contract='', frm='2025-01-01', to='2025-12-31', claims=''):
    """one F_SCH_A row; the premium goes on line 10a"""
    r = {'ACK_ID': ack, 'INS_CARRIER_NAME': carrier, 'INS_CONTRACT_NUM': contract, 'INS_PRSN_COVERED_EOY_CNT': str(persons),
         'WLFR_TYPE_BNFT_OTH_TEXT': other, 'WLFR_PREMIUM_RCVD_AMT': '', 'WLFR_TOT_EARNED_PREM_AMT': '0',
         'WLFR_TOT_CHARGES_PAID_AMT': str(premium), 'WLFR_CLAIMS_PAID_AMT': claims, 'INS_POLICY_FROM_DATE': frm,
         'INS_POLICY_TO_DATE': to, 'INS_BROKER_COMM_TOT_AMT': '0', 'INS_BROKER_FEES_TOT_AMT': '0'}
    for b in BOXES: r[f'WLFR_BNFT_{b}_IND'] = '1' if b in ticks else ''
    return r


class ContractKind(unittest.TestCase):
    """contract_kind(): a contract counts as insured medical only when its health box is ticked and it is not dental or vision
    only, empty, or a limited plan (telemedicine, EAP, accident, prepaid dental) priced like one"""

    @classmethod
    def setUpClass(cls):
        cls.bh = load_build_history()

    def kind(self, *a, **k):
        return self.bh.contract_kind(sched_a('X', *a, **k))

    def test_round_seven_contracts(self):
        """December 18, round seven: medical filed with every box blank (J&J's Kaiser, HMSA, Cigna International), stop-loss
        written under Other (CTDI's Sun Life 'STOP LOSS SPECIFIC ONLY'), Magellan behavioral cover and retiree drug carriers"""
        self.assertEqual(self.kind('KAISER OF CALIFORNIA', 913, set(), 12993086), 'medical')
        self.assertEqual(self.kind('CIGNA INTERNATIONAL', 452, set(), 3149594), 'medical')
        self.assertIsNone(self.kind('CIGNA INTERNATIONAL DENTAL', 379, set(), 207860), 'a dental carrier name stays out')
        self.assertIsNone(self.kind('DELTA DENTAL', 45171, set(), 57404775), 'not a medical carrier')
        self.assertIsNone(self.kind('KAISER OF CALIFORNIA', 913, set(), 300000), 'priced below medical')
        self.assertIsNone(self.kind('SUN LIFE ASSURANCE COMPANY OF CANADA', 4585, {'OTHER'}, 1506857, other='STOP LOSS SPECIFIC ONLY'))
        self.assertTrue(self.bh.stop_loss(sched_a('X', 'SUN LIFE', 4585, {'OTHER'}, 1506857, other='STOP LOSS SPECIFIC ONLY')))
        self.assertEqual(self.kind('MAGELLAN HEALTH', 4500, {'HEALTH'}, 150000), 'limited')
        self.assertEqual(self.kind('ELIXIR', 415, {'HEALTH'}, 643516), 'limited')

    def test_dental_hmo_is_not_medical(self):
        # United Concordia on the Kimberly-Clark plan and Kaiser Foundation Health Plan of the Northwest on Intel's: dental and
        # HMO ticked, no health box
        self.assertEqual(self.kind('UNITED CONCORDIA INSURANCE COMPANY', 278, {'DENTAL', 'HMO'}, 288930), 'dv')
        self.assertEqual(self.kind('KAISER FOUNDATION HEALTH PLAN OF THE NORTHWEST', 8946, {'DENTAL', 'HMO'}, 8191344), 'dv')
        self.assertEqual(self.kind('DELTA DENTAL OF CALIFORNIA', 7172, {'HEALTH'}, 1518967), 'dv')        # named dental

    def test_telemedicine_eap_and_limited_plans(self):
        cases = [   # carrier, persons, boxes, premium, other benefit text: each seen on a reviewed plan
            ('TELADOC, INC.', 166, {'HEALTH', 'OTHER'}, 10059, 'TELEMEDICINE'),                         # Eclipse
            ('RELIANCE STANDARD LIFE INSURANCE COMPANY', 200, {'HEALTH', 'DRUG'}, 109910, ''),           # Eclipse, $550 a person
            ('RELIANCE STANDARD LIFE INSURANCE COMPANY', 210, {'HEALTH', 'OTHER'}, 49255, 'ACCIDENT INSURANCE'),
            ('CIGNA HEALTH AND LIFE INSURANCE COMPANY', 6750, {'HEALTH', 'DENTAL', 'DRUG', 'HMO', 'OTHER'}, 2202723, 'PREPAID DENTAL'),
            ('KEPRO', 212, {'HEALTH', 'OTHER'}, 5959, 'EAP'),                                             # Servatron's EAP
        ]
        for carrier, persons, boxes, prem, other in cases:
            with self.subTest(carrier=carrier, other=other):
                self.assertEqual(self.kind(carrier, persons, boxes, prem, other), 'limited')

    def test_empty_contract(self):
        # MetLife 'health' on Intel's plan: no one covered, no premium
        self.assertEqual(self.kind('METROPOLITAN LIFE INSURANCE COMPANY', 0, {'HEALTH'}, 0), 'empty')

    def test_medical_contracts_stay_medical(self):
        cases = [
            ('AETNA LIFE INSURANCE COMPANY', 40, {'HEALTH', 'DENTAL', 'VISION', 'DRUG', 'PPO'}, 296773, ''),
            ('KAISER FOUNDATION HEALTH PLAN REGION CA', 126, {'HEALTH'}, 931782, ''),
            ('SENTARA HEALTH INSURANCE COMPANY', 20, {'HEALTH', 'OTHER'}, 168215, 'HOSPITALIZATION'),    # $8,411 a person
            # a low premium alone never makes a medical carrier's contract limited: Anthem's PPO on Haynes Furniture reported
            # $11,545 for 146 people on its 2025 filing ($1.35M for 183 in 2024); both reviewers passed it as insured medical
            ('ANTHEM HEALTH PLANS OF VIRGINIA DBA ANTHEM BCBS', 146, {'HEALTH', 'DENTAL', 'VISION', 'PPO', 'INDEMNITY'}, 11545, ''),
        ]
        for carrier, persons, boxes, prem, other in cases:
            with self.subTest(carrier=carrier):
                self.assertEqual(self.kind(carrier, persons, boxes, prem, other), 'medical')

    def test_stop_loss_and_other_cover_are_not_health_contracts(self):
        # Dole's Anthem contract 174140 on its 2025 filing: stop-loss, indemnity and other ticked
        self.assertIsNone(self.kind('ANTHEM BLUE CROSS LIFE AND HEALTH INSURANCE COMPANY', 325, {'STOP_LOSS', 'INDEMNITY', 'OTHER'}, 2524880))
        self.assertIsNone(self.kind('RELIANCE STANDARD LIFE INSURANCE COMPANY', 671, {'LIFE_INSUR'}, 275366))

    def test_premium_is_annualised(self):
        # $900 for 3 months and 2 people: $1,800 a year each, limited; $1,500 for 1 month: $9,000 a year each, medical
        self.assertEqual(self.kind('METROPOLITAN LIFE INSURANCE COMPANY', 2, {'HEALTH'}, 900, frm='2025-10-01', to='2025-12-31'), 'limited')
        self.assertEqual(self.kind('METROPOLITAN LIFE INSURANCE COMPANY', 2, {'HEALTH'}, 1500, frm='2025-12-01', to='2025-12-31'), 'medical')


# ---------------------------------------------------------------------------------------------------------------------------
# data/build_history.py: build() on tiny DOL zips
# ---------------------------------------------------------------------------------------------------------------------------
def f5500(ack, ein, pn, sponsor, plan, codes, boy, active, active_boy, py='2025-01-01', gen=1, trust=0, ins=1, amended=0, final=0):
    return {'ACK_ID': ack, 'SPONS_DFE_EIN': ein, 'SPONS_DFE_PN': pn, 'SPONSOR_DFE_NAME': sponsor, 'PLAN_NAME': plan,
            'TYPE_WELFARE_BNFT_CODE': codes, 'TYPE_PLAN_ENTITY_CD': '2', 'TOT_PARTCP_BOY_CNT': str(boy),
            'TOT_ACTIVE_PARTCP_CNT': '' if active is None else str(active), 'TOT_ACT_PARTCP_BOY_CNT': '' if active_boy is None else str(active_boy),
            'FORM_PLAN_YEAR_BEGIN_DATE': py, 'SHORT_PLAN_YR_IND': '0', 'AMENDED_IND': str(amended), 'FINAL_FILING_IND': str(final),
            'INITIAL_FILING_IND': '0', 'BENEFIT_GEN_ASSET_IND': str(gen), 'BENEFIT_TRUST_IND': str(trust), 'BENEFIT_INSURANCE_IND': str(ins),
            'FUNDING_INSURANCE_IND': str(ins), 'SPONS_DFE_LOC_US_STATE': 'WI', 'SPONS_DFE_LOC_US_CITY': 'NEENAH', 'SPONS_DFE_LOC_US_ZIP': '54957',
            'BUSINESS_CODE': '339900', 'COLLECTIVE_BARGAIN_IND': '0', 'ADMIN_NAME_SAME_SPON_IND': '1', 'LAST_RPT_SPONS_EIN': '',
            'LAST_RPT_PLAN_NUM': '', 'LAST_RPT_SPONS_NAME': ''}


def write_zip(folder, kind, year, rows):
    cols = list(dict.fromkeys(k for r in rows for k in r)) or ['ACK_ID']
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for r in rows: w.writerow(r)
    with zipfile.ZipFile(folder / f'{kind}_{year}_Latest.zip', 'w') as z:
        z.writestr(f'f_{kind.lower()}_{year}_latest.csv', buf.getvalue())


class Extract(unittest.TestCase):
    """build() keeps what build_graph.py needs to pick the plan and label its funding"""

    @classmethod
    def setUpClass(cls):
        cls.bh = load_build_history()
        ford = [('HEALTH ALLIANCE PLAN', 7251), ('BLUE CROSS BLUE SHIELD OF KANSAS CITY', 6957), ('PRIORITY HEALTH', 2382),
                ('BLUECROSS BLUESHIELD OF ILLINOIS', 575), ('UNIVERA HEALTHCARE', 300), ('KAISER FOUNDATION HEALTH PLAN, INC.', 29)]
        cls.tmp = Path(tempfile.mkdtemp(prefix='extract-', dir=support.SESSION))
        raw, out = cls.tmp / 'raw', cls.tmp / 'hist'
        raw.mkdir()
        write_zip(raw, 'F_5500', 2025, [
            # the Kimberly-Clark shape: 34,809 participants, 11,661 active, insured medical for 28 people
            f5500('A1', '920000001', '590', 'KC SHAPE CORPORATION', 'KC SHAPE CORPORATION HEALTH AND WELFARE BENEFIT PLAN',
                  '4A4B4D4E4F4H4I4L4Q', 34809, 11661, 12349),
            # the Dole shape: a stop-loss contract that ticks no health box this year
            f5500('A2', '920000002', '501', 'DOLE SHAPE, LLC', 'DOLE SHAPE, LLC HEALTH AND WELFARE PLAN', '4A4B4D4E4F4H4I4L4Q', 881, 652, 671),
            # the active line left blank
            f5500('A3', '920000003', '501', 'BLANK LINE INC', 'BLANK LINE INC HEALTH PLAN', '4A', 300, None, None),
            # the Starbucks shape: the 2025 dataset holds two amended returns for old plan years; the later one is kept
            f5500('A4', '920000004', '506', 'STARBUCKS SHAPE CORP', 'STARBUCKS SHAPE CORP WELFARE BENEFITS PLAN', '4A4B4D4E4G4H4L4Q',
                  245365, 258086, 245365, py='2021-10-01', amended=1),
            f5500('A5', '920000004', '506', 'STARBUCKS SHAPE CORP', 'STARBUCKS SHAPE CORP WELFARE BENEFITS PLAN', '4A4B4D4E4G4H4L4Q',
                  257450, 230825, 257450, py='2022-10-01', amended=1),
            # the Eclipse shape: telemedicine and limited contracts only
            f5500('A6', '920000006', '506', 'ECLIPSE SHAPE, LLC', 'ECLIPSE SHAPE, LLC HEALTH AND WELFARE PLAN', '4A4B4D4E4F4G4H4L', 2411, 3332, 2407),
            # the Haynes shape: insurance only, Anthem PPO reported at a low premium plus Sentara
            f5500('A7', '920000007', '506', 'HAYNES SHAPE COMPANY', 'HAYNES SHAPE COMPANY EMPLOYEE BENEFITS PLAN', '4A4B4D4E4F4G4H4Q',
                  363, 354, 363, gen=0),
            # the Ford hourly shape: six insured medical carriers
            f5500('A8', '920000008', '520', 'FORD SHAPE COMPANY', 'FORD SHAPE COMPANY HOURLY MEDICAL PROGRAM', '4A4D4E', 56294, 55887, 56294),
        ])
        write_zip(raw, 'F_SCH_A', 2025, [
            sched_a('A1', 'BLUE CROSS BLUE SHIELD OF HAWAII', 1, {'HEALTH', 'HMO', 'PPO'}, 31314, contract='BCBSH1'),
            sched_a('A1', 'UNITED CONCORDIA INSURANCE COMPANY', 278, {'DENTAL', 'HMO'}, 288930, contract='UC278'),
            sched_a('A1', 'CIGNA HEALTH AND LIFE INSURANCE COMPANY', 27, {'HEALTH', 'DENTAL'}, 434880, contract='CG27'),
            sched_a('A2', 'ANTHEM BLUE CROSS LIFE AND HEALTH INSURANCE COMPANY', 325, {'STOP_LOSS', 'INDEMNITY', 'OTHER'}, 2524880,
                    other='ACCIDENT, CRITICAL ILLNESS, HOSPITAL IND', contract='174140'),
            sched_a('A2', 'KAISER FOUNDATION HEALTH PLAN INC', 55, {'HEALTH', 'DRUG', 'HMO'}, 707750, contract='231531'),
            sched_a('A2', 'KAISER FOUNDATION HEALTH PLAN INC', 15, {'HEALTH', 'DRUG', 'HMO'}, 152680, contract='605580'),
            sched_a('A6', 'TELADOC, INC.', 166, {'HEALTH', 'OTHER'}, 10059, other='TELEMEDICINE'),
            sched_a('A6', 'RELIANCE STANDARD LIFE INSURANCE COMPANY', 200, {'HEALTH', 'DRUG'}, 109910, contract='RS1'),
            sched_a('A7', 'ANTHEM HEALTH PLANS OF VIRGINIA DBA ANTHEM BCBS', 146, {'HEALTH', 'DENTAL', 'VISION', 'PPO', 'INDEMNITY'}, 11545, contract='043358'),
            sched_a('A7', 'SENTARA HEALTH INSURANCE COMPANY', 20, {'HEALTH', 'OTHER'}, 168215, other='HOSPITALIZATION', contract='70440'),
        ] + [sched_a('A8', name, n, {'HEALTH', 'HMO'}, n * 9000, contract=f'F{i}') for i, (name, n) in enumerate(ford)])
        write_zip(raw, 'F_SCH_A_PART1', 2025, [{'ACK_ID': 'A1', 'INS_BROKER_NAME': 'AON CONSULTING, INC.', 'INS_BROKER_COMM_PD_AMT': '1000',
                                                 'INS_BROKER_FEES_PD_AMT': '0', 'INS_BROKER_US_CITY': 'CHICAGO', 'INS_BROKER_US_STATE': 'IL'}])
        write_zip(raw, 'F_SCH_C_PART1_ITEM2', 2025, [])
        cls.bh.RAW, cls.bh.OUT = raw, out
        with contextlib.redirect_stdout(io.StringIO()): cls.bh.build(2025)
        cls.plans = json.loads((out / '2025.json').read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_medical_carriers_and_persons_covered(self):
        p = self.plans['920000001-590']
        self.assertEqual(p['car'], ['Blue Cross Blue Shield Of Hawaii', 'Cigna Health And Life Insurance Company'])   # no United Concordia
        self.assertEqual(p['mp'], 28)
        self.assertEqual((p['l'], p['act'], p['ab']), (34809, 11661, 12349))
        self.assertEqual(p['wc'], '4A4B4D4E4F4H4I4L4Q')
        self.assertEqual(p['pnm'], 'KC SHAPE CORPORATION HEALTH AND WELFARE BENEFIT PLAN')
        self.assertEqual((p['sf'], p['sfk']), (1, 'g'))
        self.assertEqual(p['dvn'], 0)
        self.assertEqual(p['brk'], [['AON CONSULTING, INC.', 1000, 'Chicago', 'IL']])

    def test_stop_loss_keeps_its_contract_number(self):
        p = self.plans['920000002-501']
        self.assertEqual(p['sl'], ['Anthem Blue Cross Life And Health Insurance Company', '2025-01-01', '2025-12-31', 2524880, 325, 0, 0, 0, '174140'])
        self.assertEqual(p['hc'], ['231531', '605580'])          # this year the stop-loss contract ticks no health box
        self.assertEqual(p['car'], ['Kaiser Foundation Health Plan Inc'])
        self.assertEqual(p['mp'], 70)

    def test_blank_active_line_is_unknown_not_zero(self):
        p = self.plans['920000003-501']
        self.assertIsNone(p['act'])
        self.assertIsNone(p['ab'])
        self.assertEqual(p['l'], 300)

    def test_later_plan_year_kept_within_a_dataset(self):
        p = self.plans['920000004-506']
        self.assertEqual((p['py'], p['l'], p['amd']), ('2022-10-01', 257450, 1))

    def test_limited_contracts_leave_no_medical_carrier(self):
        p = self.plans['920000006-506']
        self.assertEqual(p['car'], [])
        self.assertIsNone(p['mp'])

    def test_four_largest_medical_carriers(self):
        # Ford's hourly plan: six insured medical carriers, about 17,500 people; reviewer B missed Priority Health in the list
        p = self.plans['920000008-520']
        self.assertEqual(p['car'], ['Blue Cross Blue Shield Of Kansas City', 'Bluecross Blueshield Of Illinois', 'Health Alliance Plan', 'Priority Health'])
        self.assertEqual(p['mp'], 17494)

    def test_low_premium_medical_contract_kept(self):
        p = self.plans['920000007-506']
        self.assertEqual(p['car'], ['Anthem Health Plans Of Virginia Dba Anthem Bcbs', 'Sentara Health Insurance Company'])
        self.assertEqual(p['mp'], 166)
        self.assertEqual(p['sf'], 0)


# ---------------------------------------------------------------------------------------------------------------------------
# tracer/build_graph.py: the rules as functions
# ---------------------------------------------------------------------------------------------------------------------------
def rec(sponsor, plan, py, l, act, wc='4A4B4D4E', ab='same', sfk='g', car=(), mp=None, sl=None, hc=(), fin=0, amd=0, st='NY',
        city='Albany', naics='541990', u=0, prev='', brk=()):
    """one plan record as data/build_history.py writes it"""
    return dict(n=sponsor, pnm=plan, wc=wc, st=st, c=city, zip='12207', naics=naics, py=py, l=l, act=act,
                ab=(l if act is not None else None) if ab == 'same' else ab, sf=1 if sfk else 0, sfk=sfk, ins=1, u=u, amd=amd, adm='',
                fin=fin, short=0, init=0, prev=prev, sl=sl, hc=list(hc), car=list(car), mp=mp, dv=0, dvn=0, bc=0, brk=list(brk), pv=[])


class SidePlans(unittest.TestCase):
    """side_plan(): plans that tick 4A (health) but are not the employer's medical plan"""

    @classmethod
    def setUpClass(cls):
        cls.ns = graph_rules()

    def side(self, sponsor, plan, **kw):
        kw.setdefault('act', 500)
        return self.ns['side_plan'](rec(sponsor, plan, '2025-01-01', kw.pop('l', 500), **kw))

    def test_reviewed_side_plans(self):
        cases = [
            # FedEx's plan 524: a pilots' health FSA, welfare code 4A only, no Schedule A
            ('FSA CORP', 'FSA CORP HEALTH CARE FLEXIBLE SPENDING ACCOUNT PLAN FOR PILOTS', dict(wc='4A'), 'fsa'),
            # Health Research's plan 506: a retiree trust, no active participants
            ('RETIREE RESEARCH, INC.', 'RETIREE RESEARCH, INC. POSTRETIREMENT HEALTH BENEFIT TRUST', dict(wc='4A4D4E4U', act=0, ab=0, sfk='gt'), 'retiree'),
            # Servatron's plan 503: an EAP whose only contract (Kepro) is limited
            ('EAP SHAPE, INC', 'EAP SHAPE, INC EAP PLAN', dict(wc='4A4Q'), 'eap'),
            # FedEx's plan 503: business travel accident cover
            ('FSA CORP', 'FSA CORP BUSINESS TRAVEL ACCIDENT PLAN', dict(wc='4A4L', sfk=''), 'limited'),
        ]
        for sponsor, plan, kw, want in cases:
            with self.subTest(plan=plan):
                self.assertEqual(self.side(sponsor, plan, **kw), want)

    def test_other_side_plans(self):
        cases = [
            ('A CORP', 'A CORP HEALTH REIMBURSEMENT ARRANGEMENT', dict(wc='4A'), 'fsa'),
            ('A CORP', 'A CORP EMPLOYEE ASSISTANCE PROGRAM', dict(wc='4A4Q'), 'eap'),
            ('A CORP', 'A CORP WORK INJURY BENEFIT PLAN', dict(wc='4A4F'), 'limited'),                  # Texas non-subscriber plan
            ('A CORP', 'A CORP RETIREE INACTIVE HEALTH AND WELFARE PLAN', dict(act=2), 'retiree'),
            ('A CORP', 'EMERITI RETIREE HEALTH PLAN FOR A COLLEGE', dict(wc='4A', act=553), 'retiree'),
            ('A CORP', 'A CORP GROUP HEALTH PLAN', dict(act=0, ab=500), 'inactive'),                    # no active participant at year end
            ('A CORP', 'A CORP GROUP HEALTH PLAN', dict(act=None, ab=0), 'inactive'),
        ]
        for sponsor, plan, kw, want in cases:
            with self.subTest(plan=plan, kw=kw):
                self.assertEqual(self.side(sponsor, plan, **kw), want)

    def test_medical_plans_pass(self):
        cases = [
            ('A CORP', 'A CORP EMPLOYEE BENEFIT PLAN (ACTIVE AND RETIREE)', dict(act=3427)),
            ('A CORP', 'A CORP RESTATED EMPLOYEE AND RETIREE WELFARE BENEFIT PLAN', dict()),
            ('A CORP', 'A CORP MEDICAL, DENTAL AND RETIREE LIFE BENEFITS PLAN FOR SALARIED EMPLOYEES', dict()),
            ('A CORP', 'A CORP FSA PLAN', dict(wc='4A4B4D4E4H4L', car=['Aetna Life'])),                    # a wrapper with insured medical
            ('A CORP', 'A CORP FLEXIBLE SPENDING ACCOUNT PLAN', dict(wc='4A4B4D4E4F4H4L4Q')),               # names other cover too
            ('A CORP', 'A CORP SELF FUNDED MEDICAL REIMBURSEMENT PLAN', dict(wc='4A', sl=['X', '', '', 1, 1, 0, 0, 0])),
            ('A CORP', 'A CORP MEDICAL AND EAP PLAN', dict(wc='4A4D4Q', car=['Cigna'])),
            ('A CORP', 'A CORP MEDICAL DENTAL LIFE ACCIDENTAL DEATH AND EMPLOYEE ASSISTANCE PLAN', dict(car=['Cigna'])),
            ('FLORIDA CANCER SPECIALISTS, LLC', 'FLORIDA CANCER SPECIALISTS, LLC', dict()),                # the sponsor's name, not the plan's
            ('ACCIDENT FUND HOLDINGS INC', 'ACCIDENT FUND HOLDINGS INC WELFARE PLAN', dict()),
            ('A CORP', 'A CORP GROUP HEALTH PLAN', dict(act=None, ab=None)),                              # active lines left blank
        ]
        for sponsor, plan, kw in cases:
            with self.subTest(plan=plan):
                self.assertEqual(self.side(sponsor, plan, **kw), '')

    def test_old_extract_has_no_side_plans(self):
        old = dict(n='OLD CORP', st='NY', c='Albany', zip='12207', naics='541990', py='2025-01-01', l=500, act=0, sf=1, ins=1, car=[], sl=None)
        self.assertEqual(self.ns['side_plan'](old), '')

    def test_plan_name_is_safe_in_flags(self):
        p = rec('A CORP', 'A CORP – RETIREE PLAN; ALL\x96 RETIREES', '2025-01-01', 500, 0)
        name = self.ns['plan_name'](p)
        self.assertNotIn(';', name)
        self.assertEqual(support.dashes_in(name), [])


class PlanChoice(unittest.TestCase):
    """newest_records() and current_plan(): the newest plan year of each plan, then the current medical plan of each EIN"""

    @classmethod
    def setUpClass(cls):
        cls.ns = graph_rules()

    def test_newest_plan_year_beats_a_later_dataset(self):
        # Starbucks: the 2025 dataset holds an amended return for plan year 2022; the newest is plan year 2024, in 2024's
        years = {2024: {'1-506': rec('S', 'S PLAN', '2024-10-01', 211247, 219580)},
                 2025: {'1-506': rec('S', 'S PLAN', '2022-10-01', 257450, 230825, amd=1)}}
        y, p = self.ns['newest_records'](years)['1-506']
        self.assertEqual((y, p['py'], p['l']), (2024, '2024-10-01', 211247))

    def test_same_plan_year_amendment_wins(self):
        years = {2024: {'1-501': rec('S', 'S PLAN', '2024-01-01', 900, 900)},
                 2025: {'1-501': rec('S', 'S PLAN', '2024-01-01', 950, 950, amd=1)}}
        self.assertEqual(self.ns['newest_records'](years)['1-501'][0], 2025)

    def test_current_then_medical_then_largest(self):
        pick = lambda *t: self.ns['current_plan'](list(t))[0]
        # Clorox: a July plan year not yet filed for 2025 is still current; the larger plan wins
        group = ('1-501', 2024, rec('C', 'C GROUP INSURANCE PLAN', '2024-07-01', 6051, 6000))
        caf = ('1-510', 2025, rec('C', 'C CAFETERIA PLAN', '2025-01-01', 294, 290))
        self.assertEqual(pick(group, caf), '1-501')
        # a plan whose newest plan year is a full year older is not current, however large
        stale = ('1-502', 2024, rec('C', 'C OLD PLAN', '2024-01-01', 9000, 9000))
        self.assertEqual(pick(stale, caf), '1-510')
        # medical cover on file (insured medical, stop-loss or employer funding) beats a larger insurance-only plan without it
        bare = ('1-520', 2025, rec('C', 'C GROUP PLAN', '2025-01-01', 5000, 5000, sfk=''))
        self.assertEqual(pick(bare, caf), '1-510')
        # a tie goes to the lower plan number (a cafeteria plan filed beside the medical plan, same head count)
        a = ('1-501', 2025, rec('C', 'C HEALTH & WELFARE BENEFIT PLAN', '2025-01-01', 607, 600))
        b = ('1-502', 2025, rec('C', 'C CAFETERIA PLAN', '2025-01-01', 607, 600))
        self.assertEqual(pick(b, a), '1-501')


class FundingLabels(unittest.TestCase):
    """fund(): 'insured contract on file' only when insured medical covers at least 80% of the active participants (or the
    plan is insurance only); never 'self-funded' without stop-loss on Schedule A"""

    @classmethod
    def setUpClass(cls):
        cls.ns = graph_rules()

    def label(self, **kw):
        return self.ns['fund'](dict(kw))

    def test_reviewers_partly_insured_cases(self):
        cases = [   # insured medical persons, active participants, all participants, funding boxes: the reviewers' figures
            (28, 11661, 34809, 'g'),          # Kimberly-Clark: BCBS Hawaii 1 and Cigna 27
            (62, 37660, 55750, 'g'),          # Intel: Aetna 40 and HMSA 22
            (17494, 55887, 56294, 'g'),       # Ford's hourly plan: HAP, BCBS Kansas City, Priority, BCBS Illinois, Univera, Kaiser
            (182, 40729, 32920, 'g'),         # Victoria's Secret: HMSA 123 and Triple-S 59
            (380, 19803, 19825, 'g'),         # Ecolab: Cigna 107, HMSA 163, MCS 110
            (60, 13947, 14212, 'g'),          # Qualcomm: UnitedHealthcare 60
            (6510, 311180, 296100, 'g'),      # TJX: regional HMOs
            (1210, 14311, 16744, 'g'),        # UNFI: Highmark and Kaiser
            (10, 2140, 2495, 'g'),            # The Children's Place: Kaiser Hawaii 1 and Triple-S 9
            (300, 15727, 34967, 'gt'),        # Prudential: Kaiser 300 (claims paid through a TPA)
        ]
        src = {'g': 'general assets', 'gt': 'general assets and a trust'}
        for mp, act, l, sfk in cases:
            with self.subTest(mp=mp, act=act):
                got = self.label(sl=None, sf=1, sfk=sfk, car=['Insurer'], mp=mp, act=act, l=l)
                self.assertEqual(got, f'{PARTLY}: insured medical covers about {mp:,} of {act:,} active participants; '
                                      f'benefits also paid from {src[sfk]} (no stop-loss filed)')
                self.assertNotIn('self-funded', got)
                self.assertEqual(support.dashes_in(got), [])

    def test_mostly_insured_and_insurance_only_stay_insured(self):
        self.assertEqual(self.label(sl=None, sf=1, sfk='g', car=['BCBS IL'], mp=621, act=450, l=462), INSURED)      # Heartland
        self.assertEqual(self.label(sl=None, sf=1, sfk='g', car=['X'], mp=800, act=1000, l=1000), INSURED)          # 80% exactly
        self.assertEqual(self.label(sl=None, sf=1, sfk='g', car=['X'], mp=799, act=1000, l=1000).split(':')[0], PARTLY)
        # insurance-only funding: nothing else can pay the benefits (Haynes: 166 of 354 took the medical cover)
        self.assertEqual(self.label(sl=None, sf=0, sfk='', car=['Anthem', 'Sentara'], mp=166, act=354, l=363), INSURED)

    def test_share_unknown_keeps_the_label(self):
        self.assertEqual(self.label(sl=None, sf=1, sfk='g', car=['X'], mp=None, act=1000, l=1000), INSURED)
        self.assertEqual(self.label(sl=None, sf=1, car=['X']), INSURED)                       # an extract from before 14 Dec

    def test_active_participants_fall_back(self):
        got = self.label(sl=None, sf=1, sfk='g', car=['X'], mp=10, act=None, ab=None, l=400)
        self.assertIn('about 10 of 400 active participants', got)

    def test_strict_stop_loss_labels_unchanged(self):
        weil = ['UHC of NY', '2025-01-01', '2025-12-31', 1220329, 1558, 0, 0, 0, 'UHIC600446']
        self.assertEqual(self.label(sl=weil, sf=1, sfk='g', car=['Cigna', 'Kaiser'], mp=69, act=1737, l=1819), SELF)
        self.assertEqual(self.label(sl=weil, sf=0, car=['Cigna']), 'stop-loss line on an insurance-only plan (likely insured)')
        self.assertEqual(self.label(sl=None, sf=1, car=[]), 'no insured medical contract on file')

    def test_dole_override_gone_and_rules_decide(self):
        self.assertNotIn('260130381-501', self.ns['FUND_OVERRIDE'])
        anthem = ['Anthem Blue Cross Life And Health Insurance Company', '2025-01-01', '2025-12-31', 2524880, 325, 0, 0, 0, '174140']
        # this year's row ticks stop-loss only; the 2024 filing ticked health on the same contract number
        self.assertEqual(self.label(sl=anthem, sf=1, sfk='g', car=['Kaiser'], hc=['174140', '231531']),
                         SELF + '; shares a contract with health cover')
        self.assertEqual(self.label(sl=anthem, sf=1, sfk='g', car=['Kaiser'], hc=['231531']), SELF)

    def test_self_funded_only_with_stop_loss_and_employer_funding(self):
        sl = ['X', '', '', 1, 1, 0, 0, 0, 'C1']
        for p in (dict(sl=None, sf=1, sfk='g', car=['X'], mp=1, act=100), dict(sl=None, sf=1, sfk='g', car=['X'], mp=100, act=100),
                  dict(sl=None, sf=0, car=['X'], mp=1, act=100), dict(sl=sl, sf=0), dict(sl=sl, sf=1), dict(sl=None, sf=1, car=[])):
            with self.subTest(p=p):
                self.assertEqual('self-funded' in self.label(**p), bool(p.get('sl') and p.get('sf')))


# ---------------------------------------------------------------------------------------------------------------------------
# tracer/build_graph.py run on a two-year extract, then client_run.py on its graph
# ---------------------------------------------------------------------------------------------------------------------------
STALE, PILOTS, FSA_ONLY, RETIREE, EAP = '910000001', '910000002', '910000003', '910000004', '910000005'
KC, DOLE, CVS, GROW, NEWPLAN, OLDFMT, TLC = '910000011', '910000019', '910000031', '910000032', '910000033', '910000041', '910000051'
RETIREE_PLAN = 'AVI FOODSYSTEMS, INC. POSTRETIREMENT HEALTH BENEFIT TRUST; RETIREES – ALL'
DOLE_SL = lambda health: ['Anthem Blue Cross Life And Health Insurance Company', '2025-01-01', '2025-12-31', 2524880, 325, 0, health, 0, '174140']

Y2024 = {
    f'{STALE}-506': rec('STARBUCKS SHAPE CORP', 'STARBUCKS SHAPE CORP WELFARE BENEFITS PLAN', '2024-10-01', 211247, 219580,
                        car=['Aetna Life Insurance Co.', 'Cigna Health And Life Insurance Company'], mp=75696, st='WA', city='Seattle'),
    f'{PILOTS}-527': rec('PILOTS SHAPE CORPORATION', 'PILOTS SHAPE CORPORATION GROUP HEALTH PLAN FOR PILOTS', '2024-06-01', 5867, 5230,
                         wc='4A4D4E', car=['Hawaii Medical Service Association'], mp=20, st='TN', city='Collierville'),
    f'{PILOTS}-528': rec('PILOTS SHAPE CORPORATION', 'PILOTS SHAPE CORPORATION RETIREE GROUP HEALTH PLAN FOR PILOTS', '2024-06-01', 944, 0,
                         wc='4A4D4E', st='TN', city='Collierville'),
    f'{DOLE}-501': rec('DOLE SHAPE, LLC', 'DOLE SHAPE, LLC HEALTH AND WELFARE PLAN', '2024-01-01', 929, 859, car=['Kaiser Foundation Health Plan Inc'],
                       mp=143, sl=DOLE_SL(1)[:3] + [2426842, 324, 0, 1, 0, '174140'], hc=['174140', '231531', '605580'], st='CA'),
    f'{CVS}-510': rec('CVS SHAPE CORP', 'THE CVS SHAPE WELFARE BENEFIT PLAN', '2024-06-01', 298847, 298716, st='RI'),
    f'{CVS}-513': rec('CVS SHAPE CORP', 'CVS SHAPE MEDICAL/DENTAL BENEFIT PLAN FOR RETIREES', '2024-01-01', 21198, 0, st='RI'),
    f'{GROW}-501': rec('GROWING CO', 'GROWING CO HEALTH PLAN', '2024-01-01', 400, 400),
    f'{NEWPLAN}-538': rec('NEW PLAN CORP', 'NEW PLAN CORP MEDICAL PLAN', '2024-01-01', 20267, 20460, fin=1, st='TX'),
}
Y2025 = {
    f'{STALE}-506': rec('STARBUCKS SHAPE CORP', 'STARBUCKS SHAPE CORP WELFARE BENEFITS PLAN', '2022-10-01', 257450, 230825, amd=1,
                        car=['Aetna Life Insurance Co.'], mp=93154, st='WA', city='Seattle'),
    f'{PILOTS}-524': rec('PILOTS SHAPE CORPORATION', 'PILOTS SHAPE CORPORATION HEALTH CARE FLEXIBLE SPENDING ACCOUNT PLAN FOR PILOTS',
                         '2025-01-01', 1327, 1256, wc='4A', st='TN', city='Collierville'),
    f'{PILOTS}-503': rec('PILOTS SHAPE CORPORATION', 'PILOTS SHAPE CORPORATION BUSINESS TRAVEL ACCIDENT PLAN', '2025-01-01', 5400, 5179,
                         wc='4A4L', sfk='', st='TN', city='Collierville'),
    f'{FSA_ONLY}-526': rec('FSA ONLY CORPORATION', 'FSA ONLY CORPORATION HEALTH CARE FLEXIBLE SPENDING ACCOUNT PLAN', '2025-01-01', 47435, 47845,
                           wc='4A', st='TN'),
    f'{RETIREE}-506': rec('AVI FOODSYSTEMS, INC.', RETIREE_PLAN, '2025-04-01', 590, 0, wc='4A4D4E4U', ab=0, sfk='gt', u=1, naics='722310'),
    f'{EAP}-503': rec('EAP SHAPE, INC', 'EAP SHAPE, INC EAP PLAN', '2022-03-01', 165, 212, wc='4A4Q', st='WA', city='Spokane'),
    f'{EAP}-504': rec('EAP SHAPE, INC', 'EAP SHAPE, INC CORE HMO MEDICAL PLAN', '2022-01-01', 108, 0, wc='4A', fin=1,
                      car=['Kaiser Foundation Health Plan Of Washington'], mp=148, st='WA', city='Spokane'),
    f'{KC}-590': rec('KC SHAPE CORPORATION', 'KC SHAPE CORPORATION HEALTH AND WELFARE BENEFIT PLAN', '2025-01-01', 34809, 11661, ab=12349,
                     wc='4A4B4D4E4F4H4I4L4Q', car=['Blue Cross Blue Shield Of Hawaii', 'Cigna Health And Life Insurance Company'], mp=28, st='WI'),
    f'{DOLE}-501': rec('DOLE SHAPE, LLC', 'DOLE SHAPE, LLC HEALTH AND WELFARE PLAN', '2025-01-01', 881, 652, car=['Kaiser Foundation Health Plan Inc'],
                       mp=70, sl=DOLE_SL(0), hc=['231531', '605580'], st='CA'),
    f'{CVS}-513': rec('CVS SHAPE CORP', 'CVS SHAPE MEDICAL/DENTAL BENEFIT PLAN FOR RETIREES', '2025-01-01', 19861, 0, st='RI'),
    f'{GROW}-501': rec('GROWING CO', 'GROWING CO HEALTH PLAN', '2025-01-01', 600, 600),
    f'{NEWPLAN}-640': rec('NEW PLAN CORP', 'NEW PLAN CORP HEALTH AND WELFARE PLAN', '2025-01-01', 65525, 25113, st='TX'),
    # an extract from before 14 Dec 2026: no welfare codes, no plan name, the active line read as 0
    f'{OLDFMT}-501': dict(n='OLD FORMAT INC', st='NY', c='Albany', zip='12207', naics='541990', py='2025-01-01', l=400, act=0, sf=1, ins=1,
                          u=0, amd=0, adm='', fin=0, short=0, init=0, prev='', sl=None, car=['Blue Cross'], bc=0, brk=[], pv=[]),
    f'{TLC}-501': rec('TL CANNON MANAGEMENT CORP.', 'TL CANNON MANAGEMENT CORP. HEALTH PLAN', '2025-01-01', 900, 880, car=['MVP'], mp=850,
                      naics='722511', city='West Nyack'),
}


class GraphBuild(unittest.TestCase):
    """build_graph.py on a two-year extract with the reviewers' shapes, and the New York WARN fixture"""

    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('planfacts')
        (box.hist / '2024.json').write_text(json.dumps({k: dict(v, ein=k.split('-')[0]) for k, v in Y2024.items()}))
        (box.hist / '2025.json').write_text(json.dumps({k: dict(v, ein=k.split('-')[0]) for k, v in Y2025.items()}))
        ny = box.cache / 'warn' / 'ny'
        ny.mkdir(parents=True)
        shutil.copy(NY_FIXTURE, ny / NY_FIXTURE.name)
        cls.out = box.run('build_graph.py', env={'TRACER_WARN_STATES': 'NY'}).stdout
        cls.c = sqlite3.connect(box.db)

    @classmethod
    def tearDownClass(cls):
        cls.c.close()

    def plan(self, ein):
        r = self.c.execute('select key, year, participants, active, plan_year_begin, fund, medical from plan where ein=?', (ein,)).fetchone()
        return r and dict(zip(('key', 'year', 'participants', 'active', 'plan_year_begin', 'fund', 'medical'), r))

    def company(self, ein):
        r = self.c.execute('select name, people, people_prev from company where ein=?', (ein,)).fetchone()
        return r and dict(zip(('name', 'people', 'people_prev'), r))

    def label(self, ein):
        return self.c.execute("select verdict, reason, source from label where kind='company' and key=?", (ein,)).fetchone()

    def test_newest_plan_year_not_newest_dataset(self):
        p = self.plan(STALE)
        self.assertEqual((p['key'], p['year'], p['plan_year_begin'], p['participants']), (f'{STALE}-506', 2024, '2024-10-01', 211247))
        self.assertEqual(self.company(STALE)['people'], 211247)
        self.assertIsNone(self.company(STALE)['people_prev'])       # the 2025 row is an older plan year: no comparison

    def test_fsa_accident_and_retiree_plans_passed_over(self):
        p = self.plan(PILOTS)
        self.assertEqual((p['key'], p['participants'], p['plan_year_begin']), (f'{PILOTS}-527', 5867, '2024-06-01'))

    def test_side_plans_only_leaves_no_plan(self):
        for ein, what in ((FSA_ONLY, 'a health FSA or HRA (FSA ONLY CORPORATION HEALTH CARE FLEXIBLE SPENDING ACCOUNT PLAN)'),
                          (EAP, 'an employee assistance plan (EAP SHAPE, INC EAP PLAN)'),
                          (RETIREE, 'a retiree plan (AVI FOODSYSTEMS, INC. POSTRETIREMENT HEALTH BENEFIT TRUST, RETIREES, ALL)')):
            with self.subTest(ein=ein):
                self.assertIsNone(self.plan(ein))
                self.assertEqual(self.company(ein)['people'], 0)
                verdict, reason, source = self.label(ein)
                self.assertEqual(verdict, 'review')
                self.assertEqual(reason, f"No current medical plan to show under this EIN. Its Form 5500 health plans on file: {what}. "
                                         "Check where the employees' medical plan is filed.")
                self.assertEqual(support.dashes_in(reason), [])
        self.assertIn('with no current medical plan: side plans only', self.out)

    def test_warn_match_on_retiree_only_employer_is_a_check(self):
        rows = self.c.execute('select title, confidence, flags, strength from event where ein=?', (RETIREE,)).fetchall()
        self.assertEqual(len(rows), 1)
        title, conf, flags, strength = rows[0]
        self.assertEqual(title, 'WARN: 45 closure permanent at 1 Saxon Drive Alfred, NY, 14802')
        self.assertEqual(conf, 'needs check')
        self.assertEqual(strength, 1.0)
        self.assertEqual(flags, 'check: no current medical plan to show under this EIN (side plans on file: '
                                'a retiree plan (AVI FOODSYSTEMS, INC. POSTRETIREMENT HEALTH BENEFIT TRUST, RETIREES, ALL))')
        self.assertTrue(all(f.strip().startswith('check') for f in flags.split(';')))      # client_run keeps it: soft flags only
        self.assertNotIn('layoff larger than plan', flags)                                 # no plan size to compare with

    def test_warn_match_on_employer_with_a_plan_unchanged(self):
        rows = self.c.execute('select confidence, flags from event where ein=?', (TLC,)).fetchall()
        self.assertEqual(rows, [('high', '')])

    def test_funding_labels(self):
        self.assertEqual(self.plan(KC)['fund'], f'{PARTLY}: insured medical covers about 28 of 11,661 active participants; '
                                                'benefits also paid from general assets (no stop-loss filed)')
        self.assertEqual(json.loads(self.plan(KC)['medical']), ['Blue Cross Blue Shield Of Hawaii', 'Cigna Health And Life Insurance Company'])
        self.assertEqual(self.plan(DOLE)['fund'], SELF + '; shares a contract with health cover')    # 2024's health tick, no override

    def test_plan_changes_compare_the_same_plan(self):
        # CVS: the welfare plan (2024 filing) is shown; the retiree plan is never compared with it
        p = self.plan(CVS)
        self.assertEqual((p['key'], p['participants']), (f'{CVS}-510', 298847))
        self.assertEqual(self.c.execute("select count(*) from event where ein=? and type in ('plan_growth', 'plan_shrink')", (CVS,)).fetchone()[0], 0)
        # the same plan grew from 400 to 600
        self.assertEqual(self.c.execute("select type, title from event where ein=? and type like 'plan%'", (GROW,)).fetchall(),
                         [('plan_growth', 'Plan grew from 400 to 600 participants')])
        self.assertEqual(self.company(GROW)['people_prev'], 400)
        # a new plan has no earlier filing of its own: no event (its predecessor filed a final return)
        self.assertEqual(self.plan(NEWPLAN)['key'], f'{NEWPLAN}-640')
        self.assertEqual(self.c.execute("select count(*) from event where ein=? and type like 'plan%'", (NEWPLAN,)).fetchone()[0], 0)
        self.assertIsNone(self.company(NEWPLAN)['people_prev'])

    def test_old_extract_still_builds(self):
        p = self.plan(OLDFMT)
        self.assertEqual((p['key'], p['fund']), (f'{OLDFMT}-501', INSURED))

    def test_summary_groups_partly_insured_labels(self):
        line = next(x for x in self.out.splitlines() if x.startswith('funding labels'))
        self.assertIn(f"('{PARTLY}', 3)", line)                  # KC shape, the 2024 Starbucks shape, the pilots' plan
        self.assertNotIn('11,661', line)


class ClientRunOnNewGraph(unittest.TestCase):
    """client_run.py on that graph: an employer with no plan to show keeps its WARN event, shows no plan facts, needs a check"""

    @classmethod
    def setUpClass(cls):
        cls.box = box = support.Sandbox('planfacts-run')
        (box.hist / '2024.json').write_text(json.dumps({k: dict(v, ein=k.split('-')[0]) for k, v in Y2024.items()}))
        (box.hist / '2025.json').write_text(json.dumps({k: dict(v, ein=k.split('-')[0]) for k, v in Y2025.items()}))
        ny = box.cache / 'warn' / 'ny'
        ny.mkdir(parents=True)
        shutil.copy(NY_FIXTURE, ny / NY_FIXTURE.name)
        box.run('build_graph.py', env={'TRACER_WARN_STATES': 'NY'})
        box.client(window_days=400, states=[])
        box.run('client_run.py', 'testco', '--preview')
        cls.accounts = support.by_ein(box.accounts(preview=True)['accounts'])

    def test_no_plan_account(self):
        a = self.accounts[RETIREE]
        self.assertEqual(len(a['events']), 1)
        self.assertEqual(a['events'][0]['confidence'], 'needs check')
        self.assertEqual((a['funding'], a['medical'], a['firms'], a['plan_key']), ('', [], [], None))
        self.assertTrue(a['needs_check'])
        self.assertTrue(a['review'].startswith('No current medical plan to show under this EIN.'))

    def test_account_with_a_plan(self):
        a = self.accounts[TLC]
        self.assertEqual((a['people'], a['funding']), (900, INSURED))
        self.assertTrue(a['plan_key'].startswith(f'P:{TLC}-501:2025'))


if __name__ == '__main__':
    unittest.main()


class Reviews17Dec(unittest.TestCase):
    """the 17 Dec 2026 blind reviews of Green Imaging, Avante and DisclosedRx, as rules"""
    @classmethod
    def setUpClass(cls):
        cls.g = graph_rules()
        cls.bh = load_build_history()

    def test_count_the_filing_contradicts(self):
        n, why = self.g['people_shown'](rec('PIERSON CONSTRUCTION CO', 'HEALTH PLAN', '2025-01-01', 22260, 245, ab=258),
                                        rec('PIERSON CONSTRUCTION CO', 'HEALTH PLAN', '2024-01-01', 224, 258))
        self.assertEqual(n, 245)
        self.assertIn('entry error', why)
        retirees = rec('EMPLOYEES HOSPITAL', 'RETIREE AND ACTIVE HEALTH PLAN', '2025-01-01', 753, 3, ab=3)
        self.assertEqual(self.g['people_shown'](retirees, dict(retirees, py='2024-01-01', l=790))[1], None,
                         'a plan that is large every year is not an entry error')
        prev = rec('WORKSHOP INC', 'HEALTH PLAN', '2024-01-01', 399, 5223, ab=399)
        n, why = self.g['people_shown'](rec('WORKSHOP INC', 'HEALTH PLAN', '2025-01-01', 5223, 401, ab=5223), prev)
        self.assertEqual(n, 401, 'a one-off spike between the previous filing and the year end')
        cut = rec('CLOSING INC', 'HEALTH PLAN', '2024-01-01', 5000, 4900)
        n, why = self.g['people_shown'](rec('CLOSING INC', 'HEALTH PLAN', '2025-01-01', 5000, 300, ab=5000), cut)
        self.assertEqual((n, why), (5000, None), 'a real cut during the year stays')
        n, why = self.g['people_shown'](rec('ACME INC', 'HEALTH PLAN', '2025-01-01', 1200, 1100))
        self.assertEqual((n, why), (1200, None), 'an ordinary count stays')

    def test_first_filing_placeholder(self):
        r = dict(rec('OUR HOME INC', 'HEALTH PLAN', '2025-01-01', 100, 889), init=1)
        n, why = self.g['people_shown'](r)
        self.assertEqual(n, 889)
        self.assertIn('first filing', why)

    def test_short_plan_year(self):
        r = dict(rec('CEC INC', 'HEALTH PLAN', '2025-09-01', 1155, 1090), short=1, pe='2025-12-31')
        self.assertEqual(self.g['short_year'](r), 'September 1, 2025 to December 31, 2025')
        r = dict(rec('ACME INC', 'HEALTH PLAN', '2024-09-01', 900, 880), sy=['2025-09-01', '2025-12-31'])
        self.assertEqual(self.g['short_year'](r), 'September 1, 2025 to December 31, 2025')
        self.assertIsNone(self.g['short_year'](rec('ACME INC', 'HEALTH PLAN', '2025-01-01', 900, 880)))

    def test_schedule_c_firms_that_stand_in_for_brokers(self):
        ok = self.g['broker_like']
        for n in ('MARSH & MCLENNAN AGENCY, LLC EAST', 'THE BENECON GROUP, LLC', 'WILLIS TOWERS WATSON US LLC'):
            self.assertTrue(ok(n), n)
        for n in ('AETNA', 'WEBTPA', 'OPTUMRX', 'ARAG INSURANCE COMPANY', 'CONNECTICUT GENERAL LIFE INS CO', 'GROUP ADMINISTRATORS, LTD.'):
            self.assertFalse(ok(n), n)

    def test_dental_hmo_stop_loss_row_shares_no_health_contract(self):
        tick = self.bh.health_tick
        self.assertFalse(tick(sched_a('A1', 'Cigna Health And Life Insurance Company', 6630, {'DENTAL', 'HMO', 'STOP_LOSS'}, 6058816)))
        self.assertTrue(tick(sched_a('A1', 'Anthem', 325, {'HEALTH', 'PPO', 'STOP_LOSS'}, 2520000)))
        self.assertTrue(tick(sched_a('A1', 'Anthem', 325, {'PPO', 'STOP_LOSS'}, 2520000)))


class NamedContacts(unittest.TestCase):
    """18 Dec 2026: the person who signed the filing and the sponsor's phone; people named in a company's own release"""
    def test_signer_is_a_person_named_on_the_filing(self):
        g = graph_rules()
        self.assertEqual(g['signer'](dict(sg='JANE Q. DOE', sgr='s', sgd='2026-07-22')), ('Jane Q. Doe', 'plan sponsor', '2026-07-22'))
        self.assertEqual(g['signer'](dict(sg="SEAN O'NEIL-SMITH", sgr='a', sgd=''))[:2], ("Sean O'Neil-Smith", 'plan administrator'))
        for junk in ('ACME SERVICES, INC.', 'HR DEPARTMENT', 'N/A', 'PLAN ADMINISTRATOR', 'JANE', '', 'ROMY RIDDICK, VP, HR'):
            self.assertIsNone(g['signer'](dict(sg=junk, sgr='s', sgd='')), junk)
        self.assertEqual(g['phone'](dict(ph='5126370304')), '(512) 637-0304')
        for bad in ('0000000000', '123', '1111111111', ''):
            self.assertIsNone(g['phone'](dict(ph=bad)), bad)

    def test_person_and_role_in_a_personnel_headline(self):
        src = (support.TRACER / 'rss_events.py').read_text(encoding='utf-8')
        ns = {'re': re}
        exec(src[src.index('NAME = r'):src.index('c = db()')], ns)
        f = ns['person_in']
        self.assertEqual(f('Acme Health Names Jane Doe Chief Financial Officer'), ('Jane Doe', 'Chief Financial Officer'))
        self.assertEqual(f('Acme Appoints Mary Ann Smith Chief Financial Officer'), ('Mary Ann Smith', 'Chief Financial Officer'))
        self.assertEqual(f('John Q. Smith Joins Atlas Group as Head of People'), ('John Q. Smith', 'Head of People'))
        for no in ('Acme Names New Chief Executive', 'Company Adds Three Board Members', 'Industry Veteran Joins Acme as CEO'):
            self.assertIsNone(f(no), no)


class RenewalSignal(unittest.TestCase):
    """18 Dec 2026: a plan whose next anniversary is 60 to 240 days out gets a plan_renewal event; the open window (120 to 210
    days) is the strong one; the account's plan item covers its date, so it has no review item of its own"""
    def test_renewal_needs_no_item_of_its_own(self):
        import client_run, review
        a = dict(events=[dict(key='E:aaaaaaaaaaaa', type='plan_renewal'), dict(key='E:bbbbbbbbbbbb', type='sec_acquisition')], plan_key='P:900000001-501:2025:abcdef')
        self.assertEqual(review.keys_of(a), ['E:bbbbbbbbbbbb', 'P:900000001-501:2025:abcdef'])
        self.assertEqual(review.keys_of(dict(a, plan_key=None)), ['E:aaaaaaaaaaaa', 'E:bbbbbbbbbbbb'], 'with no plan item, the event is reviewed itself')
        e = client_run.Ev('900000001', '2026-12-03', '2027-06-01', 'plan_renewal', .9, 'Health plan year renews June 1, 2027', None, 'Form 5500 2025', None, 'filing', '')
        self.assertEqual(client_run.timing(e), 1.0)
        self.assertEqual(client_run.plan_sentence([e]), 'Its health plan year renews on June 1, 2027.')

    def test_size_fit(self):
        import client_run
        cfg = dict(min_participants=500, max_participants=5000)
        self.assertAlmostEqual(client_run.size_fit(1581, cfg), 1.0, places=2)
        self.assertAlmostEqual(client_run.size_fit(500, cfg), .5, places=2)
        self.assertIsNone(client_run.size_fit(1581, dict(min_participants=500, max_participants=0)))


class Reviews18Dec(unittest.TestCase):
    """the 18 Dec 2026 blind reviews, as rules"""
    @classmethod
    def setUpClass(cls): cls.g = graph_rules()

    def test_a_drifted_plan_year_starts_the_next_day(self):
        self.assertEqual(self.g['year_start'](dict(py='2025-02-28', pe='2026-02-28')), '2025-03-01')
        self.assertEqual(self.g['year_start'](dict(py='2025-03-01', pe='2026-02-28')), '2025-03-01')
        self.assertEqual(self.g['year_start'](dict(py='2025-06-01', pe='2026-05-31')), '2025-06-01')
        self.assertEqual(self.g['year_start'](dict(py='2025-01-01')), '2025-01-01')

    def test_administrators_and_insurers_are_not_brokers(self):
        for n in ('IMAGINE360 ADMINISTRATORS', 'ASR CORPORATION', 'HEALTH CARE SERVICE CORPORATION', 'BLUE CROSS OF TEXAS'):
            self.assertFalse(self.g['paid_broker'](n), n)
        for n in ('LOCKTON COMPANIES LLC', 'MARSH & MCLENNAN AGENCY LLC', 'HEALTHCARE SOLUTIONS GROUP'):
            self.assertTrue(self.g['paid_broker'](n), n)
        self.assertFalse(self.g['broker_like']('HEALTHCARE SOLUTIONS GROUP', 'PLAN SUPERVISOR'), 'its role on Schedule C says what it is')
        self.assertTrue(self.g['broker_like']('THE BENECON GROUP, LLC', 'CONSULTANT'))

    def test_group_plans(self):
        for n in ('MAINE AUTOMOBILE DEALERS ASSOCIATION INSURANCE TRUST', 'CONSTRUCTION INDUSTRY HEALTH AND WELFARE TRUST'):
            self.assertTrue(self.g['GROUP_PLAN'].search(n), n)
        self.assertIsNone(self.g['GROUP_PLAN'].search('ALRO STEEL CORPORATION'))
