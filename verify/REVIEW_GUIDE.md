# Review guide: the two-reviewer rule

Internal, for the Indux team. Nothing reaches a client until two reviewers, working blind, have checked every claim behind an account. `tracer/review.py` and the ledger `tracer/private/ledger.csv` turn that rule into code: `client_run.py` delivers an account only when each of its items has the client's `require_reviews` (2 for any real client) `ok` verdicts from different reviewers and none says `wrong`.

This guide draws on the first three blind reviews (`review_A.md`, `review_B.md`, `review_GI_A.md`) and the funding rules in `tracer/HANDOFF.md`. Every mistake listed under "Seen before" below was real and was caught by a reviewer.

## 1. What you review

Each account rests on items. Each item has a key:

| Key | What it covers |
|---|---|
| `E:<12 hex>` | One event: the fact (a WARN notice, an 8-K, a headline) **and** its match to this company. `common.ekey(ein, type, date, title)` |
| `P:<EIN-plan number>:<year>` | The Form 5500 plan facts the client sees: participants, plan year start, funding label, firms paid, and that this is the right plan for this company |

Verdicts:

| Verdict | When |
|---|---|
| `ok` | You opened the source yourself and every part of the claim holds, including the match to this company |
| `wrong` | Any part is false: wrong company, wrong date, wrong count, wrong plan, temporary shown as permanent. A `wrong` event is removed from the account at the next run; a `wrong` plan item holds the whole account back |
| `unsure` | You could not open the source, or it is ambiguous. It counts as no verdict, so the item stays open |

`wrong` and `unsure` need a note: what is wrong, and the source you used (URL, file and row, or filing ACK ID). Write notes in plain words. Never record a verdict for something you did not check.

## 2. How to check each kind of claim

### WARN notice (`warn_layoff`, `warn_closure`)

Open the state's WARN report at the link (California: the EDD WARN report, `warn/raw/` holds the copy the graph used; other states: the state page the reader cites). Find the row by filer name **and** address.

- **Same employer.** The filer name and site must fit this company, not a namesake. Check the industry: Levy Restaurants at the Oakland Coliseum was once matched to The Levy Company, a highway contractor in Texas.
- **Site suffixes.** Filers like "Qualcomm Incorporated (3165 Kifer Road)" or "Federal Express Corporation - Gardena" are the same company. Search by keyword too, because the same notice often lists more sites than the one in the item (Qualcomm's 13 Nov notice had nine more sites, 517 people, not 442).
- **Dates.** Notice (filed) date and effective date both match the row. "Ahead" means the effective date is after the run date.
- **Headcount** matches the row for that site.
- **Kind.** Closure or layoff, and **permanent**. Temporary layoffs and temporary closures are never a reason to call (Dreyer's, Fender and Neil Jones were temporary).
- **Ownership.** If the company was bought, the buyer makes the decision (Crinetics had been owned by Vertex since 1 Sep 2026; the cut was Vertex's integration). Mark `wrong` with the note when the match itself no longer holds, `unsure` when you can't tell.
- **Press dates differ.** When news reports a different closure date from the WARN effective date (Dole: March 2027 in the press, January 20 on the notice), the item is still `ok` for what the notice says, but put the press date in the note.

### SEC 8-K (`sec_restructuring`, `sec_bankruptcy`, `sec_acquisition`)

Open the filing at the link on sec.gov (EDGAR, no login).

- **Filer.** The cover page names this company; its EIN (IRS Employer Identification No.) or CIK matches. SEC matches are by EIN, so check that the EIN on the filing is the EIN of the account.
- **Date.** The filing date (not the event date inside it) matches.
- **Item.** 2.05 restructuring or exit costs, 1.03 bankruptcy or receivership, 2.01 completed acquisition or disposition. The item number must appear in the filing.
- **Substance.** For 2.05, note in one line what is being cut (sites, people, a share of staff). The client will read "restructuring costs", so a 2.05 about, say, an impairment only, with no people affected, is `ok` but say so in the note.
- **Parent and subsidiary.** If the 8-K is filed by a parent and the plan sits under a subsidiary EIN (or the reverse), the match is `wrong` unless the account is the filer.

### News (`news_*`)

Open the article at the link.

- **Real and dated.** The article exists, the date matches, the headline says what the item says.
- **About this company.** The company is the subject of the headline, not a namesake and not one name in a roundup. Matches are on the headline only, and every one is stored as "headline, verify", so this check matters most here.
- **Paywalled or blocked:** mark `unsure` with the note. Never get around a paywall, login or bot check.

### Plan facts (`P:` items)

Use the public Form 5500 filing: EFAST2 search (https://www.efast.dol.gov/5500Search/) by EIN, or the DOL Form 5500 datasets. `data/hist/<year>.json` is our extract; check it against the filing, not the other way round.

- **Right plan.** It is the company's medical plan: not an FSA or HRA only, not dental or vision only, not a plan that filed a **final** return, not a sister company's plan. Example: the graph links FedEx to a 1,327-person plan under EIN 710427007, and an open label says its medical plan is probably under another EIN. If the filing confirms that, the plan item is `wrong`.
- **Company status.** Check `LAST_RPT_SPONS_NAME`, the 401(k) plan under the same EIN, and news for a sale, merger or new name. Two of the first ten Green Imaging accounts had been bought.
- **Participants.** "People on the plan" (`TOT_PARTCP_BOY_CNT`) counts everyone in any benefit, including life, disability and dental. When the plan shows a stand-alone stop-loss contract with a lower "persons covered", note that number (Apache: 4,012 participants, stop-loss covering 953).
- **Plan year start.** Must match the filing. A short plan year means the plan year changed; use the full-year filing (CEC's short 2025 year made "September 1" wrong).
- **Firms paid.** Schedule C and Schedule A broker fees. Firms only, never a person's name. Check for firms that were bought (USI is part of Aon since November 16, 2026; HUB bought ANCO).
- **Funding label (strict rule).** Check the label against Schedule A and the funding boxes (line 9a and 9b):

| Label | Holds only when |
|---|---|
| `stop-loss on file (self-funded, verify contract)` | Schedule A shows a stop-loss contract **and** the plan is funded from general assets or a trust |
| `...; shares a contract with health cover` | As above, but stop-loss sits on one contract with health cover |
| `stop-loss line on an insurance-only plan (likely insured)` | Stop-loss is ticked but the funding boxes say insurance only (Whirlwind Steel: a Blue Cross contract that paid $6.54M of $6.77M premium in claims) |
| `no insured medical contract on file` | No insured medical contract on Schedule A. Probably self-funded with stop-loss held outside the plan, but we **don't say so** |
| `insured contract on file` | Fully insured medical on Schedule A |

  - A trust or general-asset tick alone is **not** proof of self-funding: 49% of those plans also had an insured medical contract, and FSAs alone set it.
  - Stop-loss premium is on line 9a or **10a**; most sit on 10a.
  - Blue Cross on a self-funded plan often reports the plan's whole claims as a contract: compare claims with premium.
  - Never write "first self-funded year". At most: "first stop-loss contract on its filing". Employers often hold stop-loss outside the plan, and Cigna level-funded plans file a "health" contract.

## 3. Running two blind reviews with two Claude agents

The rule is two **independent** checks. With Claude agents, that means two separate sessions that never see each other's work.

1. **Make the packet once** (the person running the week):

   ```bash
   cd tracer
   python3 review.py packet when          # -> out/when/review/packet_<date>.md and verdicts_template.csv
   ```

   The packet is blind: it shows the claims and their sources, never earlier verdicts. `--all` lists every item of every pending account, not only items still short of reviews.

2. **Give each reviewer its own copy** in its own folder, for example `~/review/<date>/A/` and `~/review/<date>/B/`: the packet, the template, and this guide. Not the ledger, not `verify/review_*.md` from this round, not the other folder.

3. **Start reviewer A** as a fresh Claude session (no shared conversation, no subagent of the session that built the run), working only in folder A. Prompt:

   > You are reviewer A. Check every item in packet_<date>.md against its source, following REVIEW_GUIDE.md. Open each source yourself. Fill verdicts_template.csv in this folder: verdict ok, wrong or unsure; a note with the reason and the source for every wrong or unsure. Do not open any other folder, tracer/private/ledger.csv, or any other reviewer's notes. Do not edit anything outside this folder. Be polite to sources: no logins, no getting around bot checks or paywalls (mark those unsure).

4. **Start reviewer B** the same way in folder B, in a separate session, with "reviewer B". B must not see A's file or notes, and A's session must not be resumed into B.

5. **Record each file** with a reviewer name that stays the same week to week (names compare without case, so `A` and `a` are one reviewer):

   ```bash
   python3 review.py record ~/review/<date>/A/verdicts_template.csv --reviewer claude-a
   python3 review.py record ~/review/<date>/B/verdicts_template.csv --reviewer claude-b
   python3 review.py status when          # cleared and pending counts
   ```

   `record` checks the whole file first and writes nothing on any error (bad key, bad verdict, a wrong or unsure without a note). Rows with an empty verdict are skipped. The latest verdict per key and reviewer wins, so a reviewer who rechecks an item simply records again.

6. **Settle disagreements.** If A says `ok` and B says `wrong`, the item is blocked. Read both notes, open the source, and fix the cause in the engine (wrong matches go into `LABELS` in `tracer/build_graph.py`, confirmed ones into its `verified` set). Re-run, make a new packet, and have the item checked again. Never overwrite a reviewer's verdict by recording it under their name.

7. **Then run the week:** `python3 client_run.py when` writes only cleared accounts to the dashboard, digest and CSV; the rest are in `out/when/review_queue.json`. `--preview` shows pending accounts too, marked `cleared: false`, for the team only.

Hitesh can be one of the two reviewers. A person who built or changed the matcher for an account should not review that account.
