"""Texas: WARN notices that the Texas Workforce Commission (TWC) publishes on the Texas Open Data Portal (Socrata dataset
8w53-c4f6, "Worker Adjustment and Retraining Notification (WARN) Notices", attribution Texas Workforce Commission,
refreshed daily, every notice since January 2019).

Why the portal: TWC's own WARN page (https://www.twc.texas.gov/data-reports/warn-notice, Excel lists by year) answered
403 "configured to block access from your country" to requests from outside the US on December 11, 2026. The portal has
the same fields as a JSON feed and answers the generic user agent.

fetch(): one request for every row as JSON (about 2,400 rows, 700 KB), written to tx_warn.json only after it parses.
parse(): one row per notice, as published:
  company         job_site_name: the employer, often with its site ("Penske Logistics LLC (Laredo)")
  notice_date     notice_date ("date layoff notice was received from employer"); wfdd_received_date (the day TWC entered
                  it) only when notice_date is blank
  effective_date  layoff_date ("date on which layoffs will occur")
  count           total_layoff_number ("total number of employees to be laid off")
  kind            always 'Layoff': TWC publishes no closure or permanence field, and a closure is never guessed from a name
  address         TWC gives no street address, so the site is described by the city where the layoffs occur ("Egypt, TX"),
                  or the county when the city is blank
  city, county    city_name, county_name as published (county without the word "County")
  url             PAGE: TWC publishes no page per notice
"""
import datetime, hashlib, json, urllib.error, urllib.parse
from pathlib import Path

from warn_states import Blocked, download, row

STATE = 'TX'
SOURCE = 'Texas Workforce Commission WARN notices (Texas Open Data Portal)'
PAGE = 'https://data.texas.gov/d/8w53-c4f6'
API = 'https://data.texas.gov/resource/8w53-c4f6.json'
FILE = 'tx_warn.json'
LIMIT = 50000               # rows per request; the whole dataset was 2,422 rows in December 2026
MAX_PAGES = 5


def _get(url, path):
    try:
        return download(url, path, headers={'Accept': 'application/json'})
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429): raise Blocked(f'HTTP {e.code} at {url}') from e
        raise


def _rows(body):
    """the list of records in one API answer; raises when the portal sent an error or something else"""
    data = json.loads(body)
    if isinstance(data, dict): raise RuntimeError(f"TX: the portal answered an error: {str(data.get('message') or data)[:200]}")
    if not isinstance(data, list) or (data and not isinstance(data[0], dict)): raise ValueError('TX: the portal did not return a list of rows')
    return data


def fetch(dest):
    dest = Path(dest)
    tmp, records, urls = dest / 'download.tmp', [], []
    for page in range(MAX_PAGES):
        q = {'$limit': LIMIT, '$offset': page * LIMIT, '$order': 'notice_date DESC, :id'}
        url = f'{API}?{urllib.parse.urlencode(q)}'
        body = _get(url, tmp)
        got = _rows(body)
        records += got; urls.append(url)
        if len(got) < LIMIT: break
    else:
        raise RuntimeError(f'TX: more than {MAX_PAGES * LIMIT} rows; raise MAX_PAGES')
    if not any(r.get('job_site_name') for r in records): raise ValueError(f'TX: no notices in {API}; did the columns change?')
    if len(urls) > 1: tmp.write_text(json.dumps(records))     # several pages: store them as one list
    notices = parse_file(tmp)                                   # raises on a changed layout, before the old file is replaced
    tmp.replace(dest / FILE)
    dates = sorted(r['notice_date'] for r in notices if r['notice_date'])
    (dest / 'source.json').write_text(json.dumps(dict(
        url=urls[0], page=PAGE, notices=len(notices), newest=dates[-1] if dates else None,
        sha256=hashlib.sha256((dest / FILE).read_bytes()).hexdigest(),
        fetched=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')), indent=1))
    return notices


def _clean(v):
    return ' '.join(str(v or '').split())


def parse_file(path):
    out = []
    for r in _rows(Path(path).read_bytes()):
        company = _clean(r.get('job_site_name'))
        if not company: continue
        city, county = _clean(r.get('city_name')), _clean(r.get('county_name'))
        site = f'{city}, TX' if city else (f'{county} County, TX' if county else '')
        out.append(row(state=STATE, company=company,
                       notice_date=r.get('notice_date') or r.get('wfdd_received_date'),
                       effective_date=r.get('layoff_date'), count=r.get('total_layoff_number'), kind='Layoff',
                       address=site, city=city, county=county, url=PAGE))
    return out


def parse(dest):
    f = Path(dest) / FILE
    return parse_file(f) if f.exists() else []
