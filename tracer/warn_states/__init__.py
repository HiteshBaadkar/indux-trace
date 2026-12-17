"""State WARN notice readers, one module per state, and the helpers they share.

Contract for tracer/warn_states/<st>.py (st = the two-letter state code in lowercase, e.g. tx.py):

    STATE  = 'TX'
    SOURCE = 'Texas Workforce Commission WARN notices'   # cited as each event's source
    PAGE   = 'https://...'                               # public page where a person can check a notice

    def fetch(dest):   Download the state's raw files into the folder `dest` (a Path; created for you).
                       Polite: download() below (generic user agent, a pause after each request), no browser
                       spoofing, and stop at any bot check, CAPTCHA or login (raise Blocked). Re-running replaces the files.
    def parse(dest):   Read the files in `dest` (no network) and return a list of rows made with row(...).
                       Return every notice in the files; build_graph.py applies the date window.

Each row has exactly these keys (row() checks them):
    state           'TX'
    company         the filer's name as published
    notice_date     'YYYY-MM-DD': the date the state received or posted the notice, or None
    effective_date  'YYYY-MM-DD': the first layoff or closure date, or None
    count           int: workers affected, or None when the state doesn't say
    kind            contains 'Closure' for a closure (anything else is a layoff) and 'Temporary' when the state marks it
                    temporary: 'Layoff Permanent', 'Closure Permanent', 'Layoff Temporary', or just 'Layoff' / 'Closure'
                    when permanence isn't given
    address         street address or site description, '' if none
    city, county    '' if none
    url             the notice's own link when the state publishes one, else PAGE

One optional key (added December 13, 2026; a row without it keeps the contract):
    notice_month    'YYYY-MM': the month the state received or posted the notice, for a state that publishes only the month
                    (NJ "Month Posted", PA's month headings), with notice_date None. Give it only when the state publishes
                    no day; never turn it into a day. row() leaves the key out when it is None, so other readers' rows are
                    unchanged and check() still passes a row without it. build_graph.py copies it into the event detail
                    next to date_is (detail.notice_month); client_run.py, dashboard.py and review.py then say "notice posted
                    November 2026" (NJ) or "notice received October 2026" (PA) and never a day. An event without it reads
                    "notice date not published".

Run a state's reader on its own:  python3 -m warn_states <st> [--fetch]   (from tracer/)
Download every state:              python3 warn_fetch.py [st ...]          (logs each run with common.log_source)

What build_graph.py does with the rows (no network; it parses each state's folder):
    - rows failing check() below are dropped and counted; a reader whose parse() raises is reported and skipped
    - keeps a notice when its notice date (its effective date when there is none) is no more than 400 days before
      common.TODAY, or its effective date is still ahead; a row with neither date is dropped. With no notice date, the
      event is dated by the effective date (detail.date_is = 'effective') for ordering only, and the published month goes in
      detail.notice_month; that date is never shown as a notice date
    - count None is stored as 0 (the title then reads "WARN: 0 ..."; detail.count 0 means the state gave no number)
    - matches the filer to a Form 5500 employer by norm(company) after removing "(...)" and anything after " - "
      ("Federal Express Corporation - Gardena"), so keep the published name and its site suffix as they are
    - type warn_closure when kind contains 'Closure', else warn_layoff ('Possible Closure', from Illinois, is a layoff: the
      employer may still avoid it, and a closure reads "closing" to clients); strength 0.3 when kind contains 'Temporary'
    - title "WARN: {count or 0} {kind.lower()} at {address.strip()[:60]}": the count, kind and address you return are
      what clients read
    - source is the module's SOURCE, url the row's url; detail keeps count, kind, address, county, filer, state, city
    - confidence 'high' when the employer's Form 5500 state is the notice's state, else 'medium'; a one-word name matched
      to an employer filed in another state is soft-flagged "check: one-word name matched outside <state_name(STATE)>"
    - outside California (build_graph.FROZEN) more soft checks: a one-word name that matches only after dropping GROUP or
      HOLDINGS, a name of generic words matched in another state, a second legal entity named in "(...)" or after " - ",
      and a restaurant or hotel brand with no legal entity (a franchisee may be the employer)
    - labels in build_graph.LABELS ('warn_match' keys 'FILER|EIN' or 'FILER|EIN|ST') and bad_filers (Levy, 24 Hr Homecare)
      mark a match 'wrong company' (strength 0, dropped from client runs): the reviewers' from 8 Dec, the audit's from 13 Dec;
      the reviewers' 'verified' matches were checked on California notices, so only California rows get 'verified'
    - unmatched notices are kept as events under ein 'warn:<norm(filer)>', confidence 'unmatched' (no site row; client_run.py skips
      them because no company has that ein); a matched notice adds a site row with source 'WARN' (California) or 'WARN <ST>'
    - a notice listed twice (same employer, dates, address and count) in one state is kept once
"""
import collections, datetime, importlib, os, pkgutil, re, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (HERE.parent, HERE.parent.parent / 'engine'):          # tracer/ (common) and engine/ (xlsx reader)
    if str(p) not in sys.path: sys.path.insert(0, str(p))
from common import UA, CACHE   # noqa: E402

KEYS = ('state', 'company', 'notice_date', 'effective_date', 'count', 'kind', 'address', 'city', 'county', 'url')
OPTIONAL = ('notice_month', 'effective_through')   # effective_through: the last day when the state gives a range (PA)          # given only by readers of states that publish the month alone (NJ, PA)
MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december')


class Blocked(Exception):
    """the site answered with a bot check, CAPTCHA or login page: skip the state, never work around it"""


def row(**kw):
    unknown = set(kw) - set(KEYS) - set(OPTIONAL)
    if unknown: raise ValueError(f'unknown WARN row keys: {sorted(unknown)}')
    r = {k: kw.get(k) for k in KEYS}
    r['state'] = (r['state'] or '').strip().upper()
    for k in ('company', 'kind', 'address', 'city', 'county', 'url'):
        r[k] = '' if r[k] is None else str(r[k])
    r['notice_date'], r['effective_date'] = iso(r['notice_date']), iso(r['effective_date'])
    r['count'] = to_int(r['count'])
    nm = month_iso(kw.get('notice_month'))
    if nm: r['notice_month'] = nm                                   # only when the state gave a month: other rows stay as they were
    et = iso(kw.get('effective_through'))
    if et and r['effective_date'] and et > r['effective_date']: r['effective_through'] = et
    return r


def month(year, name):
    """'YYYY-MM' from a year and a month as published ('November', 'Nov.', 'Sept', 'OCTOBER 2026', '11'); None when either
    is unreadable or the text names no month (an Excel date serial, 'TBD'). The year is the one given (the sheet's or the
    heading's): a month cell never moves a notice to another year."""
    y = to_int(year)
    s = str(name or '').strip().lower()
    if not y or not 1900 < y < 2100 or not s: return None
    if re.fullmatch(r'\d{1,2}(\.0+)?', s): m = int(float(s))
    else:
        w = re.match(r'[a-z]+', re.sub(r'[^a-z0-9 ]', ' ', s).strip())
        w = w.group(0) if w else ''
        m = next((i for i, n in enumerate(MONTHS, 1) if len(w) >= 3 and n.startswith(w)), None)
    return f'{y:04d}-{m:02d}' if m and 1 <= m <= 12 else None


def month_iso(v):
    """'YYYY-MM' from 'YYYY-MM' (or a full ISO date, cut to its month); None otherwise"""
    m = re.fullmatch(r'\s*(\d{4})-(\d{1,2})(?:-\d{1,2})?\s*', str(v or ''))
    return f'{int(m.group(1)):04d}-{int(m.group(2)):02d}' if m and 1 <= int(m.group(2)) <= 12 else None


def _d(y, m, d):
    try: return datetime.date(y, m, d).isoformat()
    except ValueError: return None


def iso(v):
    """'YYYY-MM-DD' from a date, an ISO string, a US date (M/D/YYYY, M/D/YY), 'Month D, YYYY' or an Excel serial; else None"""
    if v is None: return None
    if isinstance(v, (datetime.date, datetime.datetime)): return v.strftime('%Y-%m-%d')
    s = str(v).strip()
    if not s: return None
    if re.fullmatch(r'\d{5}(\.\d+)?', s):                     # Excel serial: days since 1899-12-30
        n = float(s)
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(n))).isoformat() if 20000 < n < 80000 else None
    m = re.match(r'(\d{4})-(\d{1,2})-(\d{1,2})', s)
    if m: return _d(*map(int, m.groups()))
    m = re.match(r'(\d{1,2})/(\d{1,2})/(\d{2,4})\b', s)
    if m:
        mo, d, y = map(int, m.groups())
        return _d(y + 2000 if y < 100 else y, mo, d)
    s2 = re.sub(r'\s+', ' ', s.replace('.', '')).strip()
    for fmt in ('%B %d, %Y', '%b %d, %Y', '%B %d %Y', '%b %d %Y', '%d-%b-%y', '%d-%b-%Y', '%m-%d-%Y', '%m-%d-%y'):
        try: return datetime.datetime.strptime(s2, fmt).date().isoformat()
        except ValueError: pass
    return None


def to_int(v):
    if v is None or isinstance(v, bool): return None
    try: return int(float(str(v).replace(',', '').strip()))
    except ValueError: return None


BOT_SIGNS = (b'captcha', b'cf-challenge', b'challenge-platform', b'are you a robot', b'are you human', b'just a moment...',
             b'incapsula', b'px-captcha', b'perimeterx', b'datadome', b'distil_r_captcha', b'_incapsula_resource')


def download(url, path, pause=1.5, timeout=60, data=None, headers=None):
    """GET (or POST `data`) url into path with the generic user agent; returns the bytes. Raises Blocked on a bot check."""
    req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body, ctype = r.read(), r.headers.get('Content-Type', '')
    time.sleep(pause)
    if 'html' in ctype.lower() and any(s in body[:30000].lower() for s in BOT_SIGNS):
        raise Blocked(f'bot check at {url}')
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.part'); tmp.write_bytes(body); tmp.replace(path)
    return body


def folder(st):
    """where a state's raw files live: cache/warn/<st>/"""
    return CACHE / 'warn' / st.lower()


STATE_NAMES = {
    'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
    'DE': 'Delaware', 'DC': 'the District of Columbia', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho',
    'IL': 'Illinois', 'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine',
    'MD': 'Maryland', 'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MS': 'Mississippi', 'MO': 'Missouri',
    'MT': 'Montana', 'NE': 'Nebraska', 'NV': 'Nevada', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico',
    'NY': 'New York', 'NC': 'North Carolina', 'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon',
    'PA': 'Pennsylvania', 'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas',
    'UT': 'Utah', 'VT': 'Vermont', 'VA': 'Virginia', 'WA': 'Washington', 'WV': 'West Virginia', 'WI': 'Wisconsin', 'WY': 'Wyoming',
    'PR': 'Puerto Rico', 'GU': 'Guam', 'VI': 'the U.S. Virgin Islands', 'AS': 'American Samoa', 'MP': 'the Northern Mariana Islands'}


def state_name(st):
    """'CA' -> 'California' (the code itself when unknown)"""
    return STATE_NAMES.get((st or '').strip().upper(), (st or '').strip().upper())


ISO = re.compile(r'\d{4}-\d{2}-\d{2}')
MONTH = re.compile(r'\d{4}-(0[1-9]|1[0-2])')


def check(rows, st):
    """(rows that keep the contract for state st, Counter of why the others were dropped). build_graph.py and warn_fetch.py
    use it so one bad row never stops a state and a reader's bug shows up as a count instead of a wrong event."""
    good, why = [], collections.Counter()
    for r in rows or []:
        if not isinstance(r, dict) or set(KEYS) - set(r): why['not made with row()'] += 1
        elif r['state'] != st: why[f"state {r['state']!r} in the {st} reader"] += 1
        elif not isinstance(r['company'], str) or not r['company'].strip(): why['no company'] += 1
        elif any(r[k] is not None and not (isinstance(r[k], str) and ISO.fullmatch(r[k])) for k in ('notice_date', 'effective_date')):
            why['date not YYYY-MM-DD'] += 1
        elif r['count'] is not None and (not isinstance(r['count'], int) or isinstance(r['count'], bool) or r['count'] < 0):
            why['count not a whole number'] += 1
        elif any(not isinstance(r[k], str) for k in ('kind', 'address', 'city', 'county', 'url')): why['text field not a string'] += 1
        elif r.get('notice_month') is not None and not (isinstance(r['notice_month'], str) and MONTH.fullmatch(r['notice_month'])):
            why['notice month not YYYY-MM'] += 1
        elif r.get('notice_month') and r['notice_date']: why['notice month with a notice date'] += 1
        else: good.append(r)
    return good, why


ERRORS = {}   # state -> why its module could not be loaded (readers() skips it and keeps going)


def readers():
    """every state module in this folder that loads, keyed by state code; TRACER_WARN_STATES='CA,TX' limits the set"""
    only = {x.strip().upper() for x in os.environ.get('TRACER_WARN_STATES', '').split(',') if x.strip()}
    out = {}
    for m in pkgutil.iter_modules([str(HERE)]):
        if not re.fullmatch(r'[a-z]{2}', m.name) or (only and m.name.upper() not in only): continue
        try:
            mod = importlib.import_module(f'warn_states.{m.name}')
            out[mod.STATE] = mod
        except Exception as e:                                   # a broken reader never stops the others
            ERRORS[m.name.upper()] = f'{type(e).__name__}: {e}'
    return dict(sorted(out.items()))
