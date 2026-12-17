"""Company websites for the accounts (December 17, 2026), so CRMs and contact tools can match them (they match companies by
web domain). Source: Wikidata, matched by an exact identifier only, never by name:
  - the SEC Central Index Key (Wikidata P5531) of companies with SEC filings (company.cik, from sec_events.py);
  - the IRS Employer Identification Number (Wikidata P1297) of the accounts in the clients' outputs.
A company gets a website only when its identifier leads to one Wikidata item with one official website (P856); anything
ambiguous gets none. Stored in tracer.db, table website (build_graph.py leaves it alone), shown on the account with its
source. Not a reviewed item yet: the dashboard labels it "from Wikidata".
Polite: one batched query per run, the shared user agent, and a wait (then one retry) when the service asks for it.

Run: python3 websites.py        (part of the weekly run's fetch step)
"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
from common import OUT, UA, db, log_source

ENDPOINT = 'https://query.wikidata.org/sparql'
SOURCE = 'Wikidata websites'


SUBS = ('www.', 'www2.', 'ir.', 'investor.', 'investors.', 'corporate.', 'about.', 'home.', 'global.', 'en.', 'us.')
COMMON = set('''INC INCORPORATED CORP CORPORATION CO COMPANY LLC LP LTD THE OF AND HOLDINGS HOLDING GROUP INTERNATIONAL
    AMERICA AMERICAN USA US SERVICES SOLUTIONS TECHNOLOGIES INDUSTRIES ENTERPRISES FKA DBA'''.split())


def domain(url):
    """the site's own host ('https://www.apple.com/' -> 'apple.com', 'https://ir.blackhillscorp.com' -> 'blackhillscorp.com'), or ''"""
    m = re.match(r'https?://([^/:?#]+)', (url or '').strip(), re.I)
    if not m: return ''
    host = m.group(1).lower()
    while host.count('.') > 1 and host.startswith(SUBS): host = host.split('.', 1)[1]
    return host


def fits(d, name, ticker=''):
    """the domain's name fits the company: it holds one of the company's words (3+ letters), starts like one (manh.com,
    Manhattan Associates), is its initials (ea.com, Electronic Arts) or its ticker (cnty.com, CNTY). A site under an old or
    another company's name (bofiholding.com for Axos Financial) fails, so no website is shown rather than a wrong one."""
    label = re.sub(r'[^a-z0-9]', '', d.rsplit('.', 1)[0].split('.')[-1])
    words = [w for w in re.sub(r'[^A-Z0-9 ]', ' ', (name or '').upper().split(' DBA ')[-1].split(' F/K/A ')[0]).split() if w not in COMMON]
    lw = [w.lower() for w in words]
    if any(len(w) >= 3 and w in label for w in lw): return True
    if any(len(label) >= 4 and w.startswith(label[:max(4, len(label) - 1)]) for w in lw): return True
    if len(lw) >= 2 and label == ''.join(w[0] for w in lw): return True
    return any(t and t.lower() == label for t in (ticker or '').split(','))


def query(sparql, tries=2):
    body = urllib.parse.urlencode({'query': sparql, 'format': 'json'}).encode()
    for i in range(tries):
        req = urllib.request.Request(ENDPOINT, data=body, method='POST', headers={
            'User-Agent': UA + ' (company websites by SEC and IRS identifier; weekly)', 'Accept': 'application/sparql-results+json',
            'Content-Type': 'application/x-www-form-urlencoded'})
        try:
            with urllib.request.urlopen(req, timeout=90) as r: return json.load(r)['results']['bindings']
        except urllib.error.HTTPError as e:
            if e.code == 429 and i + 1 < tries:
                wait = min(int(e.headers.get('Retry-After') or 65), 180)
                print(f'  Wikidata asked us to wait {wait} s'); time.sleep(wait); continue
            raise


def wanted(c):
    """(ciks, eins): CIKs of graph companies with SEC filings, and EINs of every account in the clients' outputs"""
    ciks = {str(int(x)) for (x,) in c.execute("select cik from company where cik is not null and cik<>''") if str(x).isdigit()}
    eins = set()
    for f in list(OUT.glob('*/accounts.json')) + list(OUT.glob('*/review_queue.json')) + list(OUT.glob('*/preview/accounts.json')):
        try: data = json.loads(f.read_text(encoding='utf-8'))
        except (OSError, ValueError): continue
        eins |= {str(a.get('ein')) for a in data.get('accounts') or [] if re.fullmatch(r'\d{9}', str(a.get('ein') or ''))}
    return ciks, eins


def sparql_for(ciks, eins):
    cv = ' '.join(f'"{x}" "{x.zfill(10)}"' for x in sorted(ciks))
    ev = ' '.join(f'"{x[:2]}-{x[2:]}" "{x}"' for x in sorted(eins))
    parts = []
    if cv: parts.append(f'{{ ?item wdt:P5531 ?cik . VALUES ?cik {{ {cv} }} }}')
    if ev: parts.append(f'{{ ?item wdt:P1297 ?ein . VALUES ?ein {{ {ev} }} }}')
    return f'SELECT ?item ?cik ?ein ?web WHERE {{ {" UNION ".join(parts)} ?item wdt:P856 ?web . }}'


def main():
    c = db()
    c.execute('CREATE TABLE IF NOT EXISTS website(ein TEXT PRIMARY KEY, url TEXT, domain TEXT, source TEXT, item TEXT, at TEXT)')
    ciks, eins = wanted(c)
    if not ciks and not eins:
        print('websites: nothing to look up'); return 0
    try: rows = query(sparql_for(ciks, eins))
    except Exception as e:
        log_source(SOURCE, False, 0, None, f'{type(e).__name__}: {e}'[:300])
        print(f'websites: Wikidata failed ({type(e).__name__}: {e}); last good websites kept'); return 1
    by_cik, by_ein = {}, {}
    for b in rows:
        web, item = b['web']['value'], b['item']['value'].rsplit('/', 1)[-1]
        if 'cik' in b: by_cik.setdefault(str(int(b['cik']['value'])), set()).add((item, domain(web), web))
        if 'ein' in b: by_ein.setdefault(re.sub(r'\D', '', b['ein']['value']), set()).add((item, domain(web), web))
    def one(found):
        """one item, one domain: else nothing (two companies, or two sites, is a guess)"""
        if not found or len({i for i, _, _ in found}) != 1 or len({d for _, d, _ in found if d}) != 1: return None
        item, d, web = sorted(found, key=lambda x: len(x[2]))[0]
        return item, d, web
    now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    got = {}
    names = {e: (n, t) for e, n, t in c.execute('select ein, name, ticker from company')}
    dropped = []
    def keep(ein, hit, src):
        n, t = names.get(ein, ('', ''))
        if fits(hit[1], n, t): got[ein] = (*hit, src)
        else: dropped.append(f'{n} -> {hit[1]}')
    for ein, cik in c.execute("select ein, cik from company where cik is not null and cik<>''"):
        hit = one(by_cik.get(str(int(cik)))) if str(cik).isdigit() else None
        if hit: keep(ein, hit, 'Wikidata (SEC CIK)')
    for ein in eins:
        hit = one(by_ein.get(ein))
        if hit and ein not in got: keep(ein, hit, 'Wikidata (EIN)')
    if dropped: print(f'  left out, name does not fit the site ({len(dropped)}): ' + '; '.join(dropped[:20]))
    with c:
        c.execute('DELETE FROM website')
        for ein, (item, d, web, src) in got.items():
            c.execute('INSERT OR REPLACE INTO website VALUES (?,?,?,?,?,?)', (ein, 'https://' + d, d, src, item, now))
    log_source(SOURCE, True, len(got), now[:10], f'{len(ciks)} CIKs, {len(eins)} EINs asked; {len(got)} websites')
    print(f'websites: {len(got)} companies with a website ({len(ciks)} CIKs and {len(eins)} EINs looked up)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
