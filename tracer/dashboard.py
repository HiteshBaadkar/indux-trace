"""Step 4: the client dashboard, rendered from out/<slug>/accounts.json. One self-contained HTML file (data inlined).
Run: python3 dashboard.py <slug>             -> out/<slug>/dashboard/index.html (and favicon.svg)
     python3 dashboard.py <slug> --preview   -> out/<slug>/preview/dashboard/, from the team preview (client_run.py --preview).
A client dashboard is never built from preview data: an out/<slug>/accounts.json marked preview (written before previews
moved to out/<slug>/preview/) stops the build. Run client_run.py <slug> first.

Open the file directly and statuses live in that browser (localStorage). Serve it with serve.py and statuses are shared
by the client's team (GET and POST api/status, stored in the client state DB).

The page (redesigned December 14, 2026): a top bar (logo, client, "Updated", and an account menu when signed in), four
views (Accounts, Monday digest, Settings, Help).
  - Help (December 17): messages with the Indux team (api/messages; a message shows at once, "Sending", and stays marked
    "Not sent" with Try again if the server refuses it; a dot on the tab for an unread reply, checked every minute),
    common questions (FAQ below), the plan (config 'plan', 'plan_started') and who on the team has a login (api/team).
    Every account has Report a problem, which opens the message box about that account. Opened as a file, the Help tab
    shows the support email instead of the message box.
  - Accounts: the week in numbers, a toolbar (search, a Signals filter with counts, New this week, sort, CSV), the ranked
    list, and the account's detail: a sticky pane on wide screens, a full-screen sheet with a Back button on phones.
    Up and Down move the selection; Escape closes the sheet and any open menu.
  - Monday digest: the digest drawn in the page itself (no frame). Its sections and lines come from the markers
    client_run.digest() writes into digest.html (digest_model() below), so the page says exactly what the email says;
    an older digest without markers falls back to each account's sentence.
  - Settings: Account (only for a signed-in login: api/me answers 200), what we watch, reference customers, scoring and
    team statuses. The Account section changes the password through api/password and signs out through POST /logout.
The page knows it is served by a signed-in login only when GET api/me answers 200 with JSON; opened as a file, through a
legacy key link or as the console's team preview, the account menu and the Account section stay hidden. A signed-in person
whose session ended (a 401 from api/status or api/password) is taken to /login?next=<this page> and back.

Every value from accounts.json comes from public feeds (headlines, filer names) and is treated as hostile:
  - the data is inlined as JSON with < > & U+2028 U+2029 escaped, so it can't close its <script>;
  - every value the page inserts goes through esc(), and only http: and https: URLs become links;
  - the digest is read with html.parser into plain text and drawn by the page through esc(), never inserted as markup;
  - the CSV export guards against formula injection.
No external resources: system fonts, inline SVG icons, one inline script allowed by its SHA-256 hash (no inline handlers).
Works with the older accounts.json too (before December 11, 2026), where the newer fields are missing.
Timeline dates: an NJ or PA notice (date_is 'effective') shows its published month ('notice posted November 2026'), never
its stored layoff day; an effective date the engine replaced or dropped also shows what the state lists.
"""
import sys, json, re, html, base64, hashlib, datetime
from html.parser import HTMLParser
from common import ROOT, OUT, PRODUCT_NAME, STATUSES, SIGNAL_TYPES, PLANS, SUPPORT_EMAIL, load_client, ConfigError

BRAND = ROOT.parent / 'brand'


def safe_json(v):
    """JSON that is safe inside an inline <script>: no '<', '>', '&' or JS line separators can end or confuse it"""
    return (json.dumps(v, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
            .replace('\u2028', '\\u2028').replace('\u2029', '\\u2029'))


def digest_body(doc):
    """the digest's own markup: between the digest markers of a full email document, or the whole (older) fragment"""
    m = re.search(r'<!-- digest:start -->(.*)<!-- digest:end -->', doc, re.S)
    return m.group(1) if m else doc


VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class _DigestReader(HTMLParser):
    """reads the markers client_run.digest() puts in digest.html: data-digest="section" (data-key, data-label, data-sub),
    "account" (data-ein) and "line" (its text is the account's digest sentence). Text only: no markup is kept."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections, self.ein, self.buf, self.depth = [], None, None, 0

    def handle_starttag(self, tag, attrs):
        if self.buf is not None:
            if tag not in VOID: self.depth += 1
            elif tag == 'br': self.buf.append(' ')
            return
        a = {k: v or '' for k, v in attrs}
        kind = a.get('data-digest')
        if kind == 'section':
            self.sections.append(dict(key=a.get('data-key', ''), label=a.get('data-label', ''), sub=a.get('data-sub', ''), items=[]))
        elif kind == 'account':
            self.ein = a.get('data-ein', '')
        elif kind == 'line' and self.sections and self.ein is not None and tag not in VOID:
            self.buf, self.depth = [], 1

    def handle_endtag(self, tag):
        if self.buf is None or tag in VOID: return
        self.depth -= 1
        if self.depth == 0:
            self.sections[-1]['items'].append(dict(ein=self.ein, line=' '.join(''.join(self.buf).split())))
            self.buf, self.ein = None, None

    def handle_data(self, data):
        if self.buf is not None: self.buf.append(data)


def digest_model(doc):
    """what the dashboard's digest view shows: None without a digest; {'sections': None} for an older digest without the
    markers (the page then uses each account's sentence); else {'sections': [{key, label, sub, items: [{ein, line}]}]}"""
    if not (doc or '').strip(): return None
    r = _DigestReader()
    r.feed(doc); r.close()
    return {'sections': r.sections or None}


def logo_svg():
    """the light logo, inline, with an accessible name (the <title> inside is replaced by the aria-label)"""
    svg = (BRAND / 'logo.svg').read_text()
    svg = re.sub(r'<title>.*?</title>', '', svg, flags=re.S)
    label = PRODUCT_NAME if 'indux' in PRODUCT_NAME.lower() else f'{PRODUCT_NAME} by Indux Studio'
    return svg.replace('<svg ', f'<svg class="logo" role="img" aria-label="{html.escape(label)}" ', 1)


SIG_LABELS = {'warn_layoff': 'state WARN layoff notices', 'warn_closure': 'state WARN closure notices',
              'sec_restructuring': 'SEC 8-K restructuring filings (Item 2.05)', 'sec_bankruptcy': 'SEC 8-K bankruptcy filings (Item 1.03)',
              'sec_acquisition': 'SEC 8-K completed acquisitions (Item 2.01)', 'news_layoff': 'news of layoffs', 'news_closure': 'news of closures',
              'news_bankruptcy': 'news of bankruptcy', 'news_acquisition': 'news of deals', 'news_funding': 'news of funding rounds',
              'news_leadership': 'news of leadership changes', 'news_expansion': 'news of expansion', 'plan_renewal': 'health plans with a renewal four to seven months out',
              'visa_hiring': 'employers filing for new positions on work visas',
              'funding_formd': 'private fundraising notices (SEC Form D)', 'gov_award': 'new federal contracts of $1 million or more', 'fda_recall': 'FDA recalls', 'plan_growth': 'health plans that grew 25% or more',
              'plan_shrink': 'health plans that shrank 25% or more'}
SIG_SOURCES = {'warn': 'State labor departments', 'sec': 'SEC EDGAR', 'news': 'Trade press', 'plan': 'DOL Form 5500', 'funding': 'SEC EDGAR',
               'gov': 'USAspending.gov', 'fda': 'FDA', 'visa': 'US Department of Labor'}
STATUS_HELP = {'New': 'Not worked yet.', 'Contacted': 'Someone on your team reached out.',
               'Meeting': 'A meeting is booked. Similar companies rank higher.', 'Won': 'Now a customer. Similar companies rank higher.',
               'Not a fit': 'Wrong for you.'}

ICONS = {
    '__I_SEARCH__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><circle cx="7" cy="7" r="4.6"/><path d="m10.4 10.4 3.1 3.1"/></svg>',
    '__I_CHEV__': '<svg class="i chev" viewBox="0 0 16 16" aria-hidden="true"><path d="m4.5 6.25 3.5 3.5 3.5-3.5"/></svg>',
    '__I_FILTER__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 4.25h11M4.5 8h7M6.5 11.75h3"/></svg>',
    '__I_DL__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.5v7.75m0 0 3-3m-3 3-3-3M3 13.25h10"/></svg>',
    '__I_ARROW__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h9.5m0 0L8.75 4.25M12.5 8l-3.75 3.75"/></svg>',
    '__I_EXT__': '<svg class="i ext" viewBox="0 0 16 16" aria-hidden="true"><path d="M6.5 3.5h-3v9h9v-3M9.5 2.5h4v4M13.5 2.5 7.75 8.25"/></svg>',
    '__I_COPY__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><rect x="5.5" y="5.5" width="8" height="8" rx="1.75"/><path d="M10.5 3.5v-.25A.75.75 0 0 0 9.75 2.5h-6.5a.75.75 0 0 0-.75.75v6.5c0 .41.34.75.75.75h.25"/></svg>',
    '__I_BACK__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3.25 5.25 8 10 12.75"/></svg>',
    '__I_ALERT__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.75 14 13.25H2L8 2.75Z"/><path d="M8 6.75v3M8 11.4v.1"/></svg>',
    '__I_OUT__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M6.5 13.25h-3a1 1 0 0 1-1-1v-8.5a1 1 0 0 1 1-1h3M10.25 11l3-3-3-3M13.25 8h-7"/></svg>',
    '__I_GEAR__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M2.5 4.5h6.25M12.75 4.5h.75M2.5 11.5h.75M7.25 11.5h6.25"/><circle cx="10.75" cy="4.5" r="1.75"/><circle cx="5.25" cy="11.5" r="1.75"/></svg>',
    '__I_CHECK__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="m3.5 8.5 3 3 6-7"/></svg>',
    '__I_SEND__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M2.75 8h7.5M13.25 8 2.75 2.75l2.5 5.25-2.5 5.25L13.25 8Z"/></svg>',
    '__I_HELP__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5.75"/><path d="M6.35 6.4a1.75 1.75 0 1 1 2.4 1.62c-.48.2-.75.6-.75 1.1v.38M8 11.4v.1"/></svg>',
    '__I_FLAG__': '<svg class="i" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 13.75V2.75M3.5 3.25h8l-1.75 3 1.75 3h-8"/></svg>',
}

# the Help tab's common questions: plain words, no dashes, 'we' (never a person). {checks} is filled per client.
FAQ = [
    ('Where do these accounts come from?',
     'From public records: state WARN layoff notices, SEC 8-K filings, Form 5500 health plan filings with the Department of Labor, '
     'and trade news. Every fact on an account links to its source, so you can open it yourself.'),
    ('Who checks the facts?', '{checks} An account reaches your list only when every fact behind it has passed.'),
    ('What does "Needs check" mean?',
     'A fact we could not fully confirm, for example a match by name only, or a date the state\'s own table disagrees on. '
     'The note on the account says what to look at before you call.'),
    ('How is the score worked out?',
     'Five parts add up to 100. Signal, 40: how strong the event is and how soon it lands. Scale, 20: how many people it '
     'affects. Fit, 20: how close the company is to your best customers and your size range. Confirmed, 10: whether separate '
     'sources agree. Reach, 10: whether a named person and a phone number are on file. Every account shows its own breakdown.'),
    ('Why do you show roles and firms, not names?',
     'We never collect or sell personal contact details. Each account names the roles that usually decide and the firms paid '
     'on its plan. Find the people in your own contacts tool or CRM.'),
    ('How do I get these accounts into my CRM?',
     'Use Export CSV on the Accounts tab. The file has every account shown, with the reason to call, the sources, the firms and '
     'your target roles, and it imports into HubSpot, Salesforce and most other CRMs.'),
    ('When do new accounts arrive?',
     'Every Monday. Accounts that are new to you are marked New, and accounts with a fresh signal are marked New signal. The '
     'Monday digest tab sums up the week.'),
    ('What do the statuses do?',
     'They are shared with everyone on your team. Meeting and Won teach the ranking which companies to put higher next week. '
     'Won and Not a fit take an account off your list until a newer signal brings it back.'),
    ('Something on an account is wrong. What happens?',
     'Open the account and choose Report a problem, or write to us here. We recheck the fact against its source, fix it, and '
     'tell you here what changed.'),
    ('Who can see this dashboard?',
     'Only the people on your team with a login. Your statuses and messages stay between your team and ours.'),
]

HTML = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="__CSP__">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow"><meta name="referrer" content="no-referrer"><meta name="color-scheme" content="light dark">
<meta name="pipeline-run" content="__RUN__">
<title>__PRODUCT_NAME__ · __CLIENT__</title><link rel="icon" href="favicon.svg" type="image/svg+xml">
<style>
:root{--bg:#f5f7fa;--surface:#fff;--sunk:#f0f3f7;--hover:#f3f6fa;--sel:#ebf1fa;--line:#e0e4e9;--line-2:#ced3da;--ink:#121b28;--ink-2:#4d5663;--ink-3:#686f7b;
 --accent:#cc9739;--accent-ink:#895b16;--accent-soft:#fbf0d9;--good:#19794d;--good-soft:#e1f7e9;--warn:#a05000;--warn-soft:#ffefdf;--bad:#b32e2f;--bad-soft:#ffeceb;
 --grid:rgb(18 27 40/.045);--sh:18 27 40;--hi:0 0 #0000;--scrim:rgb(18 27 40/.32);
 --shadow-1:0 1px 2px rgb(var(--sh)/.05),0 1px 3px rgb(var(--sh)/.04);
 --shadow-2:0 1px 2px rgb(var(--sh)/.04),0 4px 8px rgb(var(--sh)/.04),0 12px 24px rgb(var(--sh)/.05),0 28px 56px rgb(var(--sh)/.05);
 --shadow-3:0 2px 4px rgb(var(--sh)/.06),0 10px 20px rgb(var(--sh)/.08),0 28px 56px rgb(var(--sh)/.14);
 --font:-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI Variable Text","Segoe UI",Inter,Roboto,"Helvetica Neue",Arial,sans-serif;
 --mono:ui-monospace,"SF Mono",SFMono-Regular,Menlo,Consolas,monospace;--ease:cubic-bezier(.2,.8,.2,1);--r:14px;--tabs:52px;--gut:24px}
@supports (color:oklch(0% 0 0)){:root{--bg:oklch(97.6% .004 255);--sunk:oklch(96.3% .006 255);--hover:oklch(97.3% .006 255);--sel:oklch(95.7% .014 255);
 --line:oklch(91.6% .008 255);--line-2:oklch(86.5% .011 255);--ink:oklch(22% .03 258);--ink-2:oklch(45% .025 258);--ink-3:oklch(54% .02 258);
 --accent:oklch(71% .125 78);--accent-ink:oklch(51% .1 72);--accent-soft:oklch(95.8% .032 85);--good:oklch(51% .11 158);--good-soft:oklch(95.6% .03 158);
 --warn:oklch(52% .13 55);--warn-soft:oklch(96.2% .028 65);--bad:oklch(51% .17 25);--bad-soft:oklch(95.8% .022 20)}}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--bg:#0c1016;--surface:#151920;--sunk:#101419;--hover:#1b2027;--sel:#1d2635;--line:#262c33;--line-2:#353b44;
 --ink:#eaedf1;--ink-2:#b2b8c1;--ink-3:#8f969f;--accent:#e0ae57;--accent-ink:#e8bd6d;--accent-soft:#31240e;--good:#5eca91;--good-soft:#10291b;--warn:#eea563;--warn-soft:#332110;
 --bad:#f3817f;--bad-soft:#3a1b1a;--grid:rgb(255 255 255/.035);--sh:0 0 0;--hi:inset 0 1px 0 rgb(255 255 255/.045);--scrim:rgb(0 0 0/.5);
 --shadow-1:0 1px 2px rgb(0 0 0/.35);--shadow-2:0 1px 2px rgb(0 0 0/.3),0 8px 24px rgb(0 0 0/.28);--shadow-3:0 2px 6px rgb(0 0 0/.4),0 18px 48px rgb(0 0 0/.5)}
 @supports (color:oklch(0% 0 0)){:root:not([data-theme=light]){--bg:oklch(17.2% .013 258);--surface:oklch(21.2% .015 258);--sunk:oklch(18.8% .013 258);--hover:oklch(24% .016 258);
 --sel:oklch(26.8% .03 258);--line:oklch(29% .016 258);--line-2:oklch(35% .018 258);--ink:oklch(94.5% .006 258);--ink-2:oklch(78% .014 258);--ink-3:oklch(67% .016 258);
 --accent:oklch(78% .12 80);--accent-ink:oklch(82% .11 82);--accent-soft:oklch(27% .04 80);--good:oklch(76% .13 158);--good-soft:oklch(25.5% .04 158);
 --warn:oklch(78% .12 62);--warn-soft:oklch(26.5% .04 62);--bad:oklch(73% .14 22);--bad-soft:oklch(26.5% .05 22)}}
 :root:not([data-theme=light]) .logo text{fill:#eaedf1}:root:not([data-theme=light]) .logo text+text{fill:#8f969f}}
*{box-sizing:border-box}[hidden]{display:none!important}html{-webkit-text-size-adjust:100%;text-size-adjust:100%;scroll-padding-top:calc(var(--tabs) + 12px)}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 var(--font);font-kerning:normal;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}
button,input,select{font:inherit;color:inherit}button{background:none;border:0;padding:0;cursor:pointer;-webkit-tap-highlight-color:transparent}
h1,h2,h3{text-wrap:balance}p{text-wrap:pretty}
.i{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;flex:none}
.vh{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%);white-space:nowrap}
.wrap{max-width:1392px;margin:0 auto;padding:0 max(var(--gut),env(safe-area-inset-left)) 0 max(var(--gut),env(safe-area-inset-right))}
:focus-visible{outline:2px solid var(--accent-ink);outline-offset:2px;border-radius:6px}
/* top bar and tabs */
.bar{background:var(--surface);border-bottom:1px solid var(--line)}
.bar-in{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:64px}
.brand{display:flex;align-items:center;gap:14px;min-width:0}.logo{width:128px;height:auto;flex:none;margin:0 -4px 0 -10px}
.vr{width:1px;height:28px;background:var(--line);flex:none}
.cl{display:flex;flex-direction:column;min-width:0;line-height:1.25}.cl b{font-size:15px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cl span{font-size:12.5px;color:var(--ink-3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.cl span:empty{display:none}
.bar-r{display:flex;align-items:center;gap:14px;flex:none}.upd{font-size:13px;color:var(--ink-3);font-variant-numeric:tabular-nums;white-space:nowrap}
.acct{position:relative}
.acct-b{display:flex;align-items:center;gap:9px;min-height:44px;padding:0 10px 0 6px;border-radius:12px;border:1px solid transparent;transition:background-color .15s,border-color .15s}
.acct-b:hover,.acct-b[aria-expanded=true]{background:var(--sunk);border-color:var(--line)}
.av{display:grid;place-items:center;width:30px;height:30px;border-radius:50%;background:var(--ink);color:var(--surface);font-size:12px;font-weight:650;letter-spacing:.02em}
.acct-n{font-size:14px;font-weight:500;max-width:180px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.chev{color:var(--ink-3);width:14px;height:14px}
.tabs{position:sticky;top:0;z-index:30;background:rgb(255 255 255/.86);border-bottom:1px solid var(--line);-webkit-backdrop-filter:saturate(1.6) blur(14px);backdrop-filter:saturate(1.6) blur(14px)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .tabs{background:rgb(21 25 32/.84)}}
.tabs-in{display:flex;gap:4px;height:var(--tabs);align-items:stretch}
.tabs button{position:relative;display:flex;align-items:center;gap:8px;padding:0 12px;font-size:14.5px;font-weight:560;color:var(--ink-3);white-space:nowrap;transition:color .15s}
.tabs button:hover{color:var(--ink)}.tabs button[aria-current=page]{color:var(--ink)}
.tabs button[aria-current=page]::after{content:"";position:absolute;left:10px;right:10px;bottom:-1px;height:2px;border-radius:2px;background:var(--ink)}
.tabs button:focus-visible{outline-offset:-4px}
.tab-n{font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;color:var(--ink-2);background:var(--sunk);border:1px solid var(--line);border-radius:999px;padding:0 7px;line-height:18px}
.banner{display:flex;gap:10px;align-items:center;margin-top:16px;padding:11px 14px;border-radius:12px;background:var(--warn-soft);color:var(--warn);font-size:14px;font-weight:500}
.banner[hidden]{display:none}
/* menus and popovers */
.menu,.pop{position:absolute;z-index:40;background:var(--surface);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow-3),var(--hi);padding:6px;opacity:0;transform:translateY(-4px) scale(.97);transition:opacity .16s var(--ease),transform .2s var(--ease)}
.menu.in,.pop.in{opacity:1;transform:none}
.menu{right:0;top:calc(100% + 6px);width:248px;transform-origin:top right}
.menu-h{padding:10px 12px 12px;border-bottom:1px solid var(--line);margin-bottom:6px;display:flex;flex-direction:column;min-width:0}
.menu-h b{font-size:14px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.menu-h span{font-size:13px;color:var(--ink-3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.menu [role=menuitem]{display:flex;align-items:center;gap:10px;width:100%;min-height:44px;padding:0 12px;border-radius:9px;font-size:14px;text-align:left;color:var(--ink-2)}
.menu [role=menuitem]:hover,.menu [role=menuitem]:focus-visible{background:var(--sunk);color:var(--ink);outline:none}
/* buttons and fields */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:0 16px;border-radius:11px;font-size:14px;font-weight:600;white-space:nowrap;
 background:var(--ink);color:var(--surface);border:1px solid var(--ink);box-shadow:var(--shadow-1);transition:background-color .15s,border-color .15s,color .15s,transform .12s var(--ease)}
.btn:hover{background:color-mix(in oklab,var(--ink) 88%,var(--surface))}.btn:active{transform:scale(.98)}
.btn.ghost{background:var(--surface);color:var(--ink);border-color:var(--line-2)}.btn.ghost:hover{background:var(--hover);border-color:color-mix(in oklab,var(--line-2) 70%,var(--ink-3))}
.btn.quiet{background:transparent;border-color:transparent;box-shadow:none;color:var(--ink-2)}.btn.quiet:hover{background:var(--sunk);color:var(--ink)}
.btn[disabled]{opacity:.55;cursor:default;transform:none}
.linkbtn{display:inline-flex;align-items:center;gap:6px;min-height:44px;padding:0 4px;color:var(--accent-ink);font-weight:600;font-size:14px}.linkbtn:hover{text-decoration:underline;text-underline-offset:3px}
input[type=search],input[type=text],input[type=password],input[type=email],select{min-height:44px;border:1px solid var(--line-2);border-radius:11px;background:var(--surface);padding:0 12px;font-size:15px;box-shadow:var(--shadow-1);transition:border-color .15s,box-shadow .15s}
input:focus-visible,select:focus-visible{outline:none;border-color:var(--accent-ink);box-shadow:0 0 0 3px color-mix(in oklab,var(--accent) 30%,transparent)}
input::placeholder{color:var(--ink-3)}
/* week header */
.view[hidden]{display:none}
.week{position:relative;isolation:isolate;padding:36px 0 4px}
.week::before{content:"";position:absolute;z-index:-1;inset:0 calc(-1 * var(--gut)) -40px;background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);
 background-size:24px 24px;-webkit-mask-image:radial-gradient(ellipse 60% 100% at 18% 0%,#000 15%,transparent 72%);mask-image:radial-gradient(ellipse 60% 100% at 18% 0%,#000 15%,transparent 72%);pointer-events:none}
.eyebrow{margin:0;font-size:13.5px;font-weight:500;color:var(--ink-3);font-variant-numeric:tabular-nums}
.week h1,.page-h h1,.dg-h h1{margin:6px 0 0;font-size:clamp(28px,1.6vw + 18px,40px);line-height:1.08;letter-spacing:-.025em;font-weight:680}
.stats{display:grid;grid-template-columns:repeat(var(--n,4),minmax(0,1fr));margin:24px 0 0;background:var(--surface);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow-2),var(--hi);overflow:hidden}
.stat{padding:16px 20px 18px;border-left:1px solid var(--line);min-width:0}.stat:first-child{border-left:0}
.stat dt{font-size:13px;font-weight:500;color:var(--ink-2)}.stat dd{margin:6px 0 0}
.stat .v{display:block;font-size:28px;line-height:1.1;font-weight:650;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.stat small{display:block;margin-top:6px;font-size:12.5px;color:var(--ink-3);line-height:1.35}
/* toolbar */
.tools{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:24px 0 14px}
.search{position:relative;flex:1 1 300px;min-width:0}.search .i{position:absolute;left:13px;top:50%;transform:translateY(-50%);color:var(--ink-3);pointer-events:none}
.search input{width:100%;padding-left:38px}.search input::-webkit-search-cancel-button{-webkit-appearance:none;appearance:none}
.tool-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.pw-wrap{position:relative}
.cnt{display:inline-grid;place-items:center;min-width:20px;height:20px;padding:0 6px;border-radius:999px;background:var(--ink);color:var(--surface);font-size:11.5px;font-weight:650;font-variant-numeric:tabular-nums}
.cnt[hidden]{display:none}
.pop{left:0;top:calc(100% + 6px);width:300px;max-width:calc(100vw - 32px);transform-origin:top left}
.opt{display:flex;align-items:center;gap:12px;min-height:44px;padding:0 10px;border-radius:9px;cursor:pointer;font-size:14px}
.opt:hover{background:var(--sunk)}.opt input{width:18px;height:18px;margin:0;accent-color:var(--ink);flex:none}
.opt .n{margin-left:auto;color:var(--ink-3);font-size:13px;font-variant-numeric:tabular-nums}
.pop-f{display:flex;justify-content:space-between;gap:8px;border-top:1px solid var(--line);margin-top:6px;padding-top:6px}
.tog .sw{position:relative;width:30px;height:18px;border-radius:999px;background:var(--line-2);transition:background-color .18s var(--ease);flex:none}
.tog .sw::after{content:"";position:absolute;top:2px;left:2px;width:14px;height:14px;border-radius:50%;background:#fff;box-shadow:0 1px 2px rgb(0 0 0/.25);transition:transform .2s var(--ease)}
.tog[aria-pressed=true] .sw{background:var(--ink)}.tog[aria-pressed=true] .sw::after{transform:translateX(12px)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .tog[aria-pressed=true] .sw{background:var(--accent)}:root:not([data-theme=light]) .tog[aria-pressed=true] .sw::after{background:#151920}}
.tog .sm{display:none}.tog[hidden]{display:none}
.sel{position:relative;display:flex;align-items:center}.sel-l{position:absolute;left:13px;font-size:14px;color:var(--ink-3);pointer-events:none}
.sel select{appearance:none;-webkit-appearance:none;padding:0 34px 0 50px;font-size:14px;font-weight:600;cursor:pointer}
.sel .chev{position:absolute;right:12px;pointer-events:none}
/* list and detail */
.split{display:grid;grid-template-columns:minmax(0,1fr) clamp(380px,44%,620px);gap:20px;align-items:start}
.split.none{grid-template-columns:minmax(0,1fr)}.split.none .det{display:none}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow-2),var(--hi)}
.list{overflow:hidden}
.lh{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:48px;padding:2px 12px 2px 18px;border-bottom:1px solid var(--line);font-size:13px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.row{position:relative;display:grid;grid-template-columns:46px minmax(0,1fr);gap:14px;padding:15px 18px 16px;border-top:1px solid var(--line);cursor:pointer;scroll-margin:calc(var(--tabs) + 16px) 0 16px;transition:background-color .12s}
.row:first-child{border-top:0}.row:hover{background:var(--hover)}.row.on{background:var(--sel)}
.row.on::before{content:"";position:absolute;left:0;top:12px;bottom:12px;width:3px;border-radius:0 3px 3px 0;background:var(--accent)}
.row:focus-visible{outline:2px solid var(--accent-ink);outline-offset:-2px;border-radius:0}
.ring{--p:0;--sz:46px;--w:3px;position:relative;display:grid;place-items:center;width:var(--sz);height:var(--sz);flex:none}
.ring::before{content:"";position:absolute;inset:0;border-radius:50%;background:conic-gradient(var(--accent) calc(var(--p) * 1%),var(--line) 0);
 -webkit-mask:radial-gradient(farthest-side,transparent calc(100% - var(--w) - .5px),#000 calc(100% - var(--w)));mask:radial-gradient(farthest-side,transparent calc(100% - var(--w) - .5px),#000 calc(100% - var(--w)))}
.ring b{position:relative;font-size:15px;font-weight:650;letter-spacing:-.01em;font-variant-numeric:tabular-nums}
.ring.lg{--sz:68px;--w:4px}.ring.lg b{font-size:22px}.ring.lg small{position:absolute;bottom:13px;font-size:9.5px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--ink-3)}
.ring.lg b{margin-top:-6px}
.rm{min-width:0}
.r1{display:flex;align-items:center;gap:8px;min-width:0}
.nm{font-size:15.5px;font-weight:620;letter-spacing:-.005em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.badge{flex:none;font-size:11.5px;font-weight:650;line-height:20px;padding:0 7px;border-radius:6px;background:var(--accent-soft);color:var(--accent-ink);white-space:nowrap}
.badge.upd{background:var(--sunk);color:var(--ink-2);box-shadow:inset 0 0 0 1px var(--line)}
.r2{display:flex;flex-wrap:wrap;align-items:center;gap:2px 8px;margin-top:2px;font-size:13px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.r2 i{width:3px;height:3px;border-radius:50%;background:currentColor;opacity:.55}
.nc{display:inline-flex;align-items:center;gap:5px;color:var(--warn);font-weight:600}.nc::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.r3{margin:7px 0 0;font-size:14px;color:var(--ink-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.r4{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:10px}.r4:empty{display:none}
.reach .tags{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 14px}.reach-l{margin:0 0 8px;font-size:13.5px;color:var(--ink-2)}.reach-n{margin:0;font-size:12.5px;color:var(--ink-3)}
.tag{font-size:12px;line-height:22px;padding:0 8px;border-radius:6px;background:var(--sunk);color:var(--ink-2);box-shadow:inset 0 0 0 1px var(--line);white-space:nowrap}
.st{display:inline-flex;align-items:center;gap:6px;margin-left:auto;font-size:12.5px;font-weight:600;line-height:22px;padding:0 9px 0 8px;border-radius:999px;background:var(--surface);box-shadow:inset 0 0 0 1px var(--line-2);white-space:nowrap}
.st::before,.seg button::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--dot,var(--line-2));flex:none}
.s-new{--dot:var(--line-2)}.s-contacted{--dot:var(--ink-2)}.s-meeting{--dot:var(--accent)}.s-won{--dot:var(--good)}.s-not-a-fit{--dot:var(--bad)}
.empty{padding:56px 24px;text-align:center}.empty h2{margin:0;font-size:18px;font-weight:650}.empty p{margin:8px auto 16px;max-width:44ch;color:var(--ink-3);font-size:14.5px}
.det{position:sticky;top:calc(var(--tabs) + 16px);max-height:calc(100vh - var(--tabs) - 32px);max-height:calc(100dvh - var(--tabs) - 32px);overflow:auto;scrollbar-width:thin;scrollbar-color:var(--line-2) transparent}
.det:focus{outline:none}
.det-in{padding:24px 24px 28px}
.sh-bar{display:none}
.dh{display:flex;gap:16px;align-items:flex-start}
.dh-t{min-width:0;flex:1}
.dh h2{margin:2px 0 4px;font-size:22px;line-height:1.2;letter-spacing:-.018em;font-weight:680;overflow-wrap:anywhere}
.dh-m{display:flex;flex-wrap:wrap;align-items:center;gap:2px 8px;font-size:13.5px;color:var(--ink-3)}.dh-m i{width:3px;height:3px;border-radius:50%;background:currentColor;opacity:.55}
.ein{font-family:var(--mono);font-size:12.5px;color:var(--ink-2);letter-spacing:0}
.dh-b{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.dh-b:empty{display:none}
.seg{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:2px;padding:3px;margin-top:20px;background:var(--sunk);border:1px solid var(--line);border-radius:13px}
.seg button{display:flex;align-items:center;justify-content:center;gap:6px;min-width:0;min-height:44px;padding:0 4px;border-radius:10px;font-size:13.5px;font-weight:500;color:var(--ink-2);white-space:nowrap;transition:background-color .15s,color .15s,box-shadow .15s}
.seg button::before{opacity:0;transition:opacity .15s}
.seg button:hover{color:var(--ink);background:color-mix(in oklab,var(--surface) 55%,transparent)}
.seg button[aria-pressed=true]{background:var(--surface);color:var(--ink);font-weight:620;box-shadow:var(--shadow-1),0 0 0 1px var(--line),var(--hi)}
.seg button[aria-pressed=true]::before{opacity:1}
.seg-note{margin:8px 2px 0;font-size:12.5px;color:var(--ink-3);min-height:19px;font-variant-numeric:tabular-nums}
.why{margin-top:20px;padding:16px 18px 17px;border-radius:13px;background:var(--sunk);border:1px solid var(--line)}
.lbl{display:block;font-size:12.5px;font-weight:600;color:var(--ink-3);letter-spacing:.005em;margin:0 0 5px}
.why p{margin:0;font-size:16.5px;line-height:1.5;font-weight:500;letter-spacing:-.005em}
.alert{display:flex;gap:10px;align-items:flex-start;margin-top:14px;padding:12px 14px;border-radius:12px;background:var(--warn-soft);color:var(--warn);font-size:14px;line-height:1.45}
.alert .i{margin-top:2px}p.quiet{margin:12px 2px 0;font-size:13.5px;color:var(--ink-3)}
.facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1px;margin:20px 0 0;background:var(--line);border:1px solid var(--line);border-radius:13px;overflow:hidden}
.facts>div{background:var(--surface);padding:12px 14px 13px;min-width:0}.facts .w{grid-column:1/-1}
.facts dt{font-size:12.5px;color:var(--ink-3)}.facts dd{margin:3px 0 0;font-size:15px;font-weight:600;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.facts dd small{font-weight:500;color:var(--ink-3);font-size:13px}.facts dd small.sub{display:block;margin-top:1px;font-size:12.5px;letter-spacing:0}
.facts .money dd{font-size:19px;letter-spacing:-.01em}.facts .w dd{font-weight:500;line-height:1.45}
.dsec{margin-top:26px}.dsec>h3{margin:0 0 12px;font-size:14px;font-weight:650;letter-spacing:-.005em}
.tl{list-style:none;margin:0;padding:0}
.tl li{position:relative;padding:0 0 18px 24px}.tl li:last-child{padding-bottom:2px}
.tl li::before{content:"";position:absolute;left:3px;top:6px;width:11px;height:11px;border-radius:50%;background:var(--surface);box-shadow:inset 0 0 0 2.5px var(--accent)}
.tl li::after{content:"";position:absolute;left:8px;top:22px;bottom:2px;width:1px;background:var(--line-2)}.tl li:last-child::after{display:none}
.tl .d{font-size:12.5px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.tl .t{margin-top:2px;font-size:14.5px;line-height:1.45;overflow-wrap:anywhere}
.tl .t a{color:var(--ink);text-decoration:underline;text-decoration-color:var(--line-2);text-decoration-thickness:1px;text-underline-offset:3px;padding:14px 0}
.tl .t a:hover{text-decoration-color:var(--accent-ink);color:var(--accent-ink)}
.tl .t .ext{display:inline;vertical-align:-2px;margin-left:4px;width:13px;height:13px;color:var(--ink-3)}
.tl .s{margin-top:2px;font-size:12.5px;color:var(--ink-3)}
.fit{margin:0;padding-left:18px;color:var(--ink-2);font-size:14px}.fit li{margin:3px 0}
.play{border:1px solid var(--line);border-radius:13px;overflow:hidden;background:var(--surface)}
.play-h{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:4px 4px 4px 16px;background:var(--sunk);border-bottom:1px solid var(--line)}
.play-h h3{margin:0;font-size:14px;font-weight:650}
.play-b{margin:0;padding:16px 18px 18px;white-space:pre-wrap;font-size:14.5px;line-height:1.62;max-width:68ch}
.d-foot{margin:18px 2px 0;font-size:12.5px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.placeholder{padding:48px 28px;text-align:center;color:var(--ink-3)}
footer.asof{margin:18px 0 40px;font-size:12.5px;color:var(--ink-3);font-variant-numeric:tabular-nums;max-width:110ch}
/* digest */
.dg{max-width:800px;margin:0 auto;padding:36px 0 48px}
.dg-h p.lede{margin:10px 0 0;color:var(--ink-2);font-size:16px;max-width:62ch}
.dg-s{margin-top:34px}.dg-s>h2{display:flex;align-items:center;gap:10px;margin:0 0 4px;font-size:18px;font-weight:650;letter-spacing:-.01em}
.dg-s>h2 .tab-n{font-size:12.5px}.dg-s>p{margin:0 0 14px;color:var(--ink-3);font-size:14px}
.dg-list{display:grid;gap:12px;margin-top:14px}
.dg-card{display:grid;grid-template-columns:46px minmax(0,1fr);gap:0 16px;padding:18px 20px 12px;background:var(--surface);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow-1),var(--hi)}
.dg-card h3{margin:2px 0 0;font-size:16.5px;font-weight:650;letter-spacing:-.01em;overflow-wrap:anywhere}
.dg-where{margin:1px 0 0;font-size:13px;color:var(--ink-3)}
.dg-line{grid-column:2;margin:10px 0 0;font-size:16px;line-height:1.55;max-width:66ch}
.dg-meta{grid-column:2;display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:10px;font-size:13px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.dg-meta b{color:var(--ink-2);font-weight:600}
.dg-go{grid-column:2;justify-self:start;margin:4px 0 0 -4px}
.dg-foot{margin-top:28px;padding-top:20px;border-top:1px solid var(--line);color:var(--ink-2);font-size:15px}.dg-foot p{margin:0 0 6px}.dg-foot p+p{color:var(--ink-3);font-size:14px}
/* settings */
.set{max-width:1080px;margin:0 auto;padding:36px 0 56px}
.page-h p{margin:10px 0 0;color:var(--ink-2);font-size:16px}
.sg{display:grid;grid-template-columns:280px minmax(0,1fr);gap:20px 40px;padding:32px 0;border-top:1px solid var(--line)}
.page-h{margin-bottom:28px}
.sg-h h2{margin:0 0 6px;font-size:16.5px;font-weight:650;letter-spacing:-.01em}.sg-h p{margin:0;color:var(--ink-3);font-size:14px;max-width:34ch}
.sg-b{padding:22px 24px}
.who{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:0 0 22px;padding-bottom:20px;border-bottom:1px solid var(--line)}
.who dt{font-size:12.5px;color:var(--ink-3)}.who dd{margin:3px 0 0;font-size:15px;font-weight:600;overflow-wrap:anywhere}
.pwf h3{margin:0 0 14px;font-size:15px;font-weight:650}
.fld{display:grid;gap:6px;margin-bottom:14px;max-width:420px}.fld label{font-size:13.5px;font-weight:600;color:var(--ink-2)}.fld input{width:100%}
.pwf .hint{margin:-6px 0 18px;font-size:13px;color:var(--ink-3)}.pwf .msg{max-width:420px}
.msg{margin:0 0 14px;font-size:14px;min-height:0}.msg:empty{display:none}.msg.err{color:var(--bad)}.msg.ok{color:var(--good)}
.msg{display:flex;gap:8px;align-items:flex-start;padding:10px 12px;border-radius:10px}.msg.err{background:var(--bad-soft)}.msg.ok{background:var(--good-soft)}
.sg-foot{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-top:22px;padding-top:20px;border-top:1px solid var(--line)}
.sg-foot b{font-size:15px}.sg-foot p{margin:2px 0 0;color:var(--ink-3);font-size:13.5px}
.watch{list-style:none;margin:0;padding:0}.watch li{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:12px 0;border-top:1px solid var(--line);font-size:14.5px}
.watch li:first-child{border-top:0;padding-top:0}.watch .src{font-size:12.5px;color:var(--ink-3);white-space:nowrap}
.asof2{margin-top:18px;padding-top:16px;border-top:1px solid var(--line);font-size:13px;color:var(--ink-3)}.asof2:empty{display:none}
.asof2 dl{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px 16px;margin:8px 0 0}.asof2 dt{font-size:12.5px}.asof2 dd{margin:1px 0 0;color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.sg-b>p{margin:8px 0 0;color:var(--ink-2);font-size:14.5px;max-width:64ch}.sg-b>p:first-child{margin-top:0}
.sg-b>.big-n{margin:0;color:var(--ink);font-size:34px;font-weight:650;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1.1}.big-n small{margin-left:8px;font-size:14px;font-weight:500;letter-spacing:0;color:var(--ink-3)}
.bar3{display:flex;height:40px;border-radius:10px;overflow:hidden;gap:2px;margin-bottom:18px}
.bar3 span{display:flex;align-items:center;padding:0 12px;font-size:13px;font-weight:650;font-variant-numeric:tabular-nums;color:var(--ink)}
.k4{background:color-mix(in oklab,var(--ink) 22%,var(--surface))}.k5{background:color-mix(in oklab,var(--ink) 10%,var(--surface))}.bar3 span{min-width:0;padding:0 8px}.k1{background:var(--accent)}.k2{background:color-mix(in oklab,var(--accent) 55%,var(--surface))}.k3{background:color-mix(in oklab,var(--accent) 24%,var(--surface))}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .bar3 .k1{color:#151920}}
.legend{list-style:none;margin:0;padding:0;display:grid;gap:12px}.legend li{display:grid;grid-template-columns:12px minmax(0,1fr);gap:4px 12px;font-size:14px}
.legend i{width:12px;height:12px;border-radius:3px;margin-top:4px}.legend b{font-weight:600}.legend span{grid-column:2;color:var(--ink-3);font-size:13.5px}
.sg-b>p.note{margin-top:18px;padding-top:16px;border-top:1px solid var(--line);max-width:none}
.stl{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:2px}.stl li{display:grid;grid-template-columns:112px minmax(0,1fr);gap:12px;align-items:baseline;padding:8px 0;font-size:14px;color:var(--ink-2)}
.stl .st{margin:0;justify-self:start}
.byf{margin-top:20px;padding-top:18px;border-top:1px solid var(--line)}.byf p{margin:2px 0 10px;font-size:13px;color:var(--ink-3)}.byf .fld{margin:0}.byf label span{font-size:14.5px;font-weight:600;color:var(--ink)}
#toast{position:fixed;left:50%;bottom:max(20px,calc(env(safe-area-inset-bottom) + 12px));z-index:80;transform:translate(-50%,8px);max-width:min(460px,calc(100vw - 32px));padding:12px 16px;border-radius:12px;
 background:var(--ink);color:var(--surface);font-size:14px;font-weight:500;box-shadow:var(--shadow-3);opacity:0;pointer-events:none;transition:opacity .2s var(--ease),transform .25s var(--ease)}
#toast.on{opacity:1;transform:translate(-50%,0)}#toast.err{background:var(--bad);color:#fff}
@media (max-width:1100px){.upd{display:none}.sg{grid-template-columns:220px minmax(0,1fr);gap:20px 28px}}
@media (max-width:860px){
 :root{--gut:16px}
 .split{grid-template-columns:minmax(0,1fr)}
 #rows:not(.picked) .row.on{background:none}#rows:not(.picked) .row.on::before{display:none}
 .det{position:fixed;inset:0;z-index:60;max-height:none;border:0;border-radius:0;box-shadow:none;background:var(--bg);transform:translateX(100%);visibility:hidden;overscroll-behavior:contain;
  transition:transform .32s var(--ease),visibility 0s linear .32s}
 .det.open{transform:none;visibility:visible;transition:transform .32s var(--ease)}
 .det-in{padding:16px max(16px,env(safe-area-inset-right)) calc(28px + env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left))}
 .sh-bar{display:flex;align-items:center;gap:8px;position:sticky;top:0;z-index:2;min-height:56px;padding:env(safe-area-inset-top) 8px 0;background:var(--bg);background:color-mix(in oklab,var(--bg) 88%,transparent);
  -webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
 .sh-bar .back{display:inline-flex;align-items:center;gap:4px;min-height:44px;padding:0 10px 0 6px;border-radius:10px;font-weight:600;font-size:15px;color:var(--accent-ink)}
 .sh-t{flex:1;min-width:0;font-size:14px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center;padding-right:72px;opacity:.85}
 .sg{grid-template-columns:minmax(0,1fr);gap:14px;padding:26px 0}.sg-h p{max-width:none}
}
@media (max-width:640px){
 .vr,.cl span,.acct-n,.acct-b .chev{display:none}.logo{width:112px}.bar-in{min-height:58px}.acct-b{padding:0 7px}
 .week{padding-top:24px}.stats{--n:2!important}.stat{padding:14px 16px 15px}.stat .v{font-size:24px}
 .stat:nth-child(odd){border-left:0}.stat:nth-child(n+3){border-top:1px solid var(--line)}
 .tools{margin-top:18px}.search{flex-basis:100%}.tool-row{width:100%;flex-wrap:nowrap}.tool-row>*{flex:0 0 auto}.tool-row .btn{padding:0 12px}
 #sig-b>.i:first-child{display:none}.tool-row>.sel{flex:1 1 auto;min-width:0}.sel select{width:100%;min-width:0}
 .tog .lg,#csv .lg{display:none}.tog .sm{display:inline}#csv{width:44px;padding:0;margin-left:auto}.sel select{padding-left:12px}.sel-l{display:none}
 .row{grid-template-columns:42px minmax(0,1fr);gap:12px;padding:14px 14px 15px}.ring{--sz:42px}.ring b{font-size:14px}
 .r3{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
 .lh{padding-left:14px}
 .dg{padding-top:24px}.dg-card{grid-template-columns:minmax(0,1fr);padding:16px 16px 10px}.dg-card .ring{display:none}.dg-line,.dg-meta,.dg-go{grid-column:1}
 .dg-top{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}.dg-sc{display:inline-flex!important}
 .set{padding-top:24px}.sg-b{padding:18px}.who{grid-template-columns:minmax(0,1fr)}.sg-foot{flex-wrap:wrap}
 .stl li{grid-template-columns:minmax(0,1fr)}
 .seg button{font-size:12.5px;gap:0}.seg button::before{display:none}
 .facts>div{padding:11px 12px 12px}
}
.dg-sc{display:none;flex:none;font-size:13px;font-weight:650;font-variant-numeric:tabular-nums;padding:2px 8px;border-radius:8px;background:var(--sunk);box-shadow:inset 0 0 0 1px var(--line)}
/* ---- help: messages, questions, plan and team (December 17, 2026) ---- */
.tabs .sm{display:none}.tabs-in{overflow-x:auto;scrollbar-width:none}.tabs-in::-webkit-scrollbar{display:none}
.dot{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
.chat{padding:0;overflow:hidden}
.thread{display:flex;flex-direction:column;gap:12px;max-height:min(60vh,520px);overflow-y:auto;overscroll-behavior:contain;padding:22px 24px;background:var(--sunk);border-bottom:1px solid var(--line)}
.thread .empty-t{margin:auto;max-width:44ch;text-align:center;color:var(--ink-3);font-size:14px;padding:18px 0}
.mb{max-width:min(78%,560px);padding:11px 14px 12px;border-radius:14px;background:var(--surface);border:1px solid var(--line);box-shadow:var(--shadow-1);transform-origin:bottom left}
.mb.me{align-self:flex-end;background:var(--ink);color:var(--surface);border-color:transparent;transform-origin:bottom right;border-bottom-right-radius:5px}
.mb.them{align-self:flex-start;border-bottom-left-radius:5px}
.mb-h{display:flex;gap:10px;align-items:baseline;justify-content:space-between;font-size:12.5px;margin-bottom:3px}
.mb-h b{font-weight:650}.mb-h time{opacity:.7;font-variant-numeric:tabular-nums;white-space:nowrap}
.mb p{margin:0;font-size:14.5px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere}
.mb .mb-a{display:inline-flex;gap:6px;align-items:center;margin:2px 0 6px;font-size:12.5px;font-weight:600;padding:2px 8px;border-radius:7px;background:var(--accent-soft);color:var(--accent-ink)}
.mb.me .mb-a{background:rgb(255 255 255/.14);color:inherit}
.mb.sending{opacity:.72}.mb .mb-s{display:block;margin-top:6px;font-size:12px;opacity:.8}
.mb.failed{background:var(--bad-soft);color:var(--bad);border-color:color-mix(in oklab,var(--bad) 30%,transparent)}
.mb.failed .linkbtn{min-height:32px;color:inherit;padding:0}
.mb.in{animation:mb-in .28s var(--ease)}
@keyframes mb-in{from{opacity:0;transform:translateY(6px) scale(.96)}to{opacity:1;transform:none}}
.compose{padding:18px 24px 20px}
.kinds{border:0;margin:0 0 14px;padding:0}.kinds legend{padding:0;margin-bottom:8px;font-size:13.5px;font-weight:600;color:var(--ink-2)}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chips label{position:relative;display:inline-flex;align-items:center;min-height:40px;padding:0 14px;border-radius:999px;border:1px solid var(--line-2);font-size:14px;font-weight:500;cursor:pointer;background:var(--surface);transition:background-color .15s,border-color .15s,color .15s}
.chips label:hover{background:var(--hover)}.chips input{position:absolute;opacity:0;inset:0;margin:0;cursor:pointer}
.chips label:has(input:checked){background:var(--ink);border-color:var(--ink);color:var(--surface);font-weight:600}
.chips label:has(input:focus-visible){outline:2px solid var(--accent);outline-offset:2px}
.fld.wide{max-width:none}.fld textarea{width:100%;min-height:104px;resize:vertical;font:inherit;line-height:1.5;padding:11px 13px;border-radius:11px;border:1px solid var(--line-2);background:var(--surface);color:var(--ink)}
.fld select{width:100%;min-height:44px;padding:0 12px;border-radius:11px;border:1px solid var(--line-2);background:var(--surface)}
.compose-f{display:flex;align-items:center;justify-content:space-between;gap:12px}.cc{font-size:12.5px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.offline{margin:0;padding:18px 24px;color:var(--ink-2);font-size:14px}
.faq details{border-top:1px solid var(--line)}.faq details:first-child{border-top:0}
.faq summary{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:52px;padding:12px 24px;cursor:pointer;list-style:none;font-weight:600;font-size:15px}
.faq summary::-webkit-details-marker{display:none}
.faq summary::after{content:"";flex:none;width:8px;height:8px;border-right:1.6px solid var(--ink-3);border-bottom:1.6px solid var(--ink-3);transform:rotate(45deg) translate(-2px,-2px);transition:transform .2s var(--ease)}
.faq details[open] summary::after{transform:rotate(225deg) translate(-2px,-2px)}
.faq summary:hover{background:var(--hover)}.faq summary:focus-visible{outline-offset:-3px}
.faq details p{margin:0;padding:0 24px 18px;color:var(--ink-2);font-size:14.5px;max-width:68ch}
.faq details[open] p{animation:faq-in .22s var(--ease)}
@keyframes faq-in{from{opacity:0;clip-path:inset(0 0 100% 0)}to{opacity:1;clip-path:inset(0 0 0 0)}}
.sub-h{margin:20px 0 8px;font-size:14px;font-weight:650}
.team{list-style:none;margin:0;padding:0;display:grid;gap:2px}.team li{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-top:1px solid var(--line);font-size:14px}
.team li:first-child{border-top:0}.team span{color:var(--ink-3);overflow-wrap:anywhere;text-align:right}.team .muted{color:var(--ink-3)}
.mailto{margin:16px 0 0!important;font-size:13.5px!important;color:var(--ink-3)!important}.mailto a{color:var(--accent-ink);font-weight:600}
.report{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:20px;padding-top:14px;border-top:1px solid var(--line);font-size:13.5px;color:var(--ink-3)}
.int{padding:0}.int-r{padding:20px 24px;border-top:1px solid var(--line)}.int-r:first-child{border-top:0}
.int-h{display:flex;align-items:center;gap:10px;margin-bottom:4px}.int-h b{font-size:15.5px}
.int-r>p,.int-r .hint{margin:4px 0 12px;color:var(--ink-2);font-size:14.5px;max-width:64ch}.int-r .hint{font-size:13.5px;color:var(--ink-3)}
.int-r .hint a{color:var(--accent-ink);font-weight:600}
.dh-m .site{display:inline-flex;align-items:center;gap:4px;color:var(--accent-ink);font-weight:600}.dh-m .site:hover{text-decoration:underline;text-underline-offset:3px}.dh-m .site .i{width:12px;height:12px}
.pp{list-style:none;margin:0 0 14px;padding:0;display:grid;gap:8px}.pp li{padding:10px 12px;border-radius:10px;background:var(--sunk);box-shadow:inset 0 0 0 1px var(--line)}
.pp-n{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:4px 12px}.pp-n b{font-size:15px}.pp .tel{font-variant-numeric:tabular-nums;font-weight:600;color:var(--accent-ink);white-space:nowrap}
.pp-e a{font-size:13.5px;font-weight:600;color:var(--accent-ink);overflow-wrap:anywhere}.pp-r{font-size:13.5px;color:var(--ink-2);margin-top:1px}.pp-s{font-size:12.5px;color:var(--ink-3);margin-top:3px}.pp-s a{color:inherit;text-decoration:underline;text-underline-offset:2px}
.deep .tags{margin-bottom:10px}.deep .facts{margin:0 0 14px}.deep dd small{display:block;font-size:12px;font-weight:500;color:var(--ink-3);margin-top:2px;line-height:1.35}
.deep dd small.up,.deep dd small.dn{display:inline;margin-left:8px;font-weight:650}.deep .up{color:var(--good)}.deep .dn{color:var(--bad)}
.sp{margin:0 0 12px;font-size:13.5px;color:var(--ink-2);font-variant-numeric:tabular-nums}
.fin{overflow-x:auto;margin:0 0 14px;border:1px solid var(--line);border-radius:10px}.fin table{width:100%;border-collapse:collapse;font-size:13.5px;font-variant-numeric:tabular-nums}
.fin th,.fin td{padding:8px 12px;text-align:right;white-space:nowrap;border-top:1px solid var(--line)}.fin thead th{border-top:0;font-weight:600;color:var(--ink-3);font-size:12.5px}
.fin th[scope=row],.fin thead th:first-child{text-align:left;font-weight:600;color:var(--ink-2)}
.bars{display:flex;align-items:flex-end;gap:10px;margin:0 0 16px;padding:12px 14px 10px;border-radius:10px;background:var(--sunk);box-shadow:inset 0 0 0 1px var(--line)}
.bars div{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;gap:4px;min-width:0}.bars i{display:block;width:100%;max-width:34px;border-radius:4px 4px 2px 2px;background:var(--accent)}
.bars b{order:-1;font-size:11.5px;font-weight:600;font-variant-numeric:tabular-nums;color:var(--ink-2)}.bars span{font-size:11.5px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.acts{margin-bottom:10px}
.hold{list-style:none;margin:0 0 16px;padding:0;border:1px solid var(--line);border-radius:10px}.hold li{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;padding:8px 12px;border-top:1px solid var(--line);font-size:14px}
.hold li:first-child{border-top:0}.hold b{font-weight:600}.hold li>span:last-child{margin-left:auto;font-size:12.5px;color:var(--ink-3);font-variant-numeric:tabular-nums}
.pill{font-size:12px;font-weight:650;padding:2px 9px;border-radius:999px;background:var(--sunk);color:var(--ink-3);box-shadow:inset 0 0 0 1px var(--line)}
.pill.on{background:var(--good-soft);color:var(--good);box-shadow:none}
.int input[type=url],.copyrow input{width:100%;min-height:44px;padding:0 12px;border-radius:11px;border:1px solid var(--line-2);background:var(--surface);font-size:13.5px;font-family:var(--mono)}
.copyrow{display:grid;grid-template-columns:52px minmax(0,1fr) auto;gap:8px;align-items:center;margin-bottom:8px}.copyrow label{font-size:13px;font-weight:650;color:var(--ink-3)}
.row-b{display:flex;flex-wrap:wrap;gap:8px}
/* the demo link's bar (serve.py /d/<token>/): who the sample is for, and what to do next */
.cta{position:fixed;left:0;right:0;bottom:0;z-index:70;background:var(--ink);color:var(--surface);box-shadow:0 -8px 30px rgb(var(--sh)/.18);padding-bottom:env(safe-area-inset-bottom)}
.cta-in{display:flex;align-items:center;justify-content:space-between;gap:12px 24px;min-height:68px;padding-top:10px;padding-bottom:10px}
.cta p{margin:0;display:flex;flex-direction:column;min-width:0;line-height:1.35}.cta b{font-size:15px;font-weight:650}.cta p span{font-size:13px;opacity:.78}
.cta-b{display:flex;gap:8px;flex:none}.cta p span a{color:inherit;text-decoration:underline;text-underline-offset:2px}.cta .btn{text-decoration:none;background:var(--accent);color:#17120a;border-color:transparent}
.cta .btn.ghost{background:transparent;color:var(--surface);border-color:rgb(255 255 255/.35)}.cta .btn.ghost:hover{background:rgb(255 255 255/.1)}
body.has-cta main{padding-bottom:110px}body.has-cta #toast{bottom:max(96px,calc(env(safe-area-inset-bottom) + 88px))}
@media (max-width:640px){.cta-in{flex-direction:column;align-items:stretch;gap:8px}.cta p span{font-size:12px}.cta-b>*{flex:1}body.has-cta main{padding-bottom:150px}body.has-cta #toast{bottom:150px}}
/* pulse to confirm: a saved status rings once */
.pulse{animation:pulse .65s var(--ease)}
@keyframes pulse{0%{box-shadow:0 0 0 0 color-mix(in oklab,var(--accent) 55%,transparent)}100%{box-shadow:0 0 0 10px color-mix(in oklab,var(--accent) 0%,transparent)}}
/* the Copy play icon turns into a check with a blurred crossfade */
.ix{position:relative;display:inline-grid;width:16px;height:16px}.ix .i{grid-area:1/1;transition:opacity .2s var(--ease),filter .2s var(--ease),transform .2s var(--ease)}
.ix .ck{opacity:0;filter:blur(3px);transform:scale(.6)}.done .ix .cp{opacity:0;filter:blur(3px);transform:scale(.6)}.done .ix .ck{opacity:1;filter:none;transform:none}
@media (max-width:640px){.tabs .lg{display:none}.tabs .sm{display:inline}.tabs button{padding:0 10px}
 .thread{padding:16px;max-height:55vh}.mb{max-width:88%}.compose{padding:16px}.faq summary{padding:12px 16px}.faq details p{padding:0 16px 16px}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition-duration:0s!important;animation-duration:0s!important}}
</style></head><body>
<header class="bar" data-bg><div class="wrap bar-in">
 <div class="brand">__LOGO__<span class="vr" aria-hidden="true"></span><div class="cl"><b>__CLIENT__</b><span>__PRODUCT__</span></div></div>
 <div class="bar-r"><span class="upd" id="upd"></span>
  <div class="acct" id="acct" hidden>
   <button type="button" class="acct-b" id="acct-b" aria-haspopup="menu" aria-expanded="false" aria-controls="acct-m"><span class="av" id="av" aria-hidden="true"></span><span class="acct-n" id="acct-n"></span>__I_CHEV__</button>
   <div class="menu" id="acct-m" role="menu" aria-label="Account" hidden>
    <div class="menu-h"><b id="m-n"></b><span id="m-e"></span></div>
    <button type="button" role="menuitem" id="m-help">__I_HELP__Help and support</button>
    <button type="button" role="menuitem" id="m-set">__I_GEAR__Settings</button>
    <button type="button" role="menuitem" id="m-out">__I_OUT__Sign out</button>
   </div>
  </div>
 </div>
</div></header>
<nav class="tabs" aria-label="__PRODUCT_NAME__ dashboard" data-bg><div class="wrap tabs-in">
 <button type="button" data-v="acc" aria-current="page">Accounts<span class="tab-n" id="tab-n" hidden></span></button>
 <button type="button" data-v="dig"><span class="lg">Monday digest</span><span class="sm">Digest</span></button>
 <button type="button" data-v="set">Settings</button>
 <button type="button" data-v="help">Help<span class="dot" id="help-dot" hidden><span class="vh">: new reply</span></span></button>
</div></nav>
<main class="wrap" id="main">
<div class="banner" id="banner" role="note" hidden data-bg></div>
<section class="view" id="v-acc" aria-labelledby="wk-h">
 <div class="week" data-bg><p class="eyebrow" id="wk-e"></p><h1 id="wk-h"></h1><dl class="stats" id="wk-s"></dl></div>
 <div class="tools" role="search" aria-label="Find accounts" data-bg>
  <label class="search"><span class="vh">Search accounts</span>__I_SEARCH__<input id="q" type="search" placeholder="Search company, city or firm" autocomplete="off" spellcheck="false"></label>
  <div class="tool-row">
   <div class="pw-wrap"><button type="button" class="btn ghost" id="sig-b" aria-haspopup="true" aria-expanded="false" aria-controls="sig-p">__I_FILTER__Signals<span class="cnt" id="sig-c" hidden></span>__I_CHEV__</button>
    <div class="pop" id="sig-p" role="group" aria-label="Filter by signal" hidden><div id="sig-l"></div><div class="pop-f"><button type="button" class="btn quiet" id="sig-x">Clear</button><button type="button" class="btn" id="sig-d">Done</button></div></div></div>
   <button type="button" class="btn ghost tog" id="new-t" aria-pressed="false" aria-label="New this week" hidden><span class="sw" aria-hidden="true"></span><span class="lg">New this week</span><span class="sm" aria-hidden="true">New</span></button>
   <label class="sel"><span class="sel-l" aria-hidden="true">Sort</span><select id="sort" aria-label="Sort accounts"><option value="score">Score</option><option value="leaving">People leaving</option><option value="date">Newest signal</option><option value="fit">Fit</option></select>__I_CHEV__</label>
   <button type="button" class="btn ghost" id="csv" aria-label="Export CSV" title="Export the accounts shown as CSV">__I_DL__<span class="lg">Export CSV</span></button>
  </div>
 </div>
 <div class="split" id="split">
  <div class="card list" data-bg><div class="lh"><span id="lc" aria-live="polite"></span><button type="button" class="linkbtn" id="clr" hidden>Clear filters</button></div><div id="rows" role="listbox" aria-label="Accounts"></div></div>
  <aside class="card det" id="det" aria-label="Account detail" tabindex="-1"></aside>
 </div>
 <footer class="asof" id="asof" data-bg></footer>
</section>
<section class="view" id="v-dig" aria-label="Monday digest" hidden></section>
<section class="view" id="v-set" aria-labelledby="set-h" hidden><div class="set">
 <div class="page-h"><p class="eyebrow">__CLIENT__</p><h1 id="set-h">Settings</h1><p>How __PRODUCT_NAME__ works for you, and your account.</p></div>
 <section class="sg" id="s-acct" aria-labelledby="sa-h" hidden><div class="sg-h"><h2 id="sa-h">Account</h2><p>Your sign-in for this dashboard.</p></div>
  <div class="card sg-b">
   <dl class="who"><div><dt>Name</dt><dd id="me-n"></dd></div><div><dt>Email</dt><dd id="me-e"></dd></div></dl>
   <form class="pwf" id="pwf" method="post" novalidate>
    <h3>Change password</h3>
    <input type="text" id="pw-u" class="vh" autocomplete="username" tabindex="-1" aria-hidden="true" readonly>
    <div class="fld"><label for="pw-c">Current password</label><input type="password" id="pw-c" autocomplete="current-password" maxlength="200" required></div>
    <div class="fld"><label for="pw-n">New password</label><input type="password" id="pw-n" autocomplete="new-password" maxlength="200" required aria-describedby="pw-h"></div>
    <p class="hint" id="pw-h">At least 12 characters. Not your email address.</p>
    <div class="fld"><label for="pw-r">Confirm new password</label><input type="password" id="pw-r" autocomplete="new-password" maxlength="200" required></div>
    <p class="msg" id="pw-m" role="status" aria-live="polite"></p>
    <button type="submit" class="btn" id="pw-go">Update password</button>
   </form>
   <div class="sg-foot"><div><b>Sign out</b><p>Ends your session in this browser.</p></div><button type="button" class="btn ghost" id="so2">__I_OUT__Sign out</button></div>
  </div></section>
 <section class="sg" id="s-int" aria-labelledby="si-h" hidden><div class="sg-h"><h2 id="si-h">Connect your tools</h2><p>Send your accounts to Slack, a spreadsheet or another tool your team already uses.</p></div>
  <div class="card int">
   <div class="int-r"><div class="int-h"><b>Slack</b><span class="pill" id="sl-st">Off</span></div>
    <p>After each Monday run, a short summary of your new accounts posts to a channel you pick, with a link back here.</p>
    <div id="sl-off"><p class="hint">In Slack, make an incoming webhook for the channel (search Slack's help for "incoming webhooks"), then paste its address here.</p>
     <div class="fld wide"><label for="sl-url">Webhook address</label><input id="sl-url" type="url" inputmode="url" placeholder="https://hooks.slack.com/services/..." autocomplete="off" spellcheck="false"></div>
     <p class="msg" id="sl-m" role="alert"></p><button class="btn" id="sl-save" type="button">Connect Slack</button></div>
    <div id="sl-on" hidden><p class="hint" id="sl-hint"></p><p class="msg" id="sl-m2" role="status"></p><div class="row-b"><button class="btn ghost" id="sl-test" type="button">Send a test</button><button class="btn quiet" id="sl-x" type="button">Disconnect</button></div></div>
   </div>
   <div class="int-r"><div class="int-h"><b>Data feed</b><span class="pill" id="fd-st">Off</span></div>
    <p>A private link to your accounts as CSV or JSON, for Google Sheets, Clay, Zapier, Make or a BI tool. Anyone with the link can read it, so keep it inside your team.</p>
    <div id="fd-off"><button class="btn" id="fd-on" type="button">Make a feed link</button></div>
    <div id="fd-yes" hidden>
     <div class="copyrow"><label for="fd-csv">CSV</label><input id="fd-csv" readonly><button class="btn ghost" data-copy="fd-csv" type="button">Copy</button></div>
     <div class="copyrow"><label for="fd-json">JSON</label><input id="fd-json" readonly><button class="btn ghost" data-copy="fd-json" type="button">Copy</button></div>
     <p class="hint">Google Sheets: type =IMPORTDATA("your CSV link") in a cell. Sheets refreshes it about once an hour.</p>
     <div class="row-b"><button class="btn ghost" id="fd-new" type="button">Make a new link</button><button class="btn quiet" id="fd-x" type="button">Turn off</button></div></div>
   </div>
   <div class="int-r"><div class="int-h"><b>HubSpot and Salesforce</b><span class="pill">On request</span></div>
    <p>Export CSV on the Accounts tab imports into both today. Want accounts to land in your CRM on their own? <button type="button" class="linkbtn" id="crm-ask">Tell us which CRM</button></p></div>
  </div></section>
 <section class="sg" aria-labelledby="sw-h"><div class="sg-h"><h2 id="sw-h">What we watch for you</h2><p>The public signals we track for __CLIENT__. Every fact links to its source.</p></div>
  <div class="card sg-b"><ul class="watch">__WATCH__</ul><div class="asof2" id="asof2"></div></div></section>
 <section class="sg" aria-labelledby="sr-h"><div class="sg-h"><h2 id="sr-h">Reference customers</h2><p>Your best customers teach the fit score.</p></div>
  <div class="card sg-b"><p class="big-n">__REFS_N__<small>on file</small></p><p>__REFS__</p></div></section>
 <section class="sg" aria-labelledby="ss-h"><div class="sg-h"><h2 id="ss-h">How scoring works</h2><p>Every account gets a score from 0 to 100.</p></div>
  <div class="card sg-b"><div class="bar3" role="img" aria-label="Signal 40, scale 20, fit 20, confirmed 10, reach 10"><span class="k1" style="flex:40">40</span><span class="k2" style="flex:20">20</span><span class="k3" style="flex:20">20</span><span class="k4" style="flex:10">10</span><span class="k5" style="flex:10">10</span></div>
   <ul class="legend"><li><i class="k1"></i><b>Signal, 40</b><span>How strong the event is and how soon it lands.</span></li><li><i class="k2"></i><b>Scale, 20</b><span>How many people it affects.</span></li><li><i class="k3"></i><b>Fit, 20</b><span>How closely the company matches your reference customers and your size range.</span></li><li><i class="k4"></i><b>Confirmed, 10</b><span>Whether separate kinds of source agree: layoff notices, SEC filings, news, benefit filings.</span></li><li><i class="k5"></i><b>Reach, 10</b><span>Whether a named person, a phone number and a website are on file.</span></li></ul>
   <p class="note">__CHECKS__</p></div></section>
 <section class="sg" aria-labelledby="st-h"><div class="sg-h"><h2 id="st-h">Your team's statuses</h2><p>Mark where each account stands. It shapes what you see next.</p></div>
  <div class="card sg-b"><p id="smode"></p><ul class="stl">__STATUS_LIST__</ul><p>__SUPPRESS__</p>
   <div class="byf" id="byf" hidden><label class="fld" for="by"><span>Your name or initials</span></label><p>Shown to your team next to a status you set.</p><div class="fld"><input id="by" type="text" maxlength="40" autocomplete="off"></div></div></div></section>
</div></section>
<section class="view" id="v-help" aria-labelledby="help-h" hidden><div class="set">
 <div class="page-h"><p class="eyebrow">__CLIENT__</p><h1 id="help-h">Help</h1><p>Ask us anything, tell us when an account looks wrong, or read how __PRODUCT_NAME__ works.</p></div>
 <section class="sg" aria-labelledby="hm-h"><div class="sg-h"><h2 id="hm-h">Message us</h2><p>Questions, a fact that looks wrong, a login for a colleague. The Indux Studio team answers here.</p></div>
  <div class="card sg-b chat">
   <div class="thread" id="thread" role="log" aria-live="polite" aria-label="Messages with Indux Studio"></div>
   <form class="compose" id="compose" novalidate>
    <fieldset class="kinds"><legend>What is it about?</legend><div class="chips" id="kinds"></div></fieldset>
    <div class="fld acc-pick" id="acc-pick" hidden><label for="m-acc">Which account?</label><select id="m-acc"></select></div>
    <div class="fld wide"><label for="m-body">Your message</label><textarea id="m-body" rows="4" maxlength="2000" placeholder="Write your message"></textarea></div>
    <p class="msg" id="m-err" role="alert"></p>
    <div class="compose-f"><span class="cc" id="m-cc"></span><button type="submit" class="btn" id="m-go">__I_SEND__Send</button></div>
   </form>
   <p class="offline" id="m-off" hidden></p>
  </div></section>
 <section class="sg" aria-labelledby="hf-h"><div class="sg-h"><h2 id="hf-h">Common questions</h2><p>How the accounts are found, checked and ranked.</p></div>
  <div class="card faq">__FAQ__</div></section>
 <section class="sg" aria-labelledby="hp-h"><div class="sg-h"><h2 id="hp-h">Your plan and team</h2><p>What you have with us, and who can open this dashboard.</p></div>
  <div class="card sg-b"><dl class="who"><div><dt>Plan</dt><dd>__PLAN__</dd></div><div><dt>Started</dt><dd>__PLAN_START__</dd></div></dl>
   <h3 class="sub-h">People with a login</h3><ul class="team" id="team"><li class="muted">Shown when you are signed in.</li></ul>
   <div class="sg-foot"><div><b>Add a colleague</b><p>We set up their sign-in and send it to them directly.</p></div><button type="button" class="btn ghost" id="add-col">Ask for a login</button></div>
   <p class="mailto">Prefer email? Write to <a href="mailto:__EMAIL__">__EMAIL__</a>.</p></div></section>
</div></section>
</main>
<aside class="cta" id="cta" aria-label="About this sample" hidden><div class="wrap cta-in">
 <p><b id="cta-t">A sample from public filings</b><span id="cta-s">Every fact links to its public filing. Questions: <a id="cta-m"></a></span></p>
 <div class="cta-b"><a class="btn ghost" id="cta-q">Ask a question</a><a class="btn" id="cta-p">Get this every Monday</a></div>
</div></aside>
<div id="toast" role="status" aria-live="polite"></div>
<script>
const C=__CONF__, D=__DATA__;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const okUrl=u=>{try{const x=new URL(String(u));return x.protocol==='http:'||x.protocol==='https:'?x.href:null}catch(e){return null}};
const link=(u,t)=>{const h=okUrl(u);return h?`<a href="${esc(h)}" target="_blank" rel="noopener noreferrer">${esc(t)}</a>`:esc(t)};
const num=n=>Number.isFinite(+n)&&n!==null&&n!==''?(+n).toLocaleString('en-US'):esc(n);
const fd=s=>/^\d{4}-\d{2}-\d{2}/.test(s||'')?new Date(s.slice(0,10)+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'}):esc(s||'');
const fdLong=s=>/^\d{4}-\d{2}-\d{2}/.test(s||'')?new Date(s.slice(0,10)+'T12:00:00').toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'}):'';
const money=n=>'$'+Math.round(+n).toLocaleString('en-US');
const moneyShort=n=>{n=+n||0;return n>=1e6?'$'+(n/1e6).toFixed(1).replace(/\.0$/,'')+'M':n>=1e4?'$'+Math.round(n/1e3).toLocaleString('en-US')+'K':money(n)};
/* NJ and PA publish only the month of a notice: such an event is stored under its layoff day (date_is 'effective', for
   ordering) and shows 'notice posted November 2026', never a day. A date the engine changed shows what the state lists. */
const monthOnly=e=>e.date_is==='effective'||!!(e.detail&&e.detail.date_is==='effective');
const noticeOf=e=>monthOnly(e)?esc(e.notice||'notice date not published'):fd(e.date);
const listed=e=>{const t=e.detail&&e.detail.effective_through;if(t)return' to '+fd(String(t));const p=e.detail&&e.detail.effective_as_published;return p&&String(p).slice(0,10)!==String(e.effective||'').slice(0,10)?' · the state lists '+fd(String(p))+' for this site':''};
const arr=v=>Array.isArray(v)?v:[];
const $=id=>document.getElementById(id);
const IC={arrow:'__I_ARROW__',ext:'__I_EXT__',copy:'__I_COPY__',back:'__I_BACK__',alert:'__I_ALERT__',check:'__I_CHECK__',flag:'__I_FLAG__'};
const nb=s=>String(s).replace(/\b8-K/g,'8\u2011K');
const plural=(n,w,ws)=>`${num(n)} ${+n===1?w:(ws||w+'s')}`;
const LBL={visa_hiring:'Hiring (visa filings)',funding_formd:'Private funding',gov_award:'Federal contract',fda_recall:'FDA recall',plan_renewal:'Plan renewal',news_expansion:'News: expansion',warn_layoff:'WARN layoff',warn_closure:'WARN closure',sec_restructuring:'SEC restructuring',sec_bankruptcy:'SEC bankruptcy',sec_acquisition:'SEC acquisition',news_layoff:'News: layoffs',news_closure:'News: closure',news_bankruptcy:'News: bankruptcy',news_acquisition:'News: deal',news_funding:'News: funding',news_leadership:'News: leadership',plan_shrink:'Plan shrank',plan_growth:'Plan grew'};
const lbl=t=>LBL[t]||C.signal_labels[t]||String(t);
const WEAK=['needs check','headline, verify','low'];
const A=arr(D.accounts).map((a,i)=>{const ev=arr(a.events);return{...a,i,ein:String(a.ein??''),events:ev,firms:arr(a.firms).map(String),fit_reasons:arr(a.fit_reasons),
 latest:ev.map(e=>String(e.effective||e.date||'')).filter(Boolean).sort().slice(-1)[0]||'',types:[...new Set(ev.map(e=>String(e.type)))]}});
const BY=new Map(A.map(a=>[a.ein,a]));
const hasDelivery=A.some(a=>a.delivery);
const served=/^https?:$/.test(location.protocol);
const DEMO=!!C.demo,live=served&&!DEMO;let LEAD='';   /* a demo link's lead account: the one its email names, shown first */   /* a demo link: served, but read only (no account, no shared statuses, no thread) */

/* statuses: keyed by EIN. Static file: this browser (localStorage). Served by serve.py: shared through api/status. */
const LK='pipeline-status-'+(D.slug||C.slug);
const valid=s=>C.statuses.includes(s);
let ST={},mode='local',me='',ME=null;
try{me=(localStorage.getItem('pipeline-by')||'').slice(0,40)}catch(e){}
function readLocal(){try{const o=JSON.parse(localStorage.getItem(LK)||'{}');return o&&typeof o==='object'?o:{}}catch(e){return{}}}
function writeLocal(){try{localStorage.setItem(LK,JSON.stringify(ST));return true}catch(e){return false}}
function seed(){const out={};A.forEach(a=>{if(valid(a.status)&&(a.status!=='New'||a.status_at))out[a.ein]={status:a.status,at:a.status_at||'',by:null}});return out}
(function initLocal(){const L=readLocal(),S=seed();
 /* statuses saved before December 2026 were keyed by company name */
 try{const old=JSON.parse(localStorage.getItem('tracer-'+D.client)||'{}');A.forEach(a=>{if(old&&valid(old[a.name])&&!L[a.ein])L[a.ein]={status:old[a.name],at:'',by:null}})}catch(e){}
 Object.entries(L).forEach(([k,v])=>{if(v&&valid(v.status))ST[k]={status:v.status,at:String(v.at||''),by:v.by?String(v.by):null}});
 Object.entries(S).forEach(([k,v])=>{const l=ST[k];if(!l||(v.at&&(!l.at||v.at>l.at)))ST[k]=v});})();
const stOf=a=>(ST[a.ein]&&ST[a.ein].status)||'New';
const stCls=s=>'s-'+String(s).toLowerCase().replace(/[^a-z]+/g,'-');

let sel=-1,VIS=[],fNew=false,toastT,sheet=false,pushed=false,openPop=null;
const fT=new Set();
const mq=matchMedia('(max-width: 860px)');
function toast(m,err){const t=$('toast');t.textContent=m;t.className='on'+(err?' err':'');clearTimeout(toastT);toastT=setTimeout(()=>t.className=err?'err':'',err?6000:2600)}
const needs=a=>typeof a.needs_check==='boolean'?a.needs_check:!!(a.review||a.unmatched||(a.cleared!==true&&a.events.some(e=>WEAK.includes(e.confidence))));
const badge=(a,long)=>C.demo?(a.ein===LEAD?'<span class="badge">In our email</span>':''):a.delivery==='new'?`<span class="badge">${long?'New this week':'New'}</span>`:a.delivery==='updated'?'<span class="badge upd">New signal</span>':'';
const pills=a=>a.types.map(t=>`<span class="tag">${esc(lbl(t))}</span>`).join('');
const where=a=>[a.city,a.state].filter(Boolean).map(esc).join(', ');
const scoreOf=a=>Number.isFinite(+a.score)&&a.score!==null&&a.score!==''?Math.round(+a.score):null;
const ring=(a,cls)=>{const s=scoreOf(a),p=Math.max(0,Math.min(100,s||0));return`<span class="ring${cls?' '+cls:''}" style="--p:${p}" role="img" aria-label="${s===null?'No score':'Score '+s+' of 100'}"><b>${s===null?'n/a':s}</b>${cls==='lg'?'<small>score</small>':''}</span>`};
const stPill=a=>{const s=stOf(a);return s==='New'?'':`<span class="st ${stCls(s)}">${esc(s)}</span>`};

/* the week in numbers: the accounts shown, so a team preview counts what it shows */
function weekStats(L){const lv=L.filter(a=>+a.leaving>0),cv=L.filter(a=>a.cover!=null&&a.cover!==''&&Number.isFinite(+a.cover)),pp=L.filter(a=>!a.unmatched&&+a.people>0);
 return{n:L.length,fresh:L.filter(a=>a.delivery==='new').length,upd:L.filter(a=>a.delivery==='updated').length,leaving:lv.reduce((s,a)=>s+(+a.leaving),0),lvN:lv.length,cover:cv.reduce((s,a)=>s+(+a.cover),0),coverKnown:cv.length>0,
 people:pp.reduce((s,a)=>s+(+a.people),0),ppN:pp.length}}
function statsHTML(s){const c=[['Accounts this week',num(s.n),s.upd?`${plural(s.upd,'account')} with a new signal`:'Ranked by score']];
 if(hasDelivery&&!C.demo)c.push(['New this week',num(s.fresh),s.fresh?'First time on your list':'Nothing new this week']);
 if(C.warn!==false)c.push(['People leaving',num(s.leaving),s.lvN?`At ${plural(s.lvN,'account')}, from WARN`:'No WARN counts this week']);
 else c.push(['Plan participants',num(s.people),s.ppN?`Across ${plural(s.ppN,'account')}, from Form 5500`:'No plan counts this week']);
 if(s.coverKnown)c.push(['Est. cover value',`<span title="${esc(money(s.cover))}">${esc(moneyShort(s.cover))}</span>`,'3 months per person']);
 return{n:c.length,html:c.map(([k,v,sub])=>`<div class="stat"><dt>${esc(k)}</dt><dd><span class="v">${v}</span><small>${esc(sub)}</small></dd></div>`).join('')}}
function title(n){const pend=+((D.counts||{}).pending_review||0);return n?`${plural(n,'account')} to call this week`:pend&&!D.preview?`${plural(pend,'account')} in review this week`:'No accounts this week'}

/* ---- the list ---- */
const ORDER=Object.keys(LBL),rank=t=>{const k=ORDER.indexOf(t);return k<0?ORDER.length:k};
const types=[...new Set(A.flatMap(a=>a.types))].sort((x,y)=>rank(x)-rank(y)||String(x).localeCompare(String(y)));
const typeN=t=>A.filter(a=>a.types.includes(t)).length;
function list(){const q=$('q').value.trim().toLowerCase(),s=$('sort').value;
 let L=A.filter(a=>(!fNew||a.delivery==='new')&&(!fT.size||a.types.some(t=>fT.has(t)))&&(!q||[a.name,a.city,a.state,...a.firms].join(' ').toLowerCase().includes(q)));
 L.sort((x,y)=>s==='leaving'?(+y.leaving||0)-(+x.leaving||0):s==='date'?y.latest.localeCompare(x.latest):s==='fit'?(y.fit??-1)-(x.fit??-1):(+y.score||0)-(+x.score||0));
 if(LEAD&&s==='score'){const k=L.findIndex(a=>a.ein===LEAD);if(k>0)L.unshift(...L.splice(k,1))}return L;}
const row=a=>`<div class="row${a.i===sel?' on':''}" role="option" id="row-${a.i}" data-i="${a.i}" tabindex="${a.i===sel?0:-1}" aria-selected="${a.i===sel}">${ring(a)}
<div class="rm"><div class="r1"><span class="nm" title="${esc(a.name)}">${esc(a.name)}</span>${badge(a)}</div>
<div class="r2">${where(a)?`<span>${where(a)}</span>`:''}${+a.leaving>0?`${where(a)?'<i></i>':''}<span>${num(a.leaving)} leaving</span>`:''}${needs(a)?'<i></i><span class="nc">Needs check</span>':''}</div>
${a.sentence?`<p class="r3">${nb(esc(a.sentence))}</p>`:''}<div class="r4">${pills(a)}${stPill(a)}</div></div></div>`;
const filtered=()=>fNew||fT.size>0||!!$('q').value.trim();
function render(){VIS=list();if(!VIS.find(a=>a.i===sel))sel=VIS.length?VIS[0].i:-1;
 const R=$('rows');
 if(!A.length){const pend=+((D.counts||{}).pending_review||0);
  R.innerHTML=pend&&!D.preview?`<div class="empty"><h2>${esc(plural(pend,'account'))} in review</h2><p>Two reviewers check every fact against its public source before an account reaches you. These appear here as soon as both have cleared them.</p></div>`
   :`<div class="empty"><h2>No accounts this week</h2><p>Nothing new matched what we watch for you. New accounts appear here after each weekly run.</p></div>`;$('split').classList.add('none')}
 else if(!VIS.length){R.innerHTML=`<div class="empty"><h2>No accounts match</h2><p>Try another search, or show every signal again.</p><button type="button" class="btn ghost" data-clear="1">Clear filters</button></div>`}
 else R.innerHTML=VIS.map(row).join('');
 $('lc').textContent=filtered()?`Showing ${VIS.length} of ${plural(A.length,'account')}`:`${plural(A.length,'account')}, ranked by ${$('sort').selectedOptions[0].textContent.toLowerCase()}`;
 $('clr').hidden=!filtered();
 det(sel>=0?A[sel]:null);}
function select(i,o){o=o||{};if(!A[i])return;const p=$('row-'+sel);if(p){p.classList.remove('on');p.setAttribute('aria-selected','false');p.tabIndex=-1}
 sel=i;const r=$('row-'+i);if(r){r.classList.add('on');r.setAttribute('aria-selected','true');r.tabIndex=0;if(o.focus)r.focus({preventScroll:true});if(o.scroll)r.scrollIntoView({block:'nearest'})}
 det(A[i]);$('det').scrollTop=0}

/* ---- the detail: a sticky pane, or a full-screen sheet on phones ---- */
function play(a){const e=a.events[a.events.length-1]||{};const ev=a.sentence?String(a.sentence).replace(/[.\s]+$/,''):String(e.title||'');
 return String(C.play).split('{event}').join(ev).split('{company}').join(String(a.name||'')).split('{leaving}').join(a.leaving?num(a.leaving)+' people':'the people affected');}
function facts(a){const F=[];
 if(+a.leaving>0)F.push(['People leaving',num(a.leaving),'']);
 if(a.cover&&+a.leaving>0)F.push(['Est. cover value',`${esc(money(a.cover))}<small class="sub">3 months of cover</small>`,'money']);
 if(a.unmatched)F.push(['Health plan','No Form 5500 plan matched','w']);
 else{F.push(['Plan participants',`${a.people==null||(!a.people&&!a.plan_key)?'n/a':num(a.people)}${a.people_prev?` <small>(was ${num(a.people_prev)})</small>`:''}`,'']);
  F.push(['Plan year starts',esc(a.plan_begins||'n/a'),'']);
  F.push(['Funding (filing)',esc(a.funding||'n/a'),'w']);F.push(['Firms paid on the plan',esc(a.firms.join(', ')||'none filed'),'w'])}
 const narrow=F.filter(f=>f[2]!=='w');if(narrow.length%2)narrow[narrow.length-1][2]+=' w';
 return`<dl class="facts">${F.map(([k,v,c])=>`<div class="${c}"><dt>${esc(k)}</dt><dd>${v}</dd></div>`).join('')}</dl>`}
/* who to reach: the client's target roles (from its config; roles, never people) and the firms paid on the plan */
const tel=p=>{const d=String(p||'').replace(/\D/g,'');return d.length===10?`<a class="tel" href="tel:+1${d}">${esc(p)}</a>`:esc(p||'')};
function person(k){const src=okUrl(k.url)?link(k.url,k.source||'Source'):esc(k.source||'');
 return`<li><div class="pp-n">${k.name?`<b>${esc(k.name)}</b>`:'<b>Main number</b>'}${k.phone?tel(k.phone):''}</div><div class="pp-r">${esc(k.role||'')}</div>${/^[^@\s<>"']+@[^@\s<>"']+\.[a-z]{2,}$/i.test(k.email||'')?`<div class="pp-e"><a href="mailto:${esc(k.email)}">${esc(k.email)}</a></div>`:''}<div class="pp-s">${src}${k.date&&k.kind==='filing'?' · signed '+fd(k.date):''}</div></li>`}
function whoTo(a){const T=C.targets||[],f=a.firms||[],P=arr(a.contacts).filter(k=>k&&(k.name||k.phone));if(!T.length&&!P.length)return'';
 return`<section class="dsec reach"><h3>Who to reach</h3>${P.length?`<p class="reach-l">Named in public records</p><ul class="pp">${P.map(person).join('')}</ul>`:''}
 ${T.length?`<p class="reach-l">Roles that usually decide</p><div class="tags">${T.map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div>`:''}${f.length?`<p class="reach-l">Or work through ${f.length>1?'the firms':'the firm'} paid on its plan: ${esc(f.join(', '))}.</p>`:''}<p class="reach-n">${P.length?'Names come from the filing or release shown, in a work role. Check the person is still there before you call.':'Find the people in your own contacts tool or CRM.'} The CSV export carries these.</p></section>`}
/* ---- the company deep dive (deepdive.py): filed figures, each with its source; estimates say so ---- */
const big=n=>{n=+n;if(!Number.isFinite(n))return'n/a';const a=Math.abs(n),s=n<0?'-':'';return a>=1e9?s+'$'+(a/1e9).toFixed(a>=1e10?1:2).replace(/\.?0+$/,'')+'B':a>=1e6?s+'$'+(a/1e6).toFixed(a>=1e8?0:1).replace(/\.0$/,'')+'M':a>=1e3?s+'$'+Math.round(a/1e3).toLocaleString('en-US')+'K':s+'$'+Math.round(a)};
const pct=(a,b)=>Number.isFinite(+a)&&Number.isFinite(+b)&&+b!==0?((a-b)/Math.abs(b)*100):null;
const chg=p=>p===null?'':`<small class="${p>=0?'up':'dn'}">${p>=0?'+':''}${p.toFixed(Math.abs(p)<10?1:0)}%</small>`;
const fyl=e=>'FY'+String(e).slice(0,4);
function deep(a){const P=a.profile;if(!P||typeof P!=='object')return'';const I=P.identity||{},F=P.financials,B=P.benefits,W=P.workforce,K=[];
 const sp=a.score_parts;
 const NP=P.kind==='nonprofit';
 const tags=[NP?'Nonprofit':P.kind==='public'?`Public${I.exchange?' · '+esc(I.exchange):''}${I.ticker?': '+esc(I.ticker):''}`:P.kind==='sec'?'Files with the SEC':'Private company',I.sic||I.sector,I.fiscal_year_end&&/^\d{4}$/.test(I.fiscal_year_end)?'Fiscal year ends '+new Date(2001,+I.fiscal_year_end.slice(0,2)-1,+I.fiscal_year_end.slice(2)).toLocaleDateString('en-US',{month:'long',day:'numeric'}):''].filter(Boolean);
 const Y=F?arr(F.years).filter(y=>y&&(y.revenue!=null||y.net_income!=null)):[];
 if(Y.length){const L=Y[Y.length-1],Pv=Y[Y.length-2]||{};
  if(L.revenue!=null)K.push(['Revenue, '+fyl(L.end),big(L.revenue)+chg(pct(L.revenue,Pv.revenue))]);
  if(L.net_income!=null)K.push([(NP?'Revenue less expenses, ':'Net income, ')+fyl(L.end),big(L.net_income)+(NP?'':chg(pct(L.net_income,Pv.net_income)))]);
  if(L.wages!=null)K.push(['Salaries and wages, '+fyl(L.end),big(L.wages)]);
  if(L.operating_income!=null)K.push(['Operating income, '+fyl(L.end),big(L.operating_income)])}
 const S=P.stock;
 if(S&&S.price!=null){K.push(['Share price'+(S.ticker?', '+esc(S.ticker):''),'$'+(+S.price).toFixed(2)+(S.change_pct!=null?chg(+S.change_pct):'')+`<small>as of ${fd(S.as_of)}, ${esc(S.source||'')}</small>`]);
  if(S.low52!=null&&S.high52!=null)K.push(['52-week range','$'+(+S.low52).toFixed(2)+' to $'+(+S.high52).toFixed(2)+(S.return52!=null?`<small>${S.return52>=0?'up':'down'} ${Math.abs(+S.return52).toFixed(1)}% over 52 weeks</small>`:'')])}
 if(F){[['Cash','cash'],['Total assets',NP?'assets':'_'],['Total liabilities',NP?'liabilities':'_'],['Long-term debt','debt'],['Public float','public_float']].forEach(([l,k])=>{const v=F[k];if(Array.isArray(v)&&v[0]!=null)K.push([l,big(v[0])+`<small>as of ${fd(v[1])}</small>`])})}
 if(W&&+W.active>0)K.push(['Employees in its retirement plan',num(W.active)+`<small>${esc(W.year)} filing</small>`]);
 if(B&&+B.participants>0)K.push(['Health plan participants',num(B.participants)+`<small>plan year ${esc(B.plan_year)}</small>`]);
 const M=[];
 if(B){if(B.est_cost)M.push(['Likely health plan cost a year (estimate)',`${big(B.est_cost[0])} to ${big(B.est_cost[1])}<small>${esc(B.est_how)}</small>`]);
  if(+B.premiums>0)M.push(['Premiums paid on its insurance contracts',big(B.premiums)+`<small>Schedule A, plan year ${esc(B.plan_year)}</small>`]);
  if(B.stoploss&&+B.stoploss.premium>0)M.push(['Stop-loss premium',big(B.stoploss.premium)+`<small>${esc(B.stoploss.carrier)}${+B.stoploss.covered>0?', '+num(B.stoploss.covered)+' covered':''}</small>`]);
  if(+B.broker_pay>0)M.push(['Paid to brokers',big(B.broker_pay)+'<small>Schedule A</small>'])}
 if(a.budget&&a.budget.low!=null)M.unshift([esc(a.budget.label||'Likely budget for you (estimate)'),`${big(a.budget.low)} to ${big(a.budget.high)}<small>${esc(a.budget.how||'')}</small>`]);
 const T=B?arr(B.trend).filter(t=>+t[1]>0):[],mx=Math.max(1,...T.map(t=>+t[1]));
 const tbl=Y.length>1?`<div class="fin"><table><thead><tr><th scope="col">Fiscal year</th>${Y.map(y=>`<th scope="col">${esc(fyl(y.end))}</th>`).join('')}</tr></thead><tbody>
  ${[['Revenue','revenue'],['Expenses','expenses'],['Salaries and wages','wages'],['Operating income','operating_income'],[NP?'Revenue less expenses':'Net income','net_income']].filter(([l,k])=>Y.some(y=>y[k]!=null)).map(([l,k])=>`<tr><th scope="row">${l}</th>${Y.map(y=>`<td>${y[k]==null?'n/a':big(y[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:'';
 const act=arr(P.activity);
 const quote=P.kind==='public'&&I.ticker&&/^[A-Z.\-]{1,8}$/.test(I.ticker)?link('https://www.google.com/finance?q='+encodeURIComponent(I.ticker),'Live share price'):'';
 const grid=L=>`<dl class="facts">${L.map(([k,v],i)=>`<div class="${L.length%2&&i===L.length-1?'w':''}"><dt>${esc(k)}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
 return`<section class="dsec deep"><h3>Company deep dive</h3><div class="tags">${tags.map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div>
 ${sp?`<p class="sp">Score ${esc(a.score)}: signal ${esc(sp.signal)} of 40, scale ${esc(sp.scale)} of 20, fit ${esc(sp.fit)} of 20${sp.confirmed!=null?`, confirmed ${esc(sp.confirmed)} of 10, reach ${esc(sp.reach)} of 10`:''}.</p>`:''}
 ${K.length?grid(K):''}${tbl}
 ${P.kind==='private'?'<p class="reach-n">A private company files no financial statements. These figures come from its benefit plan filings.</p>':''}
 ${M.length?`<p class="reach-l">Money on its benefit plan</p>${grid(M)}`:''}
 ${P.hiring&&arr(P.hiring.quarters).length?`<p class="reach-l">Hiring on work visas (Labor Department filings)</p><div class="fin"><table><thead><tr><th scope="col">Quarter</th>${arr(P.hiring.quarters).map(q=>`<th scope="col">${esc(q[0])}</th>`).join('')}</tr></thead><tbody><tr><th scope="row">Certified filings</th>${arr(P.hiring.quarters).map(q=>`<td>${num(q[1])}</td>`).join('')}</tr><tr><th scope="row">New positions</th>${arr(P.hiring.quarters).map(q=>`<td>${num(q[2])}</td>`).join('')}</tr></tbody></table></div>${arr(P.hiring.roles).length?`<p class="reach-n">Mostly: ${esc(arr(P.hiring.roles).join(', '))}.</p>`:''}`:''}
 ${arr(P.holders).length?`<p class="reach-l">Shareholders with over 5% (SEC ownership filings)</p><ul class="hold">${arr(P.holders).map(h=>`<li><b>${esc(h.name)}</b>${h.active?'<span class="tag two">Active holder (13D)</span>':''}<span>filed ${fd(h.date)}</span></li>`).join('')}</ul>`:''}
 ${T.length>1?`<p class="reach-l">Health plan participants by plan year</p><div class="bars" role="img" aria-label="${esc(T.map(t=>t[0]+': '+num(t[1])).join(', '))}">${T.map(t=>`<div><i style="height:${Math.max(6,Math.round(56*t[1]/mx))}px"></i><b>${esc(String(t[1]>=1e4?Math.round(t[1]/1e3)+'K':num(t[1])))}</b><span>${esc(String(t[0]).slice(2))}</span></div>`).join('')}</div>`:''}
 ${act.length?`<p class="reach-l">Everything on file, last 18 months</p><ol class="tl acts">${act.map(e=>`<li><div class="d">${fd(e.date)}${e.effective?' · effective '+fd(e.effective):''} · ${esc(e.label)}</div><div class="t">${link(e.url,e.text)}${okUrl(e.url)?IC.ext:''}</div></li>`).join('')}</ol>`:''}
 <p class="reach-n">${F&&okUrl(F.source)?link(F.source,NP?'Its IRS Form 990 filings':'Annual reports on SEC EDGAR')+'. ':''}${quote?quote+'. ':''}Filed figures are the company's own; anything marked estimate is ours.</p></section>`}
function stNote(a){const s=ST[a.ein];return(s&&s.at?'Status set '+fd(s.at)+(s.by?' by '+esc(s.by):''):'Not worked yet')}
function det(a){const el=$('det');
 if(!a){el.innerHTML=A.length?'<div class="placeholder">Pick an account to see its sources, plan facts and play.</div>':'';return}
 const ein=/^\d{9}$/.test(a.ein)?a.ein.slice(0,2)+'-'+a.ein.slice(2):'';
 const site=okUrl(a.website),meta=[where(a),site?`<a class="site" href="${esc(site)}" target="_blank" rel="noopener noreferrer" title="Website, from ${esc(a.website_source||'Wikidata')}">${esc(site.replace(/^https?:\/\//,'').replace(/\/$/,''))}${IC.ext}</a>`:'',a.ticker?esc(a.ticker):'',ein?`<span class="ein" title="Employer Identification Number">EIN ${esc(ein)}</span>`:''].filter(Boolean);
 el.innerHTML=`<div class="sh-bar"><button type="button" class="back" id="back">${IC.back}Accounts</button><span class="sh-t" aria-hidden="true">${esc(a.name)}</span></div><div class="det-in">
 <div class="dh">${ring(a,'lg')}<div class="dh-t"><h2 id="det-h">${esc(a.name)}</h2><div class="dh-m">${meta.join('<i></i>')}</div>
 <div class="dh-b">${badge(a,true)}${arr(a.source_kinds).length>1?`<span class="tag two" title="${esc(arr(a.source_kinds).join(', '))}">${arr(a.source_kinds).length} sources agree</span>`:''}${a.fit!=null?`<span class="tag">Fit ${esc(a.fit)}</span>`:''}${needs(a)?'<span class="nc">Needs check</span>':''}</div></div></div>
 <div class="seg" role="group" aria-label="Status">${C.statuses.map(x=>`<button type="button" class="${stCls(x)}" data-s="${esc(x)}" aria-pressed="${stOf(a)===x}">${esc(x)}</button>`).join('')}</div>
 <p class="seg-note" id="stnote">${stNote(a)}</p>
 ${a.sentence?`<div class="why"><span class="lbl">Why now</span><p>${nb(esc(a.sentence))}</p></div>`:''}
 ${a.cleared===false&&a.review_note?`<p class="quiet">${esc(a.review_note)}</p>`:''}
 ${a.review?`<div class="alert">${IC.alert}<span>Needs check: ${esc(a.review)}</span></div>`:''}
 ${facts(a)}
 ${whoTo(a)}
 ${deep(a)}
 <section class="dsec"><h3>Timeline</h3><ol class="tl">${a.events.map(e=>`<li><div class="d">${noticeOf(e)}${e.effective?' · effective '+fd(e.effective):''}${listed(e)}</div><div class="t">${link(e.url,e.title)}${okUrl(e.url)?IC.ext:''}</div><div class="s">${esc(e.source)}${e.confidence?' · '+esc(e.confidence):''}</div></li>`).join('')}</ol></section>
 ${a.fit_reasons.length?`<section class="dsec"><h3>Why it fits you</h3><ul class="fit">${a.fit_reasons.map(r=>`<li>${esc(r)}</li>`).join('')}</ul></section>`:''}
 <section class="dsec play"><div class="play-h"><h3>Play</h3><button type="button" class="btn quiet" id="cp"><span class="ix">${IC.copy.replace('class="i"','class="i cp"')}${IC.check.replace('class="i"','class="i ck"')}</span><span id="cp-t">Copy play</span></button></div><p class="play-b">${esc(play(a))}</p></section>
 ${a.first_seen?`<p class="d-foot">First delivered ${fd(a.first_seen)}</p>`:''}
 ${live?`<div class="report"><span>Something look wrong here?</span><button type="button" class="linkbtn" id="rep">${IC.flag}Report a problem</button></div>`:''}</div>`;
 el.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>setStatus(a,b.dataset.s));
 $('back').onclick=()=>closeSheet();
 $('cp').onclick=()=>{const b=$('cp');if(!navigator.clipboard){toast('Could not copy. Select the play and copy it by hand.',true);return}
  navigator.clipboard.writeText(play(a)).then(()=>{b.classList.add('done');$('cp-t').textContent='Copied';toast('Play copied.');clearTimeout(b._t);b._t=setTimeout(()=>{b.classList.remove('done');const t=$('cp-t');if(t)t.textContent='Copy play'},1600)}).catch(()=>toast('Could not copy. Select the play and copy it by hand.',true))};
 const rp=$('rep');if(rp)rp.onclick=()=>{if(sheet)closeSheet();report(a)};
 if(sheet)el.setAttribute('aria-labelledby','det-h');}
const BG=()=>document.querySelectorAll('[data-bg]');
function openSheet(){if(!mq.matches||sel<0)return;const el=$('det');sheet=true;$('rows').classList.add('picked');el.classList.add('open');el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-labelledby','det-h');
 BG().forEach(n=>n.inert=true);try{history.pushState({sheet:1},'');pushed=true}catch(e){pushed=false}
 const b=$('back');if(b)b.focus({preventScroll:true})}
function closeSheet(fromHistory){if(!sheet)return;const el=$('det');sheet=false;el.classList.remove('open');el.removeAttribute('role');el.removeAttribute('aria-modal');el.removeAttribute('aria-labelledby');
 BG().forEach(n=>n.inert=false);const r=$('row-'+sel);if(r)r.focus({preventScroll:true});
 if(!fromHistory&&pushed){pushed=false;try{history.back()}catch(e){}}else pushed=false}
addEventListener('popstate',()=>{if(sheet)closeSheet(true)});
mq.addEventListener('change',()=>{if(!mq.matches&&sheet)closeSheet()});

/* ---- statuses: shown at once, undone if the save fails ---- */
function paint(a){const s=stOf(a),r=$('row-'+a.i);
 if(r){const box=r.querySelector('.r4'),old=box.querySelector('.st');if(old)old.remove();box.insertAdjacentHTML('beforeend',stPill(a))}
 if(sel===a.i){$('det').querySelectorAll('[data-s]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.s===s));const n=$('stnote');if(n)n.innerHTML=stNote(a)}}
async function setStatus(a,s){if(!valid(s)||stOf(a)===s)return;const prev=ST[a.ein];
 ST[a.ein]={status:s,at:new Date().toISOString(),by:ME?(ME.name||ME.email):(me||null)};paint(a);
 const undo=m=>{if(prev)ST[a.ein]=prev;else delete ST[a.ein];paint(a);toast(m,true)};
 if(mode==='team'){try{const r=await fetch('api/status',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({ein:a.ein,name:String(a.name||'').slice(0,200),status:s,by:ME?undefined:(me||undefined)})});
   if(!r.ok){if(ME&&r.status===401){undo('Not saved: you are signed out. Taking you to the sign-in page.');signInAgain();return}
    undo(r.status===401||r.status===403?(ME?'Not saved: your sign-in has expired. Sign in again, then retry.':'Not saved: your sign-in has expired. Open your dashboard link again, then retry.'):'Not saved: the server refused the change, so it was undone. Try again, or tell us if it keeps happening.');return}
   const j=await r.json();if(j&&j.at&&ST[a.ein])ST[a.ein].at=j.at;if(j&&j.by&&ST[a.ein])ST[a.ein].by=String(j.by).slice(0,60);paint(a);toast('Saved for your team.');pulseStatus(a)}
  catch(e){undo('Not saved: the change could not reach the server, so it was undone. Check your connection and try again.')}}
 else{if(writeLocal()){toast('Saved in this browser.');pulseStatus(a)}else undo('Not saved: this browser is blocking storage, so the change was undone.')}
 if(!$('v-dig').hidden)renderDigest()}

function pulse(el){if(!el)return;el.classList.remove('pulse');void el.offsetWidth;el.classList.add('pulse');clearTimeout(el._p);el._p=setTimeout(()=>el.classList.remove('pulse'),700)}
function pulseStatus(a){if(sel===a.i)pulse($('det').querySelector('[data-s][aria-pressed="true"]'))}

/* ---- toolbar ---- */
function syncFilters(){$('new-t').setAttribute('aria-pressed',fNew);const c=$('sig-c');c.hidden=!fT.size;c.textContent=fT.size;$('sig-l').querySelectorAll('input').forEach(x=>x.checked=fT.has(x.value))}
$('sig-l').innerHTML=types.length?types.map(t=>`<label class="opt"><input type="checkbox" value="${esc(t)}"><span>${esc(lbl(t))}</span><span class="n">${typeN(t)}</span></label>`).join(''):'<p class="opt">No signals this week.</p>';
$('sig-l').addEventListener('change',e=>{const x=e.target;if(!x.matches('input'))return;x.checked?fT.add(x.value):fT.delete(x.value);syncFilters();render()});
function setPop(btn,panel,on){if(on){closePops(false);panel.hidden=false;requestAnimationFrame(()=>panel.classList.add('in'));btn.setAttribute('aria-expanded','true');openPop=[btn,panel];
  const f=panel.querySelector('input,[role=menuitem]');if(f)f.focus()}
 else{panel.classList.remove('in');panel.hidden=true;btn.setAttribute('aria-expanded','false');if(openPop&&openPop[1]===panel)openPop=null}}
function closePops(restore){if(!openPop)return false;const[b,p]=openPop;setPop(b,p,false);if(restore!==false)b.focus();return true}
$('sig-b').onclick=()=>setPop($('sig-b'),$('sig-p'),$('sig-p').hidden);
$('sig-d').onclick=()=>closePops();
$('sig-x').onclick=()=>{fT.clear();syncFilters();render()};
document.addEventListener('click',e=>{if(openPop&&!openPop[1].contains(e.target)&&!openPop[0].contains(e.target))closePops(false)});
$('new-t').hidden=!!C.demo||!A.some(a=>a.delivery==='new');
$('new-t').onclick=()=>{fNew=!fNew;syncFilters();render()};
$('q').addEventListener('input',render);$('sort').addEventListener('change',render);
function clearAll(){fT.clear();fNew=false;$('q').value='';syncFilters();render()}
$('clr').onclick=clearAll;
$('rows').addEventListener('click',e=>{if(e.target.closest('[data-clear]')){clearAll();$('q').focus();return}const r=e.target.closest('.row');if(!r)return;select(+r.dataset.i,{focus:true});openSheet()});
$('rows').addEventListener('keydown',e=>{const r=e.target.closest('.row');if(!r)return;
 if(e.key==='Enter'||e.key===' '){e.preventDefault();select(+r.dataset.i);openSheet()}
 else if(e.key==='Home'||e.key==='End'){e.preventDefault();const t=VIS[e.key==='Home'?0:VIS.length-1];if(t)select(t.i,{focus:true,scroll:true})}});
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){if(closePops())return;if(sheet){closeSheet();return}}
 if((e.key==='ArrowDown'||e.key==='ArrowUp')&&!e.altKey&&!e.metaKey&&!e.ctrlKey&&!$('v-acc').hidden&&!sheet&&!openPop&&VIS.length){
  const t=e.target;if(t!==document.body&&t!==document.documentElement&&!(t.closest&&t.closest('#rows')))return;
  e.preventDefault();const k=VIS.findIndex(a=>a.i===sel),n=Math.max(0,Math.min(VIS.length-1,k+(e.key==='ArrowDown'?1:-1)));select(VIS[n].i,{focus:true,scroll:true})}
 if(openPop&&openPop[1].getAttribute('role')==='menu'&&(e.key==='ArrowDown'||e.key==='ArrowUp')){e.preventDefault();const I=[...openPop[1].querySelectorAll('[role=menuitem]')],k=I.indexOf(document.activeElement);
  I[(k+(e.key==='ArrowDown'?1:-1)+I.length)%I.length].focus()}});
const cell=v=>{let s=String(v??'');if(/^[=+\-@\t\r\n\uff1d\uff0b\uff0d\uff20]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'};
$('csv').onclick=()=>{
 const kc=a=>{const L=arr(a.contacts),k=L.find(x=>x.name)||L[0]||{};return[k.name||'',k.role||'',k.phone||(L.find(x=>x.phone)||{}).phone||'',k.source||'',(L.find(x=>x.email)||{}).email||'']};
 const rows=[['EIN','Company name','Website','City','State/Region','Score','Fit','Status','New this week','Why now','Signals','Latest date','People leaving','Plan participants','Firms paid on plan','Sources','Needs check','Target roles','Contact name','Contact role','Contact phone','Contact source','Contact email']].concat(list().map(a=>[a.ein,a.name,okUrl(a.website)||'',a.city,a.state,a.score,a.fit??'',stOf(a),a.delivery==='new'?'Yes':a.delivery==='updated'?'New signal':a.delivery?'No':'',a.sentence||'',a.types.map(lbl).join('; '),a.latest,a.leaving||'',a.unmatched?'':a.people??'',a.firms.join('; '),[...new Set(a.events.map(e=>okUrl(e.url)).filter(Boolean))].join(' | '),needs(a)?'Yes':'',(C.targets||[]).join('; '),...kc(a)]));
 const name=String(C.client||D.client).toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')||'client';
 const u=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(cell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const l=document.createElement('a');l.href=u;l.download=`${name}-accounts-${/^\d{4}-\d{2}-\d{2}$/.test(D.generated||'')?D.generated:'export'}.csv`;document.body.appendChild(l);l.click();l.remove();setTimeout(()=>URL.revokeObjectURL(u),1000)};

/* ---- views ---- */
function show(v){document.querySelectorAll('.tabs [data-v]').forEach(b=>{if(b.dataset.v===v)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});
 document.querySelectorAll('.view').forEach(x=>x.hidden=x.id!=='v-'+v);closePops(false);if(sheet)closeSheet();if(v==='dig')renderDigest();if(v==='help')renderHelp();scrollTo(0,0)}
document.querySelectorAll('.tabs [data-v]').forEach(b=>b.onclick=()=>show(b.dataset.v));
function openAccount(i){show('acc');if(!VIS.find(a=>a.i===i))clearAll();select(i,{focus:true,scroll:true});openSheet()}

/* ---- the Monday digest, drawn from the digest's own sections and lines ---- */
function digestSections(){if(!C.digest)return null;let S=C.digest.sections;
 if(!Array.isArray(S))S=[['new','New this week',''],['updated','Still open','new signals on accounts you already have']].map(([k,l,s])=>({key:k,label:l,sub:s,items:A.filter(a=>a.delivery===k).map(a=>({ein:a.ein,line:a.sentence||''}))}));
 return S.filter(s=>s&&arr(s.items).length)}
function dgCard(it){const a=BY.get(String(it.ein));const name=a?a.name:'';const s=a?stOf(a):'New';
 const m=[];if(a&&+a.leaving>0)m.push(`<span><b>${num(a.leaving)}</b> leaving</span>`);if(a&&a.cover&&+a.leaving>0)m.push(`<span>about <b>${esc(money(Math.round(+a.cover/1000)*1000))}</b> in cover</span>`);
 if(a&&needs(a))m.push('<span class="nc">Needs check</span>');if(a&&a.cleared===false)m.push('<span>In review, not cleared to send</span>');if(a&&s!=='New')m.push(`<span class="st ${stCls(s)}" style="margin:0">${esc(s)}</span>`);
 return`<article class="dg-card">${a?ring(a):'<span></span>'}<div><div class="dg-top"><h3>${esc(name)}</h3>${a&&scoreOf(a)!==null?`<span class="dg-sc" aria-hidden="true">${scoreOf(a)}</span>`:''}</div>${a&&where(a)?`<p class="dg-where">${where(a)}</p>`:''}</div>
 <p class="dg-line">${nb(esc(it.line))}</p>${m.length?`<div class="dg-meta">${m.join('')}</div>`:''}${a?`<button type="button" class="linkbtn dg-go" data-open="${a.i}">View account${IC.arrow}</button>`:'<span></span>'}</article>`}
function renderDigest(){const el=$('v-dig'),S=digestSections();
 if(!S){el.innerHTML=`<div class="dg"><div class="empty card"><h2>No digest for this run.</h2><p>The Monday digest appears here after the weekly run.</p></div></div>`;return}
 const st=statsHTML(weekStats(A)),n=A.length;
 el.innerHTML=`<div class="dg"><header class="dg-h"><p class="eyebrow">Monday digest${D.generated?' · Week of '+esc(fdLong(D.generated)):''}</p><h1>${esc(title(n))}</h1>
 <p class="lede">One plain sentence per account, ranked by score. Open any account for its sources, the firms on its health plan and a written play.</p></header>
 <dl class="stats" style="--n:${st.n}">${st.html}</dl>
 ${S.map(s=>`<section class="dg-s"><h2>${esc(s.label)}<span class="tab-n">${arr(s.items).length}</span></h2>${s.sub?`<p>${esc(s.sub.charAt(0).toUpperCase()+s.sub.slice(1))}.</p>`:''}<div class="dg-list">${arr(s.items).map(dgCard).join('')}</div></section>`).join('')||'<div class="dg-s"><p>No new accounts or new signals this week.</p></div>'}
 <div class="dg-foot"><p>${n?`${plural(n,'account')} ${n===1?'is':'are'} in your dashboard, each with its sources, the firms on its health plan and a written play.`:'No accounts are in your dashboard this week.'}</p><p>Mark any account that turns into a meeting, and we will rank similar companies higher.</p></div></div>`}
$('v-dig').addEventListener('click',e=>{const b=e.target.closest('[data-open]');if(b)openAccount(+b.dataset.open)});

/* ---- settings and the account (only for a signed-in login: api/me) ---- */
function smode(){$('smode').textContent=mode==='team'?'Statuses are shared with everyone on your team who opens this dashboard. Each change shows who made it, and outcomes feed next week\'s ranking.':'Statuses are saved in this browser only. Ask us for your team sign-in to share them.';
 $('byf').hidden=!(mode==='team'&&!ME)}
const byIn=$('by');byIn.value=me;byIn.onchange=()=>{me=byIn.value.trim().slice(0,40);try{localStorage.setItem('pipeline-by',me)}catch(e){}};
/* signed out on the server (another tab, a password reset, 30 days): back to the sign-in page, then here again */
const signInAgain=(wait=1800)=>setTimeout(()=>location.assign('/login?next='+encodeURIComponent(location.pathname)),wait);
addEventListener('pageshow',e=>{if(e.persisted&&ME)fetch('api/me',{credentials:'same-origin',cache:'no-store'}).then(r=>{if(r.status===401)signInAgain(0)}).catch(()=>{})});
const initials=s=>String(s||'').trim().split(/[\s@._-]+/).map(w=>w.replace(/[^\p{L}\p{N}]/gu,'')).filter(Boolean).slice(0,2).map(w=>[...w][0].toUpperCase()).join('')||'?';
function showAccount(){const nm=ME.name||ME.email;$('acct').hidden=false;$('av').textContent=initials(ME.name||ME.email);$('acct-n').textContent=nm;$('acct-b').setAttribute('aria-label','Account: '+nm);$('m-n').textContent=nm;$('m-e').textContent=ME.email;
 $('s-acct').hidden=false;$('me-n').textContent=ME.name||'Not set';$('me-e').textContent=ME.email;$('pw-u').value=ME.email;smode()}
$('acct-b').onclick=()=>setPop($('acct-b'),$('acct-m'),$('acct-m').hidden);
$('m-set').onclick=()=>{closePops(false);show('set');$('sa-h').scrollIntoView({block:'start'})};
$('m-help').onclick=()=>{closePops(false);show('help')};
async function signOut(){try{const r=await fetch('/logout',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json',Accept:'application/json'},body:'{}'});
  if(r.ok||r.redirected){let next='/login?out=1';if((r.headers.get('content-type')||'').includes('application/json')){const j=await r.json().catch(()=>null);if(j&&typeof j.next==='string'&&/^\/[^/\\]/.test(j.next))next=j.next}
   else if(r.redirected){try{const u=new URL(r.url);if(u.origin===location.origin)next=u.pathname+u.search}catch(e){}}location.assign(next);return}}catch(e){}
 toast('Could not sign out. Check your connection and try again.',true)}
$('m-out').onclick=signOut;$('so2').onclick=signOut;
function pwMsg(m,ok){const el=$('pw-m');el.className='msg '+(ok?'ok':'err');el.innerHTML=m?(ok?IC.check:IC.alert)+'<span>'+esc(m)+'</span>':'';if(!m)el.className='msg'}
$('pwf').addEventListener('submit',async e=>{e.preventDefault();if(!ME)return;const cur=$('pw-c').value,nw=$('pw-n').value,re=$('pw-r').value,go=$('pw-go');
 const bad=!cur?'Type your current password.':nw.length<12?'Your new password needs at least 12 characters.':nw.trim().toLowerCase()===ME.email.toLowerCase()?'Your new password cannot be your email address.':nw===cur?'Your new password must be different from the current one.':nw!==re?'The two new passwords do not match.':'';
 if(bad){pwMsg(bad);(!cur?$('pw-c'):nw!==re&&nw.length>=12&&nw!==cur?$('pw-r'):$('pw-n')).focus();return}
 go.disabled=true;go.textContent='Updating';pwMsg('');
 try{const r=await fetch('api/password',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify({current:cur,new:nw})});
  const j=(r.headers.get('content-type')||'').includes('application/json')?await r.json().catch(()=>null):null;
  if(r.ok){$('pwf').reset();$('pw-u').value=ME.email;pwMsg('Password updated. Any other browsers signed in to your account were signed out.',true)}
  else if(r.status===401){pwMsg('You are signed out. Taking you to the sign-in page.');signInAgain()}
  else pwMsg(j&&typeof j.error==='string'&&j.error.length<300?j.error:'Not changed: the server refused the request. Try again.')}
 catch(err){pwMsg('Not changed: the request could not reach the server. Check your connection and try again.')}
 go.disabled=false;go.textContent='Update password'});

/* ---- help: messages with the Indux team (served only), common questions, plan and team ----
   A message shows at once and says "Sending"; if the server refuses it, it stays in the thread marked "Not sent" with
   Try again, and the text goes back into the box. Team replies are signed "Indux Studio", never a person. */
const KN={question:'A question',account:'An account looks wrong',login:'Add a colleague',change:'Change what we watch',billing:'Plan or billing'};
let MSG=[],kind='question',tmpN=0,EMAIL=C.support_email||'';
const stamp=s=>{const d=new Date(s);if(isNaN(d))return'';const t=d.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'});
 return d.toDateString()===new Date().toDateString()?t:d.toLocaleDateString('en-US',{month:'short',day:'numeric'})+', '+t};
function bubble(m){const st=m.failed?' failed':m.pending?' sending':'';
 return`<div class="mb ${m.from_team?'them':'me'}${st}${m.fresh?' in':''}"><div class="mb-h"><b>${m.from_team?'Indux Studio':esc(m.by||'You')}</b><time datetime="${esc(m.at||'')}">${m.pending||m.failed?'':esc(stamp(m.at))}</time></div>
 ${m.account?`<span class="mb-a">${IC.flag}${esc(m.account)}</span>`:''}<p>${esc(m.body)}</p>${m.pending?'<span class="mb-s">Sending</span>':''}
 ${m.failed?`<span class="mb-s">Not sent. <button type="button" class="linkbtn" data-retry="${esc(m.id)}">Try again</button></span>`:''}</div>`}
function renderThread(){const T=$('thread');
 T.innerHTML=MSG.length?MSG.map(bubble).join(''):'<p class="empty-t">No messages yet. Ask us anything: a question about an account, a login for a colleague, or a change to what we watch. We answer here.</p>';
 MSG.forEach(m=>{delete m.fresh});T.scrollTop=T.scrollHeight}
const HOLD={account:'What looks wrong? For example, the company was sold, or a date is off.',login:'Their name and work email.',change:'What should we watch, or stop watching?',billing:'Your question about your plan.'};
function setKind(k){kind=KN[k]?k:'question';$('kinds').querySelectorAll('input').forEach(x=>x.checked=x.value===kind);$('acc-pick').hidden=kind!=='account';$('m-body').placeholder=HOLD[kind]||'Write your message'}
$('kinds').innerHTML=Object.entries(KN).map(([k,v])=>`<label><input type="radio" name="kind" value="${k}"${k==='question'?' checked':''}>${esc(v)}</label>`).join('');
$('kinds').addEventListener('change',e=>{if(e.target.name==='kind')setKind(e.target.value)});
$('m-acc').innerHTML='<option value="">Pick an account</option>'+A.slice().sort((x,y)=>String(x.name).localeCompare(String(y.name))).map(a=>`<option value="${esc(a.ein)}">${esc(a.name)}</option>`).join('');
function errM(m){const el=$('m-err');el.className='msg'+(m?' err':'');el.innerHTML=m?IC.alert+'<span>'+esc(m)+'</span>':''}
const cc=()=>{const n=$('m-body').value.length;$('m-cc').textContent=n>1700?`${2000-n} characters left`:''};
$('m-body').addEventListener('input',()=>{cc();errM('')});
async function loadMessages(){if(!live)return;
 try{const r=await fetch('api/messages',{credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json'}});
  if(r.status===401){if(ME)signInAgain();return}
  if(!r.ok||!(r.headers.get('content-type')||'').includes('application/json'))return;const j=await r.json();if(!j||!Array.isArray(j.messages))return;
  if(typeof j.email==='string')EMAIL=j.email;
  MSG=j.messages.concat(MSG.filter(m=>m.pending||m.failed));
  if(!$('v-help').hidden){renderThread();if(j.unread)markRead()}else $('help-dot').hidden=!j.unread}catch(e){}}
function markRead(){$('help-dot').hidden=true;fetch('api/messages/read',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json',Accept:'application/json'},body:'{}'}).catch(()=>{})}
async function send(m){m.pending=true;m.failed=false;renderThread();
 try{const r=await fetch('api/messages',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify({kind:m.kind,body:m.body,ein:m.ein||undefined})});
  const j=(r.headers.get('content-type')||'').includes('application/json')?await r.json().catch(()=>null):null;
  if(r.ok&&j&&j.message){const k=MSG.indexOf(m);if(k>=0)MSG[k]=Object.assign(j.message,{fresh:true});renderThread();pulse($('thread').lastElementChild);return true}
  m.pending=false;m.failed=true;renderThread();
  if(r.status===401&&ME){errM('You are signed out. Taking you to the sign-in page.');signInAgain();return false}
  errM(j&&typeof j.error==='string'&&j.error.length<300?j.error:'Not sent: the server refused it. Try again.');return false}
 catch(e){m.pending=false;m.failed=true;renderThread();errM('Not sent: the message could not reach us. Check your connection, then try again.');return false}}
$('compose').addEventListener('submit',async e=>{e.preventDefault();const body=$('m-body').value.trim(),ein=kind==='account'?$('m-acc').value:'';
 if(kind==='account'&&!ein){errM('Pick the account the message is about.');$('m-acc').focus();return}
 if(!body){errM('Write your message first.');$('m-body').focus();return}
 const a=ein?BY.get(ein):null,m={id:'tmp'+(++tmpN),kind,body,ein,account:a?a.name:null,from_team:false,by:ME?(ME.name||ME.email):'You',at:new Date().toISOString(),fresh:true};
 MSG.push(m);$('m-body').value='';cc();errM('');
 if(await send(m)){if(kind!=='question')setKind('question')}else if(!$('m-body').value){$('m-body').value=body;cc()}});
$('thread').addEventListener('click',e=>{const b=e.target.closest('[data-retry]');if(!b)return;const m=MSG.find(x=>String(x.id)===b.dataset.retry);if(m)send(m)});
function renderHelp(){if(!live){$('compose').hidden=true;$('thread').hidden=true;const o=$('m-off');o.hidden=false;
  o.innerHTML=(DEMO?'This is a sample, so there is no message thread yet. Clients write to us here and we answer in the same place.':'Messages work in your online dashboard.')+(EMAIL?` ${DEMO?'For now, email':'You can also email'} us at <a href="mailto:${esc(EMAIL)}">${esc(EMAIL)}</a>.`:'');return}
 renderThread();if(!$('help-dot').hidden)markRead();loadMessages()}
function report(a){show('help');setKind('account');$('m-acc').value=a.ein;$('compose').scrollIntoView({block:'center'});$('m-body').focus({preventScroll:true});pulse($('m-body'))}
$('add-col').onclick=()=>{if(!live){if(EMAIL)location.href='mailto:'+EMAIL;return}setKind('login');$('compose').scrollIntoView({block:'center'});$('m-body').focus({preventScroll:true});pulse($('m-body'))};
async function loadTeam(){try{const r=await fetch('api/team',{credentials:'same-origin',headers:{Accept:'application/json'}});if(!r.ok)return;const j=await r.json();const T=arr(j&&j.team);
 $('team').innerHTML=T.length?T.map(u=>`<li><b>${esc(u.name||u.email)}</b><span>${u.name?esc(u.email):''}</span></li>`).join(''):'<li class="muted">No logins yet.</li>'}catch(e){}}

/* ---- settings: connect your tools (Slack, the data feed). Signed-in logins only (api/integrations). ---- */
const INT_ERR='Could not save. Check your connection and try again.';
function paintInt(j){if(!j)return;const sl=j.slack||{},fd=j.feed||{};
 $('sl-st').textContent=sl.on?'Connected':'Off';$('sl-st').classList.toggle('on',!!sl.on);$('sl-off').hidden=!!sl.on;$('sl-on').hidden=!sl.on;
 $('sl-hint').textContent=sl.on?`Posting to ${sl.hint}${sl.since?' since '+fd_(sl.since):''}.`:'';
 $('fd-st').textContent=fd.on?'On':'Off';$('fd-st').classList.toggle('on',!!fd.on);$('fd-off').hidden=!!fd.on;$('fd-yes').hidden=!fd.on;
 if(fd.on){$('fd-csv').value=fd.csv||'';$('fd-json').value=fd.json||''}}
const fd_=s=>fd(String(s||'').slice(0,10));
async function intCall(body,btn){if(btn)btn.disabled=true;
 try{const r=await fetch('api/integrations',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify(body)});
  const j=(r.headers.get('content-type')||'').includes('application/json')?await r.json().catch(()=>null):null;
  if(r.status===401){signInAgain();throw new Error('You are signed out. Taking you to the sign-in page.')}
  if(!r.ok)throw new Error(j&&typeof j.error==='string'&&j.error.length<300?j.error:INT_ERR);
  paintInt(j);return j}
 finally{if(btn)btn.disabled=false}}
function intMsg(id,m,ok){const el=$(id);el.className='msg'+(m?(ok?' ok':' err'):'');el.innerHTML=m?(ok?IC.check:IC.alert)+'<span>'+esc(m)+'</span>':''}
async function loadInt(){try{const r=await fetch('api/integrations',{credentials:'same-origin',headers:{Accept:'application/json'}});if(!r.ok)return;paintInt(await r.json());$('s-int').hidden=false}catch(e){}}
$('sl-save').onclick=async()=>{const u=$('sl-url').value.trim();intMsg('#sl-m'.slice(1),'');
 if(!/^https:\/\/hooks\.slack\.com\/services\//.test(u)){intMsg('sl-m','Paste a Slack incoming webhook address: it starts with https://hooks.slack.com/services/');$('sl-url').focus();return}
 try{await intCall({action:'slack_save',url:u},$('sl-save'));$('sl-url').value='';toast('Slack connected.');pulse($('sl-st'))}catch(e){intMsg('sl-m',e.message)}};
$('sl-test').onclick=async()=>{intMsg('sl-m2','');try{await intCall({action:'slack_test'},$('sl-test'));intMsg('sl-m2','Test sent. Check your Slack channel.',true)}catch(e){intMsg('sl-m2',e.message)}};
$('sl-x').onclick=async()=>{try{await intCall({action:'slack_off'},$('sl-x'));toast('Slack disconnected.')}catch(e){toast(e.message,true)}};
$('fd-on').onclick=async()=>{try{await intCall({action:'feed_on'},$('fd-on'));toast('Feed link made.');pulse($('fd-st'))}catch(e){toast(e.message,true)}};
$('fd-new').onclick=async()=>{try{await intCall({action:'feed_new'},$('fd-new'));toast('New link made. The old one no longer works.');pulse($('fd-csv'))}catch(e){toast(e.message,true)}};
$('fd-x').onclick=async()=>{try{await intCall({action:'feed_off'},$('fd-x'));toast('Feed turned off. Its link no longer works.')}catch(e){toast(e.message,true)}};
document.querySelectorAll('[data-copy]').forEach(b=>b.onclick=()=>{const v=$(b.dataset.copy).value;if(!v)return;
 (navigator.clipboard?navigator.clipboard.writeText(v):Promise.reject()).then(()=>{toast('Link copied.');pulse(b)}).catch(()=>{$(b.dataset.copy).select();toast('Select the link and copy it by hand.',true)})});
$('crm-ask').onclick=()=>{show('help');setKind('change');$('m-body').value='We use this CRM: ';$('compose').scrollIntoView({block:'center'});$('m-body').focus()};

/* ---- header, numbers and footers ---- */
(function header(){const n=A.length,st=statsHTML(weekStats(A));
 if(D.generated)$('upd').textContent='Updated '+fd(D.generated);
 const tn=$('tab-n');tn.hidden=!n;tn.textContent=n;
 $('wk-e').textContent=D.generated?'Week of '+fdLong(D.generated):'This week';$('wk-h').textContent=title(n);
 const s=$('wk-s');s.style.setProperty('--n',st.n);s.innerHTML=st.html;
 if(D.preview){const b=$('banner');b.hidden=false;b.textContent='Team preview: this includes accounts still in review. Do not send it to the client.'}
 const asof=D.data_as_of&&typeof D.data_as_of==='object'?Object.entries(D.data_as_of).filter(([k,v])=>v):[];
 $('asof').innerHTML=(asof.length?'Data as of: '+asof.map(([k,v])=>`${esc(k)} ${fd(v)}`).join(' · ')+'. ':'')+`Every fact links to its public source. ${esc(C.product_name)} by Indux Studio.`;
 $('asof2').innerHTML=asof.length?`<span class="lbl">Latest data</span><dl>${asof.map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${fd(v)}</dd></div>`).join('')}</dl>`:'';})();
smode();render();
/* a demo link: say who the sample is for and offer the next step; each button tells us it was pressed */
if(DEMO){
 const mail=(subj,body)=>'mailto:'+EMAIL+'?subject='+encodeURIComponent(subj)+'&body='+encodeURIComponent(body);
 const links=to=>{$('cta-p').href=mail('Pilot'+(to?' for '+to:''),'Hi Indux Studio team,\n\nWe looked at the sample'+(to?' for '+to:'')+' and would like a list like this every Monday. How does a pilot month work?\n\n');
  $('cta-q').href=mail('Question about the sample'+(to?' for '+to:''),'Hi Indux Studio team,\n\n');const m=$('cta-m');m.textContent=EMAIL;m.href='mailto:'+EMAIL};
 const tell=w=>{try{fetch('api/cta',{method:'POST',credentials:'same-origin',keepalive:true,headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify({which:w})})}catch(e){}};
 $('cta-p').addEventListener('click',()=>tell('pilot'));$('cta-q').addEventListener('click',()=>tell('question'));
 links('');$('cta').hidden=false;document.body.classList.add('has-cta');
 fetch('api/demo',{credentials:'same-origin',headers:{Accept:'application/json'}}).then(r=>r.ok?r.json():null).then(j=>{if(!j)return;
  const to=typeof j.to==='string'?j.to.slice(0,80):'';if(typeof j.email==='string'&&j.email)EMAIL=j.email;
  if(to)$('cta-t').textContent='A sample built for '+to;links(to);
  const lead=typeof j.lead==='string'?j.lead:'',a=lead&&A.find(x=>x.ein===lead);
  if(a){LEAD=lead;sel=a.i;render()}}).catch(()=>{});
}
if(live){fetch('api/status',{credentials:'same-origin',headers:{Accept:'application/json'}}).then(r=>r.ok&&(r.headers.get('content-type')||'').includes('application/json')?r.json():null).then(j=>{
 if(!j||typeof j!=='object'||Array.isArray(j))return;mode='team';const S=seed();ST={};
 Object.entries(j).forEach(([k,v])=>{if(v&&valid(v.status))ST[k]={status:v.status,at:String(v.at||''),by:v.by?String(v.by).slice(0,60):null}});
 Object.entries(S).forEach(([k,v])=>{const l=ST[k];if(!l||(v.at&&(!l.at||v.at>l.at)))ST[k]=v});smode();A.forEach(paint)}).catch(()=>{});
 fetch('api/me',{credentials:'same-origin',headers:{Accept:'application/json'}}).then(r=>r.ok&&(r.headers.get('content-type')||'').includes('application/json')?r.json():null).then(j=>{
 if(!j||typeof j!=='object'||typeof j.email!=='string'||!j.email)return;ME={email:j.email.slice(0,254),name:typeof j.name==='string'?j.name.slice(0,80):''};showAccount();loadTeam();loadInt()}).catch(()=>{});
 loadMessages();setInterval(()=>{if(document.visibilityState==='visible')loadMessages()},60000)}
</script></body></html>'''


def build(slug, preview=False):
    try:
        cfg = load_client(slug)
    except ConfigError as e:
        sys.exit(f'dashboard: {e}')
    O = OUT / slug / 'preview' if preview else OUT / slug
    data = json.loads((O / 'accounts.json').read_text(encoding='utf-8'))
    if bool(data.get('preview')) != preview:
        if not preview:
            sys.exit(f'dashboard: {O / "accounts.json"} is a team preview (it holds accounts still in review), so no client '
                     f'dashboard was built. Run client_run.py {slug} (without --preview) first; previews go to out/{slug}/preview/.')
        sys.exit(f'dashboard: {O / "accounts.json"} is not a preview run; run client_run.py {slug} --preview first.')
    digest = (O / 'digest.html').read_text(encoding='utf-8') if (O / 'digest.html').exists() else ''
    D = O / 'dashboard'; D.mkdir(parents=True, exist_ok=True)
    (D / 'favicon.svg').write_text((BRAND / 'icon.svg').read_text())

    rr = data.get('require_reviews')
    if isinstance(rr, int) and rr >= 2: checks = f'Every account is checked by {rr} independent reviewers before it reaches you.'
    elif rr == 1: checks = 'Every account is checked by a reviewer before it reaches you.'
    else: checks = 'Anything marked "needs check" is still in review.'
    refs, learned = data.get('reference_customers') or 0, data.get('learned_customers') or 0
    if refs or learned:   # the two counts are separate: learned accounts are not among the references you sent
        ref_txt = ' and '.join(x for x in (f'{refs} you sent us' if refs else '', f'{learned} learned from accounts you marked Meeting or Won'
                                           if learned else '') if x) + '.'
        ref_txt = ref_txt[0].upper() + ref_txt[1:]
    else:
        ref_txt = f'None yet. Send us 10 to 20 of your best customers and {PRODUCT_NAME} scores every account against them.'
    watch = ''.join(f'<li><span>{html.escape((lambda s: s[0].upper() + s[1:])(SIG_LABELS.get(s, SIGNAL_TYPES.get(s, s))))}</span>'
                    f'<span class="src">{html.escape(SIG_SOURCES.get(s.split("_")[0], ""))}</span></li>' for s in cfg['signals'])
    statuses = ''.join(f'<li><span class="st s-{re.sub(r"[^a-z]+", "-", s.lower())}">{html.escape(s)}</span><span>{html.escape(STATUS_HELP.get(s, ""))}</span></li>'
                       for s in STATUSES)
    sup = [s for s in STATUSES if s in cfg['suppress']]
    suppress = (f'{" and ".join(sup)} take the account off your list until a newer signal brings it back.' if sup else
                'Every account stays on your list whatever its status.')
    faq = ''.join(f'<details><summary>{html.escape(q)}</summary><p>{html.escape(a.replace("{checks}", checks))}</p></details>' for q, a in FAQ)
    started = cfg.get('plan_started') or ''
    try: started_txt = datetime.date.fromisoformat(started).strftime('%B %-d, %Y') if started else 'Not started yet'
    except ValueError: started_txt = 'Not started yet'
    conf = dict(product_name=PRODUCT_NAME, client=cfg['name'], slug=slug, statuses=STATUSES, play=cfg['play'], signal_labels=SIGNAL_TYPES,
                support_email=SUPPORT_EMAIL,
                warn=any(t.startswith('warn') for t in cfg['signals']), targets=cfg['targets'],
                digest=digest_model(digest))
    subs = {
        '__CONF__': safe_json(conf), '__DATA__': safe_json(data), '__LOGO__': logo_svg(),
        '__PRODUCT_NAME__': html.escape(PRODUCT_NAME), '__CLIENT__': html.escape(cfg['name']), '__PRODUCT__': html.escape(cfg.get('product') or ''),
        '__WATCH__': watch, '__STATUS_LIST__': statuses, '__SUPPRESS__': html.escape(suppress), '__REFS_N__': str(refs + learned),
        '__REFS__': html.escape(ref_txt), '__CHECKS__': html.escape(checks), '__RUN__': 'preview' if preview else 'client', **ICONS,
        '__FAQ__': faq, '__PLAN__': html.escape(PLANS.get(cfg.get('plan'), 'Sample')), '__PLAN_START__': html.escape(started_txt),
        '__EMAIL__': html.escape(SUPPORT_EMAIL),
    }
    # The page's own policy (it holds when the file is opened directly, too): only its one inline script runs, by hash, so
    # markup that ever slipped past esc() could not run code (no inline event handlers, no javascript: URLs, no new scripts).
    head_t, rest = HTML.split('<script>', 1)
    script_t, tail_t = rest.split('</script>', 1)
    def render(conf):
        subs['__CONF__'], subs['__CSP__'] = safe_json(conf), ''
        pat = re.compile('|'.join(map(re.escape, subs)))
        def fill(t): return pat.sub(lambda m: subs[m.group(0)], t)   # one pass: a placeholder-like string in the data is never substituted
        script = fill(script_t)
        subs['__CSP__'] = (f"script-src 'sha256-{base64.b64encode(hashlib.sha256(script.encode('utf-8')).digest()).decode()}'; "
                           "object-src 'none'; base-uri 'none'; form-action 'none'")
        return fill(head_t) + '<script>' + script + '</script>' + fill(tail_t)
    page = render(conf)
    (D / 'index.html').write_text(page, encoding='utf-8')
    # the same page for a prospect's demo link (serve.py /d/<token>/, demo.py): no account, no message thread, and a bar
    # that says who the sample is for with two buttons. Never built from a team preview.
    if not preview: (D / 'demo.html').write_text(render(dict(conf, demo=True)), encoding='utf-8')
    else: (D / 'demo.html').unlink(missing_ok=True)
    return D / 'index.html', page


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--preview']
    if len(args) != 1 or args[0].startswith('-'): sys.exit('usage: python3 dashboard.py <client slug> [--preview]')
    path, page = build(args[0], preview='--preview' in sys.argv[1:])
    print('dashboard', path, len(page), 'bytes | dashes', sum(ch in '\u2013\u2014' for ch in page))
