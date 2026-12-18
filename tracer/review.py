"""The two-reviewer rule, in code. Internal tool for the Indux team: nothing here is client-facing.

Every account a client sees rests on items a reviewer can check against a source:
  E:<12 hex>                one event (the fact and its match to this company): common.event_review_key
  P:<plan key>:<year>:<fp>  the Form 5500 plan facts shown (participants, plan year start, funding label, firms);
                            the fingerprint changes when any of them does, so old verdicts stop counting (common.plan_review_key)
  V:<EIN>:<8 hex>           one contact from the visa labor filings (name, title, phone, email; client_run.contact_key). It
                            never holds an account back: the contact is simply not shown until it is cleared (18 Dec 2026)
A reviewer marks each item ok, wrong or unsure; the verdicts go into tracer/private/ledger.csv (TRACER_LEDGER overrides it),
latest per key and reviewer wins. client_run.py delivers an account only when each of its items has the client's
'require_reviews' ok verdicts from different reviewers and no 'wrong'. A 'wrong' event is removed from the account.

Run:
  python3 review.py packet <slug> [--all]       out/<slug>/review/packet_<date>.md and verdicts_template.csv, for the accounts
                                                 still in review (blind: no earlier verdicts are shown). --all: every item of
                                                 every pending account, not only the items still short of reviews.
  python3 review.py record <file.csv> --reviewer NAME
                                                 append a filled verdicts file to the ledger (verdicts ok, wrong, unsure;
                                                 rows with an empty verdict are skipped). Checks the whole file first.
  python3 review.py status <slug>                cleared and pending counts, and what each pending account still needs.
  python3 review.py lca-rows <out.csv> <EIN>...   the Labor Department's own LCA rows for these tax IDs, unchanged, from the
                                                 quarterly files in ~/Downloads (TRACER_LCA_DIR): the reviewers' source for V: items
How to review: verify/REVIEW_GUIDE.md.

Dates in the packet. NJ and PA publish only the month a notice was posted or received: their events show "Notice: notice
posted November 2026" and never a day (the event's stored date is its layoff day, kept only for ordering). A WARN date the
engine changed or doubts gets a "Check the date" line: a row whose effective date is far from the other rows of the same
notice (client_run.settle) and any notice giving fewer than 60 days between notice and effective date (Haynes Furniture,
VA: the table said 12/13/2026, the letter February 15 to 28, 2027). Open the notice document itself for those.
"""
import sys, csv, json, re, datetime, io
from pathlib import Path

from common import OUT, TODAY, LEDGER, LEDGER_COLUMNS, VERDICTS, SIGNAL_TYPES, load_client, ConfigError, read_ledger, db, csv_cell

TEMPLATE_COLUMNS = ['key', 'ein', 'company', 'item', 'verdict', 'note']
KEY_RE = re.compile(r'^(E:[0-9a-f]{12}|P:[0-9]{9}-[0-9A-Za-z]{1,4}:[0-9]{4}:[0-9a-f]{6}|V:[0-9]{9}:[0-9a-f]{8})$')

OK_MEANS = {
    'warn': ('ok = the state WARN record at the link says this: same employer (filer name and site fit THIS company, not a '
             'namesake), same notice and effective dates (NJ and PA publish only the month a notice was posted or received: '
             'check that month), same headcount, same kind (closure or layoff, permanent, not temporary).'),
    'sec': ('ok = the 8-K at the link was filed by THIS company (EIN or CIK on the filing), on this date, and reports this item '
            '(2.05 restructuring, 1.03 bankruptcy, 2.01 completed acquisition or disposition).'),
    'news': ('ok = the article at the link is real, dated as shown, the headline says this, and it is about THIS company '
             '(not a namesake, not a roundup that only mentions it).'),
    # plan_growth / plan_shrink: two filings of the same plan compared (build_graph.py); they carry no web link of their own
    'plan_change': ('ok = this plan\'s Form 5500 filings for the earlier plan year and for the latest, same EIN and plan number '
                    '(or the earlier EIN-PN the plan was refiled from), show these participant counts (TOT_PARTCP_BOY_CNT, '
                    'participants at the start of the plan year) and the latest plan year start shown. If the jump comes from a '
                    'merger, a sister plan folded in, a refiling or a change in how participants are counted, say so in the note '
                    '(still ok when the counts are right; wrong when the counts are not on the filings).'),
    'plan': ('ok = the Form 5500 filing for this EIN and plan number shows these participants, this plan year start and these '
             'firms paid, the funding label follows the strict rule in verify/REVIEW_GUIDE.md, and this plan is the right '
             "medical plan for the company (not an FSA, dental-only or ended plan, not a sister company's plan, company not sold)."),
}


def family(t): return (t or '').split('_')[0]


PLAN_CHANGE = ('plan_growth', 'plan_shrink')
FORM5500_SOURCE = ('EFAST2 filing search https://www.efast.dol.gov/5500Search/ (search EIN {ein}), or the DOL Form 5500 datasets '
                   'https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets '
                   '(F_5500, F_SCH_A, F_SCH_A_PART1 and F_SCH_C_PART1_ITEM2 for each year)')


def keys_of(a):
    return [e['key'] for e in a['events'] if not (e['type'] == 'plan_renewal' and a.get('plan_key'))] + ([a['plan_key']] if a.get('plan_key') else [])


def _md(s):
    """one line of untrusted text for the markdown packet: no raw HTML, links or code spans when a viewer renders it
    (a feed title like '<!--' could otherwise hide the items after it)"""
    s = re.sub(r'\s+', ' ', str('' if s is None else s)).strip().replace('`', "'")
    return re.sub(r'([\\<>\[\]])', r'\\\1', s)


def _url(u):
    """a source link as plain text, only http(s); anything else is flagged for the reviewer"""
    u = str(u or '').strip()
    if not u: return 'NO LINK (mark unsure and say so)'
    if not re.match(r'(?i)https?://', u) or re.search(r'\s', u): return f'NOT A WEB LINK: {_md(u)} (mark unsure and say so)'
    return f'<{u}>' if '>' not in u else _md(u)


_cell = csv_cell   # company names and headlines in the template come from public filings: no cell runs as a formula


def plan_row(c, key):
    """the plan facts behind a 'P:' key, straight from the graph DB"""
    m = re.match(r'^P:(.+):(\d{4})(?::[0-9a-f]{6})?$', key or '')
    if not m: return None
    r = c.execute('select key, ein, year, participants, active, plan_year_begin, fund, medical, stoploss from plan where key=?',
                  (m.group(1),)).fetchone()
    if not r: return None
    return dict(zip(('key', 'ein', 'year', 'participants', 'active', 'plan_year_begin', 'fund', 'medical', 'stoploss'), r))


SHORT_NOTICE = 60   # days: the WARN Act's notice period. A notice giving fewer is checked against its own document


def month_only(e):
    """a WARN event whose state publishes only the month of the notice (NJ, PA): its 'date' is the layoff day, kept for
    ordering, and is never shown as a notice date"""
    return family(e['type']) == 'warn' and (e.get('date_is') == 'effective' or (e.get('detail') or {}).get('date_is') == 'effective')


def when(e):
    """the notice date as the packet shows it: the day, or for NJ and PA the published month ('notice posted November 2026')"""
    if month_only(e): return e.get('notice') or 'notice date not published'
    return e['date'] or 'none'


def short_notice(e):
    """days from the notice date to the effective date when that is under SHORT_NOTICE (negative: effective first), else None.
    Month-only notices have no notice day, so none"""
    if family(e['type']) != 'warn' or month_only(e) or not e.get('effective') or not e.get('date'): return None
    try: gap = (datetime.date.fromisoformat(e['effective'][:10]) - datetime.date.fromisoformat(e['date'][:10])).days
    except ValueError: return None
    return gap if gap < SHORT_NOTICE else None


def _event_lines(e, ein=None):
    fam = family(e['type'])
    L = [f"- **{e['key']}**  {SIGNAL_TYPES.get(e['type'], e['type'])}",
         f"  - Says: {_md(e['title'])}"]
    if month_only(e):
        L.append(f"  - Notice: {_md(when(e))} (the state publishes the month only, never the day)"
                 + (f"; effective {e['effective']}" if e.get('effective') else ''))
    else:
        L.append(f"  - Date: {e['date'] or 'none'}" + (f"; effective {e['effective']}" if e.get('effective') else ''))
    src = (f"{_md(e.get('source'))}, both filings: " + FORM5500_SOURCE.format(ein=ein or e.get('ein') or 'of this account')
           if e['type'] in PLAN_CHANGE and not e.get('url') else f"{_md(e.get('source'))}: {_url(e.get('url'))}")
    L += [f"  - Source: {src}",
          f"  - Match confidence: {_md(e.get('confidence')) or 'none given'}"]
    d = e.get('detail') or {}
    if fam == 'warn' and d:
        bits = [f"{k}: {_md(d[k])}" for k in ('filer', 'count', 'kind', 'address', 'city', 'county', 'state', 'notice_month',
                                               'effective_as_published') if d.get(k) not in (None, '')]
        if bits: L.append('  - WARN record: ' + '; '.join(bits))
        if d.get('effective_through'): L.append(f"  - The state gives a range of dates: {e.get('effective')} to {d['effective_through']}; the client reads 'from' the first day.")
        if d.get('effective_note'):
            L.append(f"  - Check the date: {_md(d['effective_note'])}. Open the notice itself and say which date it gives.")
    gap = short_notice(e)
    if gap is not None:
        L.append(f"  - Check the date: the effective date is {abs(gap)} days {'after' if gap >= 0 else 'before'} the notice date "
                 f"(the WARN Act asks for {SHORT_NOTICE}). Open the notice document itself, not only the state's table, and compare its dates.")
    L.append(f"  - {OK_MEANS['plan_change'] if e['type'] in PLAN_CHANGE else OK_MEANS.get(fam, OK_MEANS['news'])}")
    return L


def _plan_lines(a, p):
    L = [f"- **{a['plan_key']}**  Form 5500 plan facts shown to the client"]
    if p:
        L += [f"  - Plan {p['key']} (EIN {p['ein']}), filing year {p['year']}",
              f"  - Participants shown: {a['people'] if a['people'] is not None else 'none'} (plan row: {p['participants']}, active {p['active']})",
              f"  - Plan year starts: {p['plan_year_begin'] or 'not on file'} (shown as '{a.get('plan_begins') or ''}')"
              + ''.join(f"; the client is told: {e['title']} (check the month and day against the filing's plan year start)" for e in a['events'] if e['type'] == 'plan_renewal'),
              f"  - Funding label shown: {a.get('funding') or 'none'}",
              f"  - Medical contracts on Schedule A: {', '.join(json.loads(p['medical'] or '[]')) or 'none'}",
              f"  - Stop-loss on Schedule A (carrier, from, to, premium, persons covered, claims, also-health): {p['stoploss'] or 'none'}"]
    else:
        L.append('  - The plan row is no longer in the graph DB: mark unsure and say so.')
    L += [f"  - Firms shown (firms only, never people): {'; '.join(a.get('firms') or []) or 'none'}",
          "  - People shown (named on the filing or a company release, in a work role): "
          + ('; '.join(f"{k.get('name') or 'main number'} ({k.get('role')}; {k.get('phone') or 'no phone'}; source: {k.get('source')})"
                       for k in a.get('contacts') or [] if k.get('kind') != 'visa') or 'none')
          + ". If a name is not on the filing it cites, say so in the note. (A contact from the visa labor filings is an item of its "
          "own, further down: leave it out of this one.)",
          f"  - Source: {FORM5500_SOURCE.format(ein=a['ein'])}",
          f"  - {OK_MEANS['plan']}"]
    return L


def packet(slug, all_items=False):
    cfg = load_client(slug)
    import client_run
    run = client_run.build(slug, cfg=cfg)
    need = cfg['require_reviews']
    c = db()
    rows, md = [], []
    md += [f"# Review packet: {cfg['name']} ({slug}), {TODAY.isoformat()}", '',
           'Internal. Blind review: this packet shows no earlier verdicts, and you must not open other reviewers\' notes or the ledger.',
           f"Rule: an account reaches the client only when each item below has {max(need, 1)} or more 'ok' verdicts from different "
           "reviewers and none says 'wrong'. How to check each kind of claim: verify/REVIEW_GUIDE.md.", '',
           'Fill in verdicts_template.csv next to this file: verdict is ok, wrong or unsure; put the reason and the source you used in note '
           '(required for wrong and unsure). Then: python3 review.py record <your file.csv> --reviewer <your name>.', '',
           'Dates: an item marked "Check the date" has a date the engine changed or doubts. Open the notice document itself, not only '
           "the state's table: tables and letters can disagree (Haynes Furniture, VA: the table said 12/13/2026, the letter February "
           '15 to 28, 2027). NJ and PA publish only the month a notice was posted or received, so their items show that month and no day.', '']
    pend = run['pending']
    if not pend:
        md.append('Nothing is waiting for review: every account in this week\'s slate is cleared, or the client has require_reviews 0.')
    for i, a in enumerate(pend, 1):
        ks = keys_of(a) if all_items else list(dict.fromkeys(a['_open'] + ([a['plan_key']] if a['_blocked'] else [])))
        if not ks: continue
        where = ', '.join(x for x in (a.get('city'), a.get('state')) if x)
        md += [f"## {i}. {_md(a['name'])} (EIN {a['ein']}){', ' + _md(where) if where else ''}", '',
               f"Score {a['score']}. Shown to the client as: {_md(a['sentence'])}"]
        if a.get('unmatched'): md.append('Unmatched WARN notice: no Form 5500 employer is linked. Check the filer is a real employer and the facts hold.')
        if a.get('review'): md.append(f"Open reviewer label in the graph: {_md(a['review'])}")
        md.append('')
        evs = {e['key']: e for e in a['events']}
        for k in ks:
            if k in evs:
                e = evs[k]
                md += _event_lines(e, a['ein'])
                item = f"{e['type']} {when(e)}: {_md(e['title'])[:120]}"
            elif k == a.get('plan_key'):
                md += _plan_lines(a, plan_row(c, k))
                item = f"plan facts {k[2:]}"
            else: continue
            rows.append(dict(key=k, ein=a['ein'], company=a['name'], item=item, verdict='', note=''))
        md.append('')
    # contacts from the visa labor filings, on any account in the slate (cleared or not): one item each
    vis = [(a, k) for a in run['slate'] for k in a.get('_visa_open') or []]
    if vis:
        md += ['## Contacts from visa labor filings', '',
               "Each is the person an employer named as its point of contact on its labor condition applications (Form ETA-9035), "
               "matched by the employer's tax ID. Check each against lca_rows.csv in your folder: the Labor Department's own rows for "
               "that tax ID, copied unchanged from its quarterly disclosure file (the file name and SHA-256 are on each row). "
               "ok: a certified filing under that tax ID names this person as the employer's point of contact, with this job title, "
               "phone and email (a phone may differ only in format). wrong: any part differs, or no filing names the person. "
               "unsure: lca_rows.csv has no rows for that tax ID.", '']
        for a, k in vis:
            md += [f"- **{k['key']}**  {_md(a['name'])} (EIN {a['ein']}): {_md(k.get('name'))}, {_md(k.get('role'))}; "
                   f"phone {_md(k.get('phone') or 'none')}; email {_md(k.get('email') or 'none')}; last filing {k.get('date') or 'not given'}",
                   f"  - Source: {_md(k.get('source'))}"]
            rows.append(dict(key=k['key'], ein=a['ein'], company=a['name'], item=f"visa filing contact: {k.get('name')}", verdict='', note=''))
        md.append('')
    out = OUT / slug / 'review'; out.mkdir(parents=True, exist_ok=True)
    pf, tf = out / f'packet_{TODAY.isoformat()}.md', out / 'verdicts_template.csv'
    pf.write_text('\n'.join(md) + '\n', encoding='utf-8')
    buf = io.StringIO(); w = csv.DictWriter(buf, TEMPLATE_COLUMNS); w.writeheader(); w.writerows({k: _cell(v) for k, v in r.items()} for r in rows)
    tf.write_text(buf.getvalue(), encoding='utf-8')
    print(f'{slug}: {len(pend)} accounts in review, {len(rows)} items to check')
    print(f'  wrote {pf}\n  wrote {tf}')
    return pf, tf


def lca_rows(dest, eins, folder=None):
    """the Labor Department's own LCA rows for these employer tax IDs, unchanged, from every quarterly disclosure file in
    `folder` (TRACER_LCA_DIR or ~/Downloads), with the file name and its SHA-256 on each row: the reviewers' source for
    contacts from the visa labor filings (the engine's own summary, cache/lca.json, is never their proof)"""
    import hashlib, os, xlsx_stream
    folder = Path(folder or os.environ.get('TRACER_LCA_DIR', Path.home() / 'Downloads'))
    files = sorted(folder.glob('LCA_Disclosure_Data_FY*_Q*.xlsx'))
    if not files: sys.exit(f'lca-rows: no LCA_Disclosure_Data_FY*_Q*.xlsx in {folder}; put the quarterly file back there first')
    want = {re.sub(r'\D', '', e) for e in eins}
    cols = ['CASE_NUMBER', 'CASE_STATUS', 'DECISION_DATE', 'EMPLOYER_NAME', 'EMPLOYER_FEIN', 'EMPLOYER_POC_LAST_NAME', 'EMPLOYER_POC_FIRST_NAME',
            'EMPLOYER_POC_JOB_TITLE', 'EMPLOYER_POC_PHONE', 'EMPLOYER_POC_EMAIL', 'SOC_TITLE', 'TOTAL_WORKER_POSITIONS', 'NEW_EMPLOYMENT']
    n = 0
    with open(dest, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['file', 'file_sha256'] + cols)
        for x in files:
            h = hashlib.sha256()
            with open(x, 'rb') as b:
                for chunk in iter(lambda: b.read(1 << 20), b''): h.update(chunk)
            for r in xlsx_stream.records(x):
                if re.sub(r'\D', '', r.get('EMPLOYER_FEIN') or '') in want:
                    w.writerow([x.name, h.hexdigest()] + [_cell(r.get(c) or '') for c in cols]); n += 1
    print(f'lca-rows: {n} rows for {len(want)} tax IDs from {len(files)} files -> {dest}')
    return n


def record(path, reviewer, ledger=None):
    """append one reviewer's verdicts to the ledger; the whole file is checked first and nothing is written on any error"""
    ledger = Path(ledger) if ledger else LEDGER
    reviewer = (reviewer or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}', reviewer):
        sys.exit('--reviewer NAME is required: letters, digits, space, dot, - or _ (up to 40). Use the same name every time.')
    with open(path, newline='', encoding='utf-8-sig') as f:
        r = csv.DictReader(f)
        miss = [k for k in ('key', 'verdict') if k not in (r.fieldnames or [])]
        if miss: sys.exit(f'{path}: missing columns {miss}; use the verdicts_template.csv from review.py packet')
        if 'reviewer' in (r.fieldnames or []): sys.exit(f'{path}: has a reviewer column; the reviewer comes only from --reviewer')
        src = list(r)
    errs, rows, seen = [], [], set()
    at = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    for n, x in enumerate(src, 2):
        k, v, note = (x.get('key') or '').strip(), (x.get('verdict') or '').strip().lower(), (x.get('note') or '').strip()
        if not v: continue
        if not KEY_RE.match(k): errs.append(f'line {n}: bad key {k!r}'); continue
        if v not in VERDICTS: errs.append(f'line {n}: verdict {v!r} is not one of {", ".join(VERDICTS)}'); continue
        if v in ('wrong', 'unsure') and not note: errs.append(f'line {n}: a {v} verdict needs a note (the reason and the source)')
        if k in seen: errs.append(f'line {n}: key {k} appears twice'); continue
        seen.add(k)
        rows.append(dict(key=k, ein=(x.get('ein') or '').strip(), company=(x.get('company') or '').strip(), item=(x.get('item') or '').strip(),
                         reviewer=reviewer, verdict=v, note=re.sub(r'\s+', ' ', note), at=at))
    if errs: sys.exit(f'{path}: nothing recorded.\n  ' + '\n  '.join(errs))
    if not rows: sys.exit(f'{path}: no verdicts filled in; nothing recorded')
    read_ledger(ledger)                                   # an existing ledger with the wrong columns stops here
    ledger.parent.mkdir(parents=True, exist_ok=True)
    new = not ledger.exists() or ledger.stat().st_size == 0
    if not new:
        with open(ledger, 'rb') as f:
            f.seek(-1, 2); needs_nl = f.read(1) not in (b'\n', b'\r')
    with open(ledger, 'a', newline='', encoding='utf-8') as f:
        if not new and needs_nl: f.write('\n')
        w = csv.DictWriter(f, LEDGER_COLUMNS)
        if new: w.writeheader()
        w.writerows({k: _cell(v) for k, v in r.items()} for r in rows)
    k = {v: sum(1 for x in rows if x['verdict'] == v) for v in VERDICTS}
    print(f"recorded {len(rows)} verdicts by {reviewer} in {ledger}: " + ', '.join(f'{v} {n}' for v, n in k.items()))
    return len(rows)


def status(slug):
    cfg = load_client(slug)
    import client_run
    run = client_run.build(slug, cfg=cfg)
    k = run['counts']
    print(f"{slug} | {TODAY} | require_reviews {cfg['require_reviews']} | slate {len(run['slate'])} | cleared {len(run['delivered'])}"
          f" | pending {k['pending_review']} | events removed as wrong {len(run['removed'])} | suppressed {k['suppressed']}")
    for a in run['pending']:
        print(f"  pending  {a['score']:>3}  {a['name'][:40]:<40}  {len(a['_open'])} of {len(keys_of(a))} items open  {a['review_note'] or ''}")
    for a in run['delivered']:
        print(f"  cleared  {a['score']:>3}  {a['name'][:40]}")
    for e in run['removed']:
        on = client_run.notice_text(client_run.detail_of(e)) if client_run.month_only(e) else e.date
        print(f"  removed as wrong: {e.ein} {e.type} {on} {e.title[:60]}")
    return run


def main(argv):
    if len(argv) < 2 or argv[0] not in ('packet', 'record', 'status', 'lca-rows'): sys.exit(__doc__)
    try:
        if argv[0] == 'lca-rows':
            if len(argv) < 3: sys.exit('usage: review.py lca-rows <out.csv> <EIN>...')
            lca_rows(argv[1], argv[2:]); return
        if argv[0] == 'packet': packet(argv[1], all_items='--all' in argv[2:])
        elif argv[0] == 'status': status(argv[1])
        else:
            if '--reviewer' not in argv or argv.index('--reviewer') + 1 >= len(argv): sys.exit('usage: review.py record <file.csv> --reviewer NAME')
            record(argv[1], argv[argv.index('--reviewer') + 1])
    except ConfigError as e:
        sys.exit(f'config error: {e}')


if __name__ == '__main__':
    main(sys.argv[1:])
