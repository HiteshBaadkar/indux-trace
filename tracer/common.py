"""Tracer shared helpers: paths, name normalisation, the graph database schema."""
import os, re, sqlite3, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIPE = ROOT.parent
# Form 5500 yearly extracts (built by data/build_history.py). Order: $TRACER_HIST, then data/hist in this repo,
# then the original location on Hitesh's Mac.
HIST = Path(os.environ['TRACER_HIST']) if os.environ.get('TRACER_HIST') else next(
    (h for h in (PIPE / 'data/hist', PIPE.parent / 'US HealthCenter lead/leads/hist') if h.exists()), PIPE / 'data/hist')
DB = ROOT / 'tracer.db'
CACHE = ROOT / 'cache'; CACHE.mkdir(exist_ok=True)
TODAY = datetime.date.today()
UA = 'Tracer research (Indux Studio)'

STOP = r'\b(INC|LLC|L L C|CO|CORP|CORPORATION|COMPANY|LTD|LP|LLP|THE|OF|AND|DBA|HOLDINGS|GROUP|USA|US|AMERICA|NA|N A|PLLC|PC|P C|INCORPORATED|DE|NEW)\b'

def norm(s):
    s = re.sub(r'[^A-Z0-9 ]', ' ', (s or '').upper().split(' DBA ')[0])
    return ' '.join(re.sub(STOP, ' ', s).split())

SCHEMA = '''
CREATE TABLE IF NOT EXISTS company(ein TEXT PRIMARY KEY, name TEXT, norm TEXT, city TEXT, state TEXT, zip TEXT, naics TEXT,
  people INTEGER, people_prev INTEGER, cik TEXT, ticker TEXT);
CREATE INDEX IF NOT EXISTS company_norm ON company(norm);
CREATE TABLE IF NOT EXISTS plan(key TEXT PRIMARY KEY, ein TEXT, year INTEGER, participants INTEGER, active INTEGER, plan_year_begin TEXT,
  fund TEXT, medical TEXT, stoploss TEXT, final INTEGER, union_flag INTEGER);
CREATE TABLE IF NOT EXISTS firm(plan_key TEXT, name TEXT, comp INTEGER, city TEXT, state TEXT);
CREATE TABLE IF NOT EXISTS site(ein TEXT, address TEXT, county TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY AUTOINCREMENT, ein TEXT, date TEXT, effective TEXT, type TEXT, strength REAL,
  title TEXT, detail TEXT, source TEXT, url TEXT, confidence TEXT, flags TEXT, UNIQUE(ein, type, date, title));
CREATE INDEX IF NOT EXISTS event_ein ON event(ein);
CREATE TABLE IF NOT EXISTS edge(src TEXT, dst TEXT, type TEXT, detail TEXT, UNIQUE(src, dst, type));
CREATE TABLE IF NOT EXISTS label(kind TEXT, key TEXT, verdict TEXT, reason TEXT, source TEXT, UNIQUE(kind, key));
'''

def db():
    c = sqlite3.connect(DB); c.executescript(SCHEMA); return c
