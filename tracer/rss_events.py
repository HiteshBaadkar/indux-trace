"""Tracer step 2c: news events from trade-press RSS (Industry Dive titles, TechCrunch layoffs, PR Newswire).
Feeds only carry their newest items, so this runs daily and keeps every item it has seen (table rss_item) to build history.
Company matching is strict: the employer's full normalised name must appear in the headline itself as whole words;
one-word names need 6+ letters and must not be dictionary words; names made only of ordinary words count only when the
headline writes them as a proper name ("Children's Place"). Every match is stored as 'headline, verify'.
Run: python3 rss_events.py
Each run is recorded with common.log_source('News RSS', ok, new items, newest item date, note naming any feed that failed);
ok is false (and the exit code 1) only when every feed failed.
"""
import re, sys, json, time, html, urllib.request, email.utils
import xml.etree.ElementTree as ET
from common import db, UA, norm, log_source

FEEDS = ['https://www.hrdive.com/feeds/news/', 'https://www.fooddive.com/feeds/news/', 'https://www.supplychaindive.com/feeds/news/',
         'https://www.constructiondive.com/feeds/news/', 'https://www.manufacturingdive.com/feeds/news/', 'https://www.retaildive.com/feeds/news/',
         'https://www.healthcaredive.com/feeds/news/', 'https://www.biopharmadive.com/feeds/news/', 'https://www.ciodive.com/feeds/news/',
         'https://techcrunch.com/tag/layoffs/feed/', 'https://www.prnewswire.com/rss/news-releases-list.rss']
TYPES = [('news_layoff', .7, r'\b(layoffs?|lay off|laying off|job cuts?|cuts? [\d,]+ (jobs|workers|employees|positions)|workforce reduction|warn notice)\b'),
         ('news_bankruptcy', .8, r'\b(bankruptcy|chapter 11|receivership)\b'),
         ('news_closure', .7, r'\b(clos(e|es|ing|ure) (its |the |a )?(plant|plants|facility|facilities|stores?|site|office|distribution center)|shut(s|ting)? down|wind(s|ing)? down)\b'),
         ('news_acquisition', .5, r'\b(acquires?|acquisition of|to acquire|completes? (the )?acquisition|merger|to merge|to buy)\b')]
DICT = {w.strip().upper() for w in open('/usr/share/dict/words')} if __import__('os').path.exists('/usr/share/dict/words') else set()
COMMON = set('GENERAL NATIONAL AMERICAN UNITED GLOBAL FIRST SERVICE SERVICES SYSTEMS TARGET APPLE AMAZON SUBWAY STAPLES SPIRIT FRONTIER UNION SECURITY PRIME METRO CENTRAL PACIFIC ATLANTIC SOUTHERN NORTHERN EASTERN WESTERN STANDARD HOLIDAY'.split())

c = db()
c.executescript('CREATE TABLE IF NOT EXISTS rss_item(link TEXT PRIMARY KEY, feed TEXT, title TEXT, summary TEXT, date TEXT);')
new = 0; failed = []; newest = None
for f in FEEDS:
    try:
        req = urllib.request.Request(f, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=30) as r: root = ET.fromstring(r.read())
    except Exception as e:
        print('  feed error', f, e); failed.append(f"{re.sub(r'https?://(www[.])?', '', f).rstrip('/')} ({type(e).__name__}: {str(e)[:60]})")
        time.sleep(1); continue
    items = 0
    for it in root.iter('item'):
        link = (it.findtext('link') or '').strip(); title = html.unescape(it.findtext('title') or '').strip()
        if not link: continue
        summ = re.sub('<[^>]+>', ' ', html.unescape(it.findtext('description') or ''))[:600]
        try: d = email.utils.parsedate_to_datetime(it.findtext('pubDate')).date().isoformat()
        except Exception: d = None
        if d and (newest is None or d > newest): newest = d
        cur = c.execute('INSERT OR IGNORE INTO rss_item VALUES (?,?,?,?,?)', (link, f, title, summ, d)); new += cur.rowcount; items += 1
    if not items: failed.append(f"{re.sub(r'https?://(www[.])?', '', f).rstrip('/')} (no items: has the feed moved?)")
    time.sleep(1)
c.commit()
print('rss items new', new, '| stored', c.execute('select count(*) from rss_item').fetchone()[0], '| newest', newest,
      '| feeds failed', f'{len(failed)} of {len(FEEDS)}')
ok = len(failed) < len(FEEDS)
log_source('News RSS', ok, new, newest, (f'{len(FEEDS) - len(failed)} of {len(FEEDS)} feeds ok'
                                        + ('; failed: ' + '; '.join(failed) if failed else '')))

# index company names once: full normalised name -> employers (largest first)
names = {}; names_plain = set()
for ein, n, people in c.execute('select ein, norm, people from company where norm is not null and norm<>""'):
    w = n.split()
    if len(w) == 1 and (len(w[0]) < 6 or w[0] in COMMON or w[0] in DICT): continue      # one-word names must not be ordinary words
    if len(w) == 1 or not all(x in DICT or x in COMMON for x in w): names_plain.add(n)  # safe to match on words alone
    if n not in names or people > names[n][1]: names[n] = (ein, people)
c.execute("DELETE FROM event WHERE type LIKE 'news%' AND confidence='headline, verify'")   # rematch all stored items with the current rules
added = 0
for link, feed, title, summ, d in c.execute('select * from rss_item').fetchall():
    etype = next(((t, s) for t, s, p in TYPES if re.search(p, title + ' ' + summ, re.I)), None)
    if not etype: continue
    text = ' ' + norm(title) + ' '                      # the company must be named in the headline itself
    # longest names first, so "Dole Packaged Foods" wins over "Dole"
    plain_title = re.sub(r"[’']", "'", title)
    def proper(n):   # ordinary-word names count only when written as a proper name, e.g. "Children's Place"
        if n in names_plain: return True
        words = [x for x in n.split() if len(x) > 1]
        return len(words) >= 2 and re.search(r"\b" + r"[\s'’-]+(?:s\s+)?".join(x.capitalize() for x in words) + r"\b", plain_title) is not None
    for n in sorted((n for n in names if ' ' + n + ' ' in text and proper(n)), key=len, reverse=True)[:2]:
        ein = names[n][0]
        cur = c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?)',
                        (ein, d, etype[0], etype[1], title[:180], json.dumps(dict(feed=feed, matched=n)), re.sub(r'https?://(www\.)?([^/]+)/.*', r'\2', feed), link, 'headline, verify', ''))
        added += cur.rowcount
c.commit()
print('news events added', added)
for r in c.execute("select c.name, e.date, e.type, substr(e.title,1,90) from event e join company c using(ein) where e.type like 'news%' order by e.date desc limit 15"):
    print(' ', r)
if not ok:
    print('FAILED: every feed failed'); sys.exit(1)
