"""Indux Pipeline engine, step 1: compact yearly extracts of every single-employer health plan (100+ people)
from the DOL Form 5500 bulk files, 2009 to 2025. Reads the zips directly (disk is tight; nothing is unzipped).
Output: data/hist/<year>.json (or $TRACE_HIST), one record per plan, keyed EIN-PN.
Run: python3 build_history.py [years...]
"""
import os, csv, io, json, re, sys, zipfile, collections
from pathlib import Path
csv.field_size_limit(10**9)
RAW = Path(os.environ.get('TRACE_DOL_RAW', Path(__file__).resolve().parent / 'dol-raw'))
OUT = Path(os.environ.get('TRACE_HIST', Path(__file__).resolve().parent / 'hist'))
OUT.mkdir(parents=True, exist_ok=True)

def rows(year, kind):
    z = zipfile.ZipFile(RAW / f'{kind}_{year}_Latest.zip')
    name = [n for n in z.namelist() if n.lower().endswith('.csv')][0]
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding='latin-1', newline=''))

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0

def g(r, *keys):
    for k in keys:
        v = r.get(k)
        if v: return v.strip()
    return ''

def build(year):
    plans, ack = {}, {}
    for r in rows(year, 'F_5500'):
        if '4A' not in (r.get('TYPE_WELFARE_BNFT_CODE') or ''): continue
        if r.get('TYPE_PLAN_ENTITY_CD') == '1': continue                 # multiemployer funds
        n = int(num(r.get('TOT_PARTCP_BOY_CNT')) or num(r.get('TOT_ACTIVE_PARTCP_CNT')))
        if n < 100: continue
        ein = g(r, 'SPONS_DFE_EIN')
        if not ein: continue
        k = ein + '-' + g(r, 'SPONS_DFE_PN')
        py = g(r, 'FORM_PLAN_YEAR_BEGIN_DATE')
        cur = plans.get(k)
        if cur and (cur['py'], cur['amd'] == 0) >= (py, r.get('AMENDED_IND') != '1'): continue
        sf = 1 if (r.get('BENEFIT_GEN_ASSET_IND') == '1' or r.get('BENEFIT_TRUST_IND') == '1') else 0
        ins = 1 if (r.get('BENEFIT_INSURANCE_IND') == '1' or r.get('FUNDING_INSURANCE_IND') == '1') else 0
        plans[k] = dict(ack=r['ACK_ID'], ein=ein, n=g(r, 'SPONSOR_DFE_NAME'), st=g(r, 'SPONS_DFE_LOC_US_STATE', 'SPONS_DFE_MAIL_US_STATE'),
                        c=g(r, 'SPONS_DFE_LOC_US_CITY', 'SPONS_DFE_MAIL_US_CITY').title(), zip=g(r, 'SPONS_DFE_LOC_US_ZIP', 'SPONS_DFE_MAIL_US_ZIP')[:5],
                        naics=g(r, 'BUSINESS_CODE')[:6], py=py, l=n, act=int(num(r.get('TOT_ACTIVE_PARTCP_CNT'))), sf=sf, ins=ins,
                        u=1 if r.get('COLLECTIVE_BARGAIN_IND') == '1' else 0, amd=1 if r.get('AMENDED_IND') == '1' else 0,
                        adm=g(r, 'ADMIN_NAME') if r.get('ADMIN_NAME_SAME_SPON_IND') != '1' else '', fin=1 if r.get('FINAL_FILING_IND') == '1' else 0)
    for k, p in plans.items(): ack[p['ack']] = k
    car, sl, bcomm = collections.defaultdict(set), collections.defaultdict(list), collections.Counter()
    for r in rows(year, 'F_SCH_A'):
        k = ack.get(r['ACK_ID'])
        if not k: continue
        name = g(r, 'INS_CARRIER_NAME').title()
        bcomm[k] += num(r.get('INS_BROKER_COMM_TOT_AMT')) + num(r.get('INS_BROKER_FEES_TOT_AMT'))
        if r.get('WLFR_BNFT_STOP_LOSS_IND') == '1':
            sl[k].append((name, g(r, 'INS_POLICY_FROM_DATE'), g(r, 'INS_POLICY_TO_DATE'), num(r.get('WLFR_PREMIUM_RCVD_AMT')) or num(r.get('WLFR_TOT_EARNED_PREM_AMT'))))
        elif name and (r.get('WLFR_BNFT_HEALTH_IND') == '1' or r.get('WLFR_BNFT_HMO_IND') == '1' or r.get('WLFR_BNFT_PPO_IND') == '1'):
            car[k].add(name)
    brk = collections.defaultdict(lambda: collections.defaultdict(float))
    bloc = {}
    for r in rows(year, 'F_SCH_A_PART1'):
        k = ack.get(r['ACK_ID'])
        if not k: continue
        name = g(r, 'INS_BROKER_NAME')
        if not name: continue
        brk[k][name] += num(r.get('INS_BROKER_COMM_PD_AMT')) + num(r.get('INS_BROKER_FEES_PD_AMT'))
        bloc[name] = (g(r, 'INS_BROKER_US_CITY').title(), g(r, 'INS_BROKER_US_STATE'))
    prov = collections.defaultdict(list)
    for r in rows(year, 'F_SCH_C_PART1_ITEM2'):
        k = ack.get(r['ACK_ID'])
        if not k: continue
        prov[k].append((g(r, 'PROVIDER_OTHER_NAME'), g(r, 'PROVIDER_OTHER_SRVC_CODES'),
                        round(num(r.get('PROVIDER_OTHER_DIRECT_COMP_AMT')) + num(r.get('PROV_OTHER_TOT_IND_COMP_AMT')))))
    for k, p in plans.items():
        s = sorted(sl.get(k, []), key=lambda x: -x[3])
        p['sl'] = list(s[0][:3]) + [round(s[0][3])] if s else None
        p['car'] = sorted(car.get(k, []))[:4]
        p['bc'] = round(bcomm.get(k, 0))
        b = sorted(brk.get(k, {}).items(), key=lambda x: -x[1])[:5]
        p['brk'] = [[n, round(v)] + list(bloc.get(n, ('', ''))) for n, v in b]
        p['pv'] = sorted(prov.get(k, []), key=lambda x: -x[2])[:6]
        del p['ack']
    json.dump(plans, open(OUT / f'{year}.json', 'w'), separators=(',', ':'))
    c = collections.Counter('sf' if p['sf'] else 'ins' for p in plans.values())
    print(year, 'plans', len(plans), dict(c), 'with brokers', sum(1 for p in plans.values() if p['brk']), flush=True)

if __name__ == '__main__':
    for y in (sys.argv[1:] or range(2009, 2026)):
        build(int(y))
