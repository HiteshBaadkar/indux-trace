# Engine internals

The engine behind **Indux Pipeline**. Its code name is **tracer**: the folder, `tracer.db`, the scripts and the `TRACER_*` settings keep that name. Text a client sees takes its name from `common.PRODUCT_NAME`.

Python 3.12 or newer, standard library only. Each script owns one step and can be re-run on its own. The engine keeps three stores:
- `tracer.db`: the company graph and every event. Rebuilt by the scripts.
- `private/state.db`: client statuses, delivery history and source runs. **It can't be rebuilt.** Back it up.
- `private/ledger.csv`: every reviewer verdict. Append-only.

Updated December 13, 2026, from the code. The overview and the to-do list are in `../HANDOFF.md`.

## Pipeline

```
DOL Form 5500 zips --> data/build_history.py --> data/hist/<year>.json ---------------------+
                                                                                            |
State WARN sites --> warn_fetch.py --> cache/warn/<st>/ --> warn_states/<st>.parse() ------+--> build_graph.py --> tracer.db
                     (warn_states/<st>.fetch())                                             |   company, plan, firm, site, label,
                                                                                            |   warn_* and plan_* events
SEC EDGAR full-text search --> sec_events.py ------------------------------------------------+--> sec_* events, linked by EIN
Trade-press RSS (11 feeds) --> rss_events.py ------------------------------------------------+--> rss_item + news_* events

tracer.db + clients/<slug>.json + private/ledger.csv + private/state.db (statuses, deliveries)
   |
   +--> client_run.py <slug> --> out/<slug>/ accounts.json, review_queue.json, CRM CSV, digest.html / .txt / .eml
           |
           +--> dashboard.py <slug> --> out/<slug>/dashboard/index.html --> serve.py --> statuses into state.db
           +--> review.py packet <slug> --> out/<slug>/review/ --> two reviewers --> review.py record --> ledger.csv
   feedback.py <slug> <crm.csv> --> statuses into state.db
   pilot_report.py <slug> --> out/<slug>/pilot_report.html and .md

run_week.py: rss_events, sec_events, warn_fetch, build_graph, then per client client_run --deliver, dashboard,
             review packet, then out/health_<date>.md
```

Things to know about the order:
- `build_graph.py` clears only what it owns: `company`, `plan`, `firm`, `site`, `edge`, `label`, and the `warn_*` and `plan_*` events. SEC events, news events and the stored RSS items survive a rebuild, because old feed items can't be fetched again. It also re-attaches CIK and ticker from the SEC events.
- `rss_events.py` and `sec_events.py` match against the companies already in `tracer.db`. `run_week.py` runs them before `build_graph.py`. That works because EINs don't change between builds. **On a brand-new database, run `build_graph.py` once first.** Otherwise news matches nothing and every SEC event is stored as "not in 5500 graph".
- `build_graph.py` uses no network. It reads whatever `warn_fetch.py` last saved.

## The graph: `tracer.db` (`common.SCHEMA`)

| Table | Key columns |
|---|---|
| `company` | ein (PK), name, norm, city, state, zip, naics, people (participants on the chosen plan), people_prev, cik, ticker |
| `plan` | key `EIN-PN` (PK), ein, year, participants, active, plan_year_begin, fund (funding label), medical (JSON list of insurers), stoploss ([carrier, from, to, premium 9a+10a, persons covered, claims paid, also-health flag]), final, union_flag |
| `firm` | plan_key, name, comp (dollars paid), city, state. Up to five per plan |
| `site` | ein, address, county, source (`WARN` for California, `WARN <ST>` for other states) |
| `event` | id, ein, date (filed or reported), effective, type, strength 0 to 1, title, detail (JSON), source, url, confidence, flags. Unique on (ein, type, date, title) |
| `label` | kind (`warn_match`, `plan`, `company`), key, verdict (`wrong`, `ended`, `not_medical`, `merged`, `review`), reason, source |
| `rss_item` | link (PK), feed, title, summary, date. Made by `rss_events.py` |
| `edge` | Created and cleared, not used yet |

What goes in `event.ein`:
- a 9-digit EIN: an employer in the graph, or an SEC filer whose EDGAR EIN isn't in the graph (confidence `not in 5500 graph`);
- `warn:<NORM>`: a WARN notice no employer matched (the filer's normalised name);
- `cik:<CIK>`: an SEC filer with no EIN on EDGAR.

`client_run.py` builds accounts only from EINs in `company`, plus `warn:` notices when a client asks for them (`include_unmatched`).

`norm()` uppercases a name, drops anything after "DBA", strips punctuation and removes legal words (INC, LLC, CORP, THE...). All name matching uses it.

## Client state: `private/state.db` (`common.STATE_SCHEMA`)

Kept apart from the graph so `tracer.db` can always be rebuilt. Client-confidential, never committed. `TRACER_STATE_DB` moves it.

| Table | Columns | Written by |
|---|---|---|
| `status` | id, client, ein, name, status, by, at (UTC), note, source (`dashboard` or `csv`) | `serve.py`, `feedback.py`. One row per change; the latest row per account wins |
| `delivery` | client, run (the day), ein, name, score, rank, kind (`new`, `updated`, `repeat`), events (JSON list of event keys). PK (client, run, ein) | `client_run.py --deliver` |
| `source_run` | id, source (`News RSS`, `SEC 8-K`, `WARN <ST>`), ran (UTC), ok, rows, newest record date, note | `common.log_source()` from `rss_events.py`, `sec_events.py`, `warn_fetch.py` |
| `status_import` | client, sha256, file, at, by, rows, imported. PK (client, sha256) | `feedback.py`, so the same file is never imported twice |

Statuses are `common.STATUSES`: New, Contacted, Meeting, Won, Not a fit.

## The review ledger: `private/ledger.csv`

Columns (`common.LEDGER_COLUMNS`): key, ein, company, item, reviewer, verdict, note, at.

Each item a reviewer can check has a key:
- `E:<12 hex>`: one event, the fact and its match to this company. It is `common.ekey(ein, type, date, title)`, a hash, so it survives graph rebuilds. **If a reader changes an event's title or date, the key changes and that event needs reviewing again.**
- `P:<plan key>:<year>`: the Form 5500 plan facts shown (participants, plan year start, funding label, firms).

Verdicts are `ok`, `wrong` or `unsure`. For each key and reviewer, the latest verdict wins (newest `at`, then the later line). Reviewer names ignore case. Only `review.py record` writes the file. It checks the whole file first and writes nothing if any row is bad. A `wrong` or `unsure` verdict needs a note.

The ledger is never committed: the repo is public and the ledger lists the companies in each client's slate. Back it up with `private/state.db`.

## Event types and strength

| Type | Strength | From |
|---|---|---|
| `warn_closure` / `warn_layoff` / temporary of either | 1.0 / 0.8 / 0.3 | WARN readers, via `build_graph.py` |
| `sec_restructuring` (8-K 2.05) / `sec_bankruptcy` (1.03) / `sec_acquisition` (2.01) | 0.9 / 0.9 / 0.6 | `sec_events.py` |
| `news_bankruptcy` / `news_layoff` / `news_closure` / `news_acquisition` | 0.8 / 0.7 / 0.7 / 0.5 | `rss_events.py` |
| `news_funding` / `news_leadership` | 0.4 / 0.3 | Only `news_events.py` (GDELT), which is not in the weekly run |
| `plan_growth` / `plan_shrink` | 0.4 | `build_graph.py`: 25% or more change in plan size between the two Form 5500 years |

`common.SIGNAL_TYPES` lists every type a client config may ask for, with a plain label. A WARN event marked "wrong company" gets strength 0.

## WARN: one reader per state

Readers live in `warn_states/<st>.py`. Ten exist: CA, IL, IN, NC, NJ, NY, PA, TX, VA, WA. `warn_states/__init__.py` holds the contract and the shared helpers. `readers()` loads every two-letter module. `TRACER_WARN_STATES=CA,TX` limits the set. A reader that fails to load is skipped and reported, and the others carry on.

### The reader contract

```
STATE  = 'TX'
SOURCE = 'Texas Workforce Commission WARN notices'   # cited as each event's source
PAGE   = 'https://...'                               # public page where a person can check a notice
def fetch(dest): ...   # download the raw files into dest (cache/warn/<st>/). Network only here
def parse(dest): ...   # read dest, no network, return every notice as rows made with row(...)
```

Each row has exactly these keys: `state`, `company` (as published), `notice_date`, `effective_date` (`YYYY-MM-DD` or None), `count` (int or None), `kind`, `address`, `city`, `county`, `url` (the notice's own link, else `PAGE`).

`kind` contains `Closure` for a closure (anything else is a layoff) and `Temporary` when the state says so. Examples: `Layoff Permanent`, `Closure Temporary`, `Layoff`.

Fetching must be polite:
- use `download()`: the generic user agent in `common.UA` and a pause after each request;
- no browser spoofing;
- stop at any bot check, CAPTCHA or login page by raising `Blocked`. `download()` raises it when it sees one.

`warn_fetch.py` runs each `fetch()`, then `parse()`, and logs the run with `log_source('WARN <ST>', ...)`. A state that fails keeps its last good files.

### What `build_graph.py` does with the rows

- Rows that break the contract are dropped and counted (`warn_states.check()`). A reader whose `parse()` raises is skipped.
- **Date window.** A notice is kept when its notice date (or its effective date, when there is no notice date) is at most 400 days before today, or its effective date is still ahead. A row with neither date is dropped.
- **No notice date** (NJ, PA): the event is dated by its effective date, and `detail.date_is` is `effective`.
- **Count.** None is stored as 0. `detail.count` 0 means the state gave no number.
- **Match.** The filer name loses anything in "(...)" and anything after " - " ("Federal Express Corporation - Gardena"). Then `norm()` must equal an employer's `norm` exactly. Two employers with the same name: the larger plan wins.
- **Type and title.** `warn_closure` when kind contains "Closure", else `warn_layoff`. Title: `WARN: {count} {kind lower case} at {address, first 60 characters}`. Clients read the count, kind and address a reader returns.
- **Detail** keeps count, kind, address, county, filer, state, city (and `date_is` when set).
- **Unmatched notices** are kept as events under ein `warn:<NORM>`, confidence `unmatched`, with no site row.
- **Duplicates.** The same employer, dates, address and count in one state is kept once.
- A matched notice adds a `site` row.

Flags. A flag that starts with `check:` is soft; every other flag is hard.
- Hard: `wrong company (reviewer label)` (from `LABELS` and `bad_filers` in `build_graph.py`, in every state).
- Hard: `temporary`.
- Hard: `layoff larger than plan: check match` (more than 1.5 times the plan's participants).
- Soft: `check: one-word name matched outside <State>`, for a one-word name matched to an employer that files in another state.

Client runs drop an event with a hard flag and keep a soft one, shown as "needs check". Known gap: an event whose flags start with a soft flag still gets through, even when a hard one follows (Known issues in `../HANDOFF.md`).

Confidence grades:
- `verified`: the employer is in the reviewed set (`verified` in `build_graph.py`) **and** the notice is from California (`VERIFIED_IN`). The December 8 reviewers checked California notices only.
- `high`: the employer files its Form 5500 in the notice's state.
- `medium`: it files in another state.
- `needs check`: a soft flag only.
- `low`: any hard flag.
- `unmatched`: no employer.

Kinds that are neither a plain layoff nor a plain closure follow the same rule. "Possible Closure" (IL, IN) contains "Closure", so it becomes a `warn_closure` event and the client sentence says "closing". "Relocation" (CA), "Transfer" and "Reduction in Hours" (IN) become `warn_layoff`. The title keeps the state's own words. One IL notice and two CA notices in the December 13 build are like this. Treat them with care in review.

### What each state publishes

December 13, 2026 build: 5,873 rows read, 1,849 in the window, 809 matched to 322 employers, 1,036 unmatched, 85 flagged.

| State | Source and format | Notice date | Kind | Notes |
|---|---|---|---|---|
| CA | EDD WARN report, one .xlsx since July 1 | Notice Date | as published (`Layoff Permanent`) | Falls back to `warn/raw/warn_report1.xlsx` until the first fetch. `build_graph.py path.xlsx` reads given reports instead |
| IL | DCEO monthly .xlsx reports, via Illinois workNet (13 newest) | WARN received date | from Type of Event and Type of Layoff | Supplements count only when they add workers. The oldest reports carry contact names; the reader never reads those columns |
| IN | DWD "Current WARNs" HTML table | Notice Date | CL, LO, TR, RH codes | Fails from Dubai (connection reset). in.gov asks crawlers to visit between 00:00 and 12:00 GMT. Transfer and Reduction in Hours become layoff events: decide before IN goes live |
| NC | Commerce WARN summary CSV, this year and last | Date Received by NC | type plus permanence | Fails from Dubai (DNS). Earlier years are PDF only |
| NJ | LWD WARN notice archive .xlsx, two newest year sheets | **None**: only the month is published | always `Layoff`: no layoff or closure field | Counts like "240 (Passaic), 417 (Bergen)" are summed |
| NY | DOL WARN dashboard, Tableau CSV export | Date of WARN Notice | Closure or Layoff, plus permanence | Keeps the latest version of amended notices. Skips rescissions |
| PA | L&I WARN Notices HTML page, two newest years | **None**: only the month is published | Closure or Layoff, plus permanence when given | Rescinded notices skipped |
| TX | TWC notices on the Texas Open Data Portal (JSON) | notice_date | always `Layoff`: no closure or permanence field | TWC's own page blocks non-US traffic. No street address: the site is the city |
| VA | Virginia Works WARN HTML table | Notice Date | Closure, else Layoff, plus permanence | Contact and union columns are dropped before the file is saved. Links each notice's PDF since 2025 |
| WA | ESD WARN database, read page by page | Received Date | Closure or Layoff, plus permanence | Reads back about 13 months (about 11 pages). Links the notice PDF when there is one |

No reader yet: FL, GA, OH, MI. Their sites block non-US traffic.

## Matching rules for SEC and news

**SEC to employer** (`sec_events.py`)
- Exact only: the EDGAR submissions file gives the filer's EIN. No name guessing.
- Each run starts 7 days before the newest filing of the last good run (else June 1, 2026). Each search covers 14 days, to stay under EDGAR's 1,000-hit page limit.
- A run with any failed request is logged as failed, so the next run doesn't skip the gap.

**News to employer** (`rss_events.py`)
- The full normalised name must appear in the **headline**. The summary is ignored for the name, because roundups mention many companies.
- One-word names need 6 or more letters and must not be dictionary words (`/usr/share/dict/words`).
- Names made only of ordinary words ("The Children's Place") count only when the headline writes them as a proper name.
- Every match is stored as `headline, verify`. Each run deletes those and matches every stored item again with the current rules.

## Funding labels (strict, tightened December 10, 2026)

| Label | Means |
|---|---|
| `stop-loss on file (self-funded, verify contract)` | Schedule A shows a stop-loss contract **and** the plan is funded from general assets or a trust. The only case we call self-funded |
| `...; shares a contract with health cover` | Same, but stop-loss sits on one contract with health cover. Flag it to confirm |
| `stop-loss line on an insurance-only plan (likely insured)` | Stop-loss is ticked but the funding boxes say insurance only: usually an experience-rated insured contract (Whirlwind Steel was one) |
| `no insured medical contract on file` | Probably self-funded with the stop-loss held outside the plan, but **don't say so** |
| `insured contract on file` | Fully insured medical on Schedule A |

Plans that filed a final return are dropped (`ended` in `build_graph.py`). So are plans refiled under a new sponsor EIN, and dental-only or vision-only plans. To overrule one plan by hand, add it to `FUND_OVERRIDE` in `build_graph.py`.

What the Form 5500 can and can't tell you (from the two Green Imaging reviews):
- **Stop-loss premium.** It's on line 9a or line **10a**. Most stop-loss premiums sit on 10a, and `data/build_history.py` reads both.
- **People covered.** "People on the plan" (`l`) counts everyone in any benefit, including life, disability and dental. For medical, use the stop-loss contract's persons covered (`sl[4]`) when it is lower and the contract is stand-alone.
- **Switching to self-funding.** A missing stop-loss contract does not mean the plan was insured: employers often hold stop-loss outside the plan, and Cigna level-funded plans file a "health" contract. Write "first stop-loss contract on its filing", never "first self-funded year".
- **Blue Cross on a self-funded plan.** It often reports the plan's whole claims as a contract, which looks like a huge "premium". Check claims against premium.
- **Short plan years.** A short year means the plan year changed. The extract prefers the full-year filing.
- **Status.** Always check ownership changes: `LAST_RPT_SPONS_NAME`, the 401(k) sponsor under the same EIN, and news. Two of the first ten Green Imaging accounts had been bought.

## Scoring (`client_run.py`, unchanged)

```
score  = 100 x (0.45 x signal + 0.35 x scale + 0.20 x fit)
signal = max over events of strength x client weight x timing, + 0.08 per extra distinct event type (cap 1)
timing = effective date still ahead: 1.0 within 90 days, else 0.7; already past: 1.0 within 30 days of the filed date,
         0.8 within 60, 0.55 within 120, else 0.3
scale  = log10(people leaving, or plan size x unknown_share) / log10(scale_top), cap 1
fit    = share of the client's reference customers matching on industry (NAICS 4) 0.30, size band 0.20, broker family 0.15,
         insurers 0.15, state 0.10, funding 0.10; neutral 0.5 when there are no references
```

"People leaving" adds up the WARN counts whose effective date is still ahead. Money (`money: "cobra"`) is people leaving x $2,378: three months of the KFF 2025 average single premium plus the 2% COBRA fee (`client_run.PER`).

Broker lists keep firms only (`is_firm()`), deduplicated by first word, at most three.

## Client config (`clients/<slug>.json`)

`clients/_template.json` documents every field. `common.load_client()` checks a config and fills the defaults. It rejects unknown fields, unknown event types, wrong types and em or en dashes in `name`, `product` and `play`, and lists every problem at once. Check one with `python3 client_run.py <slug> --check`.

| Field | Default | Meaning |
|---|---|---|
| `name` | required | Shown on the dashboard and in the digest subject |
| `signals` | required | Event types this client cares about (`common.SIGNAL_TYPES`) |
| `product` | `''` | What the client sells, shown on the dashboard |
| `money` | null | `"cobra"` adds the cover value |
| `weights` | `{}` | Per-type multiplier, e.g. acquisitions count less for When |
| `window_days` | 120 | How far back an event's date may be. An event whose effective date is still ahead always counts |
| `scale_top` | 1000 | People affected that count as full scale |
| `unknown_share` | 0.03 | Share of the plan assumed affected when the event gives no headcount |
| `states` | `[]` | Keep an account when its headquarters or a WARN site is in one of these states |
| `examples` | `[]` | Reference customers for fit, by name or 9-digit EIN |
| `max_accounts` | 25 | Size of the weekly slate. Accounts in review still take a slot |
| `play` | short play | Opening message. Placeholders `{event}`, `{leaving}`, `{company}` |
| `suppress` | Won, Not a fit | Statuses that hide an account until a newer event reopens it |
| `require_reviews` | 0 | Reviewers who must pass every item. **2 for any real client.** 0 is for internal tests |
| `include_unmatched` | false | Also build accounts from unmatched WARN notices. They always need two reviewers |

`when.json` sets `require_reviews: 2`.

## The weekly client run (`client_run.py`)

`build(slug)` does the work and writes nothing. `review.py` uses it too. `write(run)` writes the files. In order:

1. **Candidate events:** the client's signal types, strength above 0, no hard flag (every flag must be a soft `check: ...` one), dated inside the window (or effective date still ahead), and never dated after today, except NJ and PA notices, which are dated by the layoff day because those states publish no notice date. Events with a `wrong` verdict in the ledger are removed.
2. **Accounts:** one per EIN. Skipped: companies labelled `merged`, plans that filed a final return, unmatched notices unless `include_unmatched`, and accounts outside `states`.
3. **Score**, then **suppress**: an account whose latest status is in `suppress` is hidden, unless an event dated after that status reopens it.
4. **Slate:** the top `max_accounts` by score.
5. **Review gate** on each slate account (below).
6. **Delivery history** marks each account new, updated or repeat (below).

Flags: `--deliver` records the delivery. `--preview` also shows accounts still in review, marked `cleared: false`, and puts "PREVIEW, NOT FOR SENDING" in the digest subject. The two flags can't go together. `--check` only checks the config.

### Review gate

- An account's items are its events (`E:` keys) and its plan facts (`P:` key).
- It is **cleared** when every item has at least `require_reviews` `ok` verdicts from different reviewers, and the plan facts have no `wrong`.
- An unmatched notice needs two, whatever the config says.
- A `wrong` on an event removes that event before scoring; the account is rebuilt from its other events, or dropped. A `wrong` on the plan facts holds the account back.
- Accounts not cleared go to `review_queue.json` with `open_keys` (items still short of verdicts) and `blocked`. They are never recorded as delivered.
- The client sees "needs check" on an account with an open reviewer label, an unmatched notice, or a weak match (`needs check`, `low`, `headline, verify`) that fewer than two reviewers have passed.

`review.py`:
- `packet <slug> [--all]` writes `out/<slug>/review/packet_<date>.md` and `verdicts_template.csv`. Only the items still open; `--all` gives every item. The packet is blind: it shows no earlier verdicts.
- `record <file.csv> --reviewer NAME` appends one reviewer's sheet to the ledger.
- `status <slug>` lists cleared and pending accounts, and what each one still needs.

How to check each kind of claim: `verify/REVIEW_GUIDE.md`.

### Delivery history

- `--deliver` writes one `delivery` row per cleared account, with its rank and the keys of the events shown. The run id is the day (`TRACER_TODAY` or today). Rerunning the same day replaces that day's rows.
- The next run compares with deliveries before today:
  - `new`: never delivered;
  - `updated`: delivered before, but has an event that wasn't in its last delivery;
  - `repeat`: nothing new.
- The digest lists **New this week** and **Still open** (updated accounts, new signal first). Repeat accounts stay in the dashboard and the count.
- `pilot_report.py` reads the same table. Use `run_week.py --dry-run` until a client really receives the digest, so the history stays true.

### Statuses and learning

- Statuses come from the `status` table, latest per account. Statuses dated more than a day after today are ignored, so a replay sees only what was known then.
- They come from three places:
  - the dashboard served by `serve.py` (source `dashboard`);
  - `feedback.py` imports from a CRM or dashboard CSV (source `csv`). It maps HubSpot, Salesforce and Pipedrive stages, never imports "New", and never imports the same file twice;
  - a dashboard opened as a file keeps statuses in that browser only (localStorage). They never reach the engine.
- **Learning:** accounts the client moved to Meeting or Won join the fit reference set (`learned_customers`). An account is never compared with itself.

### Outputs in `out/<slug>/`

| File | What it holds |
|---|---|
| `accounts.json` | Dashboard data. Top level: client, product, product_name, slug, generated, preview, per_person, reference_customers, learned_customers, require_reviews, data_as_of (newest record per source), counts, files, accounts. Per account: ein, name, city, state, naics, ticker, people, people_prev, plan_year, plan_begins, funding, medical, firms, leaving, cover, review, score, fit, fit_reasons, sentence, status, status_at, delivery, first_seen, cleared, review_note, unmatched, plan_key, events. Per event: date, effective, type, title, source, url, confidence, key, detail (WARN only) |
| `review_queue.json` | Same shape, accounts still in review, plus open_keys and blocked |
| `indux-pipeline-<slug>-<date>.csv` | CRM import (`-preview` added for a preview). Text that a spreadsheet could run as a formula gets a leading apostrophe |
| `digest.html`, `digest.txt`, `digest.eml` | The Monday digest. One plain sentence per account. `.eml` is a draft (From xperience@indux.studio, To `TO_BE_CONFIRMED`, `X-Unsent: 1`). **Nothing is sent** |
| `dashboard/index.html` | From `dashboard.py`. One self-contained file. All feed text is escaped, the digest sits in a sandboxed frame |
| `review/` | From `review.py packet` |
| `pilot_report.html`, `.md` | From `pilot_report.py`: weeks, accounts delivered, the funnel, results by signal type, days to first status |

All client-facing text goes through `common.nodash()`, which replaces em and en dashes. "8-K" uses a non-breaking hyphen so it never breaks across lines.

## `serve.py`: dashboards with shared statuses

`python3 serve.py [--port 8095] [--host 127.0.0.1]`

| Route | What it does |
|---|---|
| `GET /<slug>/` | The dashboard from `out/<slug>/dashboard/` |
| `GET /<slug>/api/status` | `{ein: {status, by, at}}`: the latest status per account |
| `POST /<slug>/api/status` | JSON `{ein, name, status, by?}`. Saves one status row (source `dashboard`, at = UTC now). Returns `{ok, ein, status, by, at}` |

Access:
- One key per client, from `TRACER_KEYS='when:KEY,gi:KEY'` or `private/keys.json` (`{"when": "KEY"}`). Keys must be 16 characters or more.
- Opening `/<slug>/?key=KEY` sets an HttpOnly, SameSite=Strict cookie for `/<slug>/` (90 days) and redirects to the clean address. The cookie holds a value derived from the key (HMAC), never the key itself. Every page and the API need it.
- Only clients with a key are served. With no keys at all, every built dashboard is served without a key, and only on 127.0.0.1.

Checks on a POST:
- a request from another site is refused (403);
- `Content-Type: application/json` (415);
- a body of 4 KB at most (413);
- a known status (422);
- an account that is in the client's `accounts.json` or already has a status (422 otherwise).

Every response sends noindex, a strict Content-Security-Policy, `X-Frame-Options: DENY` and no referrer. Keys never appear in the log.

**Before a client gets a link:** run it behind a reverse proxy that serves HTTPS and sets `X-Forwarded-Proto: https`. The cookie is then marked Secure.

## `run_week.py` and the health report

Runs every step as its own subprocess, so one failure doesn't stop the rest. A step that hangs is stopped after three hours.
- Flags: `--no-fetch`, `--clients a,b`, `--dry-run` (no `--deliver`).
- Output goes to `out/logs/<date>.log`. The report goes to `out/health_<date>.md`.
- The report has one row per source (one per WARN state): last run, last good run, newest record, age.
- STALE when WARN or News is older than 10 days, SEC older than 7, or the newest Form 5500 plan year began more than 450 days ago.
- Per client: delivered, new, updated, in review, suppressed.
- Exit code 1 when any step failed.

## How to add a state reader

1. **Check the source.** It must be public, with no login, no CAPTCHA and no bot wall. If the site blocks you, stop: don't work around it. Note any robots.txt hours (Indiana asks for 00:00 to 12:00 GMT).
2. **Copy the shape of a close reader:** `tx.py` for JSON, `ny.py` or `nc.py` for CSV, `ca.py`, `il.py` or `nj.py` for .xlsx (they use `engine/xlsx.py`), `va.py` or `pa.py` for an HTML table, `wa.py` for a paged search. Name it `warn_states/<st>.py`.
3. **Set `STATE`, `SOURCE` and `PAGE`.** Write the module docstring as the others do: the page, the columns, and how each column maps to a row field.
4. **`fetch(dest)`:** download with `download()` only. Write to a `.part` file and rename it once it parses, so a failed fetch leaves the last good file. Save nothing about people. If the source has contact or union columns, drop them before saving, as `va.py` does.
5. **`parse(dest)`:** no network. Return every notice with `row(...)` and leave the date window to `build_graph.py`.
   - Keep the company name exactly as published, site suffix included.
   - Use None when the state doesn't give a date or a count. Never guess.
   - Never guess a closure from a name. If the state has no layoff or closure field, use `Layoff`.
   - Skip rescinded notices. Keep only the latest version of an amended one.
6. **Try it:** `python3 -m warn_states <st> --fetch` (from `tracer/`). It prints the count, the date range, the share of empty fields and three sample rows.
7. **Add a fixture:** a small saved source file and its expected rows in `tests/fixtures/warn/<st>/`. Run `python3 -m unittest discover -s tracer/tests` from the repo root.
8. **Build on a copy** (set `TRACER_DB`, `TRACER_OUT`, `TRACER_STATE_DB`) and read the `WARN <ST>:` line from `build_graph.py`.
9. **Hand-check a sample of matches**, above all one-word names and big employers. Wrong ones go into `LABELS` or `bad_filers` in `build_graph.py`.
10. **Update the state tables** in this file and in `../README.md`.

Don't change a working reader's titles or dates without a reason: the review keys of its events change with them (see the ledger above).

## Adding another data source

1. Write a script that inserts `event` rows. Give each one:
   - a real `url`;
   - a `confidence` that says how the company was matched;
   - a `strength`.

   Prefer exact IDs (EIN, CIK, UEI) to name matching.
2. If you must match names, reuse `norm()` and the rules above, then **review a sample by hand** before trusting it.
3. Log each run with `common.log_source()` so the health report shows its freshness. Add it to `FETCH` and `SOURCES` in `run_week.py`.
4. Add each new type to `common.SIGNAL_TYPES`, to `SIG_LABELS` in `dashboard.py`, and a plain sentence for it in `client_run.sentence()`. Then add it to a client's `signals` and rerun `client_run.py`.
