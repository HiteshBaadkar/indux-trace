# Indux Pipeline by Indux Studio

Indux Pipeline turns free US government data into a short, ranked list of companies a B2B vendor should call this week. Each account comes with a dated reason to call, the money at stake, the firms already paid on the company's health plan, a written opening line, and a link to every source.

Example: a company files a layoff notice. The people leaving will need health cover, so the notice is a reason for a severance-cover vendor (When) to call. The engine finds the notice, links it to the company's Form 5500 health plan, sizes the opportunity and writes the play. For a real client, two reviewers check every fact before the client sees it.

**Names.** Clients see **Indux Pipeline** (`common.PRODUCT_NAME`). The code, folders, database and settings keep the old code name **tracer** (`tracer/`, `tracer.db`, `TRACER_*`). The GitHub repo (`indux-trace`) and the live team preview still say "trace". Why the name changed: see [HANDOFF.md](HANDOFF.md).

New here? **[GETTING_STARTED.md](GETTING_STARTED.md)** is one page in plain words: what it does, what to do each Monday, how to add a client, review and send a dashboard. Then **[HANDOFF.md](HANDOFF.md)** for what's done, what's next and the rules. The engine internals are in **[tracer/HANDOFF.md](tracer/HANDOFF.md)**, the US server in **[deploy/README.md](deploy/README.md)**.

## Folder map

| Folder | What it is |
|---|---|
| `tracer/` | **The engine.** Python 3.12+, standard library only. One script per step (see Quick start) |
| `tracer/warn_states/` | One WARN reader per state (`ca.py`, `tx.py`...) plus shared helpers in `__init__.py` |
| `tracer/clients/` | One JSON config per client. `_template.json` documents every field. The console's Clients page writes them too |
| `tracer/console/` | The operator console's page, styles and script. `serve.py` serves it at `/console/` |
| `tracer/tests/` | The offline test suite, and in `fixtures/warn/<st>/` a saved source file with the rows each WARN reader should give. No test touches the real files or the network |
| `tracer/private/` | **Never committed.** `state.db` (client statuses, deliveries, source runs), `ledger.csv` (every reviewer verdict, append-only) and `keys.json` (dashboard and console keys, when used). Back it up: it can't be rebuilt |
| `tracer/cache/`, `tracer/out/`, `tracer/tracer.db` | Rebuilt by the scripts. Never committed |
| `deploy/` | The US server kit: setup script, HTTPS (Caddy), systemd timers, client keys, backups. Not used yet: there is no server |
| `data/` | Downloads the DOL Form 5500 bulk files and compacts them into `data/hist/<year>.json` |
| `engine/` | The hand-built sample scripts (When v1 and v2, Green Imaging v2 to v4, PDF maker). Also `xlsx.py`, the .xlsx reader the CA, IL and NJ WARN readers use |
| `warn/raw/` | The California EDD report of December 2, 2026. The CA reader falls back to it until the first fetch |
| `verify/` | The blind reviews of both samples, `REVIEW_GUIDE.md` (how to review) and the name check |
| `prices/raw/` | Houston MRI cash prices behind the Green Imaging sample |
| `When sample/`, `Green Imaging sample/` | The samples as HTML and PDF |
| `Send now/` | First emails, decision makers, trust audit. **Nothing here is sent without Hitesh's yes** |
| `tracer-preview/` | Internal explainer and dashboard mock-up for the team. Live copy: https://indux-trace-preview.netlify.app |
| `tracer-site/` | The public product page (`build.py` writes `dist/`). Not deployed |
| `brand/` | Logo files. `make_logo.py` writes `logo.svg`, `logo-on-dark.svg` and `icon.svg` from `PRODUCT_NAME` (navy `#0F1B2D`, gold `#C99A3B`). The old `tracer-*.svg` files stay |

## Quick start

You need Python 3.12 or newer. There is nothing to install.

```bash
# 1. Form 5500 data (once a year): about 55 MB per year, public, from the US Department of Labor
bash data/fetch_dol.sh 2024 2025
python3 data/build_history.py 2024 2025     # writes data/hist/2024.json and 2025.json

# 2. The weekly run, from tracer/
cd tracer
python3 build_graph.py                      # first time only: news and SEC match against the companies it builds
python3 run_week.py --dry-run               # every step below, then a health report. --dry-run records no delivery
```

The first run takes about half an hour, most of it the SEC search. Later runs take a few minutes.

**Run it from a US server.** Florida, Georgia, Ohio and Michigan block traffic from outside the US. Texas's own WARN page does too (the reader uses the Texas open data portal instead). Indiana's and North Carolina's sites fail from the Dubai network. Indiana asks crawlers to visit between 00:00 and 12:00 GMT.

`run_week.py` runs these steps. Each one also runs on its own, from `tracer/`:

| Step | Command | What it does |
|---|---|---|
| 1. News | `python3 rss_events.py` | Reads 11 trade-press feeds and stores every item. Feeds keep only their newest items, so run this **daily** too |
| 2. SEC | `python3 sec_events.py [start] [end]` | 8-K filings (Items 2.05, 1.03, 2.01) linked by EIN. With no dates it starts a week before the newest filing it already has |
| 3. WARN | `python3 warn_fetch.py [st ...]` | Downloads each state's WARN files into `cache/warn/<st>/`. A state that fails is skipped and keeps its last good files |
| 4. Graph | `python3 build_graph.py` | Builds `tracer.db`: employers, plans, firms, funding labels, WARN events from every state. No network. About 5 s |
| 5. Rank | `python3 client_run.py <slug> --deliver` | Ranks, gates and writes `out/<slug>/`: `accounts.json`, the CRM CSV, the digest drafts, `review_queue.json`. `--deliver` records the delivery |
| 6. Dashboard | `python3 dashboard.py <slug>` | `out/<slug>/dashboard/index.html`, one self-contained file |
| 7. Review packet | `python3 review.py packet <slug>` | `out/<slug>/review/`: the blind packet and a blank verdicts sheet. Each reviewer fills in their own copy |
| 8. Health | (inside `run_week.py`) | `out/health_<date>.md`: steps, source freshness, per-client counts. Log in `out/logs/<date>.log` |

`run_week.py` flags: `--no-fetch` skips steps 1 to 3, `--clients when` limits the clients (a comma list), `--dry-run` runs step 5 without `--deliver`. Use `--dry-run` until a client really receives the digest, so the delivery history stays true.

Other commands, from `tracer/`:

```bash
python3 client_run.py when --preview         # team view in out/when/preview/: also shows accounts still in review, marked as such
python3 dashboard.py when --preview          # its dashboard: out/when/preview/dashboard/
python3 client_run.py when --check           # check clients/when.json and print it with every default
python3 review.py record verdicts.csv --reviewer A   # add one reviewer's verdicts to the ledger
python3 review.py status when                # cleared and pending accounts, and what each one still needs
python3 serve.py                             # dashboards with shared statuses (http://127.0.0.1:8095/when/) and the console (/console/)
python3 feedback.py when crm_export.csv      # import the client's statuses from a CRM or dashboard CSV
python3 pilot_report.py when                 # out/when/pilot_report.html and .md
python3 -m warn_states tx                    # try one state's reader on its cached files (add --fetch to download)
```

The tests run from the repo root: `python3 -m unittest discover -s tracer/tests`.

Nothing is ever sent. The digest is written as a draft (`digest.eml`).

## The console

The console is the team's control panel in the browser. It runs the same scripts as the commands above: the weekly run, the blind review, client configs and statuses.

```bash
cd tracer
python3 serve.py                            # then open http://127.0.0.1:8095/console/
```

- **On the Mac, with no keys set:** it opens without a key and answers only requests to this machine.
- **With keys (the server):** the console needs its own admin key, `TRACER_ADMIN_KEY` (or `"admin"` in `tracer/private/keys.json`): 16 characters or more, never the same as a client's key. Open `/console/` and paste it into the sign-in page, or open `/console/?key=<admin key>` once. Either sets a cookie for 30 days. With client keys but no admin key, the console is off. The server kit doesn't set the console up yet: see [deploy/README.md](deploy/README.md), "The console on the server".
- **Pages:** Overview (counts, freshness, health), Review (the blind queue), Clients (new and edit), Statuses (CRM import), Runs (one job at a time, with a live log). How to use them: [GETTING_STARTED.md](GETTING_STARTED.md). How they work: [tracer/HANDOFF.md](tracer/HANDOFF.md).

## Settings

All optional. Each is an environment variable.

| Variable | Default | What it sets |
|---|---|---|
| `TRACER_DB` | `tracer/tracer.db` | The graph database |
| `TRACER_OUT` | `tracer/out` | Where client outputs, review packets, health reports and logs go |
| `TRACER_CACHE` | `tracer/cache` | Downloads: WARN files in `warn/<st>/`, SEC company files `sub_<cik>.json` |
| `TRACER_STATE_DB` | `tracer/private/state.db` | The client state database (statuses, deliveries, source runs) |
| `TRACER_TODAY` | today | `YYYY-MM-DD`: replay a past day. Later events, statuses and deliveries are ignored |
| `TRACER_HIST` | `data/hist` | Form 5500 yearly extracts. `build_history.py` writes here and `build_graph.py` reads here |
| `TRACER_DOL_RAW` | `data/dol-raw` | The DOL bulk zips that `build_history.py` reads. `fetch_dol.sh` always writes to `data/dol-raw` |
| `TRACER_YEARS` | the latest two years in `TRACER_HIST` | `2024,2025`: the Form 5500 years the graph is built from |
| `TRACER_WARN_STATES` | every reader | `CA,TX`: limit the WARN readers that load |
| `TRACER_CLIENTS` | `tracer/clients` | The folder of client configs |
| `TRACER_LEDGER` | `tracer/private/ledger.csv` | The review ledger |
| `TRACER_KEYS` | not set: `serve.py` then reads `tracer/private/keys.json` | `when:KEY,gi:KEY`: one dashboard key per client for `serve.py`. Keys are 16 characters or more. An `admin` entry is the console's key, not a client. Never commit one |
| `TRACER_ADMIN_KEY` | not set: `admin` in `TRACER_KEYS` or `keys.json` | The console's key, 16 characters or more and never a client's key (`serve.py` refuses to start otherwise). Jobs the console starts never see it |

To test without touching the real files, copy `tracer.db`, `tracer/out/`, `tracer/private/` and `tracer/clients/` to a work folder and point `TRACER_DB`, `TRACER_OUT`, `TRACER_STATE_DB`, `TRACER_LEDGER` and `TRACER_CLIENTS` (and `TRACER_CACHE` if needed) at the copies. The console and every job it starts use the same settings.

## Data sources

| Source | What it gives | Script |
|---|---|---|
| DOL Form 5500 with Schedules A and C | Every US employer health plan with 100 or more people: size, insurers, stop-loss, plan year start, firms paid. One plan is shown per employer: its current medical plan (rules of December 14 in [tracer/HANDOFF.md](tracer/HANDOFF.md)) | `data/build_history.py`, `tracer/build_graph.py` |
| State WARN notices | Layoffs and closures with dates, site and headcount. One reader per state (table below) | `tracer/warn_fetch.py`, `tracer/warn_states/`, `tracer/build_graph.py` |
| SEC EDGAR 8-K full-text search | Restructuring (Item 2.05), bankruptcy (1.03), completed acquisitions (2.01), linked by EIN | `tracer/sec_events.py` |
| Trade-press RSS (11 feeds) | Layoffs, closures, bankruptcies and deals named in headlines | `tracer/rss_events.py` |
| GDELT news search | Tried and dropped: rate limits and empty results. `news_events.py` is kept but not in the weekly run | `tracer/news_events.py` |

WARN states (numbers from the December 13, 2026 build):

| State | Source | Reader | In window | Matched | Notes |
|---|---|---|---|---|---|
| CA | California EDD WARN report (.xlsx, about weekly) | Working | 655 | 328 | |
| IL | Illinois DCEO monthly WARN reports (.xlsx, via Illinois workNet) | Working | 173 | 73 | |
| NJ | NJ Department of Labor WARN archive (.xlsx) | Working | 176 | 69 | No notice day, only the month posted (shown as "notice posted November 2026"). No layoff or closure field |
| NY | NY Department of Labor WARN dashboard (Tableau CSV) | Working | 367 | 175 | |
| PA | PA Department of Labor and Industry WARN page (HTML) | Working | 104 | 38 | No notice day, only the month received (shown as "notice received October 2026") |
| TX | Texas Workforce Commission notices on the Texas Open Data Portal | Working | 141 | 41 | No closure field, no street address |
| VA | Virginia Works WARN table (HTML) | Working | 74 | 24 | |
| WA | Washington ESD WARN database (paged search) | Working | 159 | 61 | |
| IN | Indiana DWD current WARN table (HTML) | Built, not live | | | The site resets connections from Dubai: run from the US |
| NC | NC Department of Commerce WARN summary (CSV) | Built, not live | | | The site doesn't resolve from Dubai: run from the US |
| FL, GA, OH, MI | | None yet | | | These sites block non-US traffic |

Across the eight working states, in the December 13 build: 5,873 rows read, 1,849 in the date window, 809 matched to 322 employers, 1,036 kept as unmatched notices, 85 flagged. Each state's quirks: [tracer/HANDOFF.md](tracer/HANDOFF.md).
