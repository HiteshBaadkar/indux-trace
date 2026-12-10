# Tracer by Indux Studio

Tracer turns free US government data into a short, ranked list of companies a B2B vendor should call this week. Each one comes with a dated reason to call, the money at stake, the firms already paid on the company's plan, a written opening line, and links to every source.

Example: a company files a layoff notice. The 1,000 people leaving will need health cover, so the layoff is a reason for a severance-cover vendor (When) to call. Tracer finds the notice, links it to the company's health plan, works out the size of the opportunity, and writes the play.

Start with **[HANDOFF.md](HANDOFF.md)** for what's done, what's next and the rules. The engine internals are in **[tracer/HANDOFF.md](tracer/HANDOFF.md)**.

## Folder map

| Folder | What it is |
|---|---|
| `tracer/` | **The engine** (Python 3, standard library only): graph, event feeds, scoring, dashboard |
| `tracer/clients/` | One JSON config per client (signals, weights, window, sales play) |
| `data/` | Downloads and compacts the DOL Form 5500 bulk files the graph is built from |
| `engine/` | Earlier hand-built sample scripts (When v1 and v2), the WARN matcher, an .xlsx reader, sample CSS |
| `verify/` | The two blind reviews of the When sample (`review_A.md`, `review_B.md`) |
| `warn/raw/` | The California EDD WARN report used so far |
| `prices/raw/` | Houston MRI cash prices behind the Green Imaging sample |
| `When sample/`, `Green Imaging sample/` | The samples as HTML and PDF |
| `Send now/` | First emails, decision makers, trust audit. **Nothing here is sent without Hitesh's yes** |
| `tracer-preview/` | Internal explainer and mock-up for the team: https://indux-trace-preview.netlify.app |
| `tracer-site/` | The public Tracer page (not deployed yet) |
| `brand/` | Tracer logo files (navy `#0F1B2D`, gold `#C99A3B`) |

## Quick start (about 30 minutes the first time)

```bash
# 1. Form 5500 data: about 55 MB per year, public, from the US Department of Labor
bash data/fetch_dol.sh 2024 2025
python3 data/build_history.py 2024 2025        # writes data/hist/2024.json and 2025.json

# 2. The engine
cd tracer
python3 build_graph.py                          # about 5 s: 60k employers, plans, firms, WARN events
python3 sec_events.py 2026-06-01                # SEC 8-K events, about 20 min the first time (cached after)
python3 rss_events.py                           # trade-press news; run daily, feeds keep only recent items
python3 client_run.py when                      # rank accounts for one client -> out/when/
python3 dashboard.py when                       # -> out/when/dashboard/index.html
python3 -m http.server 8093 -d out/when/dashboard
```

No packages to install. `tracer.db`, `cache/`, `out/` and the DOL files are never committed: the scripts rebuild them.

To point the engine at Form 5500 extracts stored somewhere else, set `TRACER_HIST=/path/to/hist`.

## Data sources

| Source | What it gives | Script |
|---|---|---|
| DOL Form 5500 and Schedules A and C | Every US employer health plan with 100+ people: size, insurers, stop-loss, plan year start, firms paid | `data/build_history.py`, `tracer/build_graph.py` |
| State WARN notices (California so far) | Layoffs and closures with dates, site and headcount | `tracer/build_graph.py` |
| SEC EDGAR 8-K full-text search | Restructuring (Item 2.05), bankruptcy (1.03), acquisitions (2.01), linked by EIN | `tracer/sec_events.py` |
| Trade-press RSS (11 feeds) | Layoffs, closures, bankruptcies, deals named in headlines | `tracer/rss_events.py` |
