# Tracer handoff

Last updated December 10, 2026. For Mayank and anyone else picking this up. Hitesh owns every decision on prices, messages and deploys.

**Name:** the product is **Tracer** (renamed from TRACE on December 10, 2026). Write "Tracer" in text; the logo wordmark is TRACER in capitals. Folders, files, the database (`tracer/tracer.db`) and the settings (`TRACER_HIST`, `TRACER_DOL_RAW`) all use the new name. Only the first commit message still says TRACE. Tracer is a working name for now: see the trademark row under the decisions below. The GitHub repo and the team preview keep "trace" in their addresses until Hitesh approves renaming them.

## The business in one paragraph

We sell Tracer to US B2B vendors whose buyers show up in public data: benefits vendors, severance-cover and outplacement firms, liquidators, brokers, and later construction suppliers, lenders and staffing firms. Each week a client gets 10 to 25 ranked accounts, each with a dated reason to call, the money at stake, the firms on the plan, a written play and the sources. BenefitFlow is the closest competitor: it tells a vendor *who*. Tracer tells them who, why now, how much and what to say, and it does the work for them. It also covers layoff, SEC and price signals that BenefitFlow doesn't.

**Prices Hitesh has approved:** free 10-account sample, then a $2,500 pilot, then $3,000 a month. These tiers are **proposed only, not approved**:
- Self-serve, $800
- Growth, $5,000
- exclusivity, +$1,000
- outreach, +$3,000

Don't quote any of those.

## Where things stand

| Piece | State |
|---|---|
| Company graph | Done. 58,255 employers from the 2024 and 2025 Form 5500 health plans, on extracts rebuilt December 10. The rebuild reads stop-loss premiums from line 10a, adds persons covered, prefers full-year filings and amendments, and drops plans that ended or moved to a new EIN. Funding labels are strict (see the rules below) |
| WARN layoffs | Done for **California only** (EDD report, 1 Jul to 2 Dec 2026). 639 rows, 318 matched to an employer, 23 flagged for a person to check |
| SEC 8-K events | Done. 801 filings since 1 Jun 2026, 184 employers linked exactly by EIN |
| News | Done. 11 trade-press RSS feeds, 135 items stored, 7 events, all checked as real. GDELT was tried and dropped (rate limits, empty results) |
| Scoring and fit | Done. Fit stays neutral until a client gives us reference customers |
| Client dashboard, CRM CSV, Monday digest | Done, local only. Status buttons are saved only in the viewer's browser |
| When sample v2 | Done. 10 accounts, checked by two blind reviewers (`verify/`). PDF rebuilt December 10 with clean metadata and a contact line (`engine/make_pdf.py`) |
| Green Imaging sample | **Done December 10 (v4).** Nine accounts, each with stop-loss and employer funding on its latest filing. Two blind reviewers checked it, then checked it again after their fixes went in (`verify/review_GI_A.md`, `review_GI_B.md`). Build with `engine/make_gi_sample_v4.py`; the PDF is in `Send now/`. v1 failed the strict rule (none of its 10 accounts had stop-loss on file) |
| Team preview | Live: https://indux-trace-preview.netlify.app (noindex). The live copy still says TRACE; the renamed build in `tracer-preview/dist` waits for Hitesh's deploy approval |
| Public Tracer page | Built in `tracer-site/dist`, **not deployed**. Some features it describes aren't finished, so soften or finish them first |

Current When run (`python3 tracer/client_run.py when`), top accounts:

| Account | Score | Note |
|---|---|---|
| FedEx | 88 | 693 leaving; **needs check**: the medical plan is probably under another EIN |
| Ford | 86 | |
| Dole | 85 | |
| VS Service | 85 | |
| Ecolab | 83 | |
| Intel | 81 | |
| Kimberly-Clark | 81 | |

Ford, Ecolab, Kimberly-Clark, Intel, PVH and VS Service rest on SEC filings alone and **haven't been reviewed yet**.

## What to pick up next (in order)

1. **Two-reviewer check of the live When top 10.**
   - Focus on the SEC-only accounts and FedEx.
   - Two people (or two separate passes) check every account blind, using the format in `verify/review_A.md`.
   - Wrong matches go into `LABELS` in `tracer/build_graph.py`; confirmed ones go into its `verified` set.
2. **More WARN states.** California is the only state so far.
   - Start with NY, TX, WA, IL and NJ, which publish WARN data as files or tables.
   - Each state needs a reader that feeds the same `event` rows.
3. **Before Green Imaging and When go out:** on the morning of the send, re-open the sources for the account named in each email (`Send now/First emails v2.md`).
4. **A first non-healthcare client config:** construction or government contracting.
   - That needs new event sources: building permits or USAspending/SAM awards.
   - New sources follow the pattern in `tracer/HANDOFF.md`.
5. **Fit scoring demo:** put 5 to 10 real customers of a client in `examples` and check that the fit reasons read well.
6. **Daily run** of `rss_events.py` and `sec_events.py`, because RSS feeds only hold their newest items. Waiting on Hitesh's OK for where it runs.
7. **Layoff Radar backtest:** can signals before a WARN filing predict it? Planned, not started.
8. **Monday digest wording** (`tracer/client_run.py`): each line is still a raw record title, such as "WARN: 74 closure permanent at 3150 N. Paseo Mercado...". Rewrite each as one plain sentence per account, for example "Nine California sites closing from February 1, 2027: 693 people leaving", and keep "8-K" from breaking across lines.
9. Dashboard statuses saved somewhere shared instead of in the browser.

## Rules (don't break)

- **Accuracy first. A wrong fact in front of a client can end us.**
  - Every claim traces to a source file or URL.
  - No sample ships until **two blind reviewers** have checked every account.
  - Unreviewed matches stay marked "verify" or "needs check".
- **"Self-funded"** only when a stop-loss contract is on Schedule A **and** the plan is funded from general assets or a trust. A trust or general-asset tick on the Form 5500 is **not** proof: 49% of those plans also had an insured medical contract.
- **Clients see firms, never individuals.** The dashboard and samples show broker firms only (`is_firm()` in `client_run.py`). Internal working files can hold whatever the filing says.
- **No scraping or reselling personal contact data** (LinkedIn, guessed email formats). US data-broker laws and LinkedIn's terms apply. Contacts will come from a licensed provider, which Hitesh hasn't chosen yet.
- **Nothing is sent, deployed or published without Hitesh's yes.** That covers emails, the public page, Netlify deploys and new prices.
- **Client-facing copy:**
  - no em or en dashes;
  - say "Indux Studio" or "we", never a personal name;
  - CAN-SPAM needs a postal address and an opt-out line in every cold email.
- **Be polite to sources.**
  - Respect rate limits and use the generic user agent in `common.UA`.
  - Never get around a bot check (Google News shows one, so it isn't used).
- **Never commit** `tracer.db`, `cache/`, `out/`, DOL raw files or any key or token.

## Waiting on Hitesh

| Decision | Options |
|---|---|
| Web address | tracer.indux.studio (needs DNS access) or a new domain (about $12) |
| Email signature and postal address | Needed for CAN-SPAM |
| SPF and DMARC records on indux.studio | Not set up yet |
| Contacts provider | Apollo's terms likely bar resale; People Data Labs is built for embedding |
| Public page | Deploy approval |
| Name and trademark | **TRACER is already a US trademark.** A check on December 10 found it registered on November 3, 2026 by Focus IP (Tracer AI), Reg. 8533794, for "analyzing and compiling business data" and "preparation of business reports". Tracer Labs (marketing data) also holds TRACER, and in US data "tracer" usually means people search (Tracers, InfoTracer). Fine as a quiet working name for pilots. Settle the final name with a trademark lawyer before the public page goes live or any money goes into the brand. Notes: `verify/name_check_tracer.md` |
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
- the Tracer page live on indux.studio.
