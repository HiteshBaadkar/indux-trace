"""Tracer step 2b: dated news events for the accounts a client will see (GDELT DOC API, free; max one request per 5 seconds).
Headlines are classified by keyword into event types and stored as 'headline, verify' until a reviewer checks them.
Run: python3 news_events.py <slug>   (reads out/<slug>/accounts.json, then re-run client_run.py)
"""
import sys, json, time, re, urllib.request, urllib.parse
from common import db, ROOT, UA, norm

TYPES = [  # (event type, strength, pattern)
    ('news_layoff', .7, r'\b(layoffs?|lay off|laying off|job cuts?|cuts? \d+ jobs|workforce reduction|eliminat\w+ \d+ (jobs|positions)|warn notice)\b'),
    ('news_closure', .7, r'\b(clos(e|es|ing|ure)|shut(s|ting)? down|wind(s|ing)? down|dissolv\w+)\b'),
    ('news_bankruptcy', .8, r'\b(bankruptcy|chapter 11|receivership)\b'),
    ('news_acquisition', .5, r'\b(acquir\w+|acquisition|merger|merges?|to buy|buys|takeover|deal to)\b'),
    ('news_funding', .4, r'\b(raises?|funding round|series [a-f]\b|financing)\b'),
    ('news_leadership', .3, r'\b(names? (new )?(ceo|chief|president|cfo|cro|chro)|appoints?|steps? down|resigns?)\b'),
]

def query(name):
    q = urllib.parse.urlencode(dict(query=f'"{name}" sourcelang:english', mode='artlist', format='json', maxrecords='25', timespan='4months', sort='datedesc'))
    req = urllib.request.Request('https://api.gdeltproject.org/api/v2/doc/doc?' + q, headers={'User-Agent': UA})
    for wait in (0, 30, 60):                       # back off politely on 429s
        time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=40) as r: txt = r.read().decode('utf-8', 'ignore')
            return json.loads(txt).get('articles', []) if txt.strip().startswith('{') else []
        except Exception as e:
            err = e
            if '429' not in str(e): break
    print('  gdelt error', name, err); return []

slug = sys.argv[1]
acc = json.loads((ROOT / 'out' / slug / 'accounts.json').read_text())['accounts']
c = db(); added = 0
for a in acc:
    short = ' '.join(w for w in re.sub(r'[,.]', ' ', a['name']).split() if w.upper() not in {'INC', 'LLC', 'CORP', 'CORPORATION', 'CO', 'THE', 'COMPANY', 'LTD', 'LP', 'LLP', 'HOLDINGS'})
    arts = query(short); time.sleep(12)
    for art in arts:
        t = art.get('title') or ''
        if norm(short).split()[0] not in norm(t): continue                      # the company must be named in the headline
        for etype, strength, pat in TYPES:
            if re.search(pat, t, re.I):
                d = art.get('seendate', '')[:8]; d = f'{d[:4]}-{d[4:6]}-{d[6:8]}' if len(d) == 8 else None
                cur = c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?)',
                                (a['ein'], d, etype, strength, t[:180], json.dumps(dict(domain=art.get('domain'))), art.get('domain'), art.get('url'), 'headline, verify', ''))
                added += cur.rowcount
                break
    c.commit()
    print(f"  {a['name'][:40]:40} articles {len(arts):3}")
print('news events added', added)
