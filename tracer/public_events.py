"""More dated events from public records (December 18, 2026), each matched to an employer by whole name and state
(match.py: 'name and state', or 'needs check' with the reason). No source here shares an ID with the graph, so every one of
these needs both reviewers before a client sees it, like any event.

  funding_formd  SEC Form D: a company raising money privately. The SEC's filing search lists each notice with the issuer's
                 business state; only notices whose issuer matches an employer are opened, for the amounts (total offering,
                 sold so far), the industry group and the first sale date. Investment funds are left out. Nobody named on a
                 Form D is kept.
  gov_award      USAspending.gov: a new federal contract of $1 million or more (prime awards, by start date), with the
                 awarding agency and the amount.
  fda_recall     openFDA enforcement reports: a drug, device or food recall, with its class (I is the most serious) and the
                 stated reason.
Not here, and why: Labor Department visa filings (dol.gov refuses automated downloads: never worked around), court
bankruptcy dockets (CourtListener needs an account token), EPA and OSHA cases (their services need exact query fields or a
key; next).

Run: python3 public_events.py [days]     default 45 days back; in the weekly run's fetch step.
Each source is logged with common.log_source and fails alone: the others still run. Space: nothing is kept but the events.
"""
import datetime, gzip, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from common import UA, SEC_UA, TODAY, db, nodash, log_source
import match

EVENT_SQL = 'INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?)'


def call(url, data=None, headers=None, ua=UA, as_json=True, tries=2):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={'User-Agent': ua, 'Accept-Encoding': 'gzip', **(headers or {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                if r.headers.get('Content-Encoding') == 'gzip': raw = gzip.decompress(raw)
            time.sleep(.15)
            return json.loads(raw) if as_json else raw.decode('utf-8', 'replace')
        except Exception as e:
            if i + 1 == tries: raise
            time.sleep(2)


def money(n):
    n = float(n or 0)
    return f'${n / 1e9:.1f} billion' if n >= 1e9 else f'${n / 1e6:.1f} million'.replace('.0 ', ' ') if n >= 1e6 else f'${n:,.0f}'


def formd(c, N, days):
    """Form D notices of the last `days` whose issuer matches an employer by name and business state"""
    start, n_seen, hits_kept = TODAY - datetime.timedelta(days=days), 0, []
    day0 = start
    while day0 <= TODAY:
        day1, frm = min(day0 + datetime.timedelta(days=6), TODAY), 0
        while True:
            q = urllib.parse.urlencode(dict(q='', forms='D', dateRange='custom', startdt=day0.isoformat(), enddt=day1.isoformat(), **{'from': frm}))
            d = call('https://efts.sec.gov/LATEST/search-index?' + q, ua=SEC_UA)
            hits = (d.get('hits') or {}).get('hits') or []
            for h in hits:
                s = h.get('_source') or {}; n_seen += 1
                name = re.sub(r'\s*\(CIK \d+\)\s*$', '', (s.get('display_names') or [''])[0]).strip()
                loc = (s.get('biz_locations') or [''])[0]
                m = N.find(name, (s.get('biz_states') or [''])[0], loc.split(',')[0])
                if m: hits_kept.append((m, name, s.get('file_date'), (s.get('ciks') or [''])[0], h.get('_id', '')))
            frm += len(hits)
            if not hits or frm >= (d.get('hits') or {}).get('total', {}).get('value', 0) or frm >= 9900: break
        day0 = day1 + datetime.timedelta(days=1)
    added = 0
    for (ein, conf, flag), name, filed, cik, hid in hits_kept:
        adsh, _, fn = hid.partition(':')
        base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh.replace('-', '')}"
        x = call(f'{base}/{fn or "primary_doc.xml"}', ua=SEC_UA, as_json=False)
        g = lambda tag: (re.search(rf'<{tag}>([^<]*)<', x) or [None, ''])[1].strip()
        if 'Pooled Investment Fund' in g('industryGroupType'): continue
        total, sold = g('totalOfferingAmount'), g('totalAmountSold')
        amt = lambda v: float(v) if re.fullmatch(r'\d+(\.\d+)?', v or '') else None
        title = (f'Raised {money(amt(sold))} in a private offering' + (f' of {money(amt(total))}' if amt(total) and amt(total) > (amt(sold) or 0) else '')
                 if amt(sold) else f'Opened a private offering of {money(amt(total))}' if amt(total) else 'Filed a notice of a private offering') + ' (SEC Form D)'
        added += c.execute(EVENT_SQL, (ein, filed, 'funding_formd', .6, title, json.dumps(dict(issuer=name, offering=amt(total), sold=amt(sold),
                           industry=g('industryGroupType'), first_sale=(re.search(r'<dateOfFirstSale>\s*<value>([^<]*)<', x) or [None, ''])[1], cik=cik)),
                           'SEC EDGAR Form D', f'{base}/xslFormDX01/primary_doc.xml', conf, flag)).rowcount
    return n_seen, len(hits_kept), added


def awards(c, N, days):
    """new federal contracts of $1 million or more that started in the last `days`"""
    start, page, seen, kept, added = (TODAY - datetime.timedelta(days=days)).isoformat(), 1, 0, 0, 0
    while page <= 60:
        body = json.dumps({'filters': {'time_period': [{'start_date': start, 'end_date': TODAY.isoformat(), 'date_type': 'new_awards_only'}],
                                       'award_type_codes': ['A', 'B', 'C', 'D'], 'award_amounts': [{'lower_bound': 1000000}]},
                           'fields': ['Award ID', 'Recipient Name', 'Award Amount', 'Start Date', 'Base Obligation Date', 'Awarding Agency', 'recipient_location_state_code',
                                      'recipient_location_city_name', 'generated_internal_id', 'Description'],
                           'limit': 100, 'page': page, 'sort': 'Award Amount', 'order': 'desc'}).encode()
        d = call('https://api.usaspending.gov/api/v2/search/spending_by_award/', data=body, headers={'Content-Type': 'application/json'})
        for r in d.get('results') or []:
            seen += 1
            signed = (r.get('Base Obligation Date') or r.get('Start Date') or '')[:10]      # when the money was first committed
            if not signed or signed < start or signed > TODAY.isoformat(): continue
            begins = (r.get('Start Date') or '')[:10]
            m = N.find(r.get('Recipient Name'), r.get('recipient_location_state_code'), r.get('recipient_location_city_name'))
            if not m: continue
            kept += 1
            what = nodash(' '.join((r.get('Description') or '').split()))[:110]
            added += c.execute(EVENT_SQL, (m[0], signed, 'gov_award', .6,
                               f"Won a federal contract of {money(r.get('Award Amount'))} from the {nodash(r.get('Awarding Agency') or 'government')}",
                               json.dumps(dict(recipient=r.get('Recipient Name'), amount=r.get('Award Amount'), award=r.get('Award ID'), what=what, work_starts=begins)),
                               'USAspending.gov', f"https://www.usaspending.gov/award/{urllib.parse.quote(r.get('generated_internal_id') or '')}", m[1], m[2])).rowcount
        if not (d.get('page_metadata') or {}).get('hasNext'): break
        page += 1
    return seen, kept, added


def recalls(c, N, days):
    """FDA recalls reported in the last `days`: drugs, devices, food"""
    a, b = (TODAY - datetime.timedelta(days=days)).strftime('%Y%m%d'), TODAY.strftime('%Y%m%d')
    seen = kept = added = 0
    for kind in ('drug', 'device', 'food'):
        skip = 0
        while skip < 5000:
            try: d = call(f'https://api.fda.gov/{kind}/enforcement.json?search=report_date:[{a}+TO+{b}]&limit=100&skip={skip}')
            except urllib.error.HTTPError as e:
                if e.code == 404: break                                # openFDA answers 404 when nothing matches
                raise
            rows = d.get('results') or []
            for r in rows:
                seen += 1
                m = N.find(r.get('recalling_firm'), r.get('state'), r.get('city'))
                if not m or not r.get('report_date'): continue
                kept += 1
                cls = (r.get('classification') or '').strip()
                day = f"{r['report_date'][:4]}-{r['report_date'][4:6]}-{r['report_date'][6:8]}"
                why = nodash(' '.join((r.get('reason_for_recall') or '').split()))[:140]
                num = r.get('recall_number') or ''
                added += c.execute(EVENT_SQL, (m[0], day, 'fda_recall', {'Class I': .8, 'Class II': .5}.get(cls, .3),
                                   f"FDA {kind} recall ({cls or 'class not given'}): {why}"[:180],
                                   json.dumps(dict(firm=r.get('recalling_firm'), number=num, product=(r.get('product_description') or '')[:200])), 'openFDA enforcement reports',
                                   f"https://api.fda.gov/{kind}/enforcement.json?search=recall_number:%22{urllib.parse.quote(num)}%22", m[1], m[2])).rowcount
            skip += len(rows)
            if len(rows) < 100: break
    return seen, kept, added


def main(argv):
    days = int(argv[0]) if argv and argv[0].isdigit() else 45
    c = db(); N = match.Names(c)
    c.execute("DELETE FROM event WHERE type='gov_award' AND date>?", (TODAY.isoformat(),))   # awards once dated by a start date still ahead
    bad = 0
    for label, fn in (('SEC Form D', formd), ('Federal awards', awards), ('FDA recalls', recalls)):
        try:
            seen, kept, added = fn(c, N, days); c.commit()
            log_source(label, True, added, TODAY.isoformat(), f'{seen} records read, {kept} matched an employer, {added} new events')
            print(f'{label}: {seen} records read | {kept} matched an employer | {added} new events')
        except Exception as e:
            bad += 1; c.rollback()
            log_source(label, False, 0, None, f'{type(e).__name__}: {e}'[:300])
            print(f'{label}: FAILED ({type(e).__name__}: {str(e)[:120]}); the other sources still ran')
    return 1 if bad == 3 else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
