# Tracer engine internals

Python 3 standard library only. One SQLite file (`tracer.db`) holds the graph. Each script owns one step and can be re-run on its own.

## Pipeline

```
DOL Form 5500 zips ─> data/build_history.py ─> data/hist/<year>.json
                                                  │
WARN .xlsx ───────────────> build_graph.py ───────┤  company, plan, firm, site, label, warn_* and plan_* events
SEC EDGAR full-text ──────> sec_events.py ────────┤  sec_* events, linked by EIN (cache/sub_<cik>.json)
Trade-press RSS ──────────> rss_events.py ────────┘  rss_item history + news_* events
                                                  │
clients/<slug>.json ──────> client_run.py ─> out/<slug>/accounts.json, tracer-<slug>-<date>.csv, digest.html
                            dashboard.py ──> out/<slug>/dashboard/index.html
```

`build_graph.py` clears only the tables it owns. SEC events, news events and the stored RSS items survive a rebuild, because old feed items can't be fetched again. It also re-attaches CIK and ticker from the SEC events.

## Schema (`common.py`)

| Table | Key columns |
|---|---|
| `company` | ein (PK), name, norm, city, state, zip, naics, people, people_prev, cik, ticker |
| `plan` | key `EIN-PN` (PK), ein, year, participants, active, plan_year_begin, fund, medical (JSON list of insurers), stoploss ([carrier, from, to, premium 9a+10a, persons covered, claims paid, also-health flag]), final, union_flag |
| `firm` | plan_key, name, comp (dollars paid), city, state |
| `site` | ein, address, county, source |
| `event` | ein, date (filed or reported), effective, type, strength 0 to 1, title, detail (JSON), source, url, confidence, flags. Unique on (ein, type, date, title) |
| `label` | kind (`warn_match`, `plan`, `company`), key, verdict (`wrong`, `ended`, `not_medical`, `merged`, `review`), reason, source |
| `rss_item` | link (PK), feed, title, summary, date |

`norm()` uppercases a name, drops anything after "DBA", strips punctuation and removes legal words (INC, LLC, CORP, THE...). All name matching uses it.

## Event types and strength

| Type | Strength | From |
|---|---|---|
| `warn_closure` / `warn_layoff` / temporary | 1.0 / 0.8 / 0.3 | WARN |
| `sec_restructuring` (8-K 2.05) / `sec_bankruptcy` (1.03) / `sec_acquisition` (2.01) | 0.9 / 0.9 / 0.6 | SEC |
| `news_bankruptcy` / `news_layoff` / `news_closure` / `news_acquisition` | 0.8 / 0.7 / 0.7 / 0.5 | RSS headlines |
| `plan_growth` / `plan_shrink` | | 25% or more change in plan size, 2024 to 2025 |

## Matching rules (where false positives come from)

**WARN to employer** (`build_graph.py`)
- Site suffixes are stripped from the filer name: anything in "(...)" and anything after " - ".
- Hard flags drop the event from client runs:
  - a different company (from the reviewer labels);
  - a temporary layoff;
  - more people laid off than the plan covers.
- A soft flag keeps the event but marks it: a one-word name matched outside California. Shown as "check: ...".
- Confidence grades:
  - `verified`: in the reviewed EIN set;
  - `high`: California;
  - `medium`;
  - `needs check`;
  - `low`.

**SEC to employer**
- Exact: the EDGAR submissions file gives the filer's EIN.
- No name guessing.

**News to employer** (`rss_events.py`)
- The full normalised name must appear in the **headline**. The summary is ignored, because roundups mention many companies.
- One-word names need 6 or more letters and must not be dictionary words (`/usr/share/dict/words`).
- Names made only of ordinary words ("The Children's Place") count only when the headline writes them as a proper name.
- Every match is stored as `headline, verify`.

## Funding labels (strict, tightened December 10, 2026)

| Label | Means |
|---|---|
| `stop-loss on file (self-funded, verify contract)` | Schedule A shows a stop-loss contract **and** the plan is funded from general assets or a trust. The only case we call self-funded |
| `...; shares a contract with health cover` | Same, but stop-loss sits on one contract with health cover. Flag it to confirm |
| `stop-loss line on an insurance-only plan (likely insured)` | Stop-loss is ticked but the funding boxes say insurance only: usually an experience-rated insured contract (Whirlwind Steel was one) |
| `no insured medical contract on file` | Probably self-funded with the stop-loss held outside the plan, but **don't say so** |
| `insured contract on file` | Fully insured medical on Schedule A |

Plans that filed a final return in 2024 or 2025 are dropped (`ended` in `build_graph.py`). To overrule one plan by hand, add it to `FUND_OVERRIDE` in `build_graph.py`.

What the Form 5500 can and can't tell you (from the two Green Imaging reviews):
- **Stop-loss premium.** It's on line 9a or line **10a**. Most stop-loss premiums sit on 10a, and `data/build_history.py` reads both.
- **People covered.** "People on the plan" (`l`) counts everyone in any benefit, including life, disability and dental. For medical, use the stop-loss contract's persons covered (`sl[4]`) when it is lower and the contract is stand-alone.
- **Switching to self-funding.** A missing stop-loss contract does not mean the plan was insured: employers often hold stop-loss outside the plan, and Cigna level-funded plans file a "health" contract. Write "first stop-loss contract on its filing", never "first self-funded year".
- **Blue Cross on a self-funded plan.** It often reports the plan's whole claims as a contract, which looks like a huge "premium". Check claims against premium.
- **Short plan years.** A short year means the plan year changed. The extract prefers the full-year filing.
- **Status.** Always check ownership changes: `LAST_RPT_SPONS_NAME`, the 401(k) sponsor under the same EIN, and news. Two of the first ten Green Imaging accounts had been bought.

## Scoring (`client_run.py`)

```
score = 100 x (0.45 x signal + 0.35 x scale + 0.20 x fit)
signal = max over events of strength x client weight x timing, + 0.08 per extra distinct event type (cap 1)
timing = effective date still ahead: 1.0 within 90 days, else 0.7; already past: 1.0 within 30 days of the filed date, 0.8 within 60, 0.55 within 120, else 0.3
scale  = log10(people leaving, or plan size x unknown_share) / log10(scale_top)
fit    = share of the client's reference customers matching on industry (NAICS 4) 0.30, size band 0.20, broker family 0.15,
         insurers 0.15, state 0.10, funding 0.10; neutral 0.5 when there are no references
```

Some accounts are skipped:
- companies labelled `merged`;
- plans that filed a final return;
- events with hard flags.

Broker lists are deduplicated by first word ("Lockton Compnaies" and "Lockton Companies" count as one) and limited to firms only.

## Client config (`clients/<slug>.json`)

| Field | Meaning |
|---|---|
| `name`, `product` | Shown on the dashboard |
| `money` | `"cobra"` adds the cover value, at $2,378 per person leaving |
| `signals` | Event types this client cares about |
| `weights` | Per-type multiplier, e.g. acquisitions count less for When |
| `window_days` | How far back events count |
| `scale_top` | Number of people that counts as the maximum scale |
| `unknown_share` | Share of the plan assumed affected when the count is unknown |
| `states` | Optional state filter |
| `examples` | Reference customers, by name or EIN, for fit |
| `max_accounts` | How many accounts to deliver |
| `play` | Opening message with `{event}` and `{leaving}` |

## Adding a data source

1. Write a script that inserts `event` rows. Give each one:
   - a real `url`;
   - a `confidence` that says how the company was matched;
   - a `strength`.

   Prefer exact IDs (EIN, CIK, UEI) to name matching.
2. If you must match names, reuse `norm()` and the rules above, then **review a sample by hand** before trusting it.
3. Add the new type to a client's `signals` and rerun `client_run.py`.
