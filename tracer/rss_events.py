"""Tracer step 2c: news events from trade-press RSS (Industry Dive titles, TechCrunch layoffs, PR Newswire).
Feeds only carry their newest items, so this runs daily and keeps every item it has seen (table rss_item) to build history.
Company matching is strict: the employer's full normalised name must appear in the headline itself as whole words;
one-word names need 6+ letters and must not be dictionary words; names made only of ordinary words count only when the
headline writes them as a proper name ("Children's Place"). Every match is stored as 'headline, verify'.
Run: python3 rss_events.py

Press-release wires (December 18, 2026). A PR Newswire item names the company that issued it (dc:contributor) and carries
the wire's own subject codes (PER personnel, VEN and FNC funding, BCY bankruptcy, TNM mergers, CXP expansion). For those:
  - the event type comes from the subject code first, the headline words second;
  - the company is the issuer, matched on its whole normalised name (confidence 'issuer name'; 'needs check' when the name
    is one word or two employers share it), never a company merely mentioned in the headline;
  - a personnel release that names a person and a role in its headline ("Acme Names Jane Doe as Chief Financial Officer")
    adds that person to the account's contacts (table contact, kind 'news') with the release as its source. The person is
    named by the company itself, in a work role; nothing else about them is kept.
Only English items. The wire's category feeds hold 20 items each, so the Mac runs this every hour.
Each run is recorded with common.log_source('News RSS', ok, new items, newest item date, note naming any feed that failed);
ok is false (and the exit code 1) only when every feed failed.
"""
import re, sys, json, time, html, urllib.request, email.utils
import xml.etree.ElementTree as ET
from common import db, UA, norm, log_source

FEEDS = ['https://www.hrdive.com/feeds/news/', 'https://www.fooddive.com/feeds/news/', 'https://www.supplychaindive.com/feeds/news/',
         'https://www.constructiondive.com/feeds/news/', 'https://www.manufacturingdive.com/feeds/news/', 'https://www.retaildive.com/feeds/news/',
         'https://www.healthcaredive.com/feeds/news/', 'https://www.biopharmadive.com/feeds/news/', 'https://www.ciodive.com/feeds/news/',
         'https://techcrunch.com/tag/layoffs/feed/', 'https://www.prnewswire.com/rss/news-releases-list.rss'] + [
         'https://www.prnewswire.com/rss/' + x + '-list.rss' for x in (
             'general-business-latest-news/personnel-announcements', 'general-business-latest-news/acquisitions-mergers-and-takeovers',
             'general-business-latest-news/corporate-expansion', 'general-business-latest-news/real-estate-transactions',
             'financial-services-latest-news/financing-agreements', 'financial-services-latest-news/venture-capital',
             'financial-services-latest-news/bankruptcy')]
# the wire's subject codes -> our event types, strongest first (an item carries several codes)
SUBJECTS = [('BCY', 'news_bankruptcy', .8), ('PER', 'news_leadership', .5), ('TNM', 'news_acquisition', .5), ('VEN', 'news_funding', .5),
            ('FNC', 'news_funding', .4), ('CXP', 'news_expansion', .5)]
# a person and a role in a personnel headline. Precision first: both must parse, the role must end in a known role word.
NAME = r"(?:Dr\.\s+)?[A-Z][a-zA-Z'’-]+(?:\s+[A-Z]\.)?(?:\s+(?:de |van |von )?[A-Z][a-zA-Z'’-]+){1,2}?"
START = (r"Chief|Senior|Executive|Global|Group|Regional|Interim|Vice|Managing|General|Associate|Deputy|Head|President|Director|VP|SVP|EVP|"
         r"CEO|CFO|COO|CTO|CIO|CMO|CHRO|CRO|CISO|Partner|Chair(?:man|woman|person)?|Controller|Treasurer")
END = (r"Officer|President|CEO|CFO|COO|CTO|CIO|CMO|CHRO|CRO|CISO|Counsel|Director|Chair(?:man|woman|person)?|Partner|Controller|Treasurer|"
       r"Head of [A-Z][a-zA-Z&-]+(?: (?:and|&|[A-Z][a-zA-Z-]+)){0,3}|(?:VP|SVP|EVP|Vice President),? (?:of )?[A-Z][a-zA-Z&-]+(?: (?:and|&|[A-Z][a-zA-Z-]+)){0,4}")
ROLE = rf"(?=(?:{START})\b)(?:[A-Za-z&.,-]+\s+){{0,7}}?(?:{END})"
VERB = r"(?i:Names?|Named|Appoints?|Appointed|Adds|Hires?|Hired|Promotes?|Promoted|Welcomes?|Taps|Elects?|Elected|Selects?|Announces)"
PEOPLE = [re.compile(rf"\b{VERB}\s+(?:the Appointment of\s+)?(?P<name>{NAME}),?\s+(?:(?:as|to|its|their|the|a|an|new|next|first)\s+){{0,4}}(?P<role>{ROLE})\b"),
          re.compile(rf"^(?P<name>{NAME})\s+(?:Joins|Named|Appointed|Promoted)\b.{{0,60}}?\b(?:as|to)\s+(?:(?:its|their|the|a|an|new|next|first)\s+){{0,3}}(?P<role>{ROLE})\b")]
NOT_NAME = re.compile(r"\b(Inc|LLC|Corp|Group|Company|Holdings|Bank|Health|Partners|Capital|Board|Team|New|Former|Industry|Veteran|Executive|Global|Chief)\b")


def person_in(title):
    """(name, role) when a personnel headline names one person and a role, else None"""
    for rx in PEOPLE:
        m = rx.search(title or '')
        if m and not NOT_NAME.search(m.group('name')):
            role = re.sub(r'\s+', ' ', m.group('role')).strip(' ,')
            if 2 <= len(m.group('name').split()) <= 4 and len(role) <= 80: return m.group('name').strip(), role
    return None

TYPES = [('news_layoff', .7, r'\b(layoffs?|lay off|laying off|job cuts?|cuts? [\d,]+ (jobs|workers|employees|positions)|workforce reduction|warn notice)\b'),
         ('news_bankruptcy', .8, r'\b(bankruptcy|chapter 11|receivership)\b'),
         ('news_closure', .7, r'\b(clos(e|es|ing|ure) (its |the |a )?(plant|plants|facility|facilities|stores?|site|office|distribution center)|shut(s|ting)? down|wind(s|ing)? down)\b'),
         ('news_acquisition', .5, r'\b(acquires?|acquisition of|to acquire|completes? (the )?acquisition|merger|to merge|to buy)\b')]
DICT = {w.strip().upper() for w in open('/usr/share/dict/words')} if __import__('os').path.exists('/usr/share/dict/words') else set()
COMMON = set('GENERAL NATIONAL AMERICAN UNITED GLOBAL FIRST SERVICE SERVICES SYSTEMS TARGET APPLE AMAZON SUBWAY STAPLES SPIRIT FRONTIER UNION SECURITY PRIME METRO CENTRAL PACIFIC ATLANTIC SOUTHERN NORTHERN EASTERN WESTERN STANDARD HOLIDAY'.split())

c = db()
c.executescript('CREATE TABLE IF NOT EXISTS rss_item(link TEXT PRIMARY KEY, feed TEXT, title TEXT, summary TEXT, date TEXT);')
have = {r[1] for r in c.execute('pragma table_info(rss_item)')}
for col in ('contributor', 'subjects', 'lang'):
    if col not in have: c.execute(f'ALTER TABLE rss_item ADD COLUMN {col} TEXT')
def tags(it, name): return [(ch.text or '').strip() for ch in it if ch.tag.rsplit('}', 1)[-1] == name and (ch.text or '').strip()]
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
        who, subj, lang = ' '.join(tags(it, 'contributor'))[:200], ' '.join(sorted({x for x in tags(it, 'subject') if re.fullmatch(r'[A-Z]{3}', x)})), ' '.join(tags(it, 'language'))[:8]
        cur = c.execute('INSERT OR IGNORE INTO rss_item(link, feed, title, summary, date, contributor, subjects, lang) VALUES (?,?,?,?,?,?,?,?)',
                        (link, f, title, summ, d, who, subj, lang)); new += cur.rowcount; items += 1
        if not cur.rowcount and who: c.execute('UPDATE rss_item SET contributor=?, subjects=?, lang=? WHERE link=? AND contributor IS NULL', (who, subj, lang, link))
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
c.execute("DELETE FROM event WHERE type LIKE 'news%' AND confidence IN ('headline, verify', 'issuer name', 'needs check')")   # rematch all stored items with the current rules
c.execute("DELETE FROM contact WHERE kind='news'")
shared = {}                                               # normalised name -> how many employers carry it
for (n,) in c.execute('select norm from company where norm is not null and norm<>""'): shared[n] = shared.get(n, 0) + 1
by_norm = {n: e for e, n, p in c.execute('select ein, norm, people from company where norm is not null and norm<>"" order by people')}
name_of = dict(c.execute('select ein, name from company'))
def strict(x):
    """a name without its legal form only: 'Hyundai Motor Company' and 'Hyundai Motor America' stay different"""
    return ' '.join(re.sub(r'\b(INC|INCORPORATED|LLC|L L C|LLP|LP|LTD|LIMITED|CORP|CORPORATION|CO|COMPANY|THE)\b', ' ', re.sub(r'[^A-Z0-9 ]', ' ', (x or '').upper())).split())
added = issuer = people = 0
SRC = lambda feed: re.sub(r'https?://(www\.)?([^/]+)/.*', r'\2', feed)
for link, feed, title, summ, d, who, subj, lang in c.execute('select link, feed, title, summary, date, contributor, subjects, lang from rss_item').fetchall():
    if lang and not lang.lower().startswith('en'): continue
    codes = set((subj or '').split())
    etype = next(((t, s) for code, t, s in SUBJECTS if code in codes), None) or \
        next(((t, s) for t, s, p in TYPES if re.search(p, title + ' ' + summ, re.I)), None)
    if not etype: continue
    if who:                                              # a wire item: the issuer is the company, or nothing is
        n = norm(who)
        ein = by_norm.get(n)
        if not ein: continue
        # a bankruptcy code is a topic, not a confession: Hilco announces other firms' bankruptcy sales. Keep it only when
        # the release says the issuer itself filed
        if etype[0] == 'news_bankruptcy' and not re.search(r'\b(files?|filed|filing|commenc\w+|enters?|voluntary)\b.{0,60}\b(chapter 11|chapter 7|bankruptcy|petition)', title + ' ' + summ, re.I): continue
        full = name_of[ein]
        flag = ('check: one-word issuer name' if len(n.split()) == 1 else 'check: more than one employer has this name' if shared.get(n, 0) > 1 else
                f"check: the issuer is '{who}', the employer on file is '{full}'" if strict(who) != strict(full) else '')
        weak = bool(flag)
        cur = c.execute('INSERT OR IGNORE INTO event(ein,date,type,strength,title,detail,source,url,confidence,flags) VALUES (?,?,?,?,?,?,?,?,?,?)',
                        (ein, d, etype[0], etype[1], title[:180], json.dumps(dict(feed=feed, issuer=who, subjects=sorted(codes))),
                         'PR Newswire', link, 'needs check' if weak else 'issuer name', flag))
        added += cur.rowcount; issuer += cur.rowcount
        # a person joins the contacts only on a clean match, when the headline is about the issuer itself
        hit = person_in(title) if etype[0] == 'news_leadership' and not weak and n.split()[0] in norm(title).split() else None
        if hit:
            c.execute('INSERT OR REPLACE INTO contact(ein, name, role, phone, source, url, date, kind) VALUES (?,?,?,?,?,?,?,?)',
                      (ein, hit[0], hit[1], None, f'Named in a company release, {d}' if d else 'Named in a company release', link, d, 'news'))
            people += 1
        continue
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
print('news events added', added, '| by issuer name', issuer, '| people named with a role', people)
for r in c.execute("select c.name, e.date, e.type, substr(e.title,1,90) from event e join company c using(ein) where e.type like 'news%' order by e.date desc limit 15"):
    print(' ', r)
if not ok:
    print('FAILED: every feed failed'); sys.exit(1)
