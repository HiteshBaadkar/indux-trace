"""The company deep dive (December 18, 2026): everything on file about each employer that has a recent event, as one
profile the dashboard shows when a client opens the account. Stored in tracer.db, table profile (ein, data JSON, at).

What a profile holds, and where each part comes from (every figure is a filed number unless it says "estimate"):
  identity    name, city, state, industry code and sector; for SEC registrants the exchange, ticker, SEC industry and fiscal
              year end (SEC submissions, matched by EIN: link_ciks() below never links on a name alone)
  financials  SEC registrants only: revenue, operating income and net income for the last four fiscal years, the latest
              cash, total assets, total liabilities and long-term debt, shares outstanding and public float, each from the
              company's own 10-K and 10-Q data (SEC XBRL company facts). A private company files none of this and gets none.
  nonprofit   an employer with no SEC record is looked up by EIN in the IRS Form 990 data (ProPublica Nonprofit Explorer):
              revenue, expenses, salaries and wages, assets and liabilities for its last four filed years. Hospitals, charities
              and universities are many of the self-funded employers. Looked up for accounts in out/ first; answers (and
              "not a nonprofit") are cached for a month in cache/np_<ein>.json
  holders     SEC registrants: institutions that filed a Schedule 13G or 13D on the company in the last 18 months (over 5% of
              a share class), by the company's SEC number; a 13D filer is marked as an active holder. Firms only.
  workforce   participants in its health plan for up to seven plan years (data/hist), and the active participants in its
              largest retirement plan (data/hist/workforce_<year>.json): the closest public count of its employees
  benefits    the plan's funding label, insurers, premiums paid on its Schedule A contracts, broker pay, stop-loss premium and
              people covered, and one labelled estimate: what the plan likely costs a year (KFF 2024 average premiums for
              single and family cover times the participants)
  activity    every dated event on file in the last 18 months, whatever the client watches: 8-K filings by item (from the SEC
              filing index, in plain words), layoff notices, plan changes, the company's own press releases
  stock       listed companies, when a Finnhub key is on file (tracer/private/api_keys.json {"finnhub": "..."}, or
              TRACER_FINNHUB_KEY): the last price, the day's change, and the 52-week high, low and return, with the day they
              are as of. The key travels in a header, never in an address. No market value from it: its two figures for one
              company disagreed, so the SEC's public float stays the only value shown. Cached a day in cache/px_<ticker>.json.

Run: python3 deepdive.py            every employer with an event in the last 800 days, and every account in out/
     python3 deepdive.py --no-fetch  local data only (keeps the SEC figures fetched before)
In the weekly run after build_graph.py, before the clients. Polite to the SEC: under 8 requests a second, the shared user
agent, and distilled results cached for a week in cache/fin_<cik>.json.
"""
import collections, datetime, gzip, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from common import HIST, CACHE, OUT, UA, SEC_UA, USERS, TODAY, db, norm, nodash, log_source

KFF = dict(year=2024, single=8951, family=25572)      # KFF Employer Health Benefits Survey 2024: average annual premiums
SECTORS = {'11': 'Agriculture', '21': 'Mining and oil', '22': 'Utilities', '23': 'Construction', '31': 'Manufacturing', '32': 'Manufacturing',
           '33': 'Manufacturing', '42': 'Wholesale', '44': 'Retail', '45': 'Retail', '48': 'Transportation', '49': 'Warehousing and delivery',
           '51': 'Information and media', '52': 'Finance and insurance', '53': 'Real estate', '54': 'Professional services',
           '55': 'Holding companies', '56': 'Business support services', '61': 'Education', '62': 'Health care', '71': 'Arts and recreation',
           '72': 'Hotels and restaurants', '81': 'Other services', '92': 'Public administration'}
ITEMS = {'1.01': 'Signed a material agreement', '1.02': 'Ended a material agreement', '1.03': 'Bankruptcy or receivership',
         '1.05': 'Reported a cybersecurity incident', '2.01': 'Completed an acquisition or sale of assets', '2.02': 'Reported results',
         '2.03': 'Took on new debt', '2.04': 'A debt came due early', '2.05': 'Restructuring or exit costs', '2.06': 'Wrote down assets',
         '3.01': 'Delisting notice', '3.02': 'Sold shares privately', '3.03': 'Changed shareholder rights', '4.01': 'Changed its auditor',
         '4.02': 'Earlier financial statements withdrawn', '5.01': 'Change in control', '5.02': 'Director or officer change'}
QUIET = {'5.03', '5.07', '7.01', '8.01', '9.01', '5.05', '5.08', '5.04', '1.04', '6.01', '6.02', '6.03', '6.04', '6.05'}
EVENT_LABEL = {'visa_hiring': 'Hiring (visa filings)', 'funding_formd': 'Private funding', 'gov_award': 'Federal contract', 'fda_recall': 'FDA recall', 'plan_renewal': 'Plan renewal', 'warn_layoff': 'State layoff notice', 'warn_closure': 'State closure notice', 'plan_growth': 'Health plan grew',
               'plan_shrink': 'Health plan shrank', 'news_layoff': 'News: layoffs', 'news_closure': 'News: closure',
               'news_bankruptcy': 'News: bankruptcy', 'news_acquisition': 'News: deal', 'news_funding': 'News: funding',
               'news_leadership': 'News: leadership', 'news_expansion': 'News: expansion'}
REVENUE = ('RevenueFromContractWithCustomerExcludingAssessedTax', 'Revenues', 'SalesRevenueNet', 'RevenueFromContractWithCustomerIncludingAssessedTax',
           'RevenuesNetOfInterestExpense', 'InterestAndDividendIncomeOperating')
FAILED = []


def get(url, tries=2):
    for i in range(tries):
        try:
            ua = SEC_UA if 'sec.gov' in url else UA
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': ua, 'Accept-Encoding': 'gzip'}), timeout=60) as r:
                raw = r.read()
                if r.headers.get('Content-Encoding') == 'gzip': raw = gzip.decompress(raw)   # company facts shrink about tenfold
                time.sleep(.13); return json.loads(raw)
        except Exception as e:
            if i + 1 == tries: FAILED.append(f'{url[:70]} ({type(e).__name__})'); return None
            time.sleep(1.5)


def day(s):
    try: return datetime.date.fromisoformat((s or '')[:10])
    except ValueError: return None


def annual(facts, names):
    """{fiscal year end: value} for the first concept in names that has full-year 10-K values; the latest filing wins"""
    best = {}
    for n in names:
        out = {}
        for x in ((facts.get(n) or {}).get('units') or {}).get('USD', []):
            a, b = day(x.get('start')), day(x.get('end'))
            if x.get('form') not in ('10-K', '10-K/A', '20-F', '40-F') or not a or not b or not 350 <= (b - a).days <= 380: continue
            if b.isoformat() not in out or (x.get('filed') or '') > out[b.isoformat()][1]: out[b.isoformat()] = (x['val'], x.get('filed') or '')
        if out and (not best or max(out) > max(best)): best = out
    return {k: v for k, (v, _) in best.items()}


def latest(facts, names, unit='USD'):
    """(value, as of) of the newest point-in-time figure among the concepts"""
    pts = [(x.get('end') or '', x.get('filed') or '', x['val']) for n in names for x in ((facts.get(n) or {}).get('units') or {}).get(unit, [])
           if x.get('end') and not x.get('start')]
    if not pts: return None
    e, _, v = max(pts)
    return [v, e]


def api_key(name):
    """a key for an outside service: TRACER_<NAME>_KEY, else tracer/private/api_keys.json. Never printed or logged."""
    v = os.environ.get(f'TRACER_{name.upper()}_KEY')
    if v: return v.strip()
    try: return (json.loads((USERS.parent / 'api_keys.json').read_text()).get(name) or '').strip() or None
    except (OSError, ValueError): return None


def shape_stock(ticker, q, m):
    """the stock part of a profile from Finnhub's quote and metric answers, or None when there is no real price"""
    if not isinstance(q, dict) or not q.get('c') or not q.get('t'): return None
    mm = (m or {}).get('metric') or {}
    num = lambda v: round(float(v), 2) if isinstance(v, (int, float)) and v == v else None
    return dict(ticker=ticker, price=num(q['c']), change_pct=num(q.get('dp')), prev_close=num(q.get('pc')),
                as_of=datetime.datetime.fromtimestamp(q['t'], datetime.timezone.utc).date().isoformat(),
                high52=num(mm.get('52WeekHigh')), low52=num(mm.get('52WeekLow')), return52=num(mm.get('52WeekPriceReturnDaily')), source='Finnhub')


def stock(ticker, fetch=True):
    """the cached stock figures for one US ticker; fetched again when over a day old and a key is on file"""
    if not re.fullmatch(r'[A-Z]{1,5}([.-][A-Z]{1,2})?', ticker or ''): return None
    f = CACHE / f'px_{ticker}.json'
    try:
        old = json.loads(f.read_text())
        if (TODAY - datetime.date.fromisoformat(old['fetched'])).days < 1: return old.get('stock')
    except (OSError, ValueError, KeyError): old = None
    key = api_key('finnhub') if fetch else None
    if not key: return (old or {}).get('stock')
    out = []
    for path in (f'quote?symbol={ticker}', f'stock/metric?symbol={ticker}&metric=all'):
        try:
            with urllib.request.urlopen(urllib.request.Request('https://finnhub.io/api/v1/' + path, headers={'User-Agent': UA, 'X-Finnhub-Token': key}), timeout=30) as r:
                out.append(json.loads(r.read()))
        except Exception as e:
            FAILED.append(f'finnhub {ticker} ({type(e).__name__})'); out.append(None)
        time.sleep(1.05)                                          # the free plan allows 60 calls a minute
    st = shape_stock(ticker, out[0], out[1])
    f.write_text(json.dumps(dict(fetched=TODAY.isoformat(), stock=st)))
    return st


GIVEN_NAMES = None
def organisation(name):
    """a shareholder that is a firm, not a person: SEC lists individuals as 'LAST FIRST MIDDLE', so a name with a common
    given name and no business word is left out (founders and directors file these too; we show institutions only)"""
    global GIVEN_NAMES
    if GIVEN_NAMES is None:
        import client_run
        GIVEN_NAMES = (client_run.GIVEN, client_run.GENERIC)
    u = re.sub(r'[^A-Z ]', ' ', (name or '').upper())
    return bool(re.search(GIVEN_NAMES[1], u)) or not (set(u.split()) & GIVEN_NAMES[0]) and len(u.split()) != 3


def holders(cik):
    """institutions that filed a Schedule 13G or 13D on this company in the last 18 months (each holds over 5% of a class of
    its shares, or did when it filed): [{name, date, active}] newest first. active: a 13D (a holder that may seek changes).
    From the SEC's filing search by the company's own number: exact, no names matched."""
    q = urllib.parse.urlencode(dict(q='', forms='SC 13G,SC 13G/A,SC 13D,SC 13D/A,SCHEDULE 13G,SCHEDULE 13G/A,SCHEDULE 13D,SCHEDULE 13D/A',
                                    ciks=str(int(cik)).zfill(10), dateRange='custom', startdt=(TODAY - datetime.timedelta(days=548)).isoformat(), enddt=TODAY.isoformat()))
    d = get('https://efts.sec.gov/LATEST/search-index?' + q)
    if d is None: return None
    out = {}
    for h in ((d.get('hits') or {}).get('hits') or []):
        s = h.get('_source') or {}
        for c2, dn in zip(s.get('ciks') or [], s.get('display_names') or []):
            if str(int(c2)) == str(int(cik)): continue
            nm = nodash(re.sub(r'\s+', ' ', re.sub(r'\s*\(CIK \d+\)\s*$', '', re.sub(r'\s+\([A-Z0-9, .-]+\)\s*(?=\(CIK)', ' ', dn))).strip())
            if not organisation(nm): continue
            cur = out.get(c2)
            if not cur or (s.get('file_date') or '') > cur['date']:
                out[c2] = dict(name=nm, date=s.get('file_date') or '', active='13D' in (s.get('form') or ''))
    return sorted(out.values(), key=lambda x: x['date'], reverse=True)[:8]


def sec_profile(cik, fetch=True):
    """the SEC part of a profile, from cache/fin_<cik>.json when it is under a week old"""
    f = CACHE / f'fin_{int(cik)}.json'
    try:
        old = json.loads(f.read_text())
        if not fetch or (TODAY - datetime.date.fromisoformat(old['fetched'])).days < 7:
            if fetch and 'holders' not in old:                   # a profile cached before holders were read: add them only
                hs = holders(cik)
                if hs is not None: old['holders'] = hs; f.write_text(json.dumps(old))
            return old
    except (OSError, ValueError, KeyError): old = None
    if not fetch: return old
    c10 = str(int(cik)).zfill(10)
    sub, facts = get(f'https://data.sec.gov/submissions/CIK{c10}.json'), get(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{c10}.json')
    if not sub: return old
    g = ((facts or {}).get('facts') or {}).get('us-gaap') or {}
    dei = ((facts or {}).get('facts') or {}).get('dei') or {}
    rev, op, ni = annual(g, REVENUE), annual(g, ('OperatingIncomeLoss',)), annual(g, ('NetIncomeLoss', 'ProfitLoss'))
    years = [dict(end=e, revenue=rev.get(e), operating_income=op.get(e), net_income=ni.get(e)) for e in sorted(set(rev) | set(ni))[-4:]]
    r = sub.get('filings', {}).get('recent', {})
    since = (TODAY - datetime.timedelta(days=548)).isoformat()
    filings, reports = [], {}
    for form, d, items, acc, doc in zip(r.get('form', []), r.get('filingDate', []), r.get('items', []), r.get('accessionNumber', []), r.get('primaryDocument', [])):
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}" if acc and doc else ''
        if form in ('10-K', '10-Q') and form not in reports: reports[form] = dict(date=d, url=url)
        if form != '8-K' or d < since: continue
        said = [ITEMS[i] for i in (items or '').split(',') if i in ITEMS]
        if said: filings.append(dict(date=d, text='; '.join(dict.fromkeys(said)), url=url, items=[i for i in (items or '').split(',') if i in ITEMS]))
    out = dict(fetched=TODAY.isoformat(), cik=str(int(cik)), name=sub.get('name'), ein=re.sub(r'\D', '', sub.get('ein') or ''),
               sic=sub.get('sicDescription') or '', exchange=next((x for x in sub.get('exchanges') or [] if x), ''), tickers=sub.get('tickers') or [],
               fiscal_year_end=sub.get('fiscalYearEnd') or '', years=years,
               cash=latest(g, ('CashAndCashEquivalentsAtCarryingValue', 'CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents')),
               assets=latest(g, ('Assets',)), liabilities=latest(g, ('Liabilities',)), debt=latest(g, ('LongTermDebt', 'LongTermDebtNoncurrent')),
               equity=latest(g, ('StockholdersEquity', 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest')),
               shares=latest(dei, ('EntityCommonStockSharesOutstanding',), 'shares'), public_float=latest(dei, ('EntityPublicFloat',)),
               filings=filings[:14], reports=reports)
    hs = holders(cik)
    if hs is not None: out['holders'] = hs
    f.write_text(json.dumps(out))
    return out


def nonprofit(ein, fetch=True):
    """the Form 990 part of a profile, or None when the EIN is no filing nonprofit. Cached a month, misses too."""
    f = CACHE / f'np_{ein}.json'
    try:
        old = json.loads(f.read_text())
        if not fetch or (TODAY - datetime.date.fromisoformat(old['fetched'])).days < 30: return old if old.get('years') else None
    except (OSError, ValueError, KeyError): old = None
    if not fetch: return old if old and old.get('years') else None
    out = dict(fetched=TODAY.isoformat(), years=[])
    try:
        with urllib.request.urlopen(urllib.request.Request(f'https://projects.propublica.org/nonprofits/api/v2/organizations/{ein}.json',
                                                           headers={'User-Agent': UA}), timeout=40) as r: d = json.loads(r.read())
        time.sleep(.25)
    except urllib.error.HTTPError as e:
        if e.code != 404: FAILED.append(f'propublica {ein} ({e.code})'); return old if old and old.get('years') else None
        d = None
    except Exception as e:
        FAILED.append(f'propublica {ein} ({type(e).__name__})'); return old if old and old.get('years') else None
    if d:
        rows = sorted((x for x in d.get('filings_with_data') or [] if x.get('tax_prd') and x.get('totrevenue') is not None), key=lambda x: x['tax_prd'])[-4:]
        for x in rows:
            t = str(x['tax_prd']); last = (datetime.date(int(t[:4]) + (t[4:6] == '12'), int(t[4:6]) % 12 + 1, 1) - datetime.timedelta(days=1)).isoformat()
            wages = (x.get('othrsalwages') or 0) + (x.get('compnsatncurrofcr') or 0)
            out['years'].append(dict(end=last, revenue=x.get('totrevenue'), expenses=x.get('totfuncexpns'),
                                     net_income=(x['totrevenue'] - x['totfuncexpns']) if x.get('totfuncexpns') is not None else None,
                                     wages=wages or None))
        if rows:
            x = rows[-1]; e = out['years'][-1]['end']
            out.update(assets=[x['totassetsend'], e] if x.get('totassetsend') is not None else None,
                       liabilities=[x['totliabend'], e] if x.get('totliabend') is not None else None,
                       name=(d.get('organization') or {}).get('name'), source=f'https://projects.propublica.org/nonprofits/organizations/{ein}')
    f.write_text(json.dumps(out))
    return out if out['years'] else None


def link_ciks(c, eins):
    """SEC registrants among the employers, by EIN. Candidates: companies that filed a 10-K in the last 13 months (the SEC's
    filing search) whose name equals an employer's normalised name. A candidate is linked only when the EIN on its SEC
    record equals the employer's: never a name alone. Links are kept in table cik_link, which build_graph.py re-applies
    (it rebuilds the company table), and a candidate checked once is not fetched again (cik_link holds misses too)."""
    c.execute('CREATE TABLE IF NOT EXISTS cik_link(cik TEXT PRIMARY KEY, ein TEXT, ticker TEXT, at TEXT)')
    last = c.execute('select max(at) from cik_link').fetchone()[0]
    if last and (TODAY - datetime.date.fromisoformat(last[:10])).days < 6 and '--relink' not in sys.argv:
        print('  SEC links: checked within the last 6 days, not searched again (--relink forces it)'); return 0
    done = {k for (k,) in c.execute('select cik from cik_link')}
    by = {}
    for ein, name, cik in c.execute('select ein, name, cik from company'):
        if not cik and ein in eins: by.setdefault(norm(name), []).append(ein)
    cands, day0 = {}, TODAY - datetime.timedelta(days=396)
    while day0 < TODAY:
        day1 = min(day0 + datetime.timedelta(days=13), TODAY); frm = 0
        while True:
            q = urllib.parse.urlencode(dict(q='', forms='10-K', dateRange='custom', startdt=day0.isoformat(), enddt=day1.isoformat(), **{'from': frm}))
            d = get('https://efts.sec.gov/LATEST/search-index?' + q)
            hits = ((d or {}).get('hits') or {}).get('hits') or []
            for h in hits:
                src = h.get('_source') or {}
                for cik, dn in zip(src.get('ciks') or [], src.get('display_names') or []):
                    n = norm(re.sub(r'\s*\(CIK \d+\)\s*$', '', re.sub(r'\s+\([A-Z0-9, .-]+\)\s+\(CIK', ' (CIK', dn)))
                    if n in by and str(int(cik)) not in done: cands[str(int(cik))] = n
            frm += len(hits)
            if not hits or frm >= ((d or {}).get('hits') or {}).get('total', {}).get('value', 0) or frm >= 9900: break
        day0 = day1 + datetime.timedelta(days=1)
    n, now = 0, time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    for cik, nm in cands.items():
        sub = get(f'https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json')
        if not sub: continue
        ein = re.sub(r'\D', '', sub.get('ein') or '')
        hit = ein if ein in by.get(nm, []) else None
        c.execute('INSERT OR REPLACE INTO cik_link VALUES (?,?,?,?)', (cik, hit, ','.join(sub.get('tickers') or []), now))
        if hit: c.execute('UPDATE company SET cik=?, ticker=? WHERE ein=?', (cik, ','.join(sub.get('tickers') or []), hit)); n += 1
    c.commit()
    print(f'  SEC links: {len(cands)} name candidates checked, {n} confirmed by EIN')
    return n


def main(argv):
    fetch = '--no-fetch' not in argv
    c = db()
    c.execute('CREATE TABLE IF NOT EXISTS profile(ein TEXT PRIMARY KEY, data TEXT, at TEXT)')
    since = (TODAY - datetime.timedelta(days=800)).isoformat()
    first = set()                                            # accounts already in a client's output: looked up in outside sources first
    eins = {e for (e,) in c.execute("select distinct ein from event where length(ein)=9 and ein glob '[0-9]*' and (date>=? or effective>=?)", (since, TODAY.isoformat()))}
    for f in list(OUT.glob('*/accounts.json')) + list(OUT.glob('*/review_queue.json')) + list(OUT.glob('*/preview/accounts.json')):
        try: first |= {str(a.get('ein')) for a in json.loads(f.read_text(encoding='utf-8')).get('accounts') or [] if re.fullmatch(r'\d{9}', str(a.get('ein') or ''))}
        except (OSError, ValueError): pass
    eins = sorted((eins | first) & {e for (e,) in c.execute('select ein from company')})
    if not eins: print('deepdive: no employers with events'); return 0
    linked = link_ciks(c, set(eins)) if fetch else 0
    years = sorted(int(p.stem) for p in HIST.glob('*.json') if re.fullmatch(r'\d{4}', p.stem))[-7:]
    want = {k: e for e, k in c.execute(f"select ein, key from plan where ein in ({','.join('?' * len(eins))})", eins)}
    hist, latest_rec, work = {}, {}, {}
    for y in years:
        data = json.load(open(HIST / f'{y}.json'))
        for k in want:
            p = data.get(k)
            if not p: continue
            hist.setdefault(k, []).append([p.get('py', '')[:4] or str(y), p['l'], p.get('act')])
            latest_rec[k] = (y, p)
        wf = HIST / f'workforce_{y}.json'
        if wf.exists():
            for e, v in json.load(open(wf)).items(): work[e] = dict(active=v[0], total=v[1], plan=nodash(' '.join(v[2].split()).title()), year=y)
    try: lca = json.loads((CACHE / 'lca.json').read_text())['quarters']          # lca_events.py: visa labor filings by quarter
    except (OSError, ValueError, KeyError): lca = {}
    lca_q = sorted(lca, key=lambda k: (int(k[2:6]), int(k[-1])))[-4:]
    short = lambda k: ('Oct to Dec', 'Jan to Mar', 'Apr to Jun', 'Jul to Sep')[int(k[-1]) - 1] + ' ' + str(int(k[2:6]) - (k[-1] == '1'))
    ev_since = (TODAY - datetime.timedelta(days=548)).isoformat()
    n = pub = nps = priced = 0
    budget = 300          # Form 990 lookups a run beyond the accounts already in out/: the rest are filled in over the next runs
    newest = dict(c.execute("select ein, max(coalesce(effective, date)) from event group by ein"))
    eins = sorted(eins, key=lambda e: (e not in first, -int((newest.get(e) or '0000')[:10].replace('-', '') or 0)))
    now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    for ein in eins:
        name, city, st, naics, people, cik, ticker = c.execute('select name, city, state, naics, people, cik, ticker from company where ein=?', (ein,)).fetchone()
        plan = c.execute('select key, year, participants, active, plan_year_begin, fund, medical, stoploss from plan where ein=?', (ein,)).fetchone()
        sec = sec_profile(cik, fetch) if cik else None
        if sec and sec.get('ein') and sec['ein'] != ein: sec = None          # the SEC record is another entity's: show nothing from it
        look = fetch and (ein in first or (budget > 0 and not (CACHE / f'np_{ein}.json').exists()))
        if look and ein not in first: budget -= 1
        np = None if sec else nonprofit(ein, look)
        P = dict(kind='public' if sec and (sec.get('exchange') or sec.get('tickers')) else ('sec' if sec else 'nonprofit' if np else 'private'),
                 identity=dict(sector=SECTORS.get((naics or '')[:2], ''), naics=naics or '', sic=(sec or {}).get('sic', ''),
                               exchange=(sec or {}).get('exchange', ''), ticker=((sec or {}).get('tickers') or [''])[0],
                               fiscal_year_end=(sec or {}).get('fiscal_year_end', '')))
        if sec:
            pub += 1
            P['financials'] = {k: sec.get(k) for k in ('years', 'cash', 'assets', 'liabilities', 'debt', 'equity', 'shares', 'public_float', 'reports')}
            if sec.get('holders'): P['holders'] = sec['holders']
            st = stock(P['identity']['ticker'], fetch) if P['kind'] == 'public' else None
            if st: P['stock'] = st; priced += 1
            P['financials']['source'] = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={sec['cik']}&type=10-K"
        if np:
            nps += 1
            P['financials'] = dict(years=np['years'], assets=np.get('assets'), liabilities=np.get('liabilities'), source=np.get('source'), form='IRS Form 990')
        if ein in work: P['workforce'] = work[ein]
        if any(ein in lca[q] for q in lca_q):
            roles = collections.Counter()
            for q in lca_q:
                for t, k in (lca[q].get(ein) or {}).get('soc') or []: roles[t] += k
            P['hiring'] = dict(quarters=[[short(q), (lca[q].get(ein) or {}).get('filings', 0), (lca[q].get(ein) or {}).get('new', 0)] for q in lca_q],
                               roles=[nodash(t) for t, _ in roles.most_common(3)])
        if plan:
            k, (y, rec) = plan[0], latest_rec.get(plan[0], (plan[1], {}))
            seen, trend = set(), []
            for yr, l, act in hist.get(k, []):
                if yr not in seen: seen.add(yr); trend.append([yr, l])
            sl = json.loads(plan[7]) if plan[7] else None
            n_part = plan[2] or 0
            P['benefits'] = dict(plan_year=plan[1], participants=n_part, trend=trend[-7:], funding=plan[5], insurers=json.loads(plan[6] or '[]'),
                                 premiums=rec.get('pa') or None, medical_premiums=rec.get('pm') or None, broker_pay=rec.get('bc') or None,
                                 stoploss=dict(carrier=nodash(sl[0]), premium=sl[3], covered=sl[4]) if sl else None,
                                 est_cost=[n_part * KFF['single'], n_part * KFF['family']] if n_part else None,
                                 est_how=f"{n_part:,} participants times the KFF {KFF['year']} average premiums: ${KFF['single']:,} single, ${KFF['family']:,} family")
        act = []
        for d, eff, t, title, url, src in c.execute('select date, effective, type, title, url, source from event where ein=? and (date>=? or effective>=?) '
                                                     'order by date desc', (ein, ev_since, TODAY.isoformat())):
            if sec and t.startswith('sec_'): continue                       # the filing index below covers every 8-K
            act.append(dict(date=d, label=EVENT_LABEL.get(t, t), text=nodash(re.sub(r'^WARN: ', '', title or '')), url=url, source=src,
                            effective=eff))
        for f in (sec or {}).get('filings', []): act.append(dict(date=f['date'], label='SEC 8-K', text=f['text'], url=f['url'], source='SEC EDGAR'))
        P['activity'] = sorted(act, key=lambda a: a.get('date') or '', reverse=True)[:16]
        c.execute('INSERT OR REPLACE INTO profile VALUES (?,?,?)', (ein, json.dumps(P, separators=(',', ':')), now)); n += 1
        if n % 25 == 0: c.commit()                      # never hold the database through the slow fetches (the console reads it)
    c.commit()
    ok = len(FAILED) < 20
    log_source('Company deep dive', ok, n, TODAY.isoformat(), f'{pub} SEC registrants, {linked} newly linked by EIN' + (f'; {len(FAILED)} fetches failed' if FAILED else ''))
    print(f'deepdive: {n} profiles | {pub} with SEC financials ({linked} newly linked by EIN) | {nps} nonprofits with Form 990 figures | {priced} with a share price | fetches failed {len(FAILED)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
