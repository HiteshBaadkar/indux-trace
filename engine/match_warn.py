"""Match WARN layoff notices to employer health plans in the Form 5500 extracts (2024 and 2025 plan years)."""
import json, re, sys, collections, datetime
from pathlib import Path
from xlsx import sheets
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tracer'))
from common import HIST as H   # same lookup as Tracer: $TRACER_HIST, data/hist, then the original folder
STOP = r'\b(INC|LLC|L L C|CO|CORP|CORPORATION|COMPANY|LTD|LP|LLP|THE|OF|AND|DBA|HOLDINGS|GROUP|USA|US|AMERICA|NA|N A|PLLC|PC|P C)\b'
def norm(s):
    s = re.sub(r'[^A-Z0-9 ]', ' ', s.upper().split(' DBA ')[0])
    return ' '.join(re.sub(STOP, ' ', s).split())
def xd(v):
    try: return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(v)))).isoformat()
    except: return v
plans = {}
for y in (2024, 2025):
    for k, p in json.load(open(H / f'{y}.json')).items():
        p['y'] = y; p['k'] = k
        n = norm(p['n'])
        if n and (n not in plans or (p['y'], p['l']) > (plans[n]['y'], plans[n]['l'])): plans[n] = p
tl = {p['k']: p for p in json.load(open(H / 'timeline.json'))}
rows = sheets(sys.argv[1])['Detailed WARN Report ']
hdr = rows[1]; out = collections.defaultdict(lambda: dict(notices=[], cut=0))
for r in rows[2:]:
    if len(r) < 8 or not r[4]: continue
    n = norm(r[4]); p = plans.get(n)
    if not p: continue
    o = out[p['k']]; o['plan'] = p; o['cut'] += int(float(r[6] or 0))
    o['notices'].append(dict(notice=xd(r[1]), effective=xd(r[3]), kind=r[5], n=int(float(r[6] or 0)), where=r[7], county=r[0]))
res = []
for k, o in out.items():
    p = o['plan']; t = tl.get(k, {})
    res.append(dict(k=k, name=p['n'], st=p['st'], city=p['c'], naics=p['naics'], people=p['l'], year=p['y'], sf=p['sf'], union=p['u'],
                    broker=(p['brk'][0][0] if p['brk'] else ''), car=p.get('car', []), renew=(p['py'] or '')[5:7], cut=o['cut'],
                    share=round(100 * o['cut'] / max(p['l'], 1)), notices=sorted(o['notices'], key=lambda x: x['notice']),
                    l3=t.get('l3'), sl=p.get('sl')))
res.sort(key=lambda x: -x['cut'])
json.dump(res, open(sys.argv[2], 'w'), indent=1)
print('notices', len(rows) - 2, '| employers matched', len(res), '| self-funded', sum(r['sf'] for r in res), '| workers in matched notices', sum(r['cut'] for r in res))
