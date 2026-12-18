# Indux Pipeline handoff

Last updated December 18, 2026. For Mayank and anyone else picking this up. Hitesh owns every decision on prices, messages and deploys. The one-page guide for running it week to week is [GETTING_STARTED.md](GETTING_STARTED.md).

## Name

Clients and prospects see **Indux Pipeline**. It is a generic working name, chosen on December 11, 2026, and it lives in one place: `PRODUCT_NAME` in `tracer/common.py`. The dashboard, digest, CSV file names, pilot report, console, public page and team preview all read it. `python3 brand/make_logo.py` redraws the logo from it (wordmark PIPELINE, "BY INDUX STUDIO" under it).

Everything internal keeps the code name **tracer**: the `tracer/` folder, `tracer.db`, the `TRACER_*` settings and the scripts. Don't rename them. The GitHub repo (`indux-trace`) and the live team preview (`indux-trace-preview.netlify.app`) still say "trace" until Hitesh approves a rename.

History: TRACE (December 5) became Tracer (December 10), then Indux Pipeline (December 11). We moved to a generic name partly because **TRACER is already a US trademark**. A check on December 10 found it registered on November 3, 2026 by Focus IP (Tracer AI), Reg. 8533794, for "analyzing and compiling business data" and "preparation of business reports". Tracer Labs (marketing data) also holds TRACER, and in US data "tracer" usually means people search (Tracers, InfoTracer). Notes: `verify/name_check_tracer.md`. No search on the new name is on file. Have a trademark lawyer clear the final name before any money goes into the brand.

## The business in one paragraph

We sell Indux Pipeline to US B2B vendors whose buyers show up in public data: benefits vendors, severance-cover and outplacement firms, liquidators, brokers, and later construction suppliers, lenders and staffing firms. Each week a client gets 10 to 25 ranked accounts. Each one has a dated reason to call, the money at stake, the firms on the plan, a written play and the sources, and two reviewers have checked it. BenefitFlow is the closest competitor: it tells a vendor *who*. We tell them who, why now, how much and what to say, and we do the work for them. We also cover layoff, SEC and price signals that BenefitFlow doesn't.

**Prices Hitesh has approved:** free 10-account sample, then a $2,500 pilot, then $3,000 a month. These tiers are **proposed only, not approved**:
- Self-serve, $800
- Growth, $5,000
- exclusivity, +$1,000
- outreach, +$3,000

Don't quote any of those.

## Where things stand

| Piece | State |
|---|---|
| Company graph | Done. December 14 build: 58,262 employers from the 2024 and 2025 Form 5500 health plans, each shown with its **current medical plan** (rules below). 555 of them file only side plans (a retiree trust, an FSA) and show no plan facts. Strict funding labels, now with "partly insured on the filing" (6,485 plans) |
| WARN layoffs | **Done for eight states:** CA, IL, NJ, NY, PA, TX, VA, WA. One reader per state in `tracer/warn_states/`, downloads by `warn_fetch.py`. December 13 build: 5,873 rows read, 1,849 in the date window, 809 matched to 322 employers, 1,036 kept as unmatched notices, 85 flagged. NJ and PA notices show the month the state published, never a day |
| WARN, more states | IN and NC readers exist and pass their fixtures, but both sites fail from the Dubai network. FL, GA, OH and MI have no reader: they block non-US traffic. All six need a US network |
| SEC 8-K events | Done. 810 filings from June 1 to December 11, 2026. 186 of the filers are employers in the graph, linked exactly by EIN. Each run starts where the last good one ended |
| News | Done. 11 trade-press RSS feeds, 245 items stored, 8 news events. All 11 feeds answered on December 13. GDELT was tried and dropped |
| Scoring and fit | Done, formula unchanged. Fit stays neutral until a client sends reference customers. Accounts a client marks Meeting or Won join the reference set (learning) |
| Review gate | **In use.** Two blind review rounds on When (December 13 and 14): 284 verdicts from two reviewers in `tracer/private/ledger.csv`. **21 of 25 accounts cleared** (below). Reviewers work in the console or on packet files (`verify/REVIEW_GUIDE.md`) |
| Weekly client run | Done. `client_run.py`: delivery history (new, updated, repeat), statuses from the client state DB, hides Won and Not a fit, review gate, CSV formula guards. A WARN row whose date is far from the other rows of the same notice is marked "needs check". `--preview` writes the team view to `out/<slug>/preview/`, never over the client's files |
| Monday digest | Done. One plain sentence per account ("One California site closing on January 20, 2027: 404 people leaving."), "8-K" never breaks across lines. Written as `digest.html`, `digest.txt` and a draft `digest.eml`. Nothing is sent. Redesigned December 14: a 600 px email that works on phones and in dark mode, with an "Open your dashboard" button when the server's address is set (the link never holds a key) |
| Dashboard | **Redesigned December 14.** Three tabs: Accounts (search, Signals filter, New this week, sort, CSV, a detail pane, or a full-screen sheet on phones), Monday digest (drawn in the page, no frame) and Settings (account, password, sign out, what we watch, scoring, statuses). Hardened: all feed text escaped, CSV guards, system fonts, nothing from the network. Opened as a file, statuses stay in that browser. Served by `serve.py`, the client's team shares them. A dashboard built from a team preview is never served to a client |
| Prospect samples (December 15) | Six client configs in `tracer/clients/`: health benefits (Green Imaging, Avante, DisclosedRx) and layoffs (When, Careerminds, Heritage Global Partners). New config options: `funding` (for example self-funded only), `min_participants`, `industries` (NAICS prefixes) and `targets` (job titles, roles never people), shown on every account as **Who to reach** with the firms paid on its plan, and added to both CSV exports. Each has a demo login or can be opened from the console (Client dashboard, Team preview). Accounts show to a client only after two reviewers clear them: When 21, Careerminds 21, Heritage 10 so far; Green Imaging, Avante and DisclosedRx need their plan facts reviewed |
| `serve.py` | Built. The sign-in page and client logins (next row), and the older key links. Statuses saved in the client state DB, with the name of the person who set them. Also serves the console. Runs on this Mac only so far. Needs a US host with HTTPS before a client gets access |
| Client logins | **Built and tested December 14.** One login per person: email and password. Made in the console (Clients, Team logins) or with `tracer/users.py`. Sign-in at `/login`; a session lasts 30 days; five wrong passwords for one email, or twenty from one address, pause sign-in for 15 minutes; a person sees only their own client. Proved in real Chrome on copies, then a QA pass fixed 17 problems. Key links still work, but logins are the way in. No client has one yet (no server) |
| Help and support (December 17) | **Built and tested.** Clients have a Help tab: messages with the Indux team (stored in `tracer/private/state.db`, never sent anywhere), Report a problem on every account, common questions, their plan (config `plan`, `plan_started`) and who on their team has a login. The console has a Support page with an unread count; replies show to the client as from Indux Studio, never a person. Also: a saved status pulses, and Copy play turns into a check. Support email shown to clients: `common.SUPPORT_EMAIL` (xperience@indux.studio, or TRACER_SUPPORT_EMAIL). Nobody is notified of a new message yet: check the console's Support page |
| Integrations (December 17) | **Built and tested** (`tracer/integrations.py`, `tracer/websites.py`). **Alerts to us:** a new client message pops a macOS notification on the Mac that serves the dashboards; add our own Slack by putting `{"slack_webhook": "https://hooks.slack.com/services/..."}` in `tracer/private/notify.json`. **Data feed:** in Settings, a signed-in client makes a private CSV/JSON link (`/feed/<token>.csv`) for Google Sheets (=IMPORTDATA), Clay, Zapier or Make; a new link stops the old one; tokens never reach the log. **Slack for clients:** they paste their own incoming webhook and can send a test; a summary posts only after a real delivery (`run_week.py` without --dry-run), never on a dry run. Client settings live in `tracer/private/integrations.json` (600). **Websites:** from Wikidata by exact SEC CIK or EIN, kept only when the site's name fits the company or ticker (83 companies; about a quarter of When and Avante accounts, none of Green Imaging's mid-size private employers). Shown on the account and in every CSV and the feed, labelled with its source; not a reviewed item. Run in the weekly run after build_graph. HubSpot and Salesforce: not built (clients use Export CSV; Settings offers "Tell us which CRM") |
| Core pipeline, step 1 (December 18) | **Named contacts and issuer-matched news.** Contacts: 45,755 of 57,700 employers have a named signer and 57,359 a phone (the plan's own filing, else the newest signature on the employer's other Form 5500 filings, from `data/hist/signers_<year>.json`). Shown under Who to reach, in both CSVs, the feed and the review packet; not part of the review key. News: PR Newswire category feeds (personnel, funding, mergers, bankruptcy, expansion); an item's company is its issuer (`dc:contributor`), matched on the whole name ('issuer name', or 'needs check' when one word, shared, or the names differ beyond the legal form); type from the wire's subject code; a bankruptcy code counts only when the release says the issuer filed. The Mac fetches news hourly. New config `max_participants` (the largest employer a client can win; unset on the samples). Accounts carry `source_kinds`; the dashboard shows "N sources agree". **Next sources, in order: SEC Form D (new funding, named executives; also our own prospect list), Labor Department visa filings (hiring, named HR contact), federal awards.** The method: one company record with every ID, dated events from each source, ID-first matching, a named person, client fit |
| Company deep dive (December 18) | **Built** (`tracer/deepdive.py`, table `profile`; in the weekly run after build_graph). Opening an account shows everything on file about the company. **Listed companies** (linked by EIN only, through the SEC's 10-K filer search; links kept in `cik_link`): four fiscal years of revenue, operating income and net income, cash, debt, public float, and every 8-K of the last 18 months in plain words, from the SEC's own data. **Nonprofits** (hospitals, charities): revenue, expenses, salaries and wages, assets and liabilities from IRS Form 990 by EIN (ProPublica Nonprofit Explorer). **Every employer:** health plan participants for up to seven years, employees in its largest retirement plan, premiums paid on its insurance contracts, stop-loss premium, broker pay, and one labelled estimate of what the plan costs a year (KFF 2024 average premiums). Also the score's three parts, and a per-client budget estimate (config `budget.per_participant`, unset on the samples). **Not there:** a private for-profit company's revenue or profit (no public source; needs a licensed provider or a Census benchmark, which needs a free API key), a live share price (no free source allows automated quotes; the page links to one), shareholders (13F) and private funding rounds (Form D): both next. Only distilled figures are cached (a few KB a company): the Mac has about 22 GB free |
| Scoring and the renewal signal (December 18) | **Score rebuilt: five parts of 100** (`client_run.WEIGHTS`): signal 40 (strongest event: strength x client weight x timing), scale 20 (people affected, log), fit 20 (reference customers and, when the client gives both `min_participants` and `max_participants`, how central the plan size is), confirmed 10 (two kinds of source agree 6, three 10), reach 10 (named person 6, phone 2.5, website 1.5). Every account carries `score_parts`. **New signal `plan_renewal`** (`build_graph.py`): a plan whose next plan-year anniversary is 60 to 240 days out; 120 to 210 days is the open window (strength 0.9). 11,255 employers today, 6,767 in the open window. It is on for Avante, DisclosedRx and Green Imaging, whose lists are now employers renewing in May and June 2027 (before, their only signal was a plan that grew in 2025: 5 of 40 signal points). A renewal has no review item of its own: its date is the plan year start the plan item fingerprints. When has `max_participants` 25,000 (no more Starbucks; change it in `clients/when.json`). **Every list changed, so every changed account needs both reviewers again** |
| More sources and the second review round (December 18) | **Three sources added** (`tracer/public_events.py`, matched by whole name and state in `tracer/match.py`; in the weekly fetch): SEC Form D private raises with amounts (25 events in 45 days), new federal contracts of $1 million or more from USAspending.gov (217 matched), FDA drug, device and food recalls (131 matched). They show in every account's deep dive; a client sees them as reasons to call only when its config lists `funding_formd`, `gov_award` or `fda_recall`. SEC requests carry a contact address (`common.SEC_UA`, Hitesh's yes). **Not built, and why:** Labor Department visa filings (dol.gov refuses automated downloads; a file Hitesh downloads by hand could be read), court bankruptcy dockets (CourtListener needs a free account token), EPA and OSHA cases, share prices (a quote provider needs an account). **Reviews:** 78 items checked by both reviewers on December 18 (A: 68 ok, 5 wrong, 5 unsure; B: 60, 5, 13), their patterns fixed in the engine (see the commit), and a third round of 37 items started. `verify/REVIEW_GUIDE.md` covers renewal dates and named people |
| Visa labor filings and share prices (December 18) | **Hiring signal and a second named contact** (`tracer/lca_events.py`, `tracer/xlsx_stream.py`): the Labor Department's LCA disclosure data for fiscal 2026 (about 2 million filings), matched by the employer's tax ID on each filing. 319 employers filed for 3 or more new positions in July to September 2026 (`visa_hiring`), and 9,169 employers have the contact they named on those filings, with job title, work phone and work email. dol.gov refuses automated downloads, so **each quarter a person downloads LCA_Disclosure_Data_FY<year>_Q<n>.xlsx into ~/Downloads** (performance data page) and `lca_events.py` reads it; only a 6 MB summary is kept (`cache/lca.json`) and the big file can go. The deep dive shows hiring by quarter. Contacts have an `email` column now, shown as a mail link and in the CSV exports and feed. **Share prices** for listed companies come from Finnhub (key in `tracer/private/api_keys.json`, never committed): price, day change, 52-week range; no market value from it. **Visa contacts are not in any packet a reviewer has checked yet**; new packets list them |
| Demo links (December 18) | **Built and tested** (`tracer/demo.py`, `serve.py` `/d/<token>/`, `dashboard.py` writes `demo.html` beside each cleared dashboard). One unique link per prospect opens its sample with **no sign-in**: only cleared accounts, read only (statuses stay in the visitor's browser, no account, no message thread), and a bar at the bottom: "A sample built for <company>" with **Start a pilot** and **Ask a question** (both open an email to xperience@indux.studio). Each open (at most one alert an hour) and each button press is logged (state DB, `demo_open`) and shows as a Mac notification. Links end after 45 days (the six made on December 18: 60 days, to February 16, 2027) and can be revoked. Tokens never reach the log. `python3 tracer/demo.py add <slug> "<company>"`, `list`, `revoke <first 8 characters>`. Links are in `tracer/private/demo-links.txt`, never in the repo |
| First emails v3 (December 18) | **Written, in creative review.** `Send now/First emails v3.md` (placeholders) and `tracer/private/emails-ready.md` (the same with each prospect's link). Each leads with one cleared fact from that prospect's own sample. Not sent: needs the postal address, SPF and DMARC, the pipeline address, and Hitesh's yes to each text |
| Review rounds 5 to 7 (December 18) | Round 5 (9 items) found: a firm under two names (Mesirow is Alliant), retiree drug and supplement contracts counted as medical (Woodward: Elixir, Companion Life, Ameritas), a WARN row shown with its siblings' date instead of the state's (Qualcomm), and a visa-filing contact checked against the wrong source. Fixed: more aliases in `client_run.ALIASES` (Mesirow, RSC Brokerage, Hays Companies, Hewitt Insurance Brokerage, Buck Global), retiree carriers in `SUPPLEMENTAL`, general-agent overrides skipped, a typo row now shows no layoff date of its own (the client reads the state's date), a firm list merged by an alias now changes the plan's review key, and plans whose contracts cover far fewer people than the filing counts are scored on the covered count. Rounds 6 and 7 check what those changes touched |
| Visa-filing contacts (December 18) | Each is now a review item of its own (`V:<EIN>:<8 hex>`), checked against the Labor Department's own rows (`python3 tracer/review.py lca-rows <out.csv> <EIN>...` reads the quarterly LCA files in ~/Downloads). Until two reviewers pass one, the contact is **not shown** to the client; it never holds an account back. The FY2026 Q1 to Q4 files are in the Trash: put them back in Downloads to review the 30 or so contacts waiting |
| Operator console | **Built, tested and pushed December 14.** `serve.py` at `/console/`: Overview, Review, Clients, Statuses, Runs. Proved in real Chrome on copies of the data; a QA pass fixed 11 problems. Later that day the Clients page gained Team logins (add, reset, disable, enable), and the console dropped Google Fonts for system fonts. Works on the Mac today; on the server it turns on with `deploy/keys.py admin` (`deploy/README.md`, section 5) |
| US server kit | Written and pushed December 13 (`deploy/`). Not used: there is no server yet |
| Weekly runner | Built: `run_week.py` (fetch, build, rank, dashboards, review packets, health report), also from the console's Runs page. Each source has its own staleness limit. Not scheduled yet: waiting on a host |
| Feedback and pilot report | Built: `feedback.py` imports statuses from CRM exports (also from the console, dry run first), `pilot_report.py` writes the pilot results page. No client data yet |
| When sample v2 | Done. 10 accounts, checked by two blind reviewers (`verify/`). PDF in `Send now/` |
| Green Imaging sample v4 | Done December 10. Nine accounts, each with stop-loss and employer funding on its latest filing. Two blind reviewers checked it twice (`verify/review_GI_A.md`, `review_GI_B.md`). Build with `engine/make_gi_sample_v4.py`; PDF in `Send now/` |
| Logo | Done. `brand/make_logo.py` writes `logo.svg`, `logo-on-dark.svg` and `icon.svg` from `PRODUCT_NAME`. The old `tracer-*.svg` files stay |
| Team preview | Live at https://indux-trace-preview.netlify.app (noindex). The live copy still says TRACE. The renamed build in `tracer-preview/dist` waits for Hitesh's deploy approval |
| Public product page | Built by `tracer-site/build.py` into `tracer-site/dist`, named Indux Pipeline. **Not deployed.** Check every claim on it is still true before it goes live |

### When after two review rounds (December 14)

`client_run.py when`: **21 of 25 accounts cleared, 4 held.** No delivery is recorded: When is a prospect, and every run so far was a dry run. Two cleared accounts, FedEx and Servatron, show their events only: neither EIN has a current medical plan to show, so no plan facts appear.

Held:

| Account | Score | What holds it | Next step |
|---|---|---|---|
| Qualcomm | 78 | Date typo at the source. One of the ten California rows of the November 13 notice says January 12, 2026; the other nine say January 12, 2027. The engine shows 2027 and marks it "needs check". Both reviewers: unsure, because EDD doesn't publish the notice letter | Confirm the date from the notice itself (ask EDD or Qualcomm), or leave that site out |
| Eclipse Advantage | 80 | Plan facts unsure (both reviewers). The label says "no insured medical contract on file", but Schedule A has four Reliance Standard contracts ticked health, at $281 to $1,488 a person a year (limited, MEC-type cover), plus Teladoc | Decide a label for plans whose only health contracts are limited cover (the reviewers suggest "only limited medical contracts on file"), rebuild, review again |
| Our Home (Powered By FTGU) | 76 | Plan facts: one ok, one unsure. A first filing: 100 people at the start of the year (looks like a placeholder), 889 active at the end | Decide whether a first filing shows the year-end count, rebuild, review again |
| Goodyear | 75 | New to the slate after Health Research dropped out. Two events and the plan facts, not reviewed yet | Both reviews |

Dropped: **Health Research, Inc** (89 on December 13). One reviewer marked the match wrong: its EIN holds only the retiree trust (no active participants), and the employer's own medical plan is filed under another EIN. The other found that the Buffalo notice moves the staff to Roswell Park under a state bill rather than ending their jobs. A `wrong` removes the event, so the account left the slate.

### Plan facts rules (December 14, from the first review round)

The full rules and their reasons are in `tracer/HANDOFF.md`. In short:
- **One plan per employer: its current medical plan.** Only plans ticking welfare code 4A (health). Each plan is read from its newest plan year on file, so a late or amended return for an old year never wins. Then: current plans first, then plans with medical cover on file, then the largest.
- **Never shown:** FSA or HRA only, employee assistance (EAP), retiree only, accident or injury plans, plans with no active participants, and plans that filed a final return. An employer with only those shows no plan facts, and its WARN matches read "needs check" until two reviewers pass them.
- **Dental, vision and limited contracts are not medical.** Limited means a carrier that sells only telemedicine or EAP cover, or a contract for accident, critical illness, hospital indemnity, prepaid dental and the like that costs under $2,000 a person a year.
- **"Partly insured on the filing"** when insured medical covers under 80% of active participants and benefits are also paid from general assets or a trust. The label gives both numbers and never says self-funded. The 80% line stays (decided December 17): the label always prints both numbers, so the reader judges for themselves, and a lower line would call more mixed plans plain "insured".
- **A person's name with only a legal suffix is not a firm** (decided December 17): "Jason Perkins LLC", "Donald C Savoy Inc" are hidden like individuals (`person_llc()` in `client_run.py`). A founder's name with a business word stays ("Reuben Warner Associates, Inc"), as do "... Co" firms ("James B Oswald Co") and partnerships ("Gregory and Appel Inc"). It hides 140 of the graph's 32,025 firm spellings and none shown to the six sample clients.
- **NJ and PA show the published month** ("notice posted November 2026", "notice received October 2026"), never an invented day.

### Rules from the December 17 review round (Green Imaging, Avante, DisclosedRx: six blind reviews, 268 verdicts)

- **Sold companies leave the slate.** CEC Electrical (Sterling, September 2025) and Leggett & Platt (Somnigroup, August 2026) are `merged` labels; AES (taken private December 2) and Acxiom (owner IPG bought by Omnicom) are `review` labels. An 8-K with Items 2.01 and 5.01 together now reads "Change in control: the company itself was acquired", never "acquisition completed" (`common.sec_title`; 156 such filings).
- **SEC matches check the filer's name.** EDGAR's header can keep an EIN the company no longer uses (LiveRamp still shows Acxiom's old EIN). When the filer's name shares no word with the employer's, the event is "needs check" (`common.sec_name_check`).
- **Counts the filing contradicts are not shown as filed** (`people_shown()` in `build_graph.py`): a one-off spike far above both the same filing's year-end active count and the plan's previous filing (R.E. Pierson: 224, then 22,260, then 245 active; Empowering People Workshop: 399, then 5,223, then 401). Five plans in the graph. Retiree-heavy plans (many people, few active, every year) stay as filed. A first filing's placeholder start count gives way to its year-end active count. Each carries a `review` label saying why, and no plan change is claimed from it.
- **Short plan years:** a plan whose latest filing is a short plan year (or has a later one on file) shows no plan year start and a `review` label (CEC: September 1 to December 31, 2025; 1,320 plans).
- **Empty Schedule A rows prove nothing:** a stop-loss row with no one covered and no premium no longer makes a plan "stop-loss on file" (Surefox), as an empty medical row was already no insured contract.
- **A dental HMO is dental:** a stop-loss row ticking dental and HMO (not health) no longer "shares a contract with health cover" (Resideo).
- **Firms paid:** never the employer itself (Franklin Electric, Comcast); when Schedule A lists no broker, broker and consultant firms paid on Schedule C stand in (R.E. Pierson: Marsh & McLennan Agency, Benecon), never a claims administrator, pharmacy benefit manager or insurer.
- **Filing typos fixed before display:** "Iinternational", "Special Ties", "Cgna", a cut-off letter after LLC.

## Done since December 13

- Plan facts rules (above), fixed from the When reviews. Firms made of surnames ("Conner Strong & Buckelew") count as firms. Sentence counts are rebuilt after a wrong event is removed.
- Two blind review rounds on When: 21 of 25 cleared.
- The operator console (`tracer/console/`, `serve.py`), with a QA pass in Chrome.
- Client logins: one per person, email and password (`tracer/users.py`, the console's Team logins, `/login` in `serve.py`). Key links keep working.
- The client dashboard, the digest email and the dashboard's Settings redesigned. No page loads anything from another site now.
- A second QA pass in real Chrome on copies of the data: 360 checks, 17 problems fixed.
- The guides updated for logins, with checks that keep them honest (`tracer/tests/test_docs.py`: no dashes, no secrets, commands and numbers that match `users.py`, links that resolve). 327 tests pass.
- Per-source staleness limits in the health report (IL and NY publish monthly). "Data as of" for WARN uses notice dates only.
- The US server kit (`deploy/`).

## What to pick up next (in order)

0. **December 18 status.** Cleared accounts per sample: see `python3 tracer/review.py status <slug>` (about 21 to 24 of 25 each). To send the first emails: the postal address, SPF and DMARC, the `pipeline` CNAME plus one Netlify domain alias (on Hitesh's yes), then Hitesh's yes to each email in `Send now/First emails v3.md`. To show visa-filing contacts: put the LCA files back in Downloads, make `lca_rows.csv` per packet, and run a review round on the `V:` items.

1. **Finish the When review.** The four held accounts above. The Eclipse and Our Home fixes are engine changes: build them, rebuild When, and have both reviewers check the changed items again. Wrong matches also go into `LABELS` or `bad_filers` in `tracer/build_graph.py`, so the graph learns too.
2. **Use the console for the When review**: Review page, one reviewer at a time, then "Rebuild this client".
3. **Hosting is on the Mac** (`deploy/mac/setup.py`). For a fixed address, a named Cloudflare tunnel (free account plus the domain's DNS); for the six US-only WARN states and uptime, a US server later (`deploy/gcp.sh` or the Ubuntu kit).
   - Steps, prices and the recommended plan: `deploy/README.md`. A small US server is enough: standard-library Python and two SQLite files.
   - Back up `tracer/private/` (it can't be rebuilt). The kit does it daily.
4. **Turn the console on on the server** with `sudo python3 /opt/indux-pipeline/deploy/keys.py admin` (`deploy/README.md`, section 5).
   - Before the Mac's data goes to the server (`deploy/README.md`, Step 5), clean `tracer/private/` on the Mac: see "The Mac's `tracer/private/` holds a demo login" under Known issues.
5. **Logins for the first client**, once Hitesh says yes to the people and the message: one per person, from the console's Team logins or `users.py` (`deploy/README.md`, Step 7 and section 4). Give new clients logins, not key links. Set the digest's dashboard button first (`deploy/README.md`, Step 8).
6. **More WARN states from a US network.** Confirm the IN and NC readers live, then write FL, GA, OH and MI readers ("How to add a state reader" in `tracer/HANDOFF.md`). Before IN goes live, decide how its Transfer and Reduction in Hours notices count: today they become layoff events.
7. **Contacts provider.** Clients bring their own contacts until Hitesh picks a licensed provider. Then add contacts per account, firms and roles only in anything we keep.
8. **A first non-health client config:** construction or government contracting. It needs new event sources (building permits, or USAspending and SAM awards) and their event types in `common.SIGNAL_TYPES`. New sources follow `tracer/HANDOFF.md`.
9. **Layoff Radar backtest:** can signals before a WARN filing predict it? Planned, not started.

Later: a fit scoring demo (5 to 10 real customers of a client in `examples`, then check the fit reasons read well).

## Known issues (December 14)

Fixed on December 13 and 14: Back after signing out showing the client's accounts, a status save from another site accepted when it sent no Origin, web fonts on the console, hard flags hidden behind a soft flag, NJ and PA layoffs still ahead being dropped, "Possible Closure" read as a closure, the stray space in names like "Owens & Minor, Inc", individual broker names reaching clients, previews overwriting client files, monthly sources (IL, NY) flagged stale every week, "data as of" for WARN showing an NJ or PA layoff day, side plans shown as the medical plan. Review keys fingerprint the facts shown (effective date and, for NJ and PA, the published month; plan size, funding, insurers, firms), so a verdict stops counting when a fact changes.

Still open:
- **Three California Chick-fil-A notices are franchisees', not Chick-fil-A Inc's** (Worthy Integrated Holdings). California matching is frozen to the reviewed December 10 rules; fix at the next California review (empty `FROZEN` in `build_graph.py`).
- **Seven audit labels added December 13** (Compass, Everest, Air Company, Emerson, M&M Manufacturing, Jack in the Box WA, Chick-fil-A PA airport) are one auditor's judgment with a cited source. Put them through review.
- **Key links carry the key in the address** (`?key=`), so a reverse proxy must not log query strings (the kit's Caddy doesn't). A wrong client key waits half a second, but nothing locks out repeated wrong keys. Logins (December 14) have a lockout and are the main way in: give new clients logins. The console has its own sign-in page, and waits half a second after a wrong admin key.
- **Anyone who knows a login's email can pause its sign-in for 15 minutes** with five wrong passwords. That is by design: it stops password guessing. A reset lifts the pause on that email.
- **No self-service password reset.** A person who forgets asks us and we reset it. The password reaches them in a message we send: send it apart from the address and the email.
- **The digest's "Open your dashboard" button on the server.** `client_run.py` takes the address from `TRACER_DASHBOARD_URL` (or `PIPELINE_DOMAIN`) in its environment, but no unit loads `/etc/indux-pipeline/site.env`. Until that changes, add `TRACER_DASHBOARD_URL=https://<server name>` to `/etc/indux-pipeline/run.env` for the Monday run. A client rebuilt from the console still gets a digest with no button, since the serve unit loads only `keys.env`. The clean fix: `EnvironmentFile=-/etc/indux-pipeline/site.env` in the week and serve units.
- **The Mac's `tracer/private/` holds a demo login** (in `users.json`) and `demo-login.txt` with its password in plain text, both made on December 14 outside the build work. Both are git-ignored. Before the Mac's data goes to the server, remove the demo login (`python3 users.py remove <email>`, after `python3 users.py list`) and move `demo-login.txt` to the Trash: the backup takes every file in that folder.
- **The console on the server, two limits** (`deploy/README.md`, section 5): restarting serve.py (a key change does) stops a running console job; and a client config made or changed on the server exists only there (the daily backup keeps it) until it is copied to the repo and committed.
- **All reviewers share one admin key.** The console can't tell people apart, so anyone can type another reviewer's name. Only a login per person, like the clients now have, would fix it. There is no sign-out button; a console session lasts 30 days, and `keys.py admin-rotate` ends them all.
- **Cosmetic, left for later:** at 1440 px the console's client cards get tall (the Team logins buttons stack); the digest email shows "Accounts 21" next to "New this week 21" when every account is new; `users.py list` columns misalign for names over 24 characters.

## Rules (don't break)

- **Accuracy first. A wrong fact in front of a client can end us.**
  - Every claim traces to a source file or URL.
  - No account reaches a client until **two blind reviewers** have passed every item behind it (`require_reviews: 2` in its config; the console's Clients form always writes 2).
  - Unreviewed matches stay marked "needs check".
  - Plan facts show only the employer's current medical plan, by the rules above. Never present a side plan as the medical plan.
- **"Self-funded"** only when a stop-loss contract is on Schedule A **and** the plan is funded from general assets or a trust. A trust or general-asset tick on the Form 5500 is **not** proof: 49% of those plans also had an insured medical contract.
- **People: only those named in a public record in their work role (changed December 18, 2026, Hitesh: "we need to give them names").** An account can show the person who signed its Form 5500 (with the sponsor's phone as filed) and a person its own press release names with a role (`contact` table; `signer()` in `build_graph.py`, `person_in()` in `rss_events.py`), each with its source. Still never: LinkedIn or any scraped profile, guessed emails, home details, or anything about the person beyond name, role and work phone. **Broker lists stay firms only** (`is_firm()` in `client_run.py`): individual agents on Schedule A are not shown. WARN readers still drop people (Virginia's contact columns, Illinois's old reports). **Before names are sold to a client, have a lawyer check the state data-broker rules** (California, Vermont, Texas, Oregon); government-record data is widely exempt, but that is unverified.
- **No scraping or reselling personal contact data** (LinkedIn, guessed email formats). US data-broker laws and LinkedIn's terms apply. Contacts will come from a licensed provider, which Hitesh hasn't chosen yet.
- **Nothing is sent, deployed or published without Hitesh's yes.** That covers emails, digests, client links and logins, the public page, Netlify deploys, the server and new prices. "Run week (deliver)" in the console records a delivery; it sends nothing.
- **Client-facing copy:**
  - no em or en dashes (`common.nodash()` cleans feed text, `load_client()` rejects them in configs);
  - say "Indux Studio" or "we", never a personal name;
  - CAN-SPAM needs a postal address and an opt-out line in every cold email.
- **Be polite to sources.**
  - Respect rate limits and use the generic user agent in `common.UA`.
  - Never get around a bot check, CAPTCHA or login. A WARN reader raises `Blocked` and the state is skipped.
- **Never commit** `tracer.db`, `cache/`, `out/`, `tracer/private/`, DOL raw files or any key, token or password. The repo is public. Never write a password into a doc or a chat either: send it to the one person, privately.

## Waiting on Hitesh

| Decision | Options |
|---|---|
| Host for the weekly run and the dashboards | **Hitesh, December 14: host on the Mac.** `deploy/mac/setup.py install` runs serve.py, a Cloudflare quick tunnel (public HTTPS, address changes on restart), and launchd timers for the Monday run (dry run), daily news and daily backup (`~/Indux-backups`). Online only while the MacBook is open and awake. Fixed address: **https://indux-pipeline.netlify.app** (a Netlify site on the 002 account that forwards to the Mac with a proxy secret; `deploy/mac/frontdoor.py check`). **Since December 17 the Mac's address is Tailscale Funnel** (Hitesh approved it; the Netlify site was relinked with his yes, one deploy), the same through restarts and sleep, so no more relink deploys. The cloudflared agent is retired (its file is in the Trash). Checked: sign-in, a client dashboard and sign-out through the Netlify address. Admin signs in there with email and password (a team login, `users.py add console <email>`). The Google Cloud project `indux-pipeline` (xperience@indux.studio) was created and left empty: no billing, no server, no cost. `deploy/gcp.sh` and the Ubuntu kit stay for a later move to a server |
| Contacts provider | Apollo's terms likely bar resale; People Data Labs is built for embedding |
| Postal address and email signature | Needed for CAN-SPAM |
| pipeline.indux.studio | Add the `pipeline` CNAME (`Send now/Email DNS records.md`), then a yes for one Netlify change (domain alias on the front-door site; not a deploy) |
| Gmail drafts | The Gmail connected to Claude is a personal address. Connect xperience@indux.studio if drafts should be made for you |
| Visa-filing contacts | Put the LCA_Disclosure_Data_FY2026_Q*.xlsx files back from the Trash into Downloads so reviewers can check the contacts |
| SPF and DMARC records on indux.studio | Not set up yet (`Send now/Email DNS records.md`) |
| Deploy approvals | The public page (`tracer-site/dist`), the renamed team preview (`tracer-preview/dist`), and its web address: a page on indux.studio (needs DNS access) or a new domain (about $12). Later, the console on the server |
| Repo rename (optional) | `indux-trace` to `indux-pipeline` on GitHub. The team preview address could follow |
| Final name | Indux Pipeline is a working name. No trademark search on it is on file. Have a lawyer clear the final name before money goes into the brand |
| Proposed tiers | Not approved yet |
| Client logins | Who at each client gets one, and the message that goes with it (draft in `deploy/README.md`, section 4) |

## Prospects

`Send now/Decision makers.md` lists the first eight, each with the person to pitch, a backup and a dated hook:
1. Green Imaging
2. When
3. PayMedix
4. Handl
5. Careerminds
6. Heritage Global Partners
7. Tiger Group
8. Integra

`Send now/First emails v2.md` holds the current drafts (the December 7 ones are superseded). They wait on four things:
- a postal address;
- SPF and DMARC records (`Send now/Email DNS records.md`);
- sending from xperience@indux.studio;
- the Indux Pipeline page live on indux.studio.

On the morning of each send, re-open the sources for the account named in the email.
