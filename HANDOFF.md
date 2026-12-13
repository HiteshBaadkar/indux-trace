# Indux Pipeline handoff

Last updated December 13, 2026. For Mayank and anyone else picking this up. Hitesh owns every decision on prices, messages and deploys.

## Name

Clients and prospects see **Indux Pipeline**. It is a generic working name, chosen on December 11, 2026, and it lives in one place: `PRODUCT_NAME` in `tracer/common.py`. The dashboard, digest, CSV file names, pilot report, public page and team preview all read it. `python3 brand/make_logo.py` redraws the logo from it (wordmark PIPELINE, "BY INDUX STUDIO" under it).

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
| Company graph | Done. 58,255 employers from the 2024 and 2025 Form 5500 health plans (extracts rebuilt December 10). Strict funding labels (rules in `tracer/HANDOFF.md`) |
| WARN layoffs | **Done for eight states:** CA, IL, NJ, NY, PA, TX, VA, WA. One reader per state in `tracer/warn_states/`, downloads by `warn_fetch.py`. December 13 build: 5,873 rows read, 1,849 in the date window, 809 matched to 322 employers, 1,036 kept as unmatched notices, 85 flagged. Only the California matches have been through a blind review |
| WARN, more states | IN and NC readers exist and pass their fixtures, but both sites fail from the Dubai network. FL, GA, OH and MI have no reader: they block non-US traffic. All six need a US network |
| SEC 8-K events | Done. 810 filings from June 1 to December 11, 2026. 186 of the filers are employers in the graph, linked exactly by EIN. Each run starts where the last good one ended |
| News | Done. 11 trade-press RSS feeds, 245 items stored, 8 news events. All 11 feeds answered on December 13. GDELT was tried and dropped |
| Scoring and fit | Done, formula unchanged. Fit stays neutral until a client sends reference customers. Accounts a client marks Meeting or Won now join the reference set (learning) |
| Review gate | **Built, not used yet.** `review.py` makes blind packets and records verdicts in `tracer/private/ledger.csv`. When needs 2 reviewers. The ledger is empty, so all 25 When accounts are held back: 107 items to check. The December 8 reviews (`verify/review_A.md`, `review_B.md`) came before the ledger and are not in it |
| Weekly client run | Done. `client_run.py`: delivery history (new, updated, repeat), statuses from the client state DB, hides Won and Not a fit, review gate, `--preview` for the team, CSV formula guards |
| Monday digest | Done. One plain sentence per account ("One California site closing on January 20, 2027: 404 people leaving."), "8-K" never breaks across lines. Written as `digest.html`, `digest.txt` and a draft `digest.eml`. Nothing is sent |
| Dashboard | Done, hardened (all feed text escaped, digest in a sandboxed frame, CSV guards). Opened as a file, statuses stay in that browser. Served by `serve.py`, the client's team shares them |
| `serve.py` | Built. One key per client, HttpOnly cookie, statuses saved in the client state DB. Runs on this Mac only so far. Needs a US host with HTTPS before a client gets a link |
| Weekly runner | Built: `run_week.py` (fetch, build, rank, dashboards, review packets, health report). Not scheduled yet: waiting on a host |
| Feedback and pilot report | Built: `feedback.py` imports statuses from CRM exports, `pilot_report.py` writes the pilot results page. No client data yet |
| When sample v2 | Done. 10 accounts, checked by two blind reviewers (`verify/`). PDF in `Send now/` |
| Green Imaging sample v4 | Done December 10. Nine accounts, each with stop-loss and employer funding on its latest filing. Two blind reviewers checked it twice (`verify/review_GI_A.md`, `review_GI_B.md`). Build with `engine/make_gi_sample_v4.py`; PDF in `Send now/` |
| Logo | Done. `brand/make_logo.py` writes `logo.svg`, `logo-on-dark.svg` and `icon.svg` from `PRODUCT_NAME`. The old `tracer-*.svg` files stay |
| Team preview | Live at https://indux-trace-preview.netlify.app (noindex). The live copy still says TRACE. The renamed build in `tracer-preview/dist` waits for Hitesh's deploy approval |
| Public product page | Built by `tracer-site/build.py` into `tracer-site/dist`, named Indux Pipeline. **Not deployed.** Check every claim on it is still true before it goes live |

Current When run (`client_run.py when --preview`, December 13). **All 25 accounts are in review, 0 cleared.** Top ten:

| Account | Score | Signal | Note |
|---|---|---|---|
| Weil, Gotshal & Manges | 90 | Five CA and NY sites closing February 4, 2027: 995 leaving | The CA notices were checked on December 8; the NY ones are new |
| Starbucks | 90 | WA and PA closures and layoffs, plus an 8-K | **Needs check:** the PA notice matched a one-word name |
| Health Research, Inc | 89 | One NY site closing December 24: 760 leaving | |
| FedEx | 88 | Nine CA sites closing from February 1, 2027: 693 leaving | **Needs check:** the medical plan is probably under another EIN |
| Owens & Minor | 86 | One VA site closing January 29, 2027: 419 leaving | |
| Ford | 86 | 8-K restructuring, December 1 | SEC only |
| Dole | 85 | One CA site closing January 20, 2027: 404 leaving | In the When sample |
| VS Service | 85 | 8-K restructuring, December 3 | SEC only |
| Buitoni | 83 | One VA site closing December 28: 251 leaving | **Needs check:** one-word name matched outside Virginia |
| Ecolab | 83 | 8-K restructuring, November 17 | SEC only |

## Done since December 10

- Monday digest wording: one plain sentence per account.
- Shared dashboard statuses: `serve.py` and the client state DB.
- Multi-state WARN: eight working states, a reader per state, unmatched notices kept.
- Weekly runner: `run_week.py` with a health report.
- Also: the review gate, delivery history, learning from statuses, `feedback.py`, `pilot_report.py`, the generic name and logo.

## What to pick up next (in order)

1. **Run the two blind reviews on the When queue.**
   - `python3 review.py packet when` writes the packet and a verdicts sheet. Two people review separately and never see each other's sheet. How to check each claim: `verify/REVIEW_GUIDE.md`.
   - Each reviewer records their sheet: `python3 review.py record <file.csv> --reviewer <name>`. Then `python3 review.py status when`.
   - Focus on FedEx, the SEC-only accounts (Ford, VS Service, Ecolab, Kimberly-Clark), the "needs check" ones and every match outside California.
   - Wrong matches also go into `LABELS` or `bad_filers` in `tracer/build_graph.py`, so the graph learns too.
   - The ledger lives in `tracer/private/` (never committed, since the repo is public and the ledger lists each client's companies). Back it up with the state DB.
2. **Pick a US host for `run_week.py` and `serve.py`, with HTTPS.**
   - A small US server is enough: standard-library Python and two SQLite files.
   - Put `serve.py` behind a reverse proxy that serves HTTPS and sets `X-Forwarded-Proto`, so the cookie is Secure. Set client keys in `TRACER_KEYS` or `tracer/private/keys.json`.
   - Schedule `rss_events.py` daily and `run_week.py` weekly, inside 00:00 to 12:00 GMT for Indiana. Back up `tracer/private/` (it can't be rebuilt).
3. **More WARN states from a US network.** Confirm the IN and NC readers live, then write FL, GA, OH and MI readers ("How to add a state reader" in `tracer/HANDOFF.md`). Before IN goes live, decide how its Transfer and Reduction in Hours notices count: today they become layoff events.
4. **Contacts provider.** Clients bring their own contacts until Hitesh picks a licensed provider. Then add contacts per account, firms and roles only in anything we keep.
5. **A first non-health client config:** construction or government contracting. It needs new event sources (building permits, or USAspending and SAM awards) and their event types in `common.SIGNAL_TYPES`. New sources follow `tracer/HANDOFF.md`.
6. **Layoff Radar backtest:** can signals before a WARN filing predict it? Planned, not started.

Later: a fit scoring demo (5 to 10 real customers of a client in `examples`, then check the fit reasons read well).

## Known issues (December 13)

Fixed on December 13: hard flags hidden behind a soft flag, NJ and PA layoffs still ahead being dropped, "Possible Closure" read as a closure, the stray space in names like "Owens & Minor, Inc", individual broker names reaching clients, previews overwriting client files. Review keys now fingerprint the facts shown (effective date; plan size, funding, insurers, firms), so a verdict stops counting when a fact changes.

Still open:
- **Three California Chick-fil-A notices are franchisees', not Chick-fil-A Inc's** (Worthy Integrated Holdings puts it in the When preview at 78). California matching is frozen to the reviewed December 10 rules; fix at the next California review (empty `FROZEN` in `build_graph.py`).
- **Seven audit labels added December 13** (Compass, Everest, Air Company, Emerson, M&M Manufacturing, Jack in the Box WA, Chick-fil-A PA airport) are one auditor's judgment with a cited source. Put them through `review.py` with the When queue.
- **The client key travels in the login link** (`?key=`), so a reverse proxy must not log query strings. No rate limit on wrong keys yet.
- **Firm names made of a person's name plus LLC or Inc** ("Jason Perkins LLC") still show as firms. Needs a policy call.
- **The weekly health report** flags monthly sources (IL, NY) as stale every week: per-state thresholds needed.
- "Data as of" for WARN can show an NJ or PA layoff date rather than the newest notice date.

## Rules (don't break)

- **Accuracy first. A wrong fact in front of a client can end us.**
  - Every claim traces to a source file or URL.
  - No account reaches a client until **two blind reviewers** have passed every item behind it (`require_reviews: 2` in its config).
  - Unreviewed matches stay marked "needs check".
- **"Self-funded"** only when a stop-loss contract is on Schedule A **and** the plan is funded from general assets or a trust. A trust or general-asset tick on the Form 5500 is **not** proof: 49% of those plans also had an insured medical contract.
- **Clients see firms, never individuals.** The dashboard and samples show broker firms only (`is_firm()` in `client_run.py`). WARN readers never keep people in what they return: Virginia's contact and union columns are dropped before the file is saved. Illinois's oldest monthly reports carry contact names in the raw files in `tracer/cache/` (never committed), and the reader never reads those columns.
- **No scraping or reselling personal contact data** (LinkedIn, guessed email formats). US data-broker laws and LinkedIn's terms apply. Contacts will come from a licensed provider, which Hitesh hasn't chosen yet.
- **Nothing is sent, deployed or published without Hitesh's yes.** That covers emails, digests, the public page, Netlify deploys and new prices.
- **Client-facing copy:**
  - no em or en dashes (`common.nodash()` cleans feed text, `load_client()` rejects them in configs);
  - say "Indux Studio" or "we", never a personal name;
  - CAN-SPAM needs a postal address and an opt-out line in every cold email.
- **Be polite to sources.**
  - Respect rate limits and use the generic user agent in `common.UA`.
  - Never get around a bot check, CAPTCHA or login. A WARN reader raises `Blocked` and the state is skipped.
- **Never commit** `tracer.db`, `cache/`, `out/`, `tracer/private/`, DOL raw files or any key or token. The repo is public.

## Waiting on Hitesh

| Decision | Options |
|---|---|
| Host for the weekly run and the dashboards | A US server with HTTPS. Needed for six WARN states, daily news and any client dashboard link |
| Contacts provider | Apollo's terms likely bar resale; People Data Labs is built for embedding |
| Postal address and email signature | Needed for CAN-SPAM |
| SPF and DMARC records on indux.studio | Not set up yet (`Send now/Email DNS records.md`) |
| Deploy approvals | The public page (`tracer-site/dist`), the renamed team preview (`tracer-preview/dist`), and its web address: a page on indux.studio (needs DNS access) or a new domain (about $12) |
| Repo rename (optional) | `indux-trace` to `indux-pipeline` on GitHub. The team preview address could follow |
| Final name | Indux Pipeline is a working name. No trademark search on it is on file. Have a lawyer clear the final name before money goes into the brand |
| Proposed tiers | Not approved yet |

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
