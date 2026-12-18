"""Indux Pipeline engine, step 1: compact yearly extracts of every single-employer health plan (100+ people)
from the DOL Form 5500 bulk files, 2009 to 2025. Reads the zips directly (disk is tight; nothing is unzipped).
Output: data/hist/<year>.json (or $TRACER_HIST), one record per plan, keyed EIN-PN.
Fields per plan: n name, pnm plan name, wc welfare benefit codes (4A health, 4B life, 4D dental, 4E vision...), c city,
st state, zip, naics, py plan year begin, l participants (any benefit), act active at year end and ab active at the start
(None when the filing leaves the line blank), sf 1 if general assets or a trust fund the plan (needed before stop-loss
counts as self-funding), sfk which of them ('g' general assets, 't' trust, 'gt' both), ins insurance box ticked,
sl the largest stop-loss contract [carrier, from, to, premium (10a, else 9a), persons covered, claims paid, also-health flag,
9a-report flag, contract number], hc contract numbers ticked health, HMO or PPO (any row, stop-loss too; not dental or vision only),
prev the plan's previous EIN-PN when it was refiled under a new sponsor EIN,
car up to four insured medical carriers (contract_kind() 'medical' only: the four covering the most people, listed
alphabetically), mp persons covered on all those contracts (None when one of them gives no count), dv 1 when every health, HMO or PPO contract is dental or vision, dvn 1 when every such carrier is
named dental or vision (the rule before December 13, 2026: build_graph.py keeps its company list on it),
brk firms paid, pv service providers, fin final filing, short short plan year, init first filing, pe plan year end,
sy [begin, end] of a later short plan year on file in the same dataset (the plan year changed; December 17, 2026),
sg the person who signed the filing for the plan sponsor (else for the administrator), sgr 's' or 'a' for which, sgd the day
they signed, ph the sponsor's phone number as filed (December 18, 2026: the named contact on each account).
Run: python3 data/build_history.py [years...]   (raw zips from data/fetch_dol.sh, or TRACER_DOL_RAW=<folder>)
"""
import os, csv, io, json, re, sys, zipfile, collections, datetime
from pathlib import Path
csv.field_size_limit(10**9)
RAW = Path(os.environ.get('TRACER_DOL_RAW', Path(__file__).resolve().parent / 'dol-raw'))
OUT = Path(os.environ.get('TRACER_HIST', Path(__file__).resolve().parent / 'hist'))

def rows(year, kind):
    z = zipfile.ZipFile(RAW / f'{kind}_{year}_Latest.zip')
    name = [n for n in z.namelist() if n.lower().endswith('.csv')][0]
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding='latin-1', newline=''))

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0

def count(x):
    """a head count from the filing, or None when the line is blank"""
    x = (x or '').strip()
    return int(num(x)) if x else None

def g(r, *keys):
    for k in keys:
        v = r.get(k)
        if v: return v.strip()
    return ''

# ---- Schedule A: which contracts are insured medical (December 14, 2026, after the When reviews of December 13) ----
# A contract is insured medical only when its health box is ticked (or HMO or PPO with neither dental nor vision ticked)
# and it is not one of these, each seen on a reviewed plan:
#   dental or vision: an HMO or PPO ticked with dental or vision and no health box (United Concordia on Kimberly-Clark,
#     Kaiser Foundation Health Plan of the Northwest on Intel: dental HMOs), or a carrier named Dental or Vision;
#   empty: no one covered and no premium (MetLife 'health' on Intel, 0 persons, $0);
#   limited: telemedicine, EAP, accident, critical illness, hospital indemnity, prepaid dental and the like, priced like it.
#     A contract is limited when (a) its carrier only sells that kind of cover (Teladoc on Eclipse; LIMITED_NAME), or
#     (b) its 'other benefit' text names it (LIMITED_TEXT: Kepro 'EAP' on Servatron, Cigna 'prepaid dental' ticked health on
#     Prudential) or its carrier is a life and supplemental insurer that sells no major medical (SUPPLEMENTAL: Reliance
#     Standard 'health and drug' contracts on Eclipse), and it costs under MEDICAL_MIN a year per person covered (or gives no
#     premium or head count). Major medical costs several thousand dollars a person a year: Kepro cost $28, Teladoc $60,
#     Reliance Standard $280 to $1,488, Cigna's prepaid dental $326. The premium is annualised when the policy ran for part of
#     the year. A low premium alone never makes a medical carrier's contract limited: Anthem's PPO on Haynes Furniture reported
#     $11,545 for 146 people in 2025 ($1.35M for 183 in 2024), and many filings report part of the premium only.
MEDICAL_MIN = 2000
LIMITED_TEXT = re.compile(r'TELE ?MED|TELE ?HEALTH|VIRTUAL|EMPLOYEE ASSISTANCE|\bEAP\b|ACCIDENT|CRITICAL|CANCER|HOSPITAL|INDEMNITY|'
                          r'DISMEMBER|AD ?& ?D|SPECIFIED DISEASE|TRANSPLANT|LEGAL|DISCOUNT|\bGAP\b|\bMEC\b|MINIMUM ESSENTIAL|'
                          r'LIMITED|WELLNESS|ADVOCA|DENTAL|VISION|EVACUATION|TRAVEL')
LIMITED_NAME = re.compile(r'TELADOC|MDLIVE|AMWELL|AMERICAN WELL|DOCTOR ON DEMAND|RECURO|98POINT6|TELE ?MED|TELE ?HEALTH|'
                          r'HEALTH ADVOCATE|EMPLOYEE ASSISTANCE|\bEAP\b|COMPSYCH|TELUS HEALTH|KEPRO|CURALINC|NEW DIRECTIONS BEHAVIORAL|MAGELL[AE]N')
SUPPLEMENTAL = re.compile(r'METROPOLITAN LIFE|\bMETLIFE\b|RELIANCE STANDARD|TRANSAMERICA|\bAFLAC\b|AMERICAN FAMILY LIFE|COLONIAL LIFE|'
                          r'\bUNUM\b|HARTFORD|ALLSTATE|AMERICAN FIDELITY|AMERICAN HERITAGE|GUARDIAN|PRINCIPAL LIFE|SUN LIFE|'
                          r'LINCOLN (NATIONAL|LIFE)|MUTUAL OF OMAHA|UNITED OF OMAHA|\bVOYA\b|FOUR EVER LIFE|NEW YORK LIFE|CHUBB|'
                          r'GLOBE LIFE|STANDARD INSURANCE|MADISON NATIONAL|CONTINENTAL AMERICAN|FIDELITY SECURITY LIFE|BOSTON MUTUAL|'
                          r'TRUSTMARK|SYMETRA|COMBINED INSURANCE|WASHINGTON NATIONAL|PROTECTIVE LIFE|AMERICAN UNITED LIFE|EQUITABLE|'
                          r'LEGALSHIELD|PRE ?PAID LEGAL|PAN[ -]?AMERICAN LIFE|'
                          # retiree supplement, drug and dental carriers priced far below major medical (Woodward 2025: Elixir $1,550,
                          # Companion Life $837 and Ameritas $866 a person on 415 retirees; reviews of December 18, round five)
                          r'\bELIXIR\b|COMPANION LIFE|AMERITAS')

def tick(r, box): return r.get(f'WLFR_BNFT_{box}_IND') == '1'

def stop_loss(r):
    """a stop-loss contract: its box ticked, or written under 'Other' with the box left blank (CTDI 2024: Sun Life 'STOP LOSS
    SPECIFIC ONLY', 4,585 people, $1.5M, filed under Other; reviews of December 18, round seven)"""
    return tick(r, 'STOP_LOSS') or bool(re.search(r'\bSTOP[ -]?LOSS\b', g(r, 'WLFR_TYPE_BNFT_OTH_TEXT').upper()))

# major medical carriers: a contract with every benefit box left blank is medical when its carrier is one of these and it is
# priced like medical (Johnson & Johnson 2025: Kaiser of California, HMSA and Cigna International filed with no box ticked;
# reviews of December 18, round seven)
MEDICAL_CARRIER = re.compile(r'KAISER|\bHMSA\b|HAWAII MEDICAL SERVICE|CIGNA|AETNA|UNITED ?HEALTH|BLUE CROSS|BLUE SHIELD|ANTHEM|HUMANA|'
                             r'HEALTH NET|HIGHMARK|REGENCE|PREMERA|EMBLEMHEALTH|HARVARD PILGRIM|TUFTS|PRIORITY HEALTH|SELECTHEALTH|'
                             r'\bMEDICA\b|GEISINGER|CAREFIRST|WELLMARK|EXCELLUS|AMERIHEALTH|INDEPENDENCE|HEALTHPARTNERS|OSCAR')
BOXES = ('HEALTH', 'DENTAL', 'VISION', 'LIFE_INSUR', 'TEMP_DISAB', 'LONG_TERM_DISAB', 'UNEMP', 'DRUG', 'STOP_LOSS', 'HMO', 'PPO', 'INDEMNITY', 'OTHER')
def blank_medical(r):
    """no box ticked at all, a major medical carrier, and a premium of MEDICAL_MIN or more a year per person covered"""
    if any(tick(r, b) for b in BOXES) or not MEDICAL_CARRIER.search(g(r, 'INS_CARRIER_NAME').upper()): return False
    if re.search(r'\b(DENTAL|VISION|LIFE)\b', g(r, 'INS_CARRIER_NAME').upper()): return False
    persons, prem = int(num(r.get('INS_PRSN_COVERED_EOY_CNT'))), premium(r)[0]
    return persons > 0 and prem > 0 and annual(prem, g(r, 'INS_POLICY_FROM_DATE'), g(r, 'INS_POLICY_TO_DATE')) / persons >= MEDICAL_MIN

def health_tick(r):
    """the row covers health: the health box, or HMO or PPO with neither dental nor vision ticked (a dental HMO is dental:
    Resideo's Cigna stop-loss row ticks dental, HMO and stop-loss, and its 'other' text says prepaid dental; December 17)"""
    return tick(r, 'HEALTH') or ((tick(r, 'HMO') or tick(r, 'PPO')) and not (tick(r, 'DENTAL') or tick(r, 'VISION')))

def premium(r):
    """line 10a when present, else line 9a (a carrier that also reports the plan's own claims puts them in 9a on the same row)"""
    p9, p10 = (num(r.get('WLFR_PREMIUM_RCVD_AMT')) or num(r.get('WLFR_TOT_EARNED_PREM_AMT'))), num(r.get('WLFR_TOT_CHARGES_PAID_AMT'))
    return p10 or p9, p9, p10

def annual(prem, frm, to):
    """a premium scaled to a full year when the policy ran for part of one (28 to 330 days)"""
    try: days = (datetime.date.fromisoformat(to[:10]) - datetime.date.fromisoformat(frm[:10])).days + 1
    except (TypeError, ValueError): return prem
    return prem * 365 / days if 28 <= days <= 330 else prem

def contract_kind(r):
    """one Schedule A row: None (not a health contract, or stop-loss), 'dv' dental or vision, 'empty', 'limited' or 'medical'"""
    if stop_loss(r): return None
    if blank_medical(r): return 'medical'
    if not (tick(r, 'HEALTH') or tick(r, 'HMO') or tick(r, 'PPO')): return None
    name = g(r, 'INS_CARRIER_NAME').upper()
    if not tick(r, 'HEALTH') and (tick(r, 'DENTAL') or tick(r, 'VISION')): return 'dv'
    if re.search(r'\b(DENTAL|VISION)\b', name): return 'dv'
    persons, prem = int(num(r.get('INS_PRSN_COVERED_EOY_CNT'))), premium(r)[0]
    if persons <= 0 and prem <= 0: return 'empty'
    # a Medicare Advantage contract number (H or R and four digits: Albemarle's Sierra Health 'H2001') is retiree cover
    if re.fullmatch(r'[HR]\d{4}', re.sub(r'[^A-Z0-9]', '', g(r, 'INS_CONTRACT_NUM').upper())): return 'retiree'
    if LIMITED_NAME.search(name): return 'limited'
    cheap = not (persons > 0 and prem > 0) or annual(prem, g(r, 'INS_POLICY_FROM_DATE'), g(r, 'INS_POLICY_TO_DATE')) / persons < MEDICAL_MIN
    if cheap and (LIMITED_TEXT.search(g(r, 'WLFR_TYPE_BNFT_OTH_TEXT').upper()) or SUPPLEMENTAL.search(name)): return 'limited'
    return 'medical'

def contract_id(r):
    """the contract number, upper case letters and digits only; '' when it says nothing ('N/A', 'VARIOUS', '00000')"""
    c = re.sub(r'[^A-Z0-9]', '', g(r, 'INS_CONTRACT_NUM').upper())
    return '' if len(c) < 3 or c in ('NONE', 'VARIOUS', 'NA', 'TBD', 'PENDING') or not c.strip('0') else c

def build(year):
    OUT.mkdir(parents=True, exist_ok=True)
    plans, ack, shorts = {}, {}, {}
    no4a = set()   # welfare plans whose filing this year no longer ticks health (4A): an older health filing of theirs is stale
    work = {}      # EIN -> [active participants, all participants, plan name] of its largest retirement plan: the closest public count
                   # of its employees (a health plan counts only those enrolled). For the company deep dive (18 Dec 2026)
    phones = {}    # EIN -> every sponsor phone on its filings this year: a number one digit off the others is a typo
    signers = {}   # EIN -> [name, 's' sponsor or 'a' administrator, signed date, plan name, sponsor phone]: the newest signature on any
                   # of the employer's Form 5500 filings (its 401(k) too), for plans whose own filing names no one (18 Dec 2026)
    refiled = {}   # old EIN-PN -> [new EIN-PN, year, plan year begin, new sponsor name, name reported for the old sponsor]
    for r in rows(year, 'F_5500'):
        le, lp, ek = g(r, 'LAST_RPT_SPONS_EIN'), g(r, 'LAST_RPT_PLAN_NUM'), g(r, 'SPONS_DFE_EIN') + '-' + g(r, 'SPONS_DFE_PN')
        if le and lp and le + '-' + lp != ek:   # the plan moved to a new sponsor EIN (any plan type, so a non-health refile still counts)
            refiled[le + '-' + lp] = [ek, year, g(r, 'FORM_PLAN_YEAR_BEGIN_DATE'), g(r, 'SPONSOR_DFE_NAME'), g(r, 'LAST_RPT_SPONS_NAME')]
        if (r.get('TYPE_PENSION_BNFT_CODE') or '').strip() and g(r, 'SPONS_DFE_EIN') and r.get('TYPE_PLAN_ENTITY_CD') != '1':
            wa, wt = count(r.get('TOT_ACTIVE_PARTCP_CNT')) or 0, int(num(r.get('TOT_PARTCP_BOY_CNT')))
            if wa > (work.get(g(r, 'SPONS_DFE_EIN')) or [0])[0]: work[g(r, 'SPONS_DFE_EIN')] = [wa, wt, g(r, 'PLAN_NAME')[:80]]
        ph_ = re.sub(r'\D', '', g(r, 'SPONS_DFE_PHONE_NUM'))
        if len(ph_) == 10 and g(r, 'SPONS_DFE_EIN'): phones.setdefault(g(r, 'SPONS_DFE_EIN'), set()).add(ph_)
        sn = g(r, 'SPONS_SIGNED_NAME', 'SPONS_MANUAL_SIGNED_NAME', 'ADMIN_SIGNED_NAME', 'ADMIN_MANUAL_SIGNED_NAME')
        if sn and g(r, 'SPONS_DFE_EIN'):
            sd = g(r, 'SPONS_SIGNED_DATE', 'SPONS_MANUAL_SIGNED_DATE', 'ADMIN_SIGNED_DATE', 'ADMIN_MANUAL_SIGNED_DATE')[:10]
            cur_s = signers.get(g(r, 'SPONS_DFE_EIN'))
            if not cur_s or sd > cur_s[2]:
                signers[g(r, 'SPONS_DFE_EIN')] = [sn, 's' if g(r, 'SPONS_SIGNED_NAME', 'SPONS_MANUAL_SIGNED_NAME') else 'a', sd, g(r, 'PLAN_NAME')[:80], re.sub(r'\D', '', g(r, 'SPONS_DFE_PHONE_NUM'))]
        if '4A' not in (r.get('TYPE_WELFARE_BNFT_CODE') or ''):
            if (r.get('TYPE_WELFARE_BNFT_CODE') or '').strip(): no4a.add(g(r, 'SPONS_DFE_EIN') + '-' + g(r, 'SPONS_DFE_PN'))
            continue
        if r.get('TYPE_PLAN_ENTITY_CD') == '1': continue                 # multiemployer funds
        n = int(num(r.get('TOT_PARTCP_BOY_CNT')) or num(r.get('TOT_ACTIVE_PARTCP_CNT')))
        if n < 100: continue
        ein = g(r, 'SPONS_DFE_EIN')
        if not ein: continue
        k = ein + '-' + g(r, 'SPONS_DFE_PN')
        py = g(r, 'FORM_PLAN_YEAR_BEGIN_DATE')
        cur = plans.get(k)
        short = 1 if r.get('SHORT_PLAN_YR_IND') == '1' else 0
        if short and py > (shorts.get(k) or ('',))[0]: shorts[k] = (py, g(r, 'FORM_TAX_PRD'))
        # a full-year filing beats a short-year one; then the later plan year; then an amendment over the original
        if cur and (cur['short'] == 0, cur['py'], cur['amd']) >= (short == 0, py, 1 if r.get('AMENDED_IND') == '1' else 0): continue   # an amendment corrects the original
        sfk = ('g' if r.get('BENEFIT_GEN_ASSET_IND') == '1' else '') + ('t' if r.get('BENEFIT_TRUST_IND') == '1' else '')
        ins = 1 if (r.get('BENEFIT_INSURANCE_IND') == '1' or r.get('FUNDING_INSURANCE_IND') == '1') else 0
        plans[k] = dict(ack=r['ACK_ID'], ein=ein, n=g(r, 'SPONSOR_DFE_NAME'), pnm=g(r, 'PLAN_NAME'), wc=g(r, 'TYPE_WELFARE_BNFT_CODE'),
                        st=g(r, 'SPONS_DFE_LOC_US_STATE', 'SPONS_DFE_MAIL_US_STATE'),
                        c=g(r, 'SPONS_DFE_LOC_US_CITY', 'SPONS_DFE_MAIL_US_CITY').title(), zip=g(r, 'SPONS_DFE_LOC_US_ZIP', 'SPONS_DFE_MAIL_US_ZIP')[:5],
                        naics=g(r, 'BUSINESS_CODE')[:6], py=py, pe=g(r, 'FORM_TAX_PRD'), l=n, act=count(r.get('TOT_ACTIVE_PARTCP_CNT')), ab=count(r.get('TOT_ACT_PARTCP_BOY_CNT')),
                        sf=1 if sfk else 0, sfk=sfk, ins=ins,
                        u=1 if r.get('COLLECTIVE_BARGAIN_IND') == '1' else 0, amd=1 if r.get('AMENDED_IND') == '1' else 0,
                        adm=g(r, 'ADMIN_NAME') if r.get('ADMIN_NAME_SAME_SPON_IND') != '1' else '', fin=1 if r.get('FINAL_FILING_IND') == '1' else 0,
                        short=short, init=1 if r.get('INITIAL_FILING_IND') == '1' else 0,
                        sg=g(r, 'SPONS_SIGNED_NAME', 'SPONS_MANUAL_SIGNED_NAME', 'ADMIN_SIGNED_NAME', 'ADMIN_MANUAL_SIGNED_NAME'),
                        sgr='s' if g(r, 'SPONS_SIGNED_NAME', 'SPONS_MANUAL_SIGNED_NAME') else ('a' if g(r, 'ADMIN_SIGNED_NAME', 'ADMIN_MANUAL_SIGNED_NAME') else ''),
                        sgd=g(r, 'SPONS_SIGNED_DATE', 'SPONS_MANUAL_SIGNED_DATE', 'ADMIN_SIGNED_DATE', 'ADMIN_MANUAL_SIGNED_DATE')[:10], ph=re.sub(r'\D', '', g(r, 'SPONS_DFE_PHONE_NUM')),
                        prev=(g(r, 'LAST_RPT_SPONS_EIN') + '-' + g(r, 'LAST_RPT_PLAN_NUM')) if g(r, 'LAST_RPT_SPONS_EIN') else '')
    for k, p in plans.items():
        ack[p['ack']] = k
        # a short plan year that began after the record kept: the plan year changed (CEC Electrical: full year from
        # September 1, then a short year September 1 to December 31, 2025, so 'September 1' no longer holds)
        if k in shorts and shorts[k][0] > p['py']: p['sy'] = list(shorts[k])
    sl, bcomm = collections.defaultdict(list), collections.Counter()
    car, old_car, kinds = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(list)
    persons = collections.defaultdict(dict)        # plan -> {(carrier, contract): persons covered} on insured medical contracts
    hc = collections.defaultdict(set)
    prem_all, prem_med = collections.Counter(), collections.Counter()
    pol, pol_sz = {}, {}
    cheap = collections.defaultdict(set)   # medical contracts under $500 a person a year (see the head counts below)
    for r in rows(year, 'F_SCH_A'):
        k = ack.get(r['ACK_ID'])
        if not k: continue
        prem_all[k] += premium(r)[0]
        if (stop_loss(r) or contract_kind(r) == 'medical') and g(r, 'INS_POLICY_FROM_DATE') and premium(r)[0] > pol_sz.get(k, 0):
            pol[k], pol_sz[k] = g(r, 'INS_POLICY_FROM_DATE')[:10], premium(r)[0]
        if contract_kind(r) == 'medical': prem_med[k] += premium(r)[0]
        name = g(r, 'INS_CARRIER_NAME').title()
        bcomm[k] += num(r.get('INS_BROKER_COMM_TOT_AMT')) + num(r.get('INS_BROKER_FEES_TOT_AMT'))
        health = tick(r, 'HEALTH') or tick(r, 'PPO') or tick(r, 'HMO')
        if health_tick(r) and contract_id(r): hc[k].add(contract_id(r))
        if stop_loss(r):
            # premium: experience-rated (line 9a) or non-experience-rated (line 10a, where most stop-loss premiums are reported)
            prem, p9, p10 = premium(r)
            # an empty row (no one covered, no premium) is no proof of stop-loss, as an empty medical row is no insured contract
            # (Surefox: an empty Cigna dental and stop-loss row on a short year; December 17)
            if prem <= 0 and int(num(r.get('INS_PRSN_COVERED_EOY_CNT'))) <= 0: continue
            # a stop-loss tick on a life and supplemental insurer's contract that also ticks life or disability is no medical
            # stop-loss (Regency Integrated: Pan-American Life contracts ticking life, indemnity and AD&D; December 18)
            if (tick(r, 'LIFE_INSUR') or tick(r, 'TEMP_DISAB') or tick(r, 'LONG_TERM_DISAB')) and SUPPLEMENTAL.search(g(r, 'INS_CARRIER_NAME').upper()): continue
            sl[k].append((name, g(r, 'INS_POLICY_FROM_DATE'), g(r, 'INS_POLICY_TO_DATE'), prem, int(num(r.get('INS_PRSN_COVERED_EOY_CNT'))),
                          num(r.get('WLFR_CLAIMS_PAID_AMT')), 1 if health_tick(r) else 0, 1 if (p9 and p10) else 0, contract_id(r)))
            continue
        if not (name and (health or blank_medical(r))): continue      # a medical contract filed with every box blank (J&J, round seven)
        old_car[k].add(name)                                             # the list before December 13 (dvn below)
        kind = contract_kind(r)
        kinds[k].append(kind)
        if kind == 'medical':
            car[k].add(name)
            key = (name.upper(), contract_id(r) or str(len(persons[k])))
            n = int(num(r.get('INS_PRSN_COVERED_EOY_CNT')))               # None: the contract gives no head count
            pr = premium(r)[0]
            if n > 0 and pr > 0 and annual(pr, g(r, 'INS_POLICY_FROM_DATE'), g(r, 'INS_POLICY_TO_DATE')) / n < 500: cheap[k].add(key)
            persons[k][key] = max(persons[k].get(key) or 0, n) if n > 0 else persons[k].get(key)
    brk = collections.defaultdict(lambda: collections.defaultdict(float))
    bloc = {}
    for r in rows(year, 'F_SCH_A_PART1'):
        k = ack.get(r['ACK_ID'])
        if not k: continue
        name = g(r, 'INS_BROKER_NAME')
        if not name: continue
        # a payee on the broker schedule that is no broker: the form's own code says third-party administrator (5), bank,
        # trust company, fund or investment manager (1, 2, 6, 7), or it was paid a fee described as administrative and no
        # commission (Workday Inc on Patient First: $12,363 'administrative'; reviews of December 18, round four)
        code, fee_text = g(r, 'INS_BROKER_CODE'), g(r, 'INS_BROKER_FEES_PD_TEXT').upper()
        if code in ('1', '2', '5', '6', '7'): continue
        if not num(r.get('INS_BROKER_COMM_PD_AMT')) and re.search(r'ADMIN|TPA|CLAIMS|SOFTWARE|TECHNOLOGY|PLATFORM|ENROLL', fee_text) and code != '3': continue
        # a carrier's general agency paid an override on the carrier's side, not the employer's broker (Indigo Insurance Services,
        # a Blue Cross Blue Shield of Massachusetts agency, on Buitoni: 'GENERAL AGENT OVERRIDE'; reviews of December 18, round five)
        # widened December 18, round nine: any payee paid only overrides (Emerson Rogers, a USI wholesale general agency, on
        # Employee Owned Holdings: 'OVERRIDES', no commission)
        if not num(r.get('INS_BROKER_COMM_PD_AMT')) and re.search(r'\bOVERRIDES?\b', fee_text): continue
        brk[k][name] += num(r.get('INS_BROKER_COMM_PD_AMT')) + num(r.get('INS_BROKER_FEES_PD_AMT'))
        bloc[name] = (g(r, 'INS_BROKER_US_CITY').title(), g(r, 'INS_BROKER_US_STATE'))
    prov = collections.defaultdict(list)
    for r in rows(year, 'F_SCH_C_PART1_ITEM2'):
        k = ack.get(r['ACK_ID'])
        if not k: continue
        prov[k].append((g(r, 'PROVIDER_OTHER_NAME'), g(r, 'PROVIDER_OTHER_SRVC_CODES'),
                        round(num(r.get('PROVIDER_OTHER_DIRECT_COMP_AMT')) + num(r.get('PROV_OTHER_TOT_IND_COMP_AMT'))), g(r, 'PROVIDER_OTHER_RELATION')[:40]))
    for k, p in plans.items():
        # the stop-loss contract in force at the end of the plan year, then the largest: a contract that ended mid-year is not
        # the one to show (Nysarc: Anthem to April 30, another carrier from May 1; reviews of December 18)
        s = sorted(sl.get(k, []), key=lambda x: (x[2] or '', x[3]), reverse=True)
        # [carrier, from, to, premium, persons covered, claims paid, 1 if the row also covers health/PPO/HMO,
        #  1 if it also carries a 9a whole-plan report, contract number]
        p['sl'] = list(s[0][:3]) + [round(s[0][3]), s[0][4], round(s[0][5]), s[0][6], s[0][7], s[0][8]] if s else None
        p['hc'] = sorted(hc.get(k, []))[:10]
        p['pol'] = pol.get(k)                                   # policy start of the largest medical or stop-loss contract
        # the four medical carriers covering the most people, in alphabetical order as before (Ford's hourly plan has six:
        # Priority Health's 2,382 people beat Kaiser's few; a plan with four or fewer lists every one, unchanged)
        size = collections.Counter()
        for (cn, _), n in persons.get(k, {}).items(): size[cn] += n or 0
        p['car'] = sorted(sorted(car.get(k, []), key=lambda x: (-size[x.upper()], x))[:4])
        # a contract listing everyone for a token premium double-counts people (Apple: Cigna, 101,108 people at about $21 a
        # person a year, beside Kaiser's 22,798). When the contracts together cover over 115% of the active participants, the
        # ones under $500 a person a year are left out of the head count. A low premium alone changes nothing (Haynes Furniture).
        pk = persons.get(k, {})
        if p.get('act') and cheap.get(k) and sum(v or 0 for v in pk.values()) > 1.15 * p['act']:
            pk = {kk: v for kk, v in pk.items() if kk not in cheap[k]}
        counts = list(pk.values())
        p['mp'] = None if (not counts or None in counts) else sum(counts)
        p['dv'] = 1 if kinds.get(k) and all(x == 'dv' for x in kinds[k]) else 0
        p['ma'] = 1 if 'retiree' in (kinds.get(k) or []) else 0       # an insured Medicare Advantage contract: retiree cover
        p['lim'] = sum(1 for x in (kinds.get(k) or []) if x == 'limited')   # contracts ticked health that are limited cover
        oc = sorted(old_car.get(k, []))[:4]
        p['dvn'] = 1 if oc and all('DENTAL' in x.upper() or 'VISION' in x.upper() for x in oc) else 0
        p['bc'] = round(bcomm.get(k, 0))
        b = sorted(brk.get(k, {}).items(), key=lambda x: -x[1])[:5]
        p['brk'] = [[n, round(v)] + list(bloc.get(n, ('', ''))) for n, v in b]
        p['pv'] = sorted(prov.get(k, []), key=lambda x: -x[2])[:6]
        del p['ack']
    with open(OUT / f'{year}.json', 'w') as f: json.dump(plans, f, separators=(',', ':'))
    with open(OUT / f'refiled_{year}.json', 'w') as f: json.dump(refiled, f, separators=(',', ':'))
    keep = {p['ein'] for p in plans.values()}
    with open(OUT / f'phones_{year}.json', 'w') as f: json.dump({e: sorted(v) for e, v in phones.items() if e in keep and len(v) > 1}, f, separators=(',', ':'))
    with open(OUT / f'no4a_{year}.json', 'w') as f: json.dump(sorted(no4a), f, separators=(',', ':'))
    with open(OUT / f'workforce_{year}.json', 'w') as f: json.dump({e: v for e, v in work.items() if e in keep}, f, separators=(',', ':'))
    for k, p in plans.items(): p['pa'], p['pm'] = round(prem_all.get(k, 0)), round(prem_med.get(k, 0))   # premiums on every Schedule A contract; on insured medical ones
    with open(OUT / f'{year}.json', 'w') as f: json.dump(plans, f, separators=(',', ':'))
    with open(OUT / f'signers_{year}.json', 'w') as f: json.dump({e: v for e, v in signers.items() if e in keep}, f, separators=(',', ':'))
    c = collections.Counter('sf' if p['sf'] else 'ins' for p in plans.values())
    print(year, 'plans', len(plans), dict(c), 'with brokers', sum(1 for p in plans.values() if p['brk']), flush=True)

if __name__ == '__main__':
    for y in (sys.argv[1:] or range(2009, 2026)):
        build(int(y))
