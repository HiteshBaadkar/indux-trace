"""Step 3 (code name tracer): the weekly product loop for one client.

Ranks accounts from the graph (score formula unchanged, see tracer/HANDOFF.md), then:
  - drops accounts whose latest client status is in cfg 'suppress' (default Won, Not a fit) unless an event dated after
    that status, and not in a delivery made by then, reopens them; accounts the client moved to Meeting or Won join the
    fit reference set (learning);
  - applies the review gate: an account goes to the client only when each of its items (one per event, one for the plan
    facts shown) has cfg 'require_reviews' 'ok' verdicts from different reviewers in the ledger and no 'wrong'.
    A 'wrong' event is removed and the account is rebuilt from its other events (or dropped);
  - marks each account new, updated (an event it did not have at its last delivery) or repeat, from the delivery history;
  - writes out/<slug>/: accounts.json (dashboard data), the CRM CSV, the Monday digest (digest.html, digest.txt and
    digest.eml, a draft: nothing is sent) and review_queue.json (accounts held back for review).
Firms only: the firms on a plan come from firm_name(), which drops people (a named broker before or after ' - ', 'C/O ...',
'LAURA BUCK', 'BUCK, JENNIFER N') and keeps the firm part of a name; a partnership of surnames ('CONNER STRONG & BUCKELEW')
or a name ending in a firm word ('MORGAN WHITE LIMITED') is a firm.
Dates (review of December 13, 2026): NJ and PA publish only the month a notice was posted or received. Their events are
stored under the layoff day for ordering (detail.date_is 'effective') and every client text says 'notice posted November
2026' (event field 'notice'), never a day. settle() checks each WARN effective date against the other rows of the same
notice before anything is counted.

Run: python3 client_run.py <slug> [--deliver | --preview] [--check]
  --deliver  record the delivered accounts in the client state DB (run id = the day, TRACER_TODAY or today; rerunning the
             same day replaces that day's rows). Use it for the run the client gets. Only cleared accounts are recorded.
  --preview  for the team: also put accounts still in review into the outputs, marked cleared false. Never with --deliver.
             Written to out/<slug>/preview/ (dashboard: dashboard.py <slug> --preview), never over the client's files.
  --check    check clients/<slug>.json, print it with every default filled in, and stop.
Settings (common.py): TRACER_DB, TRACER_OUT, TRACER_STATE_DB, TRACER_CLIENTS, TRACER_LEDGER, TRACER_TODAY=YYYY-MM-DD (replay a day).
The digest's "Open your dashboard" button: TRACER_DASHBOARD_URL (the server's address, e.g. https://pipeline.example.com), else the
address of TRACER_SIGNIN_URL, else https://<PIPELINE_DOMAIN>; with none of them the digest has no button (dashboard_url()).
From Python: build(slug) returns the run without writing anything (review.py uses it); write(run) writes the files.
"""
import sys, json, math, csv, datetime, re, collections, html, hashlib, sqlite3, urllib.parse
import email.policy
from email.message import EmailMessage
from common import (funding_ok, db, state, OUT, TODAY, PRODUCT_NAME, US_STATES, norm, ekey, event_review_key, plan_review_key, nodash, load_client, ConfigError,
                    latest_verdicts, read_ledger, csv_cell)

PER = round(3 * 9325 * 1.02 / 12)   # cover per person leaving: 3 months of the KFF 2025 average single premium, plus the 2% COBRA fee
FROM_ADDR, TO_ADDR = 'xperience@indux.studio', 'TO_BE_CONFIRMED'
WEAK = {'needs check', 'headline, verify', 'low'}   # match confidences shown as "needs check" until two reviewers clear them
PRODUCT_SLUG = re.sub(r'[^a-z0-9]+', '-', PRODUCT_NAME.lower()).strip('-')

KEEP = {'LLC', 'LLP', 'LP', 'USA', 'US', 'NFP', 'HUB', 'EPIC', 'AES', 'TJX', 'RTX', 'HD', 'PVH', 'ISS', 'JVS', 'II', 'III', 'CA', 'NY', 'PA', 'PR', 'WTW', 'ABC', 'VS', 'GIS', 'MBL', 'USI', 'PKA', 'IBM', 'CVS', 'UPS', 'SYS', 'AT&T', 'MCR', 'AJM', 'FTGU', 'CTDI'}
# typos filers repeat in firm and carrier names, fixed before display (December 17, 2026 reviews): 'HUB Iinternational',
# 'Lockton Special Ties', 'Cgna', and a cut-off letter after the legal form ('Accretive Enrollment Services LLC D')
TYPOS = [(r'\bIINTERNATIONAL\b', 'INTERNATIONAL'), (r'\bSPECIAL TIES\b', 'SPECIALTIES'), (r'\bCGNA\b', 'CIGNA'),
         (r'\bSTEATH\b', 'STEALTH'), (r'\bINSURNACE\b', 'INSURANCE'),
         (r'\b(LLC|INC|CORP|LTD|LLP|LP)\.?\s+[A-Z]$', r'\1'),
         (r'\bMCLENNAN AG$', 'MCLENNAN AGENCY')]      # the filing's 30-character name field cut 'McGriff, A Marsh & McLennan Agency'

def tidy(s):
    s = re.sub(r'\s+,', ',', re.sub(r'\s+', ' ', s or '')).strip().rstrip(',')      # 'Owens & Minor , Inc' -> 'Owens & Minor, Inc'
    for a, b in TYPOS: s = re.sub(a, b, s, flags=re.I)
    def cap(x):   # each run of letters capitalised, so '(AMERICAS)' -> '(Americas)', '@RISK' -> '@Risk', '(U.S.)' stays
        return re.sub(r"[A-Za-z][A-Za-z']*", lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(), x)
    def word(w):
        core = w.strip(',.()&')
        if core.upper() in KEEP: return w.upper()
        return '-'.join(cap(x) for x in w.split('-')) if w.isupper() else w
    s = re.sub(r'(?<=\w) % (?=\w)', ' & ', s)                                     # 'MARSH % MCLENNAN' (a filing's typo for &)
    out = ' '.join(word(w) for w in s.split()).replace(' Inc.', ' Inc').replace('Llc', 'LLC').replace(' And ', ' and ').replace(' Of ', ' of ')
    return re.sub(r'\bMc([a-z])(?=[a-z]{2})', lambda m: 'Mc' + m.group(1).upper(), out)   # 'Mclennan' -> 'McLennan'
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
# firm words, with the cut-off spellings Schedule C names come in ('COTTINGHAM AND BUTLER INSURANC', 'ASSURANCE, MARSH & MCLENNAN
# AGCY', 'MARSHALL & STERLING EMPLOYEE BENEFI'). BENEFIELD and BENEFIEL are surnames, so the BENEFIT cut-offs are listed one by one
BIZ = r'\b(INC|INCORPORATED|LLC|L L C|LLP|LP|LTD|LIMITED|CORP|CORPORATION|CO|COMPANY|COMPANIES|GROUP|AGENC\w*|AGCY|AGNCY|AGY|INSUR\w*|INS|BENEFITS?|BENEFI|BENEF|BENE|BENFTS|BNFTS|PARTNERS|SERVICES|SERVICE|SVCS|ASSOC\w*|CONSULTING|CONSULTANTS|SOLUTIONS|FINANCIAL|ADVISORS|ADVISORY|BROKERAGE|TRUST|PLANS|ADMINISTRATORS|ADMINISTRA\w*|RISK|HEALTH|CAPITAL|FUNDING|MANAGEMENT|NETWORK|SYSTEMS|SYS|HOLDINGS|SECURITIES|CENTER|INTERNATIONAL|JOINT VENTURE|VENTURES?|WATSON|MERCER|AON|MARSH|LOCKTON|GALLAGHER|HUB|USI|NFP|EPIC|ALERA|ONEDIGITAL|SEQUOIA|NEWFRONT|CBIZ|BSWIFT|WEX|TRION|ACRISURE|ALLIANT|SEGAL|BUCK|PAYCHEX|ADP)\b'
# broker brands that are also surnames or plain words: 'LAURA BUCK', 'ELLEN H GALLAGHER' and 'BUCK, JENNIFER N' are people on
# Schedule C, so a brand counts alone only when it leads the name or sits in a firm phrase ('J W Terrill, a Marsh & McLennan Agency')
BRANDS = r'\b(WATSON|MERCER|AON|MARSH|LOCKTON|GALLAGHER|HUB|USI|NFP|EPIC|ALERA|ONEDIGITAL|SEQUOIA|NEWFRONT|CBIZ|BSWIFT|WEX|TRION|ACRISURE|ALLIANT|SEGAL|BUCK|PAYCHEX|ADP)\b'
GENERIC = BIZ.replace(BRANDS[3:-3], '').replace('||', '|').replace('|)', ')')     # BIZ without the brand names
BRAND_PHRASE = (r'\b(AN? (MARSH|ALERA|HUB|LOCKTON|GALLAGHER)|DIV(ISION)? OF (HUB|MARSH|ALERA|LOCKTON)|SERIES OF LOCKTON|'
                r'WILLIS TOWERS? WATSON|TOWERS? WATSON|ARTHUR (J )?GALLAGHER)\b')
assert not re.search(BRANDS, GENERIC) and re.search(GENERIC, 'X AGENCY')
# common US given names. A partnership of surnames ('CONNER STRONG & BUCKELEW') is a firm, but a side that reads as a person
# ('ELIZABETH SAMPLE BROWN & BROWN', 'SMITH, JOHN & MARY') is not. Names that are also common firm surnames (ALLEN,
# GORDON, HOWARD, LEWIS, MARSHALL, MORRIS, PARKER, ROSS, WALLACE, CONNER...) are left out on purpose: they only count when
# they lead a word group, and in a firm name they stand alone ('COBBS, ALLEN & HALL', 'MARSHALL & STERLING')
GIVEN = set('''AARON ABIGAIL ADAM ADRIAN ALAN ALBERT ALEXANDER ALEXANDRA ALEXIS ALICE ALICIA ALISON ALLISON ALYSSA AMANDA AMBER AMY
ANA ANDREA ANDREW ANGELA ANGELICA ANGIE ANITA ANN ANNA ANNE ANNETTE ANNIE ANTHONY ANTONIO APRIL ASHLEY AUDREY BARBARA BARRY BECKY
BEN BENJAMIN BETH BETTY BEVERLY BILL BILLY BOB BOBBY BONNIE BRAD BRADLEY BRANDI BRANDON BRANDY BRENDA BRETT BRIAN BRIANNA BRITTANY
BRUCE BRYAN CAITLIN CANDACE CARL CARLA CARLOS CAROL CAROLINE CAROLYN CARRIE CASEY CATHERINE CATHY CHAD CHARLENE CHARLES CHARLOTTE
CHERYL CHRIS CHRISTINA CHRISTINE CHRISTOPHER CHRISTY CINDY CLAUDIA COURTNEY CRYSTAL CYNTHIA DAN DANA DANIEL DANIELLE DANNY DARLENE
DARREN DAVE DAVID DAWN DEBBIE DEBORAH DEBRA DENISE DENNIS DEREK DIANA DIANE DONALD DONNA DOROTHY DOUG EDWARD ELAINE ELIZABETH
ELLEN EMILY EMMA ERIC ERICA ERIK ERIN EVAN FRANK GARY GEORGE GERALD GINA GLORIA GREG GREGORY HAILEY HANNAH HAROLD HEATHER HEIDI
HELEN HOLLY IAN JACK JACKIE JACOB JACQUELINE JAIME JAMES JAMIE JANE JANET JANICE JASMINE JASON JAVIER JEAN JEFF JEFFREY JENNA
JENNIFER JENNY JEREMY JERRY JESSE JESSICA JILL JIM JIMMY JOAN JOANNE JODI JODY JOE JOEL JOHN JOHNNY JON JONATHAN JORGE JOSE JOSEPH
JOSH JOSHUA JOY JOYCE JUAN JUDITH JUDY JULIA JULIE JUSTIN KAREN KARI KARL KATHERINE KATHLEEN KATHRYN KATHY KATIE KAYLA KEITH KELLY
KEN KENNETH KERRY KEVIN KIM KIMBERLY KRISTEN KRISTIN KRISTINA KRISTY KURT KYLE LARRY LAURA LAUREN LEAH LINDA LISA LORI LUIS LYNN
MANDY MARC MARCIA MARCUS MARGARET MARIA MARIE MARILYN MARISOL MARK MARTHA MARY MATT MATTHEW MEGAN MELANIE MELISSA MICHAEL MICHELE
MICHELLE MIGUEL MIKE MISTY MONICA NANCY NATALIE NATHAN NICHOLAS NICOLE NICK NOAH OLIVIA PAM PAMELA PATRICIA PATRICK PAUL PAULA
PEGGY PETER PHILIP PHILLIP RACHAEL RACHEL RANDY REBECCA RICHARD RICK RICKY ROBERT ROBIN RODNEY RON RONALD ROSA ROSE RUTH RYAN SALLY
SAMANTHA SAMUEL SANDRA SANDY SARA SARAH SEAN SHANNON SHARON SHAWN SHEILA SHELLY SHERRY SHIRLEY STACY STEPHANIE STEPHEN STEVE
STEVEN SUSAN SUZANNE TAMMY TARA TERESA TERRI TERRY THERESA THOMAS TIFFANY TIM TIMOTHY TINA TODD TOM TONY TRACY TRAVIS TRICIA
TROY VALERIE VANESSA VICKI VICTOR VICTORIA VIRGINIA WENDY WILLIAM ZACHARY'''.split())
OTHERS = {'OTHER', 'OTHERS', 'VARIOUS', 'ALL', 'AGENT', 'AGENTS'}   # 'JANE MARIE SAMPLE & OTHER AGENTS' names a person
NOT_PERSON = {'OF', 'THE', 'FOR'}                                     # 'BROWN & BROWN OF FLORIDA': a person's name has none
# firm phrases whose parts are two words each, like two people's names ('WELLMARK BLUE CROSS AND BLUE SHIELD')
FIRM_PHRASE = r'\bBLUE (CROSS|SHIELD)\b|\bMARSH (&|AND) MC ?LENN'

def partnership(raw):
    """'CONNER STRONG & BUCKELEW', 'COTTINGHAM AND BUTLER', 'BROWN & BROWN OF FLORIDA': surnames joined by '&' or 'and' are a
    firm. Not when a part is an initial ('R & T SAMPLE'), a given name followed by another word or after a comma
    ('ELIZABETH SAMPLE BROWN & BROWN', 'SMITH, JOHN & MARY'), 'others' or 'agents' ('LISA SAMPLE & OTHERS'), when every
    part has two or three words like a person's name ('JOHN SMITH & MARY JONES'), or when the name was cut off ('PEDERSEN,
    DOWIE, CLABBY &'). Only the part before 'DBA' is read ('DAWN SAMPLE DBA JJ & DR ENTERPRISES' is a person; firm_name()
    then shows the trade name after DBA, never the person). An escaped ampersand is one ampersand ('KELLY &AMP;' and
    'KELLY & AMP' are 'KELLY &', cut off). Words like BLUE CROSS or MARSH & MCLENNAN (FIRM_PHRASE) make a firm of parts
    that read like two people's names, but never one led by a given name."""
    s = re.sub(r'&\s*AMP\b;?', '&', (raw or '').upper())
    s = re.split(r'\bD\.?B\.?A\b', re.sub(r'\([^)]*\)?', ' ', s))[0]
    sides = re.split(r'\s*&\s*|\s+AND\s+', ' ' + s.strip() + ' ')
    if len(sides) < 2: return False
    words = []
    for side in sides:
        side = side.strip(' ,.')
        w = re.findall(r"[A-Z][A-Z']*", side)
        if not w or set(w) & OTHERS or any(len(x) == 1 for x in w): return False
        for i, x in enumerate(w):
            if x in GIVEN and (i + 1 < len(w) or re.search(r',\s*' + x + r'\b', side)): return False
        words.append(w)
    if re.search(FIRM_PHRASE, ' '.join(s.split())): return True
    return not all(2 <= len(w) <= 3 and not set(w) & NOT_PERSON for w in words)

# legal-form words only: 'JASON PERKINS LLC' is a person's name with a suffix, not a firm a client can call (policy, December 17)
LEGAL = r'\b(INC|INCORPORATED|LLC|L L C|LLP|LP|PLLC|P L L C|PC|P C|PA|P A|LTD|LIMITED|CORP|CORPORATION)\b'

def person_llc(raw):
    """a person's name plus only a legal suffix ('JASON PERKINS LLC', 'Jennifer N Buck, Inc', 'MARY ANN SMITH PLLC'): two to
    four words led by a common given name (GIVEN), with no business word left once the suffix is taken off.
    A firm named after a founder that says what it is stays a firm ('Reuben Warner Associates, Inc', 'John Smith Insurance
    Agency', 'James B Oswald Co'), and so does a partnership ('Gregory and Appel Inc') or one whose first word isn't on the
    given-name list ('Emerson Rogers LLC'), since that list is kept short."""
    u = re.sub(r'[^A-Z ]', ' ', re.sub(r'&\s*AMP\b;?', '&', (raw or '').upper()))
    if '&' in (raw or '') or re.search(r'\bAND\b', u) or not re.search(LEGAL, u): return False      # partnerships: partnership()
    rest = re.sub(LEGAL, ' ', u).split()
    if not 2 <= len(rest) <= 4 or re.search(GENERIC, ' '.join(rest)): return False                  # brands that are surnames count as names here ('BUCK')
    return rest[0] in GIVEN

def is_firm(name):
    """firms only: never show an individual broker's name (house rule). A name counts as a firm when it has a business word
    (INC, AGENCY, INSURANCE, BENEFITS, LIMITED...), ends '& SON' or '& SONS', is a partnership of surnames (partnership()),
    or has a broker brand that leads it or sits in a firm phrase and it is not shaped like a person ('LAST, FIRST M', or an
    initial: 'JENNIFER N BUCK', 'WATSON JAMES W'), and not a person's name with only a legal suffix (person_llc())"""
    raw = (name or '').upper()
    u = re.sub(r'[^A-Z ]', ' ', raw)
    if u.strip() in ('', 'N A', 'NA', 'NONE'): return False
    if person_llc(raw): return False                                                              # 'JASON PERKINS LLC'
    if re.search(GENERIC, u) or re.search(r'(&|\bAND\b)\s*SONS?\b', raw): return True
    if partnership(raw): return True
    if not re.search(BRANDS, u): return False
    words, phrase = u.split(), re.search(BRAND_PHRASE, ' '.join(u.split()))
    if re.fullmatch(r"\s*[A-Z'-]+\s*,\s*(?!USA\b)[A-Z'-]+(\s+[A-Z]\.?)?\s*", raw): return False     # 'BUCK, JENNIFER N'
    tokens = re.findall(r"[A-Z][A-Z'&]*", raw)                                                    # 'H&B', "INT'L" stay whole
    if any(len(w) == 1 for w in tokens) and not phrase: return False                             # an initial: a person
    return bool(re.fullmatch(BRANDS, words[0]) or phrase)

def firm_name(raw):
    """the firm part of a Schedule C name, or None: drops '(...)', 'C/O ...', 'ATTN ...' and anything after ' - ' (a site or a
    person: 'Lockton Companies, LLC - Robert Vog', 'Gallagher - Elizabeth A Flynn'). A code or state before the dash is skipped
    ('NY - GJK Insurance Agency'); any other non-firm part first ('Katherine Henry - NFP Corporate') drops the whole name.
    A person trading under a firm name shows only that name ('Ellen Sample DBA Winning Team Agcy' -> 'Winning Team Agcy'),
    and words a cut-off left hanging go ('Brown & Brown of', 'Acrisure LLC DBA', 'Simkiss & Block, An': dangling())."""
    s = re.sub(r'\([^)]*\)?', ' ', re.sub(r'(?i)&\s*amp\b;?', '&', str(raw or '')))      # 'KELLY &AMP; ASSOC': one '&'
    parts = [dangling(p.strip(' ,;:&/.')) for p in re.split(r'\s+-\s*|\s*-\s+|\bC/O\b|\bATTN\b:?', s, flags=re.I)]
    for p in parts:
        if not p: continue
        dba = re.split(r'(?i)\s*,?\s*\b(?:d\.?b\.?a|t/a)\b\.?\s*', p, maxsplit=1)
        if len(dba) == 2 and dba[1] and not is_firm(dba[0]) and is_firm(dba[1]): return dangling(dba[1])   # 'ELLEN SAMPLE DBA WINNING TEAM AGCY'
        if is_firm(p): return p
        if re.search(r'\d', p) or re.fullmatch(r'[A-Za-z]{1,4}', p): continue          # 'NFP008', '0009K726', 'NY', 'KSPH'
        return None
    return None
def dangling(p):
    """a firm name without the words a cut-off left hanging at its end ('BROWN & BROWN OF', 'SIMKISS & BLOCK, AN') or a stray
    quote in front ("'WORD & BROWN")"""
    p = re.sub(r'\s+', ' ', p).strip(" '\"`")
    while True:
        q = re.sub(r'(?i)[\s,&/]+(of|an|a|the|and|dba|d/b/a|t/a|for)$', '', p).strip(' ,;:&/.')
        if q == p or not q: return p
        p = q
# one firm under two names on a filing shows once (reviews of December 18): EPIC is Edgewood Partners Insurance Center,
# OneDigital files as Digital Insurance, McGriff is part of Marsh McLennan Agency, J Smith Lanier too
ALIASES = [(r'EDGEWOOD PARTNERS', 'EPIC'), (r'DIGITAL INSUR', 'ONEDIGITAL'), (r'ONE DIGITAL', 'ONEDIGITAL'), (r'MCGRIFF', 'MARSH'), (r'J SMITH LANIER', 'MARSH'),
           (r'MESIROW', 'ALLIANT'),            # Mesirow Insurance Services joined Alliant in July 2016 (reviews of December 18, round five)
           (r'\bRSC (INSURANCE )?BROKERAGE|\bRISK STRATEGIES', 'BROWN'),   # RSC Insurance Brokerage is Risk Strategies Company's
                                                                          # agency; Brown & Brown bought its parent on 1 Aug 2025
           (r'\bHAYS COMPANIES', 'BROWN'),               # Brown & Brown bought Hays Companies in 2022
           (r'\bHEWITT INSURANCE BROKERAGE', 'AON'),     # Aon's own brokerage (from Aon Hewitt)
           (r'\bBUCK GLOBAL', 'GALLAGHER'),              # Gallagher bought Buck in 2023
           (r'\bTOMPKINS INSURANCE', 'GALLAGHER'),       # Gallagher bought Tompkins Insurance Agencies in November 2025
           (r'\bWINSTON FINANCIAL', 'BROWN'),            # Winston Financial Services joined Brown & Brown in October 2021
           (r'\bWOODRUFF[ -]?SAWYER', 'GALLAGHER')]      # Gallagher bought Woodruff-Sawyer on April 10, 2025
def firm_family(name, aliases=True):
    u = re.sub(r'[^A-Z ]', ' ', (name or '').upper())
    for pat, fam in (ALIASES if aliases else ()):
        if re.search(pat, ' '.join(u.split())): return fam
    w = [x for x in u.split() if x not in ('THE', 'A')]
    return w[0] if w else ''

# a firm that now trades under its buyer's name: shown as filed, with the name a vendor would call today (reviews of
# December 18, round six: 'the client would phone a name no longer in use')
NOW = [(r'\bRSC (INSURANCE )?BROKERAGE|\bRISK STRATEGIES', 'Brown & Brown'), (r'\bHAYS COMPANIES', 'Brown & Brown'),
       (r'\bWINSTON FINANCIAL', 'Brown & Brown'), (r'\bTOMPKINS INSURANCE', 'Gallagher'), (r'\bBUCK GLOBAL', 'Gallagher'),
       (r'\bWOODRUFF[ -]?SAWYER', 'Gallagher'), (r'\bBAILEY GROUP\b', 'NFP, an Aon company'),   # The Bailey Group: NFP since 2016
       (r'\bGBS HOUSTON\b', 'GBS Benefits, a Leavitt Group company')]   # Americanized Benefits Consultants, bought 2024
def now_name(name):
    u = ' '.join(re.sub(r'[^A-Z ]', ' ', (name or '').upper()).split())
    return next((owner for pat, owner in NOW if re.search(pat, u)), None)

def alias_merged(names):
    """two firms filed under different names are shown as one because ALIASES says they are one firm"""
    names = [x for x in names if x]
    return len({firm_family(x) for x in names}) < len({firm_family(x, aliases=False) for x in names})

# ---- events ----
EV = ('ein', 'date', 'effective', 'type', 'strength', 'title', 'detail', 'source', 'url', 'confidence', 'flags')
Ev = collections.namedtuple('Ev', EV)

def contact_key(ein, k):
    """the review ledger key of one contact from the visa labor filings: what the client would read about the person"""
    raw = '|'.join(str(k.get(x) or '').strip().lower() for x in ('name', 'role', 'phone', 'email'))
    return f"V:{ein}:{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:8]}"

def ev_key(e):
    """the review ledger key of one event (fact plus its match to this company). The facts shown are folded in: the effective
    date (common.event_review_key) and, for a WARN notice whose state publishes only the month (NJ, PA), the notice line the
    client reads ('notice posted November 2026', or 'notice date not published' while the graph holds no month). So a
    verdict given while such an event still showed its layoff day as the notice date (before December 14, 2026) stops
    counting, and so does one given before the month reached the graph"""
    extra = f'|notice:{notice_text(detail_of(e))}' if month_only(e) else ''
    return event_review_key(e.ein, e.type, e.date, (e.title or '') + extra, e.effective)

def detail_of(e):
    try: d = json.loads(e.detail or '{}')
    except (TypeError, ValueError): return {}
    return d if isinstance(d, dict) else {}

def count_of(d):
    """workers on a WARN notice, or None when the state gave no number"""
    v = d.get('count')
    if isinstance(v, bool): return None
    if isinstance(v, (int, float)): return int(v)
    try: return int(float(str(v).replace(',', '')))
    except (TypeError, ValueError): return None

ADDR_STATE = re.compile(r'\b([A-Z]{2})\s+\d{5}(?:-\d{4})?\s*$')
def site_state(e):
    """two-letter state of a WARN notice's site: the reader's 'state', else an address ending 'ST 12345', else the California EDD source"""
    d = detail_of(e)
    st = str(d.get('state') or '').strip().upper()
    if st in US_STATES: return st
    m = ADDR_STATE.search(str(d.get('address') or '').strip())
    if m and m.group(1) in US_STATES: return m.group(1)
    return 'CA' if (e.source or '').startswith('California') else ''

def site_free(filer):
    """a WARN filer name without its site suffix: 'Qualcomm Incorporated (3165 Kifer Road)', 'Federal Express Corporation - Gardena'"""
    return re.sub(r'\s+', ' ', re.sub(r'\(.*?\)', ' ', str(filer or '')).split(' - ')[0]).strip()

def most(xs):
    xs = [x for x in xs if x]
    return collections.Counter(xs).most_common(1)[0][0] if xs else ''

def family(t): return (t or '').split('_')[0]

def plausible(e):
    """a WARN effective date more than a year before its own notice date is a typo on the state's page (Indiana lists Cummins,
    Whitestown: notice 5/1/2026, effective 7/31/2020): the date is dropped, never stated, and the event is marked 'needs check'.
    The review key follows what is shown (no effective date), so a reviewer checks the event as the client reads it."""
    if not (family(e.type) == 'warn' and e.effective and e.date and re.match(r'\d{4}-\d{2}-\d{2}$', e.date[:10])
            and re.match(r'\d{4}-\d{2}-\d{2}$', e.effective[:10])): return e
    if e.effective[:10] >= (datetime.date.fromisoformat(e.date[:10]) - datetime.timedelta(days=365)).isoformat(): return e
    d = detail_of(e); d['effective_as_published'] = e.effective
    return e._replace(effective=None, confidence='needs check', detail=json.dumps(d))

SIBLING_GAP = 90   # days: a row this far from the date its sibling rows share is checked against them

def settle(E):
    """WARN effective dates checked against the notice's own other rows, then plausible() on each event.

    Siblings are the rows of one multi-site notice: the same employer, state, filer without its site suffix ('Qualcomm
    Incorporated (3000 Oakmead Village Court)' is 'Qualcomm Incorporated') and published notice date. When a notice has
    three rows or more and a strict majority of them share one effective date, a row more than SIBLING_GAP days from that
    date is marked 'needs check', keeps its published date in detail.effective_as_published and gets a note for reviewers
    (detail.effective_note). When the row also looks like a typo at the source, it takes its siblings' date, so the sentence
    counts every site of the notice once, on the date the notice gives. A typo means: the published date is before the
    notice's own date while the siblings' date is not, or it differs from the siblings' date only in the year. CA EDD,
    Qualcomm, notice 2026-11-13: nine sites say 2027-01-12 and 3000 Oakmead Village Court says 2026-01-12. Until 18 Dec 2026
    the typo row took its siblings' date; both blind reviewers then held it, because the client would read a date the state
    does not list for that site. Now a typo row loses its layoff date (never one we inferred) and the dashboard tells the
    client the state's own date for it ('the state lists January 12, 2026 for this site'). A far date with no typo sign (a later phase at one site) keeps its
    date and is only marked. Ties, notices of one or two rows and month-only notices (NJ, PA: no notice day to group by)
    are left as published. A one-row notice whose table date differs from its own document (Haynes Furniture, VA: table
    12/13/2026, letter February 15 to 28, 2027) has no siblings: review.py asks reviewers to open the document whenever a
    notice gives fewer than 60 days."""
    groups = collections.defaultdict(list)
    for i, e in enumerate(E):
        if family(e.type) != 'warn' or month_only(e) or not (_iso(e.effective) and _iso(e.date)): continue
        groups[(e.ein, site_state(e), norm(site_free(detail_of(e).get('filer'))), e.date[:10])].append(i)
    out = list(E)
    for idx in groups.values():
        if len(idx) < 3: continue
        effs = collections.Counter(E[i].effective[:10] for i in idx)
        (mode, n), *rest = effs.most_common()
        if n < 2 or 2 * n <= len(idx) or (rest and rest[0][1] == n): continue      # no clear majority date
        for i in idx:
            e = E[i]
            pub, sib, notice = _iso(e.effective), _iso(mode), _iso(e.date)
            gap = abs((pub - sib).days)
            if gap <= SIBLING_GAP: continue
            typo = (pub < notice <= sib) or (pub.month, pub.day) == (sib.month, sib.day)
            d = detail_of(e)
            d['effective_as_published'] = e.effective
            d['effective_note'] = (f"the state lists {e.effective[:10]} for this site, {gap} days from {mode}, the date the other "
                                   f"{n} sites of this notice give; " + ("shown with no layoff date of its own, and the client is told the "
                                   "state's own date for this site, until a reviewer checks the notice" if typo else
                                   "shown as published until a reviewer checks the notice"))
            out[i] = e._replace(effective=None if typo else e.effective, confidence='needs check', detail=json.dumps(d))
    return [plausible(e) for e in out]

def _iso(s):
    """a date from 'YYYY-MM-DD...', else None"""
    try: return datetime.date.fromisoformat(str(s or '')[:10])
    except ValueError: return None

# ---- WARN notices with no published day (NJ, PA) ----
NOTICE_VERB = {'NJ': 'posted', 'PA': 'received'}   # NJ's archive column is "Month Posted"; PA lists "WARN Notices received"

def month_only(e):
    """a WARN event whose state publishes no notice day, only the month (NJ, PA). build_graph.py dates it by its layoff day
    for ordering (detail.date_is 'effective'), so its 'date' is never a notice date and is never shown as one."""
    return family(e.type) == 'warn' and detail_of(e).get('date_is') == 'effective'

def month_text(ym):
    """'2026-11' -> 'November 2026'; None when it is not a month"""
    m = re.fullmatch(r'(\d{4})-(\d{2})', str(ym or ''))
    return f'{MONTHS[int(m.group(2)) - 1]} {m.group(1)}' if m and 1 <= int(m.group(2)) <= 12 else None

def notice_text(d):
    """what a month-only notice's date may say: 'notice posted November 2026' (NJ), 'notice received October 2026' (PA), or
    'notice date not published' when the graph holds no month (built before December 13, 2026). Never a day."""
    m = month_text(d.get('notice_month'))
    return f"notice {NOTICE_VERB.get(str(d.get('state') or '').upper(), 'posted')} {m}" if m else 'notice date not published'

def notice_month(e):
    """'YYYY-MM' of a month-only notice (NJ, PA) when the graph holds it, else None"""
    nm = str(detail_of(e).get('notice_month') or '') if month_only(e) else ''
    return nm if re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', nm) else None

def published_after(e, day_):
    """was this event published after day_ ('YYYY-MM-DD')? A month-only notice only when its month is later than day_'s
    (it may have been posted on any day of its own month); with no month in the graph its date, the layoff day, is all
    there is (reopens() reads it that way, as it always has)"""
    nm = notice_month(e)
    if nm: return nm > day_[:7]
    return (e.date or '')[:10] > day_

def shown_title(e):
    """the event title as clients read it: a WARN notice with no street address ('WARN: 89 layoff at ', New Jersey lists
    only a town) names its place from the same record ('WARN: 89 layoff at Newark, NJ')"""
    t = nodash(e.title or '')
    if family(e.type) == 'warn' and re.search(r'\bat\s*$', t):
        d = detail_of(e)
        place = [str(d.get(k) or '').strip() for k in ('city', 'county', 'state')]
        if any(place): t = t.rstrip() + ' ' + ', '.join(x for x in place if x)
    return t

WEIGHTS = dict(signal=40, scale=20, fit=20, confirmed=10, reach=10)     # points of 100 (the dashboard's Settings shows them)

def size_fit(people, cfg):
    """1.0 at the middle of the client's size range (min_participants to max_participants, on a log scale), 0.5 at its
    edges; None when the client gave no full range or the plan size is unknown"""
    lo, hi = cfg.get('min_participants') or 0, cfg.get('max_participants') or 0
    if not lo or not hi or hi <= lo or not people: return None
    mid, half = (math.log(lo) + math.log(hi)) / 2, (math.log(hi) - math.log(lo)) / 2
    return max(.5, 1 - .5 * abs(math.log(people) - mid) / half)

def timing(e):
    today = TODAY.isoformat()
    if e.type == 'plan_renewal': return 1.0                           # its strength already says how open the window is (build_graph.py)
    if e.effective and e.effective >= today:                         # effective date still ahead: the decision is open
        days = (datetime.date.fromisoformat(e.effective[:10]) - TODAY).days
        return 1.0 if days <= 90 else .7
    if not e.date: return .3
    days = (TODAY - datetime.date.fromisoformat(e.date[:10])).days    # filed / reported date
    return 1.0 if days <= 30 else (.8 if days <= 60 else (.55 if days <= 120 else .3))

# ---- fit: how much an account resembles the client's reference customers ----
def features(c, ein):
    r = c.execute('select naics, people, state from company where ein=?', (ein,)).fetchone()
    if not r: return None
    naics, people, st = r
    p = c.execute('select key, fund, medical from plan where ein=?', (ein,)).fetchone()
    firms = [f for f in (firm_name(r[0]) for r in c.execute('select name from firm where plan_key=? order by comp desc', (p[0],))) if f] if p else []
    return dict(n4=(naics or '')[:4], n2=(naics or '')[:2], size=int(math.log2(max(people or 1, 1))), state=st,      # broker: the top firm,
                fund=p[1] if p else '', broker=firm_family(firms[0]) if firms else '', carriers=set(json.loads(p[2] or '[]')) if p else set())   # never a person

def fit(prof, f):
    """share of the client's reference customers this account resembles, by feature; with reasons"""
    if not prof or not f: return None, []
    n = len(prof); score = 0; why = []
    def share(key, w, label):
        nonlocal score
        k = sum(1 for p in prof if p[key] and p[key] == f[key])
        if k: score += w * k / n; why.append(f'{label} as {k} of your {n} reference customers')
    share('n4', .30, 'same industry'); share('state', .10, 'same state'); share('broker', .15, 'same broker')
    share('fund', .10, 'same plan funding')
    k = sum(1 for p in prof if abs(p['size'] - f['size']) <= 1)
    if k: score += .20 * k / n; why.append(f'similar size to {k} of your {n} reference customers')
    k = sum(1 for p in prof if p['carriers'] & f['carriers'])
    if k: score += .15 * k / n; why.append(f'shares an insurer with {k} of your {n} reference customers')
    return round(100 * score), why

# ---- the plain sentence per account (digest, CSV 'Why now', dashboard) ----
NUM = ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')
def num(n, cap=False):
    s = NUM[n] if 0 <= n < 10 else f'{n:,}'
    return s[:1].upper() + s[1:] if cap else s
def people_n(n): return f"{num(n)} {'person' if n == 1 else 'people'}"
def day(iso):
    """'December 3' in the current year, 'February 1, 2027' in any other"""
    try: d = datetime.date.fromisoformat(str(iso)[:10])
    except ValueError: return str(iso)
    return f'{MONTHS[d.month - 1]} {d.day}' + ('' if d.year == TODAY.year else f', {d.year}')
def join_and(xs):
    xs = list(xs)
    return '' if not xs else xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]

def sites(n, states, cap=False):
    """'nine California sites', 'two sites in New York and Virginia'; n None: a notice names several places, so no number
    is given ('New Jersey sites', 'sites in Pennsylvania and Washington')"""
    if n is None:
        if len(states) == 1: return f'{US_STATES.get(states[0], states[0])} sites'
        w = 'Sites' if cap else 'sites'
        if len(states) == 2: return f'{w} in {US_STATES.get(states[0], states[0])} and {US_STATES.get(states[1], states[1])}'
        if len(states) > 2: return f'{w} in {num(len(states))} states'
        return w
    w = 'site' if n == 1 else 'sites'
    if len(states) == 1: return f'{num(n, cap)} {US_STATES.get(states[0], states[0])} {w}'
    if len(states) == 2: return f'{num(n, cap)} {w} in {US_STATES.get(states[0], states[0])} and {US_STATES.get(states[1], states[1])}'
    if len(states) > 2: return f'{num(n, cap)} {w} in {num(len(states))} states'
    return f'{num(n, cap)} {w}'

def site_id(d):
    """one WARN site: street number plus ZIP when the address has both ('5808 W. Sunset Blvd' and '5808 Sunset Blvd' in
    90028 are one site; a Queens number keeps its hyphen, so '205-06 Hillside Ave' and '205-19 Jamaica Avenue' in 11423 are
    two), else the address without punctuation"""
    a = re.sub(r'\s+', ' ', str(d.get('address') or '')).strip()
    num_, zip_ = re.match(r'(\d+(?:-\d+)?)\b', a), re.search(r'\b(\d{5})(?:-\d{4})?\s*$', a)
    if num_ and zip_: return f'{num_.group(1)}|{zip_.group(1)}'
    return re.sub(r'[^a-z0-9]+', ' ', a.lower()).strip()

def several_places(d):
    """does one WARN notice name several places, so it can't count as one site? Several street sites joined with ';' (PA:
    '2201 South Street, Philadelphia, PA 19146; 1018 North Second Street...'), a list of towns or counties (NJ: 'Atlantic,
    Bergen, Camden...'; WA: 'Seattle, Redmond, Vancouver, and Spokane'; PA county 'York and Philadelphia'), or 'Statewide',
    'various', 'multiple', 'multi-state', 'locations'. One street address ('1730 North First Street, Suites 650 & 500 San
    Jose CA 95112', 'Elm & Carlton Sts Buffalo, NY, 14203'), one town ('Newark', 'Waco, TX') or one landmark ("O'Hare
    Terminal 2") is one site."""
    a = re.sub(r'\s+', ' ', str(d.get('address') or '')).strip()
    county = re.sub(r'\s+', ' ', str(d.get('county') or '')).strip()
    if ';' in a: return True
    if re.search(r'\b(statewide|various|multiple|multi-?state|throughout|counties|several|locations)\b', f'{a} {county}', re.I): return True
    if re.search(r'[,;&]|\band\b', county, re.I): return True
    if not a or re.match(r'\d', a) or re.search(r'\b\d{5}(-\d{4})?\W*$', a): return False
    town = re.sub(r'\([^)]*\)?', ' ', a).strip(' ,')                         # 'Atlanta, GA (work location: Newark Airport)'
    if re.fullmatch(r"[A-Za-z.' -]+,\s*[A-Z]{2}\.?", town): return False      # 'Waco, TX'
    return bool(re.search(r',|&|\band\b', town, re.I))

def tally(E):
    """(sites, people, partial) for WARN events. Each site counts once (site_id); the same layoff listed twice (same place,
    effective date, headcount and type: a repeated or amended notice, or one site written two ways) counts its people once.
    A notice with no street address is its own site. partial: some notice gives no headcount."""
    seen, sites, total, partial = set(), set(), 0, False
    for i, e in enumerate(E):
        d = detail_of(e)
        sid = site_id(d)
        place = sid or ' '.join(str(d.get(k) or '') for k in ('city', 'county', 'state')).strip().lower() or f'#{i}'
        k = (place, (e.effective or '')[:10], count_of(d), e.type)
        if k in seen: continue
        seen.add(k); sites.add(sid or f'#{i}')
        c = count_of(d)
        if c: total += c
        else: partial = True
    return len(sites), total, partial

def warn_sentence(E):
    """'Nine California sites closing from February 1, 2027: 693 people leaving.' Notices still ahead count; else all of them.
    Built only from the events given: build() removes an event a reviewer marked wrong before any sentence is written, and
    settle() has already put a likely typo of a multi-site notice on its siblings' date, so the counts say exactly what
    remains (tally(): each site once, the same layoff listed twice once). When a notice names several places (several_places())
    no site number is given: 'Layoffs at New Jersey sites on February 4, 2027'. NJ and PA notices never give a notice day."""
    today = TODAY.isoformat()
    ahead = [e for e in E if e.effective and e.effective >= today]
    use = ahead or E
    n, total, partial = tally(use)
    if any(several_places(detail_of(e)) for e in use): n = None          # a notice names several places: no site number
    states = sorted({site_state(e) for e in use} - {''})
    closing = [e.type == 'warn_closure' for e in use]
    kind = 'closure' if all(closing) else ('layoff' if not any(closing) else 'mixed')
    effs = sorted({e.effective[:10] for e in use if e.effective})
    if effs:
        ranged = any(detail_of(e).get('effective_through') for e in use)      # the state gave a range: 'from', never 'on'
        if ahead: when = f'on {day(effs[0])}' if len(effs) == 1 and not ranged else f'from {day(effs[0])}'
        else: when = f'on {day(effs[0])}' if len(effs) == 1 else f'between {day(effs[0])} and {day(effs[-1])}'
    else:
        notices = sorted({e.date[:10] for e in use if e.date and not month_only(e)})
        months = sorted((e for e in use if month_only(e)), key=lambda e: str(detail_of(e).get('notice_month') or ''))
        when = (f'(notice filed {day(notices[-1])})' if notices else f'({notice_text(detail_of(months[-1]))})' if months else '')
    verb = 'closing' if ahead or not effs else 'closed'
    sc = sites(n, states, True)
    head = {'closure': f'{sc[:1].upper() + sc[1:]} {verb} {when}', 'layoff': f'Layoffs at {sites(n, states)} {when}',
            'mixed': f'Closures and layoffs at {sites(n, states)} {when}'}[kind].strip()
    if not total: return head + ('; the notice gives no headcount.' if len(use) == 1 else '; the notices give no headcount.')
    return f"{head}: {'at least ' if partial else ''}{people_n(total)} {'leaving' if ahead else 'affected'}."

SEC_ITEMS = {'sec_bankruptcy': 'bankruptcy or receivership (Item 1.03)', 'sec_restructuring': 'restructuring costs (Item 2.05)',
             'sec_acquisition': 'a completed acquisition or disposition of assets (Item 2.01)'}
def sec_sentence(E):
    """'Filed an SEC 8-K on December 3 reporting restructuring costs (Item 2.05).'"""
    dates = sorted({e.date[:10] for e in E if e.date})
    what = join_and(v for k, v in SEC_ITEMS.items() if any(e.type == k for e in E)) or 'a material event'
    k = len({e.url or e.date for e in E})
    if k <= 1: return f"Filed an SEC 8-K{' on ' + day(dates[0]) if dates else ''} reporting {what}."
    if len(dates) == 1: return f'Filed {num(k)} SEC 8-Ks on {day(dates[0])} reporting {what}.'
    if len(dates) == 2 and k == 2: return f'Filed SEC 8-Ks on {day(dates[0])} and {day(dates[1])} reporting {what}.'
    return f'Filed {num(k)} SEC 8-Ks between {day(dates[0])} and {day(dates[-1])} reporting {what}.'

PUBS = {'hrdive.com': 'HR Dive', 'fooddive.com': 'Food Dive', 'supplychaindive.com': 'Supply Chain Dive', 'constructiondive.com': 'Construction Dive',
        'manufacturingdive.com': 'Manufacturing Dive', 'retaildive.com': 'Retail Dive', 'healthcaredive.com': 'Healthcare Dive',
        'biopharmadive.com': 'BioPharma Dive', 'ciodive.com': 'CIO Dive', 'techcrunch.com': 'TechCrunch', 'prnewswire.com': 'PR Newswire'}
def news_sentence(e):
    """'Healthcare Dive, December 2: "<headline>"'"""
    dom = re.sub(r'^www\.', '', (e.source or '').strip().lower())
    if '.' not in dom and e.url: dom = re.sub(r'^www\.', '', urllib.parse.urlparse(e.url).netloc.lower()) or dom
    pub = PUBS.get(dom, dom or 'News')
    head = re.sub(r'\s+', ' ', nodash(e.title or '')).replace('"', "'").strip()
    return f'{pub}, {day(e.date)}: "{head}"' if e.date else f'{pub}: "{head}"'

def plan_sentence(E):
    r = [e for e in E if e.type == 'plan_renewal']
    if r: return (f"Its largest health insurance contract renews on {day(r[0].effective)}." if 'contract renews' in (r[0].title or '')
                  else f"Its health plan year renews on {day(r[0].effective)}.")
    e = max(E, key=lambda e: e.date or '')
    return f'{nodash(e.title)} on its Form 5500 filings' + (f' (plan year starting {day(e.date)}).' if e.date else '.')

FAM_RANK = {'warn': 3, 'sec': 2, 'news': 1, 'plan': 0}
def sentence(E, W):
    """one plain sentence from the account's strongest signal (same strength x weight x timing as the score);
    '8-K' carries a non-breaking hyphen (U+2011) so it never breaks across lines"""
    best = max(E, key=lambda e: (e.strength * W.get(e.type, 1) * timing(e), FAM_RANK.get(family(e.type), -1), e.date or ''))
    fam = family(best.type); same = [e for e in E if family(e.type) == fam]
    s = (warn_sentence(same) if fam == 'warn' else sec_sentence(same) if fam == 'sec' else news_sentence(best) if fam == 'news'
         else plan_sentence(same) if fam == 'plan' else nodash(best.title or '') + (f' ({day(best.date)}).' if best.date else '.'))
    return re.sub(r'\b8-K', '8‑K', nodash(s))

# ---- client state: statuses and the delivery history ----
def latest_statuses(slug):
    """{ein: (status, at)}: the latest status per account for this client. Statuses dated more than a day after TODAY are
    ignored, so a replay (TRACER_TODAY) sees only what was known then; the day of slack covers time zones."""
    canon = {s.lower(): s for s in ('New', 'Contacted', 'Meeting', 'Won', 'Not a fit')}
    limit = (TODAY + datetime.timedelta(days=1)).isoformat()
    S = state()
    try: rows = S.execute('SELECT ein, status, at FROM status WHERE client=? ORDER BY at, id', (slug,)).fetchall()
    finally: S.close()
    out = {}
    for ein, st, at in rows:
        if not ein or not st or (at and at[:10] > limit): continue
        out[ein.strip()] = (canon.get(st.strip().lower(), st.strip()), at)
    return out

def past_deliveries(slug):
    """{ein: dict(first, last, keys)} from this client's deliveries before TODAY (so rerunning a day is idempotent)"""
    S = state()
    try: rows = S.execute('SELECT run, ein, events FROM delivery WHERE client=? AND run<? ORDER BY run', (slug, TODAY.isoformat())).fetchall()
    finally: S.close()
    out = {}
    for run, ein, evs in rows:
        h = out.setdefault(ein, dict(first=run, runs=[]))
        h['last'] = run
        try: h['keys'] = set(json.loads(evs or '[]'))
        except ValueError: h['keys'] = set()
        h['runs'].append((run, h['keys']))                              # every run, for the suppression check
    return out

def reopens(E, at, h):
    """does an event reopen an account the client closed at 'at'? Only one dated after that day and not already in a
    delivery made on or before it: an event the client saw when deciding (an NJ or PA notice dated by its layoff day, say)
    never reopens it. A status with no date is never reopened."""
    m = re.match(r'\d{4}-\d{2}-\d{2}', at or '')
    if not m: return False
    seen = set().union(*[k for run, k in (h or {}).get('runs', []) if run <= m.group(0)])
    return any(published_after(e, m.group(0)) and ev_key(e) not in seen for e in E)

# a WARN event dated by its layoff day, not a notice date (NJ and PA publish only the month): detail.date_is 'effective'. CASE keeps
# json_extract away from a detail that isn't JSON.
DATED_BY_LAYOFF = "(CASE WHEN json_valid(detail) THEN json_extract(detail, '$.date_is') END) IS 'effective'"

def data_as_of(c):
    """newest record date per source family in the graph (never after TODAY). 'WARN notices' is the newest notice date:
    events dated by their layoff day (NJ and PA, detail.date_is 'effective') never count, past or future."""
    t = TODAY.isoformat()
    def q(sql):
        try: v = c.execute(sql, (t,)).fetchone()[0]
        except sqlite3.OperationalError: v = None                     # table not built yet (e.g. rss_item)
        return v[:10] if v else None
    news = [q("select max(date) from event where type like 'news%' and date<=?"), q('select max(date) from rss_item where date<=?')]
    # the newest filing signed, not the newest plan year start: a plan year that began Nov 1, 2025 read as data 13 months old
    # (creative review, December 18); falls back to the plan year start when no signature is on file
    signed = q("select max(date) from contact where kind='filing' and date<=?")
    return {'Form 5500 filings': signed or q('select max(plan_year_begin) from plan where plan_year_begin<=?'),
            'WARN notices': q(f"select max(date) from event where type like 'warn%' and date<=? and not {DATED_BY_LAYOFF}"),
            'SEC 8-K filings': q("select max(date) from event where type like 'sec%' and date<=?"),
            'News': max((x for x in news if x), default=None)}

# ---- the run ----
def build(slug, preview=False, cfg=None):
    """rank, filter, gate and label one client's accounts. Returns a dict; writes nothing."""
    cfg = cfg or load_client(slug)
    c = db(); c.row_factory = None
    today, req, W = TODAY.isoformat(), cfg['require_reviews'], cfg['weights']
    limit = (TODAY + datetime.timedelta(days=1)).isoformat()
    V = latest_verdicts([r for r in read_ledger() if (r.get('at') or '')[:10] <= limit])   # a replay sees only the verdicts of its day
    def wrong(k): return 'wrong' in V.get(k, {}).values()
    def oks(k): return {r for r, v in V.get(k, {}).items() if v == 'ok'}
    statuses, hist = latest_statuses(slug), past_deliveries(slug)

    # fit reference set: the client's own examples, plus accounts the client moved to Meeting or Won (learning)
    ex = []
    for x in cfg['examples']:
        if re.fullmatch(r'\d{9}', x): ex.append(x); continue
        r = c.execute('select ein from company where norm=? order by people desc limit 1', (norm(x),)).fetchone()
        if r: ex.append(r[0])
    prof_ex = [(e, f) for e, f in ((e, features(c, e)) for e in ex) if f]
    learned = sorted(e for e, (s, _) in statuses.items() if s in ('Meeting', 'Won') and e not in ex)
    prof_learned = [(e, f) for e, f in ((e, features(c, e)) for e in learned) if f]
    prof = prof_ex + prof_learned          # (ein, features); a learned account is not compared with itself (its fit uses the others)

    # candidate events: the client's signal types, unflagged, in the window (or effective date still ahead), minus 'wrong' ones
    since = (TODAY - datetime.timedelta(days=cfg['window_days'])).isoformat()
    types = cfg['signals']; qs = ','.join('?' * len(types))
    rows = c.execute(f'''select {', '.join(EV)} from event
                         where type in ({qs}) and strength>0 and
                         (date>=? or (effective is not null and effective>=?))''',
                      (*types, since, today)).fetchall()
    ev, removed, cands = collections.defaultdict(list), [], []
    for e in map(Ev._make, rows):
        if not e.ein: continue
        # every flag must be a soft 'check: ...' one: a hard flag anywhere in the list (e.g. '...; temporary') drops the event
        if any(f.strip() and not f.strip().startswith('check') for f in (e.flags or '').split(';')): continue
        # nothing filed after TODAY, so a replay sees only what was known. NJ and PA publish only the month, so their events
        # are dated by the layoff day (detail.date_is 'effective'); those stay even when the layoff is still ahead, unless
        # the month they were posted or received is after TODAY's.
        if month_only(e):
            if (notice_month(e) or '') > today[:7]: continue
        elif e.date and e.date[:10] > today: continue
        cands.append(e)
    # effective dates checked against each notice's other rows (settle), then the review key of what is shown: an event a
    # reviewer marked wrong is removed before anything is counted, so every sentence is built from the events that remain
    for e in settle(cands):
        if wrong(ev_key(e)): removed.append(e); continue
        ev[e.ein].append(e)

    accounts, suppressed = [], []
    for ein, E in ev.items():
        unmatched = ein.startswith('warn:')
        if unmatched:                                                    # a WARN notice no Form 5500 employer matched
            if not cfg['include_unmatched']: continue
            D = [detail_of(e) for e in E]
            name = most(site_free(d.get('filer')) for d in D) or ein[5:]
            city, st = most(str(d.get('city') or '') for d in D), most(site_state(e) for e in E)
            naics = people = pprev = ticker = p = None; lab = {}; firms = []; people_rows = []; site = None; prof = None
        else:
            co = c.execute('select name, city, state, naics, people, people_prev, ticker from company where ein=?', (ein,)).fetchone()
            if not co: continue
            name, city, st, naics, people, pprev, ticker = co
            lab = dict(c.execute("select verdict, reason from label where kind='company' and key=?", (ein,)).fetchall())
            if 'merged' in lab: continue
            fin = c.execute('select final from plan where ein=?', (ein,)).fetchone()
            if fin and fin[0]: continue                                  # plan has ended
            p = c.execute('select key, year, participants, plan_year_begin, fund, medical from plan where ein=?', (ein,)).fetchone()
            site = c.execute('select url, source from website where ein=?', (ein,)).fetchone()   # websites.py: by exact ID only
            # people named in public records in their work role (18 Dec 2026): a company release first (it gives the role),
            # then the person who signed the plan's filing. Never from LinkedIn, never a guessed email.
            prof = c.execute('select data from profile where ein=?', (ein,)).fetchone()      # deepdive.py: everything on file
            people_rows = c.execute('''select name, role, phone, source, url, date, kind, email from contact where ein=?
                                       order by case kind when 'news' then 0 when 'filing' then 1 else 2 end, date desc limit 3''', (ein,)).fetchall()
            raw = [f[0] for f in c.execute('select name from firm where plan_key=? order by comp desc', (p[0],))] if p else []
            firms, seenf = [], set()
            for f in raw:
                f = firm_name(f)                                         # the firm part only, never a person (house rule)
                if not f: continue
                fam = firm_family(f)
                if fam and fam not in seenf:
                    seenf.add(fam); owner = now_name(f)
                    firms.append(tidy(f) + (f' (part of {owner})' if owner else ''))
            firms = firms[:3]
        if cfg['states'] and st not in cfg['states'] and not any(site_state(e) in cfg['states'] for e in E if e.type.startswith('warn')):
            continue                                                     # neither headquarters nor a WARN site in the client's states
        if not funding_ok(cfg, p[4] if p else ''): continue      # the client's funding filter (an unmatched notice has no plan)
        if cfg['min_participants'] and (people or 0) < cfg['min_participants']: continue          # too small for this client
        if cfg['max_participants'] and (people or 0) > cfg['max_participants']: continue          # too big for this client to win
        if cfg['industries'] and not any(str(naics or '').startswith(x) for x in cfg['industries']): continue   # outside its industries
        ahead = [e for e in E if e.effective and e.effective >= today]
        leaving = tally([e for e in ahead if e.type.startswith('warn')])[1]       # each site and each layoff once
        # score (rebuilt December 18, 2026), five parts, each 0..1 (WEIGHTS):
        #   signal     the strongest event: strength x the client's weight x timing
        #   scale      people affected (WARN people leaving, else a share of the plan), on a log scale up to scale_top
        #   fit        likeness to the client's reference customers and to its size range, when it gave them; else neutral
        #   confirmed  independent kinds of source that agree (layoff notices, SEC filings, news, Form 5500): two 0.6, three 1
        #   reach      a way in: a named person on a public record 0.6, a phone 0.25, a website 0.15
        sig = min(1, max(e.strength * W.get(e.type, 1) * timing(e) for e in E))
        kinds = {e.type.split('_')[0] for e in E}
        confirmed = min(1, {1: 0, 2: .6}.get(len(kinds), 1) + (.2 if len({e.type for e in E}) > len(kinds) else 0))
        reach = 0 if unmatched else (.6 * any(r[0] for r in people_rows) + .25 * any(r[2] for r in people_rows) + .15 * bool(site))
        # a plan whose filing counts far more participants than its contracts cover (build_graph's review note) is scored on
        # the covered count: the health plan itself may be that small (Patton Wings: 2,878 participants, 337 covered; 18 Dec)
        small = re.search(r'contracts cover ([\d,]+): the health plan itself may be much smaller', lab.get('review') or '')
        size = min(people or 0, int(small.group(1).replace(',', ''))) if small else (people or 0)
        impact = leaving if leaving else size * cfg['unknown_share']
        scale = min(1, math.log10(max(impact, 1)) / math.log10(cfg['scale_top']))
        fscore, why = fit([f for e, f in prof_ex] + [f for e, f in prof_learned if e != ein], features(c, ein))
        sz = size_fit(people, cfg)
        fparts = [x for x in (None if fscore is None else fscore / 100, sz) if x is not None]
        f = sum(fparts) / len(fparts) if fparts else .5
        parts = dict(signal=sig, scale=scale, fit=f, confirmed=confirmed, reach=reach)
        score = round(sum(WEIGHTS[k] * v for k, v in parts.items()))
        Es = sorted(E, key=lambda e: e.date or '')
        a = dict(ein=ein, name=nodash(tidy(name)), city=nodash((city or '').title()), state=st, naics=naics, ticker=ticker, people=people, people_prev=pprev,
            website=site[0] if not unmatched and site else None, website_source=site[1] if not unmatched and site else None,
            contacts=[dict(name=nodash(n or ''), role=nodash(r or ''), phone=ph, email=em, source=nodash(src or ''), url=u, date=d, kind=k)
                      for n, r, ph, src, u, d, k, em in people_rows],
            source_kinds=sorted({KIND_LABEL.get(e.type.split('_')[0], e.type.split('_')[0]) for e in E}),
            profile=json.loads(prof[0]) if prof else None,
            score_parts={k: round(WEIGHTS[k] * v) for k, v in parts.items()},
            budget=budget_for(cfg, people),
            plan_year=p[1] if p else None, plan_begins=(f"{MONTHS[int(p[3][5:7]) - 1]} {int(p[3][8:10])}" if p and p[3] and len(p[3]) >= 10 else ''),
            funding=p[4] if p else ('no Form 5500 health plan matched' if unmatched else ''), medical=[nodash(x) for x in json.loads(p[5] or '[]')] if p else [],
            firms=[nodash(x) for x in firms], leaving=leaving, review=nodash(lab.get('review')), cover=leaving * PER if cfg['money'] == 'cobra' else None,
            score=score, fit=fscore, fit_reasons=why,
            events=[dict(date=e.date, effective=e.effective, type=e.type, title=shown_title(e), source=nodash(e.source), url=e.url, confidence=e.confidence,
                         key=ev_key(e), detail=({k: nodash(v) for k, v in detail_of(e).items()} if family(e.type) == 'warn' else None),
                         # NJ and PA: 'date' only orders the event (it is the layoff day); 'notice' is what may be said
                         **({'date_is': 'effective', 'notice': notice_text(detail_of(e))} if month_only(e) else {})) for e in Es],
            delivery=None, first_seen=None, status='New', status_at=None, cleared=False, review_note=None,
            sentence=sentence(Es, W), unmatched=unmatched, plan_key=plan_review_key(*p[:6], raw + (['shown: ' + '; '.join(firms)] if alias_merged([firm_name(f) for f in raw]) or any(now_name(f) for f in raw) else [])) if p else None, _E=Es)
        s, at = statuses.get(ein, (None, None))
        if s: a['status'], a['status_at'] = s, at
        if s in cfg['suppress'] and not reopens(E, at, hist.get(ein)):    # closed by the client: hidden until a newer event reopens it
            suppressed.append(a); continue
        accounts.append(a)
    accounts.sort(key=lambda a: (-a['score'], -(a['leaving'] or 0)))
    slate = accounts[:cfg['max_accounts']]

    for a in slate:
        # the review gate: every item needs `need` ok verdicts from different reviewers, and the plan facts no 'wrong'
        # a renewal date is the plan year start the plan item already covers (its key fingerprints that date): no item of its own
        keys = [e['key'] for e in a['events'] if not (e['type'] == 'plan_renewal' and a['plan_key'])] + ([a['plan_key']] if a['plan_key'] else [])
        need = max(req, 2) if a['unmatched'] else req                   # an unmatched notice is never delivered unreviewed
        ok = {k: oks(k) for k in keys}
        a['_blocked'] = bool(a['plan_key'] and wrong(a['plan_key']))
        a['_open'] = [k for k in keys if len(ok[k]) < need]
        a['_reviewed'] = len(set.intersection(*ok.values())) if keys else 0      # reviewers who passed every item
        a['_need'] = need
        a['cleared'] = not a['_blocked'] and not a['_open']
        # a contact from the visa labor filings is a fact of its own (18 Dec 2026: a reviewer held Woodward's plan item over a
        # name that is on the LCA file, not the Form 5500): its own key, and the client sees it only once `need` reviewers
        # passed it against the Labor Department's file. It never holds the account back; until then it is simply not shown.
        for k in a['contacts']:
            if k['kind'] == 'visa': k['key'] = contact_key(a['ein'], k)
        a['_visa_open'] = [k for k in a['contacts'] if k.get('key') and (len(oks(k['key'])) < max(need, 1) or wrong(k['key']))]
        if not preview: a['contacts'] = [k for k in a['contacts'] if k not in a['_visa_open']]
        a['needs_check'] = needs_check(a)                               # written out, so the dashboard and CSV agree with the digest
        if not a['cleared']:
            unsure = sum(1 for k in keys if 'unsure' in V.get(k, {}).values())
            a['review_note'] = ('Held back: a reviewer marked the plan facts wrong. Fix the plan match, then review again.' if a['_blocked'] else
                                f"In review: {min(a['_reviewed'], need)} of {need} checks done"
                                + (f"; {unsure} item{'s' if unsure != 1 else ''} marked unsure" if unsure else ''))
        h = hist.get(a['ein'])
        if not h: a['delivery'], a['first_seen'] = 'new', today
        else:
            fresh = [e for e in a['_E'] if ev_key(e) not in h['keys']]
            a['delivery'], a['first_seen'] = ('updated' if fresh else 'repeat'), h['first']
            if fresh: a['_new_sentence'] = sentence(fresh, W)          # the digest's 'Still open' line says what is new
    delivered = [a for a in slate if a['cleared']]
    pending = [a for a in slate if not a['cleared']]
    counts = dict(delivered=len(delivered), new=sum(a['delivery'] == 'new' for a in delivered),
                  updated=sum(a['delivery'] == 'updated' for a in delivered), repeat=sum(a['delivery'] == 'repeat' for a in delivered),
                  pending_review=len(pending), suppressed=len(suppressed))
    return dict(cfg=cfg, slug=slug, preview=preview, slate=slate, delivered=delivered, pending=pending, shown=slate if preview else delivered,
                suppressed=suppressed, removed=removed, counts=counts, reference_customers=len(prof_ex), learned_customers=len(prof_learned),
                data_as_of=data_as_of(c), verdicts=V)

def public(a):
    return {k: v for k, v in a.items() if not k.startswith('_')}

def needs_check(a):
    """shown to the client as 'needs check': an open reviewer label, an unmatched notice, or a weak match not yet passed by two reviewers"""
    return bool(a['review'] or a['unmatched'] or (a['_reviewed'] < 2 and any(e['confidence'] in WEAK for e in a['events'])))

# ---- deliverables ----
def out_dir(slug, preview=False):
    """where a run's files go: out/<slug>/ for the client, out/<slug>/preview/ for a team preview, so a preview (which holds
    accounts still in review) never replaces the files the client gets, the dashboard is built from or serve.py serves"""
    return OUT / slug / 'preview' if preview else OUT / slug

def file_names(run):
    sfx = '-preview' if run['preview'] else ''
    return dict(csv=f"{PRODUCT_SLUG}-{run['slug']}-{TODAY.isoformat()}{sfx}.csv", digest_html='digest.html', digest_txt='digest.txt',
                digest_eml='digest.eml', review_queue='review_queue.json')

def _put(path, data):
    """write whole files only (a dashboard or server reading at the same moment never sees half a file)"""
    tmp = path.with_name(path.name + '.part')
    tmp.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    tmp.replace(path)

def top_level(run, accounts):
    cfg = run['cfg']
    return dict(client=cfg['name'], product=cfg['product'], generated=TODAY.isoformat(), per_person=PER,
                reference_customers=run['reference_customers'], product_name=PRODUCT_NAME, slug=run['slug'], preview=run['preview'],
                learned_customers=run['learned_customers'], require_reviews=cfg['require_reviews'], data_as_of=run['data_as_of'], targets=cfg['targets'],
                counts=run['counts'], files=file_names(run), accounts=accounts)

CSV_COLS = ['EIN', 'Company name', 'Website', 'City', 'State/Region', 'Industry code', 'Score', 'Fit score', 'Status', 'New this week', 'Why now',
            'Key date', 'People leaving', 'Plan participants', 'Firms paid on plan', 'Sources', 'Needs check', 'Target roles',
            'Contact name', 'Contact role', 'Contact phone', 'Contact source', 'Confirmed by', 'Contact email']
KIND_LABEL = {'visa': 'Visa labor filings', 'warn': 'State layoff notices', 'sec': 'SEC filings', 'news': 'News', 'plan': 'Form 5500', 'funding': 'Funding filings',
              'gov': 'Federal awards', 'fda': 'FDA'}
def budget_for(cfg, people):
    """the client's likely yearly budget at this account, from its config: dollars a plan participant a year times the
    participants. An estimate, labelled as one, with its arithmetic"""
    pp = (cfg.get('budget') or {}).get('per_participant')
    if not pp or not people: return None
    return dict(label=cfg['budget'].get('label') or 'Likely budget for you (estimate)', low=round(people * pp[0]), high=round(people * pp[1]),
                how=f'{people:,} participants times ${pp[0]:,.0f} to ${pp[1]:,.0f} a participant a year')

def first_contact(a):
    """the first named person on the account (else its main number), as four CSV cells"""
    L = a.get('contacts') or []
    k = next((x for x in L if x.get('name')), L[0] if L else {})
    return [k.get('name') or '', k.get('role') or '', k.get('phone') or next((x['phone'] for x in L if x.get('phone')), ''), k.get('source') or '']
NEWNESS = {'new': 'Yes', 'updated': 'New signal', 'repeat': 'No'}
def web_url(u):
    """an http(s) link, or None: a feed item's 'javascript:' or 'data:' link never reaches a client file"""
    return u if isinstance(u, str) and re.match(r'(?i)https?://[^\s]+$', u.strip()) else None

def cell(v):
    """a text cell a spreadsheet could run as a formula gets a leading apostrophe (common.csv_cell)"""
    return csv_cell(v)

def crm_csv(run):
    rows = [CSV_COLS]
    for a in run['shown']:
        e = a['events'][-1]
        rows.append([a['ein'], a['name'], a.get('website') or '', a['city'], a['state'], a['naics'], a['score'], a['fit'] if a['fit'] is not None else '', a['status'],
                     NEWNESS[a['delivery']], a['sentence'].replace('‑', '-'), e['effective'] or e.get('notice') or e['date'], a['leaving'] or '', a['people'],
                     '; '.join(a['firms']), ' | '.join(sorted({x['url'] for x in a['events'] if web_url(x['url'])})),
                     'Yes' if a.get('needs_check') else '', '; '.join(run['cfg']['targets']), *first_contact(a),
                     '; '.join(a.get('source_kinds') or []), next((x['email'] for x in a.get('contacts') or [] if x.get('email')), '')])
    import io
    buf = io.StringIO(); w = csv.writer(buf)
    for r in rows: w.writerow([cell('' if v is None else v) for v in r])
    return buf.getvalue()

NOWRAP = '<span style="white-space:nowrap">8&#8209;K</span>'
def h(s):
    """escape any inserted value for HTML; '8-K' can't break (nowrap span plus a non-breaking hyphen)"""
    return re.sub(r'\b8[-‑]K', NOWRAP, html.escape('' if s is None else str(s), quote=True))
def t(s): return re.sub(r'\b8-K', '8‑K', '' if s is None else str(s))

def line(a):
    """the digest sentence: for an account the client already has, the new signal first, then the main one if different"""
    n = a.get('_new_sentence')
    if not n or n == a['sentence']: return a['sentence']
    return f"New: {n} Also: {a['sentence']}"

def meta_bits(a):
    """what the digest says about an account after its sentence (the score is shown on its own)"""
    bits = []
    if a['cover']: bits.append(f"three months of cover for {people_n(a['leaving'])}: about ${round(a['cover'], -3):,.0f}")
    if a['unmatched']: bits.append('no Form 5500 health plan matched')
    if a['status'] != 'New': bits.append(f"your status: {a['status']}")
    if needs_check(a): bits.append('needs check')
    if not a['cleared']: bits.append('in review, not cleared to send')
    return bits

def meta(a, run):
    return ' · '.join([f"Score {a['score']}"] + meta_bits(a))

def dashboard_url(slug):
    """the client's dashboard address for the digest's button, when this run knows it: TRACER_DASHBOARD_URL (the server's
    address, for example https://pipeline.example.com), else the address of TRACER_SIGNIN_URL, else https://<PIPELINE_DOMAIN>.
    Returns <address>/<slug>/ (the sign-in page asks for the login; a link never carries a key), or None"""
    import os
    base = (os.environ.get('TRACER_DASHBOARD_URL') or '').strip()
    if not base and (os.environ.get('TRACER_SIGNIN_URL') or '').strip():
        u = urllib.parse.urlsplit(os.environ['TRACER_SIGNIN_URL'].strip())
        base = f'{u.scheme}://{u.netloc}' if u.scheme and u.netloc else ''
    if not base and (os.environ.get('PIPELINE_DOMAIN') or '').strip(): base = 'https://' + os.environ['PIPELINE_DOMAIN'].strip()
    u = urllib.parse.urlsplit(base)
    if u.scheme not in ('http', 'https') or not u.netloc or '@' in u.netloc or u.query or u.fragment or re.search(r'[\s"<>\\]', base):
        return None
    return f"{u.scheme}://{u.netloc}{u.path.rstrip('/')}/{urllib.parse.quote(slug)}/"

# the digest email: tables and inline styles (a 600px column), no scripts and no images. A <style> block adds dark-mode colours
# and the phone layout where mail apps support it; the inline light colours stand on their own where they don't.
MAIL_FONT = "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
MAIL = dict(ink='#121b28', ink2='#4d5663', ink3='#686f7b', line='#e0e4e9', bg='#f0f3f7', card='#ffffff', band='#121b28', band2='#aab3c2',
            gold='#cc9739', tint='#f5f7fa', warn='#a05000', warnbg='#ffefdf')
MAIL_CSS = ('body{margin:0;padding:0;-webkit-text-size-adjust:100%;text-size-adjust:100%}\n'
            '@media (prefers-color-scheme:dark){\n'
            '.dg-bg{background-color:#0c1016 !important}.dg-card{background-color:#151920 !important;border-color:#262c33 !important}\n'
            '.dg-band{background-color:#1d2430 !important}.dg-ink{color:#eaedf1 !important}.dg-mut{color:#9aa1ab !important}\n'
            '.dg-rule{border-color:#262c33 !important}.dg-tint{background-color:#101419 !important;border-color:#262c33 !important}\n'
            '.dg-warn{color:#eea563 !important}.dg-wbg{background-color:#332110 !important;color:#eea563 !important}\n'
            '.dg-btn{background-color:#eaedf1 !important}.dg-btn a{color:#121b28 !important}}\n'
            '@media (max-width:480px){.dg-pad{padding-left:18px !important;padding-right:18px !important}\n'
            '.dg-h1{font-size:22px !important;line-height:28px !important}.dg-stat{width:50% !important}.dg-week{display:none !important}}')

def _mail_button(url, top):
    """a button that works in every mail app: a table cell carries the colour, the link sits inside it"""
    F, ink = MAIL_FONT, MAIL['ink']
    return (f'<tr><td class="dg-pad" style="padding:{top}px 28px 4px;{F}">'
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>'
            f'<td class="dg-btn" bgcolor="{ink}" style="background-color:{ink};border-radius:10px;">'
            f'<a href="{html.escape(url, quote=True)}" target="_blank" style="{F}display:inline-block;padding:13px 22px;font-size:15px;line-height:20px;'
            'font-weight:600;color:#ffffff;text-decoration:none;border-radius:10px;">Open your dashboard</a></td></tr></table></td></tr>')

def digest(run):
    """the Monday digest as (subject, html, text). Sections: New this week, Still open (accounts with a new signal), then the count.
    The HTML marks each section (data-digest="section"), account (data-digest="account", data-ein) and sentence
    (data-digest="line"): dashboard.py reads them, so its Monday digest view says exactly what the email says."""
    cfg, A, preview = run['cfg'], run['shown'], run['preview']
    n = len(A)
    s = '' if n == 1 else 's'
    subject = f"{cfg['name']}: {n} account{s} to call this week"
    if preview: subject = 'PREVIEW, NOT FOR SENDING: ' + subject
    week = f"{MONTHS[TODAY.month - 1]} {TODAY.day}, {TODAY.year}"
    head = f"{PRODUCT_NAME} · {cfg['name']} · week of {week}"
    title = f'{n} account{s} to call this week'
    sections = [('new', 'New this week', '', [a for a in A if a['delivery'] == 'new']),
                ('updated', 'Still open', 'new signals on accounts you already have', [a for a in A if a['delivery'] == 'updated'])]
    total = (f"{n} account{' is' if n == 1 else 's are'} in your dashboard, each with its sources, the firms on its health plan and a written play."
             if n else 'No accounts are in your dashboard this week.')
    reply = 'Reply to this email with any account that turned into a meeting, and we will rank similar companies higher.'
    banner = 'Team preview: this includes accounts still in review. Do not send it.'
    url = dashboard_url(run['slug'])

    T = [t(head), t(title), '']
    if preview: T += [banner, '']
    if url: T += [f'Open your dashboard: {url}', '']
    for _, label, sub, L in sections:
        if not L: continue
        T += [f"{label.upper()} ({len(L)}){': ' + sub if sub else ''}", '']
        for a in L:
            T += [t(f"{a['name']}, {a['city']}, {a['state']}" if a['city'] else f"{a['name']}, {a['state']}"), t(line(a)), t(meta(a, run)), '']
    if not any(L for *_, L in sections): T += ['No new accounts or new signals this week.', '']
    T += [t(total), t(reply), '']
    text = '\n'.join(T)

    M, F = MAIL, MAIL_FONT
    pad = 'padding-left:28px;padding-right:28px;'
    stats = [('Accounts', f'{n:,}')]
    if any(a['delivery'] for a in A): stats.append(('New this week', f"{sum(a['delivery'] == 'new' for a in A):,}"))
    stats.append(('People leaving', f"{sum(a['leaving'] or 0 for a in A):,}"))
    if any(a['cover'] is not None for a in A):
        cover = sum(a['cover'] or 0 for a in A)
        stats.append(('Est. cover value', f'${cover / 1e6:.1f}M'.replace('.0M', 'M') if cover >= 1e6 else f'${round(cover, -3):,.0f}'))
    width = f'{100 / len(stats):.4g}%'
    who = cfg['name'] + (f" · {cfg['product']}" if cfg.get('product') else '')

    H = ['<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width, initial-scale=1">', '<meta name="color-scheme" content="light dark">',
         '<meta name="supported-color-schemes" content="light dark">', f'<title>{h(subject)}</title>', '<style>', MAIL_CSS, '</style>', '</head>',
         f'<body class="dg-bg" style="margin:0;padding:0;background-color:{M["bg"]};">', '<!-- digest:start -->',
         f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;font-size:1px;line-height:1px;color:{M["bg"]};">{h(line(A[0]) if A else total)}</div>',
         f'<table role="presentation" class="dg-bg" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:{M["bg"]};">',
         '<tr><td align="center" style="padding:24px 10px 32px;">',
         f'<table role="presentation" class="dg-card" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;background-color:{M["card"]};'
         f'border:1px solid {M["line"]};border-radius:14px;">',
         f'<tr><td class="dg-band dg-pad" bgcolor="{M["band"]}" style="background-color:{M["band"]};border-radius:13px 13px 0 0;padding-top:22px;padding-bottom:24px;{pad}{F}">',
         '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
         f'<td style="{F}font-size:12px;line-height:16px;font-weight:700;letter-spacing:1.6px;text-transform:uppercase;color:#ffffff;">'
         f'<span style="display:inline-block;width:8px;height:8px;border-radius:4px;background-color:{M["gold"]};margin-right:8px;vertical-align:1px;"></span>{h(PRODUCT_NAME)}</td>'
         f'<td class="dg-week" align="right" style="{F}font-size:12px;line-height:16px;color:{M["band2"]};">Week of {h(week)}</td></tr></table>',
         f'<div class="dg-h1" style="{F}font-size:26px;line-height:32px;font-weight:700;letter-spacing:-0.3px;color:#ffffff;padding-top:20px;">{h(title)}</div>',
         f'<div style="{F}font-size:14px;line-height:20px;color:{M["band2"]};padding-top:6px;">{h(who)}</div>',
         '</td></tr>']
    if preview:
        H.append(f'<tr><td class="dg-pad" style="padding-top:18px;{pad}{F}"><div class="dg-wbg" style="background-color:{M["warnbg"]};color:{M["warn"]};'
                 f'border-radius:10px;padding:10px 12px;font-size:13px;line-height:19px;font-weight:600;">{h(banner)}</div></td></tr>')
    H.append(f'<tr><td class="dg-pad" style="padding-top:20px;padding-bottom:2px;{pad}font-size:0;line-height:0;">'
             + ''.join(f'<div class="dg-stat" style="display:inline-block;vertical-align:top;width:{width};">'
                       f'<div style="{F}padding:0 8px 14px 0;"><div class="dg-mut" style="font-size:12.5px;line-height:17px;color:{M["ink3"]};">{h(k)}</div>'
                       f'<div class="dg-ink" style="font-size:24px;line-height:30px;font-weight:700;letter-spacing:-0.3px;color:{M["ink"]};'
                       f'font-variant-numeric:tabular-nums;">{h(v)}</div></div></div>' for k, v in stats)
             + '</td></tr>')
    if url: H.append(_mail_button(url, 6))
    for key, label, sub, L in sections:
        if not L: continue
        H.append(f'<tr data-digest="section" data-key="{key}" data-label="{html.escape(label, quote=True)}" data-sub="{html.escape(sub, quote=True)}">'
                 f'<td class="dg-pad" style="padding-top:28px;padding-bottom:6px;{pad}{F}">'
                 f'<span class="dg-ink" style="font-size:15px;line-height:20px;font-weight:700;color:{M["ink"]};">{h(label)}</span>'
                 f'<span class="dg-tint dg-mut" style="display:inline-block;margin-left:8px;padding:0 7px;border-radius:9px;background-color:{M["tint"]};'
                 f'border:1px solid {M["line"]};font-size:12px;line-height:18px;font-weight:600;color:{M["ink2"]};">{len(L)}</span>'
                 + (f'<div class="dg-mut" style="font-size:13px;line-height:19px;color:{M["ink3"]};padding-top:3px;">{h(sub[0].upper() + sub[1:])}.</div>' if sub else '')
                 + '</td></tr>')
        for a in L:
            where = f"{a['city']}, {a['state']}" if a['city'] else (a['state'] or '')
            bits = ' · '.join((f'<span class="dg-warn" style="color:{M["warn"]};font-weight:600;">{h(x)}</span>' if b == 'needs check' else h(x))
                              for i, b in enumerate(meta_bits(a)) for x in [b[0].upper() + b[1:] if i == 0 else b])
            H += [f'<tr><td class="dg-pad" style="{pad}">',
                  f'<table role="presentation" class="dg-rule" data-digest="account" data-ein="{html.escape(str(a["ein"]), quote=True)}" width="100%" '
                  f'cellpadding="0" cellspacing="0" border="0" style="border-top:1px solid {M["line"]};"><tr>',
                  f'<td valign="top" style="padding:16px 12px 16px 0;{F}">',
                  f'<div class="dg-ink" style="font-size:16px;line-height:22px;font-weight:700;color:{M["ink"]};">{h(a["name"])}</div>'
                  + (f'<div class="dg-mut" style="font-size:13px;line-height:18px;color:{M["ink3"]};padding-top:1px;">{h(where)}</div>' if where else ''),
                  f'<div class="dg-ink" data-digest="line" style="font-size:15px;line-height:23px;color:{M["ink"]};padding-top:8px;">{h(line(a))}</div>'
                  + (f'<div class="dg-mut" style="font-size:12.5px;line-height:18px;color:{M["ink3"]};padding-top:6px;">{bits}</div>' if bits else ''),
                  '</td>',
                  f'<td valign="top" align="right" width="52" style="width:52px;padding:16px 0;{F}">'
                  f'<div class="dg-tint" style="display:inline-block;width:44px;padding:6px 0 5px;border-radius:9px;background-color:{M["tint"]};'
                  f'border:1px solid {M["line"]};text-align:center;">'
                  f'<div class="dg-ink" style="font-size:16px;line-height:18px;font-weight:700;color:{M["ink"]};">{h(a["score"])}</div>'
                  f'<div class="dg-mut" style="font-size:9px;line-height:12px;letter-spacing:0.8px;text-transform:uppercase;color:{M["ink3"]};">Score</div></div></td>',
                  '</tr></table>', '</td></tr>']
    if not any(L for *_, L in sections):
        H.append(f'<tr><td class="dg-pad dg-ink" style="padding-top:24px;{pad}{F}font-size:15px;line-height:22px;color:{M["ink"]};">'
                 'No new accounts or new signals this week.</td></tr>')
    if url and n: H.append(_mail_button(url, 22))
    H += [f'<tr><td class="dg-pad" style="padding-top:22px;{pad}{F}"><div class="dg-rule dg-ink" style="border-top:1px solid {M["line"]};padding-top:20px;'
          f'font-size:15px;line-height:22px;color:{M["ink"]};">{h(total)}</div>'
          f'<div class="dg-mut" style="font-size:13.5px;line-height:20px;color:{M["ink2"]};padding-top:6px;">{h(reply)}</div></td></tr>',
          f'<tr><td class="dg-pad dg-mut" style="padding-top:18px;padding-bottom:26px;{pad}{F}font-size:12px;line-height:18px;color:{M["ink3"]};">'
          f'{h(PRODUCT_NAME)} by Indux Studio. Every account in your dashboard links to its public sources.</td></tr>',
          '</table>', '</td></tr>', '</table>', '<!-- digest:end -->', '</body>', '</html>', '']
    return subject, '\n'.join(H), text

def eml(subject, html_doc, text):
    """a draft email (multipart text and HTML). Nothing is sent; X-Unsent opens it as a draft in mail apps."""
    m = EmailMessage()
    m['Subject'], m['From'], m['To'], m['X-Unsent'] = subject, FROM_ADDR, TO_ADDR, '1'
    m.set_content(text)
    m.add_alternative(html_doc, subtype='html')
    m.set_boundary('==indux-digest-' + hashlib.sha1((text + html_doc).encode()).hexdigest()[:20])   # same input, same bytes
    return m.as_bytes(policy=email.policy.SMTP)

def write(run):
    """write every output for this run into out/<slug>/ (a preview: out/<slug>/preview/); returns the file names"""
    out = out_dir(run['slug'], run['preview']); out.mkdir(parents=True, exist_ok=True)
    names = file_names(run)
    _put(out / 'accounts.json', json.dumps(top_level(run, [public(a) for a in run['shown']]), indent=1))
    queue = top_level(run, [dict(public(a), open_keys=a['_open'], blocked=a['_blocked']) for a in run['pending']])
    _put(out / names['review_queue'], json.dumps(queue, indent=1))
    _put(out / names['csv'], crm_csv(run))
    subject, html_doc, text = digest(run)
    _put(out / names['digest_html'], html_doc)
    _put(out / names['digest_txt'], text)
    _put(out / names['digest_eml'], eml(subject, html_doc, text))
    return names

def record_delivery(run):
    """the delivered accounts become this client's history for the day (rerunning the same day replaces them)"""
    if run['preview']: raise ValueError('a preview is never recorded as delivered')
    rows = [(run['slug'], TODAY.isoformat(), a['ein'], a['name'], a['score'], i, a['delivery'], json.dumps([e['key'] for e in a['events']]))
            for i, a in enumerate(run['delivered'], 1)]
    S = state()
    try:
        with S:
            S.execute('DELETE FROM delivery WHERE client=? AND run=?', (run['slug'], TODAY.isoformat()))
            S.executemany('INSERT INTO delivery(client, run, ein, name, score, rank, kind, events) VALUES (?,?,?,?,?,?,?,?)', rows)
    finally: S.close()
    return len(rows)

def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    flags = {a for a in argv if a.startswith('--')}
    if len(args) != 1 or flags - {'--deliver', '--preview', '--check'}: sys.exit(__doc__)
    if {'--deliver', '--preview'} <= flags:
        sys.exit('--deliver and --preview cannot go together: a preview holds accounts still in review, and only cleared accounts are delivered.')
    try: cfg = load_client(args[0])
    except ConfigError as e: sys.exit(f'config error: {e}')
    if '--check' in flags:
        print(json.dumps(cfg, indent=1)); print(f"{args[0]}: config ok"); return
    if '--deliver' in flags:                                   # a replayed day after later deliveries would rewrite the history
        S = state()
        try: later = S.execute('SELECT max(run) FROM delivery WHERE client=? AND run>?', (args[0], TODAY.isoformat())).fetchone()[0]
        finally: S.close()
        if later: sys.exit(f'--deliver refused: {args[0]} already has a delivery on {later}, after {TODAY}. Replay a day without --deliver.')
    run = build(args[0], preview='--preview' in flags, cfg=cfg)
    names = write(run)
    k = run['counts']
    print(f"{args[0]} | {TODAY} | delivered {k['delivered']} (new {k['new']}, updated {k['updated']}, repeat {k['repeat']}) | in review {k['pending_review']}"
          f" | suppressed {k['suppressed']} | events removed as wrong {len(run['removed'])} | reference customers {run['reference_customers']}"
          f" | learned {run['learned_customers']}" + (' | PREVIEW' if run['preview'] else ''))
    print('  top:', [(a['name'][:28], a['score'], a['delivery'], 'cleared' if a['cleared'] else 'review') for a in run['slate'][:6]])
    where = out_dir(args[0], run['preview']).relative_to(OUT)
    print('  wrote', ', '.join(f'out/{where}/{n}' for n in ['accounts.json', *names.values()]))
    if '--deliver' in flags:
        print(f'  recorded delivery {TODAY}: {record_delivery(run)} accounts')
        if cfg['require_reviews'] < 2:
            print(f"  WARNING: require_reviews is {cfg['require_reviews']} in clients/{args[0]}.json, so these accounts were not checked by "
                  'two reviewers. Any real client needs require_reviews 2 (house rule).')

if __name__ == '__main__':
    main(sys.argv[1:])
