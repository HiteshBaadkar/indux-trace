"""Tracer step 1: the company graph.
One node per employer (EIN) from the latest two years of Form 5500 health-plan extracts (data/hist/<year>.json, or
TRACER_YEARS=2024,2025), with its current medical plan (or none, when it files only side plans such as a retiree trust or
an FSA: see current_plan() and side_plan()), the firms paid on it, strict funding labels, and dated events: state WARN
notices from every reader in warn_states/ (matched with confidence and reviewer labels; notices with no matching employer
are kept under ein 'warn:<name>') and plan changes. No network: warn_fetch.py downloads the WARN files beforehand.
Run: python3 build_graph.py [path.xlsx ...]   (.xlsx paths: read California from these EDD reports instead of the cache)
     TRACER_WARN_STATES=CA,TX limits the states read.
"""
import json, os, sys, datetime, collections, re
from common import HIST, PIPE, DB, CACHE, db, norm, nodash, TODAY, sec_title, sec_name_check
import warn_states


def hist_years():
    """the Form 5500 years to build from: TRACER_YEARS='2024,2025', else the latest two years with data/hist/<year>.json"""
    env = os.environ.get('TRACER_YEARS', '').strip()
    ys = sorted({int(y) for y in re.findall(r'\d{4}', env)}) if env else \
        sorted(int(p.stem) for p in HIST.glob('*.json') if re.fullmatch(r'\d{4}', p.stem))[-2:]
    missing = [y for y in ys if not (HIST / f'{y}.json').exists()]
    if not ys or missing: sys.exit(f'no Form 5500 extract for {missing or "any year"} in {HIST}: run data/build_history.py')
    return ys
YEARS = hist_years()
Y_PREV, Y_LAST = (YEARS[-2] if len(YEARS) > 1 else None), YEARS[-1]     # plan changes compare these two filings
print('Form 5500 years', ', '.join(map(str, YEARS)))

c = db()
# rebuild only what this step owns; SEC and news events and the stored RSS items stay (old feed items can't be fetched again)
for t in ('company', 'plan', 'firm', 'site', 'edge', 'label'): c.execute(f'DELETE FROM {t}')
c.execute("DELETE FROM contact WHERE kind='filing'")      # news contacts stay (rss_events.py owns them)
c.execute("DELETE FROM event WHERE type LIKE 'warn%' OR type LIKE 'plan%'")

# ---- reviewer labels (8 Dec 2026, verify/review_A.md and review_B.md) and audit labels (13 Dec 2026): wrong matches,
# non-medical plans, accounts to review. The two 8 Dec warn_match keys were read EIN-wide until 13 Dec; bad_filers covers them ----
LABELS = [
    ('warn_match', 'LEVY|742942371', 'wrong', 'WARN Levy is Levy Restaurants (Compass Group) at Oakland Coliseum, not The Levy Company of Selma TX', 'review A+B'),
    ('warn_match', '24 HR HOMECARE|263224545', 'wrong', 'matched plan is dental only (Delta Dental); caregivers mostly not on plan', 'review A+B'),
    ('plan', '203688273-502', 'ended', 'Everidge plan filed a final 2025 return; company merged into KPS Global 31 Jul 2026', 'review B'),
    ('plan', '710427007-526', 'not_medical', 'FedEx plan 526 is a spending-account plan, not the medical plan', 'review B'),
    ('company', '203688273', 'merged', 'Everidge merged into KPS Global 31 Jul 2026; its plans filed final returns', 'review B'),
    ('company', '710427007', 'review', 'FedEx: medical plan likely under a different EIN; WARN rows at other site names also missed', 'review A+B'),
    # blind reviews of the When accounts, 13 Dec 2026: FedEx's plan 524 is the pilots' health FSA (now dropped by side_plan()); the
    # next plan under the EIN, 527, covers pilots only, while the WARN notices are couriers' and handlers' sites
    ('plan', '710427007-527', 'wrong', "FedEx plan 527 is the Group Health Plan for Pilots only (5,867 people); the staff in the WARN notices are not on it. FedEx Corporation's Group Health Plan is under another EIN (621721435, plan 501)", 'review A+B 13 Dec 2026'),
    # audit of the matches outside California, 13 Dec 2026 (each checked against the notice, the state record or the press)
    ('warn_match', 'COMPASS|561874931', 'wrong', 'WARN filer Compass Inc. (Madison NJ, 110) is Compass, the real estate brokerage, cutting staff at the former Anywhere Real Estate head office after their January 2026 merger; not Compass Group USA (food service)', 'audit 13 Dec 2026'),
    ('warn_match', 'EVEREST GROUP|815423461', 'wrong', 'WARN filer Everest Group (Warren NJ, 110) is the reinsurer Everest Group, Ltd., whose head office is in Warren NJ; not Everest Group Holdings LLC, a Wexford PA property manager (NAICS 531310)', 'audit 13 Dec 2026'),
    ('warn_match', 'AIR HOLDINGS|223620908', 'wrong', 'WARN filer Air Company Holdings Inc. (three Brooklyn NY research sites) is Air Company, the carbon technology firm; not Air Group, LLC, a Whippany NJ heating and cooling contractor (NAICS 238220)', 'audit 13 Dec 2026'),
    ('warn_match', 'EMERSON|232811186', 'wrong', 'WARN filer Emerson (Charlottesville VA, 139) is Intelligent Platforms, LLC of Emerson Electric (the notice is on Emerson letterhead); not Emerson Group, a Wayne PA marketing firm (NAICS 541800)', 'audit 13 Dec 2026'),
    ('warn_match', 'M M MANUFACTURING|660748007|TX', 'wrong', 'WARN filer M&M Manufacturing, Inc. (Garland TX, 110) is the Texas maker of sheet metal for air conditioning (plants in Fort Worth, Houston and Garland); not M M Manufacturing, LLC, an apparel maker in Lajas PR (NAICS 315210)', 'audit 13 Dec 2026'),
    ('warn_match', 'JACK IN BOX|952698708|WA', 'wrong', 'The Washington Jack in the Box notices (Kent, Everett, Anacortes) were filed by the franchisee PARS Group LLC (NWFMGI) of Kirkland WA, per the notice files; its staff are not on the plan of Jack in the Box Inc.', 'audit 13 Dec 2026'),
    ('warn_match', 'CHICK FIL A|580941582|PA', 'wrong', 'The Chick-fil-A at Philadelphia International Airport (8500 Essington Ave, 49) was run by the airport food service operator, which its former staff sued in 2026; not Chick-fil-A, Inc.', 'audit 13 Dec 2026'),
    # blind reviews of Green Imaging, Avante and DisclosedRx, 17 Dec 2026: companies sold, so their buyer decides on benefits
    ('company', '270387107', 'merged', 'CEC Electrical: Sterling Infrastructure completed its purchase of CEC Facilities Group on 2 Sep 2025; the 401(k) moved to CEC Facilities, LLC (EIN 334353685) and the health plan filed a short year ending 31 Dec 2025', 'review A+B 17 Dec 2026'),
    ('company', '440324630', 'merged', 'Leggett & Platt became a Somnigroup subsidiary on 26 Aug 2026 (its own 8-K, Items 2.01 and 5.01), then was delisted', 'review A+B 17 Dec 2026'),
    ('company', '113723753', 'review', 'AES was taken private by a group led by Global Infrastructure Partners and EQT on 2 Dec 2026 (8-K Items 2.01 and 5.01); the new owners may change who decides on benefits', 'review A+B 17 Dec 2026'),
    ('company', '710581897', 'review', "Acxiom's owner IPG was bought by Omnicom on 26 Nov 2025 and Acxiom is being folded in; check the plan carries on for 2026 and who decides", 'review A+B 17 Dec 2026'),
    # blind reviews of December 18, 2026 (third round)
    ('company', '854254017', 'merged', 'The Pep Boys: Mavis Tire bought the company on 20 Aug 2026 and filed its WARN notice; the plan facts are from before the sale', 'review A+B 18 Dec 2026'),
    ('company', '351781118', 'review', 'Corteva spun off its seed business as Vylor Inc. on 1 Oct 2026: the plan count is from before the split; check which company the plan stays with', 'review A+B 18 Dec 2026'),
    ('company', '381300597', 'review', 'Alro Steel: Lindsay Goldberg announced a majority investment on 10 Aug 2026; check who decides on benefits now', 'review A+B 18 Dec 2026'),
    # blind reviews of December 18, 2026
    ('company', '263744114', 'merged', 'Crinetics Pharmaceuticals: Vertex closed its acquisition on 1 Sep 2026 (Vertex 8-K); the plan facts are from before the sale', 'review A+B 18 Dec 2026'),
    ('company', '462070030', 'merged', 'Formagrid (Airtable): Bending Spoons closed its acquisition on 4 Sep 2026', 'review B 18 Dec 2026'),
    ('company', '741672992', 'merged', 'Rio Grande Valley Sugar Growers: the mill closed in 2024; 37 active participants at year end, and its retirement plan filed a final return', 'review A+B 18 Dec 2026'),
    ('company', '464309365', 'review', 'The Buffalo notice (760 people, reason given: contract termination) matches New York bill A11547, which moves the Buffalo division to Roswell Park Cancer Research Corporation with staff kept in the same jobs; check how many actually lose cover', 'audit 13 Dec 2026'),
]
c.executemany('INSERT OR REPLACE INTO label VALUES (?,?,?,?,?)', LABELS)
LEGAL_FORMS = r'\b(INC|INCORPORATED|LLC|L L C|LLP|LP|L P|LTD|CORP|CORPORATION|CO|COMPANY|PLLC|PC|P C|NA|N A|THE|OF|AND|USA|US|AMERICA)\b'
def loose(s):
    """a name without its legal form and country words only: unlike norm(), GROUP, HOLDINGS and NEW stay, so Compass Inc.
    (COMPASS) and Compass Group USA, Inc. (COMPASS GROUP) differ although both norm() to COMPASS"""
    s = re.sub(r'[^A-Z0-9 ]', ' ', (s or '').upper().split(' DBA ')[0])
    return ' '.join(re.sub(LEGAL_FORMS, ' ', s).split())
# a 'warn_match' label is 'FILER|EIN' or 'FILER|EIN|ST': that filer (its loose() name, '*' for any) matched to that EIN, in
# every state or only in ST. It marks those notices only, so Compass Group USA's own notices still match Compass Group USA.
bad_match = {(p[0], p[1], p[2] if len(p) > 2 else '*'): src for kind, k, v, r, src in LABELS if kind == 'warn_match' for p in [k.split('|')]}
def wrong_label(filer, ein, st):
    """'reviewer' or 'audit' when a warn_match label marks this filer matched to this EIN in this state, else None"""
    src = next((bad_match[k] for f in (loose(filer), '*') for s in (st, '*') for k in [(f, ein, s)] if k in bad_match), None)
    return src and ('reviewer' if src.startswith('review') else 'audit')
bad_plan = {k for kind, k, v, *_ in LABELS if kind == 'plan'}
bad_filers = {'LEVY', '24HR HOMECARE', '24 HR HOMECARE'}   # WARN filer names confirmed as a different business than any 5500 match (review A+B)
# matches both reviewers verified on 8 Dec 2026 (same company): Comcast, AES, RTX, Cisco, TJX, Synopsys, ServiceNow, Weil, Qualcomm, Dole, ZOLL, Menzies, WFS, HD Supply, Corteva
verified = {'270000798', '113723753', '060570975', '770059951', '042207613', '561546236', '202056195', '131456110', '953685934', '260130381', '042711626', '231707864', '751932711', '752007383', '351781118'}
VERIFIED_IN = {'CA'}   # the reviewers checked these matches on California notices; another state's notice by the same name is unreviewed

# A reviewer's funding label for one plan, for a case the rules below can't decide. Empty since 14 Dec 2026: Dole's override
# ('260130381-501', "stop-loss line ... is accident cover") was wrong. Its Anthem contract 174140 costs $2.52M for 325 people and
# ticked health and PPO on the 2024 filing (both reviewers, 13 Dec), so the rules now decide it.
FUND_OVERRIDE = {}
def fund(p, k=None, most=.8):
    """the strict funding label of one plan record (tracer/HANDOFF.md). `most`: the share of active participants the insured
    medical contracts must cover before a plan that also pays benefits from general assets or a trust reads as insured."""
    if k in FUND_OVERRIDE: return FUND_OVERRIDE[k]
    # self-funded only with stop-loss AND employer funding (general assets or trust); an insurance-only plan with a
    # stop-loss line is an experience-rated insured contract (Green Imaging reviews, December 10, 2026)
    sl = p.get('sl')
    if sl and p.get('sf'):
        # 'shares a contract': the stop-loss row also ticks health, PPO or HMO, or its contract number is ticked health
        # on another row of this filing or the plan's other filing (p['hc']; Dole's Anthem 174140 ticked health in 2024)
        shared = (len(sl) > 6 and sl[6]) or (len(sl) > 8 and sl[8] and sl[8] in (p.get('hc') or ()))
        return 'stop-loss on file (self-funded, verify contract)' + ('; shares a contract with health cover' if shared else '')
    if sl: return 'stop-loss line on an insurance-only plan (likely insured)'
    if not p.get('car'):
        # contracts ticked health that are not cover for active staff are named, never passed over (reviews of December 14 and
        # 18: Albemarle's only health contract is retiree Medicare Advantage; Eclipse Advantage's four are limited benefits)
        if p.get('ma'): return 'no insured medical contract for active staff on file (its insured health contract is retiree Medicare cover)'
        if p.get('lim'): return 'no insured medical contract on file (only limited-benefit health contracts)'
        return 'no insured medical contract on file'
    # Insured medical on a plan that also pays benefits from general assets or a trust (When reviews, 13 Dec 2026): it reads
    # as insured only when the medical contracts cover at least `most` (80%) of the active participants: persons covered at
    # the end of the year (p['mp'], insured medical contracts only) against active participants at the end of the year
    # (else at the start, else all participants). Below that, the label gives both numbers and never says self-funded
    # (no stop-loss on Schedule A): Kimberly-Clark 28 of 11,661, Intel 62 of 37,660, Ford's hourly plan about 17,500.
    # Insurance-only funding stays insured whatever the share: nothing else can pay the benefits (people who waive cover).
    # Unknown when a medical contract gives no head count (mp None): the label stays as before.
    act = next((x for x in (p.get('act'), p.get('ab'), p.get('l')) if x), 0)
    mp = p.get('mp')
    if p.get('sf') and mp is not None and act and mp < most * act:
        src = {'g': 'general assets', 't': 'a trust', 'gt': 'general assets and a trust'}.get(p.get('sfk'), 'general assets or a trust')
        return (f'partly insured on the filing: insured medical covers about {mp:,} of {act:,} active participants; '
                f'benefits also paid from {src} (no stop-loss filed)')
    return 'insured contract on file'

def people_shown(p, q=None):
    """(count to show, why it differs from the filing's participants or None). The filing's participant line (l) is kept,
    except (17 Dec 2026, blind reviews of Avante and DisclosedRx):
      - a one-off spike: far above both the same filing's active count at the end of the year and the plan's previous
        filing (q). R.E. Pierson: 224 at the start of 2024, 22,260 at the start of 2025, 245 active at the end of 2025.
        Empowering People Workshop: 399, then a typo of 5,223 (carried from the end of 2024), then 401. The year-end active
        count shows. A retiree-heavy plan (Santa Fe Employees Hospital: 753 people, 3 active) is large every year, and a
        real cut (many at the start, few at the end) has a large previous count too, so both stay as filed.
      - a first filing's start count can be a placeholder (Our Home: 100 at the start, 889 active at the end): the year-end
        active count shows when it is larger."""
    l, act = p['l'], p.get('act') or 0
    far = lambda n: n and l > 4 * n and l - n >= 500
    if far(act) and q and far(q.get('l') or 0):
        return act, (f"The filing's participant count ({l:,}) is far above both its active count at the end of the year ({act:,}) "
                     f"and the plan's previous filing ({q['l']:,}): likely an entry error, so {act:,} is shown")
    if p.get('init') and act > l:
        return act, f"A first filing: its start-of-year count ({l:,}) looks like a placeholder, so the {act:,} active at the end of the year is shown"
    return l, None

def short_year(p):
    """the short plan year on file, as 'Month D, YYYY to Month D, YYYY', when the plan year changed (the record shown is a short
    year, or a later short year is on file); else None. CEC Electrical: September 1 to December 31, 2025; Surefox: January 1
    to April 30, 2025 (17 Dec 2026)"""
    span = ([p.get('py'), p.get('pe')] if p.get('short') else p.get('sy')) or []
    try: a, b = (datetime.date.fromisoformat((x or '')[:10]) for x in span)
    except ValueError: return None
    f = lambda d: f"{d:%B} {d.day}, {d.year}"
    return f'{f(a)} to {f(b)}'

# Schedule C lists every service provider paid; only broker and consultant firms stand in for missing Schedule A brokers,
# never a claims administrator, pharmacy benefit manager, insurer, auditor or law firm (Prudential: WebTPA, OptumRx, ARAG
# Insurance Company and Connecticut General are not firms a vendor works through)
BROKER_WORDS = re.compile(r'\b(AGENC\w*|AGCY|AGNCY|BROKER\w*|BENEFITS?|CONSULT\w*|ADVISOR\w*|ADVISORY|GROUP|PARTNERS|ASSOCIATES|RISK|'
                          r'MARSH|LOCKTON|GALLAGHER|HUB|USI|NFP|ALERA|ONEDIGITAL|SEQUOIA|NEWFRONT|CBIZ|ACRISURE|ALLIANT|SEGAL|MERCER|'
                          r'WILLIS|AON|BROWN|HIGGINBOTHAM|ASSUREDPARTNERS|INSURANCE AGENCY)\b')
NOT_BROKER = re.compile(r'\b(TPA|ADMINISTRAT\w*|ADMIN|CLAIMS?|RX|PHARMAC\w*|LIFE|ASSURANCE|INSURANCE CO(MPANY)?|INS CO|HEALTH PLANS?|'
                        r'HOSPITALS?|MEDICAL|LABORATOR\w*|DENTAL|VISION|BANK|AUDIT\w*|CPAS?|ACCOUNT\w*|LAW|ATTORNEYS?|LEGAL|'
                        r'TRUST COMPANY|PAYROLL|PEO|IMAGINE ?360|ASR|HEALTH ?CARE SERVICE CORP\w*|HCSC|MERITAIN|UMR|ALLEGIANCE|'
                        r'BLUE ?CROSS|CIGNA|AETNA|UNITED ?HEALTH\w*|ANTHEM|HUMANA|KAISER|'
                        # general agencies and wholesalers that work for brokers or carriers, and product vendors paid on their own
                        # contracts: never the employer's broker (reviews of December 18, round six: Stealth Partner Group on HD
                        # Supply and James R. Nelligan on Newly Weds, both Amwins; Indigo, Blue Cross Blue Shield of Massachusetts'
                        # agency, on Spectrum; Hooray Health's own limited plans on GP Mobile; The Benefit Company, an enrollment
                        # and claims administrator, on Ali Group)
                        r'AMWINS|STEA?L?TH PARTNER\w*|NELLIGAN|INDIGO INSURANCE|HOORAY HEALTH|THE BENEFIT COMPANY|'
                        # an investment adviser to a health plan is no benefits broker ('Investment Consulting Services' on the
                        # Building Industry Health Plan; round seven)
                        r'INVESTMENTS?|'
                        # round eight: Centro Benefits Research (a OneDigital wholesaler that works for brokers and carriers),
                        # Alight Solutions (benefits administration), BevCap Management (a captive program manager brokers place into)
                        r'CENTRO BENEFITS|ALIGHT|BEVCAP)\b')
# what a Schedule C provider does for the plan, in its own words: these are not brokers ('PLAN SUPERVISOR' is a claims
# administrator: Healthcare Solutions Group on Ledwell & Son; reviews of December 18, 2026)
NOT_BROKER_ROLE = re.compile(r'SUPERVIS|ADMINISTRAT|\bTPA\b|CLAIM|RECORD ?KEEP|TRUSTEE|ACTUAR|AUDIT|ACCOUNT|LEGAL|ATTORNEY|CUSTOD|INVEST|PHARMAC|\bPBM\b|CARRIER|INSURER')
def broker_like(name, role=''):
    u = re.sub(r'[^A-Z0-9& ]', ' ', (name or '').upper())
    return bool(BROKER_WORDS.search(u)) and not NOT_BROKER.search(u) and not NOT_BROKER_ROLE.search((role or '').upper())
def paid_broker(name):
    """a Schedule A broker row that is a firm a vendor can work through: not an insurer or a claims administrator paid a
    commission-like fee (Imagine360, ASR, Health Care Service Corporation)"""
    return not NOT_BROKER.search(re.sub(r'[^A-Z0-9& ]', ' ', (name or '').upper()))

# a sponsor that is a trust or an association plan covers many employers: no single employer decides, so it gets no renewal
# signal (Maine Automobile Dealers Association Insurance Trust, AGC of North Dakota, Construction Industry Health and Welfare Trust)
GROUP_PLAN = re.compile(r'\b(TRUST|ASSOCIATION|ASSN|WELFARE (FUND|PLAN|TRUST)|BENEFIT (FUND|TRUST)|TRUSTEES|MULTIPLE EMPLOYER|MEWA)\b')

def year_drifted(p):
    """the filing's plan year start when year_start() moved it a day (the account then says so), else None"""
    a, b = (p.get('py') or '')[:10], year_start(p)
    return a if a and b and a != b else None

def typo_phone(a, b):
    """two ten-digit numbers on one employer's filings that differ in exactly one digit: one of them is mis-keyed (Advisors
    Excel: 816 on the health filing, 866 on its 401(k) and its website), so neither is shown"""
    a, b = re.sub(r'[^0-9]', '', a or ''), re.sub(r'[^0-9]', '', b or '')
    if len(a) != 10 or len(b) != 10 or a == b: return False
    diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])   # or two neighbours swapped

def year_start(p):
    """the plan year start, corrected when the filing's own dates drifted a day: a 'year' that starts on the same month and day
    it ends on (Rentech Boiler: February 28 to February 28, with every contract from March 1) really starts the next day"""
    try: a, b = datetime.date.fromisoformat((p.get('py') or '')[:10]), datetime.date.fromisoformat((p.get('pe') or '')[:10])
    except ValueError: return (p.get('py') or '')[:10] or None
    if (a.month, a.day) == (b.month, b.day) or (a.month == 2 and a.day >= 28 and b.month == 2 and b.day >= 28):
        return (a + datetime.timedelta(days=1)).isoformat()
    return a.isoformat()

# ---- the named contact on the filing (18 Dec 2026): the person who signed the Form 5500 for the plan sponsor (else for the
# plan administrator), and the sponsor's phone as filed. A name only: two to four words, letters only, no business word
# (some filers type the company's name on the signature line). The filing gives no job title, so the role says what the
# filing says: they signed it.
SIGNER_OK = re.compile(r"[A-Za-z][A-Za-z.'-]*(?: [A-Za-z][A-Za-z.'-]*){1,3}")
NOT_PERSON = re.compile(r'\b(INC|LLC|LLP|CORP|CORPORATION|COMPANY|CO|PLAN|TRUST|COMMITTEE|BENEFITS?|ADMINISTRAT\w*|SERVICES?|GROUP|HR|HUMAN|RESOURCES|'
                        r'DEPARTMENT|DEPT|FINANCE|OFFICE|NA|NONE|SIGNED|SIGNATURE|ELECTRONIC\w*|SAME|ABOVE)\b', re.I)
def signer(p):
    """(name as filed in title case, 'plan sponsor' or 'plan administrator', signed date) or None"""
    n = ' '.join((p.get('sg') or '').replace(',', ' ').split())
    if not n or not SIGNER_OK.fullmatch(n) or NOT_PERSON.search(n) or len(n) < 5: return None
    cap = lambda w: w if (len(w) <= 2 and w.endswith('.')) else '-'.join(x[:1].upper() + x[1:].lower() for x in w.split('-'))
    name = re.sub(r"\b(Mc|O')([a-z])", lambda m: m.group(1) + m.group(2).upper(), ' '.join(cap(w) for w in n.split()))
    return name, 'plan sponsor' if p.get('sgr') == 's' else 'plan administrator', (p.get('sgd') or '')[:10]

other_phones = {}   # EIN -> the sponsor phones on all its Form 5500 filings (data/hist/phones_<year>.json)
for yy in YEARS:
    f = HIST / f'phones_{yy}.json'
    for e, v in (json.load(open(f)).items() if f.exists() else []): other_phones.setdefault(e, set()).update(v)
nf = HIST / f'no4a_{Y_LAST}.json'
no4a_last = set(json.load(open(nf))) if nf.exists() else set()    # plans whose newest filing no longer ticks health (4A)
other_signers = {}   # EIN -> the newest signature on any of its Form 5500 filings (data/hist/signers_<year>.json)
for yy in YEARS:
    f = HIST / f'signers_{yy}.json'
    for e, v in (json.load(open(f)).items() if f.exists() else []):
        if e not in other_signers or v[2] > other_signers[e][0][2]: other_signers[e] = (v, yy)

def phone(p):
    d = re.sub(r'\D', '', p.get('ph') or '')
    return f'({d[:3]}) {d[3:6]}-{d[6:]}' if len(d) == 10 and d[0] not in '01' and len(set(d)) > 2 else None

def medical(p):
    return [x for x in (p.get('car') or []) if 'DENTAL' not in x.upper() and 'VISION' not in x.upper()]

# ---- which plan is the employer's current medical plan (14 Dec 2026, after the blind reviews of the When accounts) ----
# Every plan in the extract ticks welfare code 4A (health). Per EIN the graph shows one plan:
#  1. Each plan (EIN-PN) is read from its newest plan year on file, whatever the dataset year: a late or amended return for an
#     old plan year never beats a newer one (Starbucks: the 2025 dataset holds amended returns for plan years 2021 and 2022;
#     the newest is plan year 2024-10-01, 211,247 people, in the 2024 dataset). Dental or vision only records are skipped.
#  2. Never shown: a plan that filed a final return, and the side plans side_plan() finds: retiree only (Health Research's
#     postretirement trust), no active participant at year end, a health FSA or HRA only (FedEx's pilots' FSA), an employee
#     assistance plan (Servatron's EAP), an accident or injury plan (FedEx's business travel accident plan).
#  3. Of the plans left: current ones first (plan year starting less than a year before the newest one's), then plans with
#     medical cover on file (an insured medical contract, stop-loss, or benefits paid from general assets or a trust), then
#     the largest, then the lower plan number. A plan with a July plan year that has not filed its 2025 return yet is still
#     current, so Clorox's group insurance plan (6,051 people, July 2024) beats its health reimbursement account (294, 2025).
# An EIN whose only health plans are side plans stays in the graph with no plan row: nothing from the side plan is shown, its
# WARN events get a 'check: ...' flag and the company a 'review' label (Health Research: the employees' plan is not under its
# EIN). Extracts built before 14 Dec 2026 lack the fields side_plan() reads (wc, pnm, act left blank): their plans pass.
SIDE_CODES = {'4A', '4Q', '4R', '4S', '4T', '4U'}     # health, other, and the filing codes: no other cover (dental, life...) named
SIDE_TEXT = {'retiree': 'a retiree plan', 'inactive': 'a plan with no active participants', 'fsa': 'a health FSA or HRA',
             'eap': 'an employee assistance plan', 'limited': 'an accident or injury plan'}
RETIREE_RE = re.compile(r'RETIREE|RETIRED|POST ?RETIREMENT')
ACTIVES_RE = re.compile(r'\bACTIVES?\b|\bEMPLOYEES? (AND )?RETIRE|\bRETIREE LIFE\b')       # 'employee and retiree', 'active and retired'
FSA_RE = re.compile(r'FLEX\w* SPENDING|\bFSA\b|SPENDING ACCOUNT|REIMBURSEMENT (ACCOUNT|ARRANGEMENT|PLAN)|HEALTH REIMBURSEMENT|'
                    r'\b(I?C?HRA|QSEHRA|HSA)\b|HEALTH SAVINGS')
EAP_RE = re.compile(r'\bEAP\b|EMPLOYEE ASSISTANCE')
LIMITED_RE = re.compile(r'ACCIDENT|\bTRAVEL\b|CRITICAL ILLNESS|HOSPITAL INDEMNITY|CANCER|TELE ?MEDICINE|TELE ?HEALTH|INJURY|OCCUPATIONAL')
COVER_RE = re.compile(r'MEDICAL|HEALTH|WELFARE|DENTAL|VISION|DISABILITY|PRESCRIPTION|\bRX\b|HOSPITALIZATION')

def own_words(p):
    """the plan name without the sponsor's own words: 'HEALTH RESEARCH, INC. POSTRETIREMENT HEALTH BENEFIT TRUST' by HEALTH
    RESEARCH, INC. -> 'POSTRETIREMENT HEALTH BENEFIT TRUST', so a sponsor called Florida Cancer Specialists is no cancer plan"""
    w = re.sub(r'[^A-Z0-9 ]', ' ', (p.get('pnm') or '').upper()).split()
    for x in re.sub(r'[^A-Z0-9 ]', ' ', (p.get('n') or '').upper()).split():
        if x in w: w.remove(x)
    return ' '.join(w)

def side_plan(p):
    """'' for a plan that can be the employer's medical plan, else why not: 'retiree', 'inactive', 'limited', 'fsa' or 'eap'"""
    if 'wc' not in p: return ''                                         # an extract from before 14 Dec 2026
    name, act = own_words(p), p.get('act')
    if RETIREE_RE.search(name) and not ACTIVES_RE.search(name): return 'retiree'
    if act == 0 or (act is None and p.get('ab') == 0): return 'inactive'
    if LIMITED_RE.search(name) and not COVER_RE.search(name): return 'limited'
    if p.get('car') or p.get('sl'): return ''                           # insured medical or stop-loss: medical whatever its name
    if set(re.findall(r'4[A-Z]', p.get('wc') or '')) <= SIDE_CODES:    # only health (and 'other') ticked
        if FSA_RE.search(name): return 'fsa'
        if EAP_RE.search(name): return 'eap'
    return ''

def dental_only(p):
    """every health, HMO or PPO contract names a dental or vision carrier and there is no stop-loss (the rule since 10 Dec)"""
    if p.get('sl'): return False
    return bool(p['dvn']) if 'dvn' in p else bool(p.get('car') and not medical(p))

def newest_records(years, skip=()):
    """plan key -> (dataset year, record) for its newest plan year on file: the later plan year begin date wins, then the
    later dataset (an amendment filed in it), then an amended return. Dental or vision only records and keys in skip are left out."""
    out = {}
    for y, plans in years.items():
        for k, p in plans.items():
            if k in skip or dental_only(p): continue
            s = (p.get('py') or '', y, p.get('amd', 0))
            if k not in out or s > out[k][0]: out[k] = (s, y, p)
    return {k: (y, p) for k, (s, y, p) in out.items()}

def current_plan(cands):
    """the employer's current medical plan among [(key, year, record)] that are not side plans"""
    def day(p):
        try: return datetime.date.fromisoformat((p.get('py') or '')[:10])
        except ValueError: return datetime.date.min
    newest = max(day(p) for k, y, p in cands)
    # ties go to the lower plan number (501 before 502: a cafeteria or prescription plan filed beside the medical one)
    return min(cands, key=lambda t: ((newest - day(t[2])).days >= 365, 0 if (medical(t[2]) or t[2].get('sl') or t[2]['sf']) else 1,
                                     -t[2]['l'], t[0]))

def plan_name(p):
    """the plan's name as filed, made safe for client text"""
    return nodash(' '.join(re.sub(r'[\x00-\x1f\x7f-\x9f]', ' ', p.get('pnm') or '').replace(';', ',').split()))   # ';' splits flags

# ---- companies and plans ----
years = {}
for y in YEARS:
    years[y] = json.load(open(HIST / f'{y}.json'))
ended = {k for y in YEARS for k, p in years[y].items() if p.get('fin')}   # a plan that filed a final return is over
# a plan refiled under a new sponsor EIN in or after its own latest filing is the same plan: keep only the new key (name-checked)
last = {k: y for y in YEARS for k in years[y]}
def w1(s): return (norm(s).split() or [''])[0]
for y in YEARS:
    f = HIST / f'refiled_{y}.json'
    for old, (new, yr, py, newname, oldname) in (json.load(open(f)).items() if f.exists() else []):
        if old in last and y >= last[old] and w1(years[last[old]][old]['n']) in (w1(oldname), w1(newname)): ended.add(old)
plans_of = collections.defaultdict(list)                      # ein -> [(key, dataset year, newest record)]
for k, (y, p) in newest_records(years, ended | bad_plan).items(): plans_of[k.split('-')[0]].append((k, y, p))
best, no_plan = {}, {}   # ein -> (key, year, record): its current medical plan; or the side plans it has instead
for ein, L in plans_of.items():
    cands = [t for t in L if not side_plan(t[2])]
    if cands: best[ein] = current_plan(cands)
    else: no_plan[ein] = sorted(L, key=lambda t: (t[2].get('py') or '', t[2]['l']), reverse=True)
# people_prev and the plan_growth / plan_shrink events compare the shown plan with its own filing for an earlier plan year in
# Y_PREV (under its earlier EIN-PN when it was refiled), never with another plan: until 14 Dec 2026 they took the EIN's largest
# Y_PREV plan of any kind (CVS: 'shrank from 298,847 to 19,861' compared its welfare plan with its retiree plan)
prev, odd = {}, {}   # odd: ein -> why the count shown differs from the filing (people_shown)
for ein, (k, y, p) in best.items():
    q = (years[Y_PREV].get(k) or years[Y_PREV].get(p.get('prev') or '')) if Y_PREV and y == Y_LAST else None
    # compare like with like: no plan change from a count the filing itself contradicts, or across a plan year change
    q_ok = q if q and (q.get('py') or '') < (p.get('py') or '') else None
    if q_ok and not people_shown(q_ok)[1] and not people_shown(p, q_ok)[1] and not short_year(p) and not q_ok.get('short'):
        prev[ein] = q_ok['l']
    shown, why = people_shown(p, q_ok)
    sy = short_year(p)
    if why: odd[ein] = why
    if sy: odd[ein] = ((odd.get(ein) + '. ') if odd.get(ein) else '') + \
        (f'Its first filing is a short plan year ({sy}), so no plan year start is shown; confirm the renewal date' if p.get('init') and p.get('short') else
         f'The plan year changed: its latest filing is a short plan year ({sy}), so no plan year start is shown; confirm the new renewal date')
    # contract numbers ticked health on either filing of this plan: a stop-loss contract among them shares a contract with
    # health cover even when this year's row ticks stop-loss only
    hc = sorted({x for yy in YEARS for x in (years[yy].get(k, {}).get('hc') or [])})
    c.execute('INSERT INTO company VALUES (?,?,?,?,?,?,?,?,?,?,?)', (ein, p['n'], norm(p['n']), p['c'], p['st'], p['zip'], p['naics'], shown, prev.get(ein) if y == Y_LAST else None, None, None))
    c.execute('INSERT INTO plan VALUES (?,?,?,?,?,?,?,?,?,?,?)', (k, ein, y, shown, p.get('act'), None if sy else year_start(p), fund(dict(p, hc=hc), k), json.dumps(medical(p)), json.dumps(p['sl']) if p.get('sl') else None, p.get('fin', 0), p.get('u', 0)))
    # firms paid: Schedule A brokers; when none is filed there, the service providers paid on Schedule C (R.E. Pierson: none on
    # Schedule A, Marsh & McLennan Agency and Benecon on Schedule C; 17 Dec 2026). Never the employer itself (Franklin Electric
    # was paid service fees on its own plan's contract), matched by first name word.
    own = w1(p['n'])
    # a firm paid a few dollars (Albemarle: $32) is not one to work through: under $500 is left out
    paid = [(n, comp, city, st) for n, comp, city, st in (p.get('brk') or []) if comp and comp >= 500 and paid_broker(n)] or \
           [(x[0], x[2], '', '') for x in (p.get('pv') or []) if x[2] and broker_like(x[0], x[3] if len(x) > 3 else '')]
    for name, comp, city, st in [f for f in paid if w1(f[0]) != own][:5]:
        c.execute('INSERT INTO firm VALUES (?,?,?,?,?)', (k, name, comp, city, st))
    sg, ph, role, src = signer(p), phone(p), None, f'Form 5500, plan year {y}'
    if sg: role = f'Signed the {y} Form 5500 for the {sg[1]}'
    elif ein in other_signers:           # no one named on the health plan's filing: who signed the employer's other plan filing
        v, yy = other_signers[ein]
        sg = signer(dict(sg=v[0], sgr=v[1], sgd=v[2]))
        if sg: role, src = f"Signed the employer's {yy} Form 5500 for another plan ({nodash(' '.join(v[3].split()).title())})", f'Form 5500, {yy} filings'
        if sg: ph = phone(dict(ph=v[4])) or ph          # the number on the filing that person signed
    if ph and any(typo_phone(p.get('ph'), x) for x in other_phones.get(ein, ())): ph = None   # a number one digit off its other filings: mis-keyed
    if sg or ph:
        c.execute('INSERT OR REPLACE INTO contact(ein, name, role, phone, source, url, date, kind) VALUES (?,?,?,?,?,?,?,?)',
                  (ein, sg[0] if sg else '', role if sg else 'Main number on the Form 5500', ph, src,
                   'https://www.efast.dol.gov/5500Search/', sg[2] if sg else '', 'filing'))
    # the renewal ahead (18 Dec 2026): a benefits seller's reason to call. Employers settle next year's vendors in the months
    # before the plan year starts, so a renewal 120 to 210 days out is the open window (strength 0.9); 60 to 119 days is late
    # and 211 to 240 early (0.6). The date is the plan year start on the latest filing, carried to its next anniversary; a
    # plan whose latest filing is a short year has no start on file and gets none. Dated 180 days before the renewal, so the
    # event (and its review key) is the same every week it is on the list.
    notes = []
    if y < Y_LAST and k in no4a_last:
        notes.append(f"Its {Y_LAST} filing no longer ticks health cover: these facts are from its {y} filing; read the newer one before you call")
    if year_drifted(p):
        d0, d1 = datetime.date.fromisoformat(year_drifted(p)), datetime.date.fromisoformat(year_start(p))
        notes.append(f"The filing gives the plan year start as {d0:%B} {d0.day}; its dates overlap the year before, so {d1:%B} {d1.day} is shown")
    others = [t for t in plans_of[ein] if t[0] != k and not side_plan(t[2]) and t[2]['l'] >= 500 and (t[2].get('py') or '')[:4] == (p.get('py') or '')[:4]]
    if others:
        notes.append(f"This employer files {len(others) + 1} medical plans for different groups of staff; the one shown is {plan_name(p) or 'its largest'} "
                     f"({p['l']:,} people)")
    covered = max((p['sl'][4] if p.get('sl') else 0) or 0, p.get('mp') or 0)
    if covered and p['l'] >= 500 and covered < .25 * p['l'] and not why:
        notes.append(f"Its filing counts {p['l']:,} participants, but its medical and stop-loss contracts cover {covered:,}: the health plan itself may be much smaller")
    if notes: odd[ein] = ((odd[ein] + '. ') if odd.get(ein) else '') + '. '.join(notes)
    winding = bool(p.get('act') is not None and p['l'] >= 100 and p['act'] < .25 * p['l'] and not why)   # most of its people gone within the year
    if winding and ein not in odd:
        odd[ein] = f"Active participants fell from {p['l']:,} to {p['act']:,} during the plan year: check the employer is still operating"
    if not sy and p.get('py') and y >= Y_LAST - 1 and not winding and not GROUP_PLAN.search(p['n'].upper()) and not (y < Y_LAST and k in no4a_last):
        try:
            # the insurance renews when its largest medical or stop-loss contract does; on most plans that is the plan year
            # start, but not all (Nyx: plan year May 1, every contract from October 1)
            start, pol = year_start(p), (p.get('pol') or '')[:10]
            b0 = datetime.date.fromisoformat(start)
            by_policy = False
            if pol:
                p0 = datetime.date.fromisoformat(pol)
                if (p0.month, p0.day) != (b0.month, b0.day):
                    # a contract cycle counts only when last year's filing shows the same one; a contract that began mid-year
                    # may renew with the plan year instead (Nysarc Nassau), so that account gets no renewal date at all
                    q_pol = ((years.get(y - 1) or {}).get(k) or {}).get('pol') or ''
                    if q_pol[5:10] != pol[5:10]: raise ValueError('contract cycle not confirmed')
                    b0, by_policy = p0, True
            nxt = next(d for d in (datetime.date(TODAY.year + k, b0.month, min(b0.day, 28) if b0.month == 2 else b0.day) for k in (0, 1, 2)) if d >= TODAY)
            ahead = (nxt - TODAY).days
            if 60 <= ahead <= 240:
                c.execute('INSERT OR IGNORE INTO event(ein,date,effective,type,strength,title,detail,source,confidence) VALUES (?,?,?,?,?,?,?,?,?)',
                          (ein, (nxt - datetime.timedelta(days=180)).isoformat(), nxt.isoformat(), 'plan_renewal', .9 if 120 <= ahead <= 210 else .6,
                           (f"Its largest health insurance contract renews {nxt:%B} {nxt.day}, {nxt.year}" if by_policy else f"Health plan year renews {nxt:%B} {nxt.day}, {nxt.year}"),
                           ('The policy start of its largest medical or stop-loss contract on Schedule A, carried to the next anniversary (its plan year starts on another date)'
                            if by_policy else 'The plan year start on its latest Form 5500, carried to the next anniversary'),
                           f'Form 5500 {y}', 'filing'))
        except ValueError: pass
    # plan-change events from the previous year's filing to the latest
    if y == Y_LAST and prev.get(ein):
        a, b = prev[ein], p['l']
        if a >= 100 and abs(b - a) / a >= .25:
            c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,confidence) VALUES (?,?,?,?,?,?,?,?)',
                      (ein, p['py'], 'plan_growth' if b > a else 'plan_shrink', .4, f"Plan {'grew' if b > a else 'shrank'} from {a:,} to {b:,} participants",
                       'Compare filings; participant counting can change between years', f'Form 5500 {Y_PREV} vs {Y_LAST}', 'filing'))
# employers whose only health plans are side plans: in the graph by name (WARN, SEC and news still match them), with no plan
# row and a check on every match. people is 0, not the side plan's count (Health Research's 590 were retirees): no plan size
# is known. 0 rather than NULL because rss_events.py compares people as numbers when two employers share a name.
no_plan_flag = {}                  # ein -> the 'check: ...' flag its WARN events carry
labelled = {k for kind, k, *_ in LABELS if kind == 'company'}
for ein, L in no_plan.items():
    k, y, p = L[0]
    c.execute('INSERT INTO company VALUES (?,?,?,?,?,?,?,?,?,?,?)', (ein, p['n'], norm(p['n']), p['c'], p['st'], p['zip'], p['naics'], 0, None, None, None))
    kinds = {}
    for kk, yy, pp in L: kinds.setdefault(side_plan(pp), plan_name(pp))
    what = ' and '.join(f'{SIDE_TEXT[s]} ({n})' for s, n in list(kinds.items())[:2])
    no_plan_flag[ein] = f'check: no current medical plan to show under this EIN (side plans on file: {what})'
    if ein not in labelled:          # an open reviewer or audit label keeps its own words; the event flag still says this
        c.execute('INSERT OR REPLACE INTO label VALUES (?,?,?,?,?)', ('company', ein, 'review',
                  f"No current medical plan to show under this EIN. Its Form 5500 health plans on file: {what}. Check where the employees' medical plan is filed.",
                  'plan rules 14 Dec 2026'))
for ein, why in odd.items():
    if ein not in labelled:
        c.execute('INSERT OR REPLACE INTO label VALUES (?,?,?,?,?)', ('company', ein, 'review', why + '.', 'plan rules 17 Dec 2026'))
print('companies', c.execute('select count(*) from company').fetchone()[0], f'({len(no_plan)} with no current medical plan: side plans only;',
      f'{sum(1 for w in odd.values() if "entry error" in w)} counts the filing contradicts, {sum(1 for w in odd.values() if "short plan year" in w)} plan year changes)')
# re-attach SEC identifiers (CIK, ticker) from events already linked by EIN
for ein, det in c.execute("select distinct ein, detail from event where type like 'sec%' and ein not like 'cik:%'").fetchall():
    cik = json.loads(det).get('cik'); f = CACHE / f'sub_{cik}.json'
    c.execute('UPDATE company SET cik=?, ticker=? WHERE ein=?', (cik, ','.join(json.loads(f.read_text()).get('tickers') or []) if f.exists() else None, ein))

# SEC registrants linked by EIN (deepdive.link_ciks): the company table was just rebuilt, so put their numbers back
if c.execute("select 1 from sqlite_master where name='cik_link'").fetchone():
    for cik, ein, ticker in c.execute('select cik, ein, ticker from cik_link where ein is not null').fetchall():
        c.execute("UPDATE company SET cik=?, ticker=? WHERE ein=? AND (cik IS NULL OR cik='')", (cik, ticker, ein))

# ---- SEC 8-K events already in the DB: titles and name checks by today's rules (common.sec_title, sec_name_check) ----
LABEL_OF = {'sec_restructuring': 'Restructuring or exit costs reported (8-K Item 2.05)', 'sec_bankruptcy': 'Bankruptcy or receivership reported (8-K Item 1.03)',
            'sec_acquisition': 'Acquisition or disposition completed (8-K Item 2.01)'}
n_sec = 0
for eid, ein, etype, title, det, conf, flags in c.execute("select id, ein, type, title, detail, confidence, flags from event where type like 'sec%'").fetchall():
    d = json.loads(det or '{}'); nm = d.get('sec_name') or title.split(':')[0]
    t = sec_title(nm, LABEL_OF.get(etype, title.split(': ', 1)[-1]), d.get('items'))
    co = c.execute('select name from company where ein=?', (ein,)).fetchone()
    flag = sec_name_check(nm, co[0]) if co else ''
    new_conf, new_flags = (('needs check' if flag else 'exact (EIN)'), flag) if co else (conf, flags or '')
    if (t, new_conf, new_flags) != (title, conf, flags or ''):
        c.execute('UPDATE OR IGNORE event SET title=?, confidence=?, flags=? WHERE id=?', (t, new_conf, new_flags, eid)); n_sec += 1
print('SEC events updated by the title and name rules:', n_sec)

# ---- WARN notices from every state reader (warn_states/<st>.py): match by normalised name, then grade the match ----
name_to_ein = collections.defaultdict(list)
for ein, n in c.execute('select ein, norm from company'):
    if n: name_to_ein[n].append(ein)
people_of, state_of, name_of, naics_of = {}, {}, {}, {}
for ein, people, st, name, naics in c.execute('select ein, people, state, name, naics from company'):
    people_of[ein], state_of[ein], name_of[ein], naics_of[ein] = people, st, name, naics or ''

# Soft checks added on 13 Dec 2026 after an audit of 40 matches outside California (wrong ones: Compass Inc. on Compass Group
# USA, M&M Manufacturing of Texas on an apparel maker in Puerto Rico, a Jack in the Box franchisee on Jack in the Box Inc.).
# They never drop a notice: each adds a 'check: ...' flag, so the match shows as 'needs check' until reviewers pass it.
# California's matches passed the 8 Dec blind review under the older rules and stay as reviewed: these checks skip the states
# in FROZEN. Empty FROZEN at the next California review (it would add checks to the three Chick-fil-A franchisee notices).
FROZEN = {'CA'}
# words that say what a business does, not which business it is: a name made only of these and single letters ("M&M
# Manufacturing" is M M MANUFACTURING) is shared by unrelated firms, like a one-word name
GENERIC = set('''MANUFACTURING MANUFACTURERS SERVICES SERVICE SOLUTIONS SYSTEMS SYSTEM LOGISTICS INDUSTRIES INDUSTRIAL ENTERPRISES
    ENTERPRISE INTERNATIONAL TECHNOLOGIES TECHNOLOGY PRODUCTS MANAGEMENT ASSOCIATES PARTNERS CONSULTING DISTRIBUTION DISTRIBUTORS
    DISTRIBUTING TRANSPORT TRANSPORTATION EXPRESS FOODS FOOD HEALTH CARE HEALTHCARE MEDICAL CENTER CENTERS NATIONAL AMERICAN UNITED
    GLOBAL GENERAL STAFFING RESOURCES SUPPLY CONSTRUCTION ENGINEERING INSURANCE FINANCIAL CAPITAL BRANDS SPECIALTY CONTRACTING
    ENERGY PACKAGING NORTH SOUTH EAST WEST'''.split())
ENTITY = re.compile(r'(?i)\b(inc|incorporated|llc|l\.l\.c|llp|lp|ltd|corp|corporation|company)\b')
FRANCHISE_NAICS = ('7225', '7211')   # restaurants and hotels: most units are run by franchisees or management companies

def other_entity(company, filer):
    """the separate legal entity a notice names in its '(...)' or ' - ...' part, as in 'Owens & Minor (Avid Medical, LLC)';
    '' when there is none or it is the filer's own family ("Dillard's Inc.(Dillard's Texas Central, LLC)", or initials:
    "MW Components (Matthew Warren Inc's ...)"). A 'd/b/a' part is a trade name, not another entity."""
    first = (norm(filer).split() or [''])[0]
    for x in re.findall(r'\(([^()]*(?:\([^()]*\)[^()]*)*)\)', company) + company.split(' - ')[1:]:
        if not ENTITY.search(x) or re.search(r'(?i)\bd\s*/?\s*b\s*/?\s*a\b', x): continue
        w = norm(x).split()
        if w and first and (w[0] == first or ''.join(t[0] for t in w[:len(first)]) == first): continue
        return ' '.join(x.split())
    return ''

def soft_checks(company, filer, ein, st, outside):
    """the 13 Dec checks for one matched notice (see FROZEN)"""
    out, n = [], norm(filer)
    if len(n.split()) == 1 and loose(filer) != loose(name_of[ein]):     # one word left only after dropping GROUP, HOLDINGS...
        diff = sorted(set(loose(filer).split()) ^ set(loose(name_of[ein]).split()))
        out.append('check: names match only without ' + ' and '.join(diff))
    if len(n.split()) > 1 and not [w for w in n.split() if len(w) > 1 and w not in GENERIC] and state_of[ein] != st:
        out.append(f'check: generic name matched {outside}')
    x = other_entity(company, filer)
    if x: out.append(f'check: the notice names another legal entity ({x})')
    if naics_of[ein].startswith(FRANCHISE_NAICS) and not ENTITY.search(filer):
        out.append('check: brand name without a legal entity (a franchisee or operator may be the employer)')
    return out

# keep a notice dated (notice date, else effective date) no more than 400 days before TODAY, or whose layoff is still ahead:
# EDD lists Merakey's four Chico notices as filed 2023-11-03, effective 2027-01-15
since, today = (TODAY - datetime.timedelta(days=400)).isoformat(), TODAY.isoformat()
xlsx_args = [a for a in sys.argv[1:] if a.lower().endswith('.xlsx')]
readers = warn_states.readers()
for st, err in sorted(warn_states.ERRORS.items()): print(f'WARN {st}: reader did not load, skipped ({err})')
if xlsx_args and 'CA' not in readers: print('WARN: .xlsx arguments ignored: the California reader is not loaded')
total = collections.Counter()
EVENT_SQL = 'INSERT OR IGNORE INTO event(ein,date,effective,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?,?)'
unmatched = []   # inserted after every matched notice, so matched events keep the ids the California-only engine gave them
for st, mod in readers.items():
    source, page = getattr(mod, 'SOURCE', ''), getattr(mod, 'PAGE', '')
    try:
        if not source: raise ValueError('the reader has no SOURCE')
        got = [r for f in xlsx_args for r in mod.parse_file(f)] if st == 'CA' and xlsx_args else mod.parse(warn_states.folder(st))
        rows, dropped = warn_states.check(got, st)
    except Exception as e:                                       # a broken reader or a changed file never stops the others
        print(f'WARN {st}: parse failed, skipped ({type(e).__name__}: {e})'); continue
    outside = 'outside ' + warn_states.state_name(st)
    n = collections.Counter({'read': len(rows) + sum(dropped.values())})
    seen = set()
    for d in rows:
        notice, eff = d['notice_date'], d['effective_date']
        if not (notice or eff): n['undated'] += 1; continue
        if (notice or eff) < since and not (eff and eff >= today): continue
        n['in window'] += 1
        url = d['url'] or page
        if not url: n['no source link'] += 1; continue
        company, kind, address, cnt = d['company'], d['kind'].strip(), d['address'], d['count'] or 0
        # Illinois 'Possible Closure' is a closure the employer may still avoid: a layoff event (never "closing" to a client)
        closure, temporary = 'closure' in kind.lower() and 'possible' not in kind.lower(), 'temporary' in kind.lower()
        filer = re.sub(r'\(.*?\)', ' ', company).split(' - ')[0]          # "Qualcomm Incorporated (3165 Kifer Road)", "Federal Express Corporation - Gardena"
        cands = name_to_ein.get(norm(filer), [])
        ein = max(cands, key=lambda e: people_of[e] or 0) if cands else 'warn:' + (norm(filer) or norm(company))
        if ein == 'warn:': n['no usable name'] += 1; continue
        key = (ein, notice, eff, address, cnt)
        if key in seen: n['duplicates'] += 1; continue           # same notice listed twice
        seen.add(key)
        flags = []
        if cands:
            reviewed = ein in verified and st in VERIFIED_IN
            lab = wrong_label(filer, ein, st) or ('reviewer' if norm(company) in bad_filers else None)
            if lab: flags.append(f'wrong company ({lab} label)')
            if len(norm(company).split()) == 1 and state_of[ein] != st and not reviewed: flags.append(f'check: one-word name matched {outside}')
            if st not in FROZEN: flags += soft_checks(company, filer, ein, st, outside)
        if temporary: flags.append('temporary')
        if cands and ein not in no_plan_flag and cnt > 1.5 * max(people_of[ein], 1): flags.append('layoff larger than plan: check match')
        if cands and ein in no_plan_flag: flags.append(no_plan_flag[ein])   # its only health plans are side plans (no plan size)
        # hard flags first: client_run keeps an event whose flags start with 'check:', so a hard flag must never follow a check
        # (California keeps its reviewed order; there "check: one-word ...; temporary" still reads as a check, see FROZEN)
        if st not in FROZEN: flags.sort(key=lambda f: f.startswith('check'))
        hard = [f for f in flags if not f.startswith('check')]
        conf = 'unmatched' if not cands else \
            'low' if hard else ('needs check' if flags else ('verified' if reviewed else ('high' if state_of[ein] == st else 'medium')))
        strength = 0 if flags and flags[0].startswith('wrong') else (.3 if temporary else (1.0 if closure else .8))
        detail = dict(count=cnt, kind=kind, address=address, county=d['county'], filer=company, state=st, city=d['city'])
        if not notice: detail['date_is'] = 'effective'          # no notice date published: the event is dated by the layoff
        if d.get('effective_through'): detail['effective_through'] = d['effective_through']   # PA gives ranges: the first day is 'effective'
        if d.get('notice_month'): detail['notice_month'] = d['notice_month']   # NJ and PA: the month the state published
        ev = (ein, notice or eff, eff, 'warn_' + ('closure' if closure else 'layoff'), strength,
              f"WARN: {cnt} {kind.lower()} at {address.strip()[:60]}", json.dumps(detail), source, url, conf, '; '.join(flags))
        if cands:
            n['events'] += c.execute(EVENT_SQL, ev).rowcount
            n['matched'] += 1; n['flagged'] += bool(flags)
            c.execute('INSERT INTO site VALUES (?,?,?,?)', (ein, address, d['county'], 'WARN' if st == 'CA' else f'WARN {st}'))
        else:
            unmatched.append(ev); n['unmatched'] += 1
    total.update(n)
    extra = ''.join(f', {n[k]} {k}' for k in ('duplicates', 'undated', 'no usable name', 'no source link') if n[k])
    extra += ''.join(f', {v} dropped ({k})' for k, v in dropped.items())
    if not n['read'] and not (st == 'CA' and xlsx_args):
        f = warn_states.folder(st)
        if not (f.is_dir() and any(p.is_file() for p in f.iterdir())): extra += ', nothing fetched yet (run warn_fetch.py)'
    print(f"WARN {st}: {n['read']} rows read, {n['in window']} in window, {n['matched']} matched, {n['unmatched']} unmatched, "
          f"{n['flagged']} flagged, {n['events']} matched events{extra}")
c.executemany(EVENT_SQL, unmatched)
c.commit()
q = lambda sql: c.execute(sql).fetchone()[0]
print('WARN all states:', total['read'], 'rows |', total['in window'], 'in window |', total['matched'], 'matched |', total['unmatched'], 'unmatched | events',
      q("select count(*) from event where type like 'warn%' and ein not like 'warn:%'"), 'matched +', q("select count(*) from event where ein like 'warn:%'"),
      'unmatched | flagged', q("select count(*) from event where type like 'warn%' and ein not like 'warn:%' and flags<>''"))
# one line per kind of label: the 'partly insured' ones carry their own numbers after the colon
print('funding labels', sorted(collections.Counter(f.split(':')[0] for (f,) in c.execute('select fund from plan')).items()))
