# Review guide: the two-reviewer rule

Internal, for the Indux team. Nothing reaches a client until two reviewers, working blind, have checked every claim behind an account. `tracer/review.py` and the ledger `tracer/private/ledger.csv` turn that rule into code: `client_run.py` delivers an account only when each of its items has the client's `require_reviews` (2 for any real client) `ok` verdicts from different reviewers and none says `wrong`.

This guide draws on the first blind reviews of the samples (`review_A.md`, `review_B.md`, `review_GI_A.md`), the two review rounds on the When accounts in the ledger (December 13 and 14, 2026), and the rules in `tracer/HANDOFF.md`. Every example below was real and was caught by a reviewer.

Two ways to review, same rules: in the browser, on the console's Review page (section 3), or on packet files, for example with two Claude sessions (section 4). Both write the same ledger through `review.record`.

## 1. What you review

Each account rests on items. Each item has a key:

| Key | What it covers |
|---|---|
| `E:<12 hex>` | One event: the fact (a WARN notice, an 8-K, a headline) **and** its match to this company. A hash of the EIN, type, date and title, with the effective date (and, for NJ and PA, the published month) folded in: `common.event_review_key` |
| `P:<EIN-plan number>:<year>:<6 hex>` | The Form 5500 plan facts the client sees: participants, plan year start, funding label, insurers, firms paid, and that this is the right plan for this company. The last part fingerprints those facts |

A verdict counts only for the facts it was given on. When a date, a count, a label or a firm changes, the key changes and the item comes back to the queue.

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
  - **NJ and PA publish no notice day**, only the month a notice was posted (NJ) or received (PA). The item says "notice posted November 2026" or "notice received October 2026": check that month.
  - **"Check the date"** on an item means the engine changed or doubts a date. Open the notice document itself, not only the state's table. Two kinds: a row whose effective date is far from the other rows of the same notice, and a notice giving fewer than 60 days between notice and effective date. Qualcomm, CA, November 13: nine sites say January 12, 2027, one says January 12, 2026; the engine shows 2027 as a likely typo. EDD doesn't publish the letter, so both reviewers marked it `unsure`, rightly. Haynes Furniture, VA: the table said 12/13/2026, the letter February 15 to 28, 2027.
- **A date only the letter could settle** (rule since December 18, after four rounds could not clear them). When the state's row matches the item in every field and the only doubt is a date the state does not publish a letter for (California publishes none), the item is `ok` **if the packet shows the client is told the state's own date** (the timeline's "the state lists ..." note, or the date exactly as the state gives it). Put the doubt in the note. It stays `unsure` when the client would read a date the state does not list. Since December 18 (round five, Qualcomm) a row whose date looks like a typo against the other rows of its notice is shown with **no layoff date of its own**, the client is told the state's own date for that site, and the account's sentence counts only the sites whose dates stand. Check that the packet says so.
- **Headcount** matches the row for that site.
- **Kind.** Closure or layoff, and **permanent**. Temporary layoffs and temporary closures are never a reason to call (Dreyer's, Fender and Neil Jones were temporary).
- **Ownership.** If the company was bought, the buyer makes the decision (Crinetics had been owned by Vertex since 1 Sep 2026; the cut was Vertex's integration). Mark `wrong` with the note when the match itself no longer holds, `unsure` when you can't tell.
- **Jobs really end.** A "closure" that moves the staff to another employer is not a reason to call. Health Research, NY: the Buffalo notice moves the division to Roswell Park under a state bill, with staff kept in their jobs.
- **The EIN is the employer's.** Health Research's EIN holds only its retiree trust; the employer's own plan is filed under another EIN. The match was marked `wrong`.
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

### Contact from visa labor filings (`V:` items, since December 18)

The person an employer named as its point of contact on its labor condition applications (Form ETA-9035: H-1B, H-1B1, E-3), matched by the employer's tax ID. Your source is `lca_rows.csv` in your folder: the Labor Department's own rows for that tax ID, copied unchanged from its quarterly disclosure file by `review.py lca-rows`, with the file name and its SHA-256 on every row. Never use the engine's own summary (`cache/lca.json`).
- `ok`: a row with `CASE_STATUS` Certified under that tax ID names this person (`EMPLOYER_POC_FIRST_NAME`, `EMPLOYER_POC_LAST_NAME`), with this job title, phone and email. A phone may differ in format only.
- `wrong`: any part differs, or no row names the person.
- `unsure`: there are no rows for that tax ID in `lca_rows.csv`.
A `V:` item never holds an account back: until it has two `ok` verdicts the contact is simply not shown to the client.

### Plan grew or shrank (`plan_growth`, `plan_shrink`)

The engine compares two filings of the same plan: the earlier plan year and the latest. These items have no web link; the packet names both filings (EFAST2 by EIN, or the DOL datasets for each year).

- **Same plan.** Both counts come from this EIN and plan number, or from the EIN-PN the plan was refiled from. Never a sister plan or another plan of the same company (CVS once "shrank" from its welfare plan to its retiree plan).
- **The counts.** "Participants" is `TOT_PARTCP_BOY_CNT`, at the start of each plan year. Both numbers must be on the filings.
- **Why it moved.** If the jump comes from a merger, a sister plan folded in, a refiling or a counting change, the item is still `ok` when the counts are right, but say so in the note: the play reads differently.

### Plan facts (`P:` items)

Use the public Form 5500 filing: EFAST2 search (https://www.efast.dol.gov/5500Search/) by EIN, or the DOL Form 5500 datasets. `data/hist/<year>.json` is our extract; check it against the filing, not the other way round.

- **Right plan.** Since December 14 the engine shows only the employer's **current medical plan**: a plan ticking welfare code 4A (health), read from its newest plan year on file, never an FSA or HRA only, an EAP, a retiree-only plan, an accident or injury plan, a plan with no active participants, or a plan that filed a **final** return (rules in `tracer/HANDOFF.md`). Check it anyway: not dental or vision only, not a sister company's plan, not a plan for one group of staff only. FedEx: the graph showed the pilots' health FSA, then plan 527, the Group Health Plan for Pilots only; FedEx Corporation's group health plan is under another EIN. Both were marked `wrong`.
- **No plan facts.** When an EIN files only side plans, the account shows no plan facts and has no `P:` item. Its WARN items carry "no current medical plan to show under this EIN": check the match on those items with that in mind.
- **Company status.** Check `LAST_RPT_SPONS_NAME`, the 401(k) plan under the same EIN, and news for a sale, merger or new name. Two of the first ten Green Imaging accounts had been bought.
- **Participants.** "People on the plan" (`TOT_PARTCP_BOY_CNT`) counts everyone in any benefit, including life, disability and dental. When the plan shows a stand-alone stop-loss contract with a lower "persons covered", note that number (Apache: 4,012 participants, stop-loss covering 953). On a first filing the start-of-year count can be a placeholder: Our Home's first filing says 100 at the start and 889 active at the end. Say so in the note.
- **Participants shown can differ from the filing's line, with a reason** (since December 17): when a count is a one-off spike far above both the year-end active count and the previous filing (R.E. Pierson: 224, then 22,260, then 245 active) or a first filing's start count is a placeholder, the active count shows and the account carries a review note saying so. Check the shown number against the active line the note names.
- **Renewal from a contract.** When the client is told "Its largest health insurance contract renews <date>", the month and day are the policy start of the largest medical or stop-loss contract on Schedule A, which differs from the plan year start on that filing (Nyx: plan year May 1, every contract from October 1).
- **Renewal date** (since December 18). When the packet says "the client is told: Health plan year renews June 1, 2027", the month and day must be the plan year start on the latest full-year filing. It has no item of its own: a wrong renewal date makes the plan item `wrong`.
- **People shown** (since December 18). The packet lists the person named on the account and their phone. The name must be the one who signed the cited Form 5500 for the sponsor or administrator (`SPONS_SIGNED_NAME`, `ADMIN_SIGNED_NAME`), and the phone the sponsor's phone on the filing (`SPONS_DFE_PHONE_NUM`). A name that is not on the filing it cites makes the plan item `wrong`. Each person's source is printed next to them. A person from a company release is checked against that release. **A contact from the visa labor filings is not part of the plan item** (since December 18, round five: Woodward's item was held over a name that is on the Labor Department's file, not the Form 5500). It is a `V:` item of its own (below).
- **Plan year start.** Must match the filing. Since December 17 a plan whose latest filing is a short plan year shows no plan year start; its review note gives the short year. A short plan year means the plan year changed; use the full-year filing (CEC's short 2025 year made "September 1" wrong).
- **Firms paid.** Schedule A broker fees; when Schedule A lists no broker, the broker and consultant firms paid on Schedule C (never a claims administrator, pharmacy benefit manager or insurer). Never the employer itself. Firms only, never a person's name. Check for firms that were bought (USI is part of Aon since November 16, 2026; HUB bought ANCO).
- **Funding label (strict rule).** Check the label against Schedule A and the funding boxes (line 9a and 9b):

| Label | Holds only when |
|---|---|
| `stop-loss on file (self-funded, verify contract)` | Schedule A shows a stop-loss contract **and** the plan is funded from general assets or a trust |
| `...; shares a contract with health cover` | As above, but stop-loss sits on one contract with health cover |
| `stop-loss line on an insurance-only plan (likely insured)` | Stop-loss is ticked but the funding boxes say insurance only (Whirlwind Steel: a Blue Cross contract that paid $6.54M of $6.77M premium in claims) |
| `no insured medical contract on file` | No insured medical contract on Schedule A. Probably self-funded with stop-loss held outside the plan, but we **don't say so** |
| `partly insured on the filing: insured medical covers about N of M active participants; ...` | Insured medical contracts cover under 80% of the active participants, and the plan also pays benefits from general assets or a trust (no stop-loss filed). Check both numbers: persons covered on the insured medical contracts, and active participants at year end (Kimberly-Clark: 28 of 11,661) |
| `insured contract on file` | Insured medical on Schedule A, covering 80% or more of active participants, or funded by insurance only |

  - **What counts as an insured medical contract:** the health box ticked (or HMO or PPO with neither dental nor vision). Not dental or vision (dental HMOs ticked PPO, carriers named Dental or Vision), not empty (no one covered, no premium), and not limited cover: telemedicine (Teladoc), EAP (Kepro), accident, critical illness, hospital indemnity, prepaid dental, or a life and supplemental insurer's contract under $2,000 a person a year. If Schedule A shows contracts ticked health that the label ignores, say which and why in the note. Eclipse Advantage: four Reliance Standard contracts ticked health at $281 to $1,488 a person a year (limited, MEC-type cover) under "no insured medical contract on file". Both reviewers marked it `unsure`, and the label is being reconsidered.

  - A trust or general-asset tick alone is **not** proof of self-funding: 49% of those plans also had an insured medical contract, and FSAs alone set it.
  - Stop-loss premium is on line 9a or **10a**; most sit on 10a.
  - Blue Cross on a self-funded plan often reports the plan's whole claims as a contract: compare claims with premium.
  - Never write "first self-funded year". At most: "first stop-loss contract on its filing". Employers often hold stop-loss outside the plan, and Cigna level-funded plans file a "health" contract.

## 3. Reviewing in the browser (the console)

For people. Open the console (`cd tracer && python3 serve.py`, then http://127.0.0.1:8095/console/; see `GETTING_STARTED.md`) and go to **Review**.

1. Pick the client and type your reviewer name. Use the same name every week: names compare without case, and two names count as two reviewers.
2. **Load my queue.** It lists every item still in review for that client, in the packet's words: the account, what the client reads, the facts, the source and what ok means. You see only your own verdicts, never another reviewer's names, notes or counts. "N of M done by you" tracks your progress.
3. For each item: **Open source**, check every part of the claim (section 2), pick `ok`, `wrong` or `unsure`, write a note for `wrong` and `unsure`, and **Save verdict**. It goes straight into the ledger through `review.record`, with the same checks. You can change a verdict: the latest one counts.
4. When both reviewers are done, press **Rebuild this client**. It runs the client run and the dashboard and says how many accounts are now cleared. Items that now have two `ok` verdicts leave the queue.

Blind on a shared computer: the name lives in that browser tab only. Changing it hides the queue at once, and a new tab starts blank. Close the tab when you finish. Two reviewers should still use their own computers when they can.

## 4. Running two blind reviews with two Claude agents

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

7. **Then run the week:** `python3 client_run.py when` writes only cleared accounts to the dashboard, digest and CSV; the rest are in `out/when/review_queue.json`. `--preview` shows pending accounts too, marked `cleared: false`, for the team only, in `out/when/preview/`. The console's **Rebuild client** and **Team preview** do the same.

Hitesh can be one of the two reviewers. A person who built or changed the matcher for an account should not review that account.
