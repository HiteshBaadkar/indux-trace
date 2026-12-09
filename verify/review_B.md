# Reviewer B: adversarial check of the When sample (8 Dec 2026)

Scope: the 38 employers in `verify/when_candidates.json` and the page `When sample/index.html`. I did not read review_A.md.

## How I checked

1. **WARN data.** I re-read the raw EDD file, `warn/raw/warn_report1.xlsx`, sheet "Detailed WARN Report ". I checked that the sheet maps to sheet3.xml through the workbook rels. I converted Excel serials from 1899-12-30. Then I searched every candidate by name keyword, so that suffix variants such as "(3165 Kifer Road)" or "- Rowland Heights" were caught too.
2. **5500 facts.** I re-checked every candidate against `hist/2024.json` and `hist/2025.json`. All 38 match the hist files field for field: name, city, state, NAICS, plan year, participants, active, stop-loss, carriers and brokers.
3. **Raw DOL records.** The hist files carry no plan name, final-filing detail or covered-lives count. So I also went back to the raw DOL bulk files in `leads/dol-raw` (F_5500 and F_SCH_A for 2024 and 2025). From these I read the plan name, final-filing flag, funding indicators and, for each Schedule A contract, the benefit flags and number of persons covered.
4. **Competing plans.** I searched both yearly files by name pattern for other plans or EINs that might fit better.
5. **Public sources.** I web-checked the facts on the page and the riskiest candidates. Anything not web-checked is marked "WARN only".

A note on what "sf" means. The extract's `sf=1` flag is set from BENEFIT_GEN_ASSET_IND or BENEFIT_TRUST_IND on the Form 5500 (line 9b). It means part of the plan's benefits are paid from general assets or a trust. FSAs and HRAs alone trigger it. **It does not show that medical cover is self-funded.** Only 11 of the 80 "self-funded" employers have any stop-loss contract on Schedule A, and two of those 11 look mis-coded (see Dole and Gate Gourmet).

---

## A. Most serious problems (fix before anything goes to When)

1. **The header's "80 self-funded" is not supported.** The figure counts every plan with sf=1. It includes:
   - an FSA (FedEx);
   - a false match whose plan has also terminated (Levy);
   - a plan that filed its final return after a merger (Everidge);
   - plans with insured medical contracts covering most members: Crinetics, Airtable/Formagrid, Step Up, Econolite, JVS SoCal and Neil Jones.
2. **Four of the ten cards on the page call the plan "Self-funded" when Schedule A shows insured medical.** Crinetics is a Cigna experience-rated contract with $5.55M premium. Airtable has an Aetna Life health contract covering 1,282 lives. Step Up has Kaiser and UHC health contracts covering 366 people. Crunchbase's funding cannot be shown either way.
3. **Everidge (card 05) is stale.** Its plan 203688273-502 filed a **final** 2025 return, with 0 active participants at year end. Everidge merged into KPS Global (majority-owned by Viessmann Generations Group) on 31 Jul 2026. The card's "374 people, self-funded, HR in Minnesota" describes a plan that no longer exists.
4. **Crinetics (card 06) has been owned by Vertex since 1 Sep 2026** (about $10B deal). Vertex filed the cut as part of its integration. The buyer is Vertex HR, and the plan is insured and likely being folded in. The card's angle ("hiring wave followed by a trim") is wrong.
5. **Qualcomm (card 02) understates the layoff.** The same 13 Nov notice also lists nine Santa Clara/San Jose sites (75 people). The California total is **517**, not 442, and press reports 517 to 520. The matcher missed those rows because of the address suffixes in the company name.
6. **The method text says "We drop the matches that don't hold up, such as two different companies with the same name."** That is false today. The matcher (`engine/match_warn.py`) uses exact normalised name, nationwide, with no state or address check. It kept "Levy" (Levy Restaurants, the Oakland Arena concessionaire) matched to The Levy Company, a Texas highway contractor (NAICS 237310) whose plan filed a final return on 30 Apr 2025.
7. **"38 of the 80 ... 6,737 people" is a 6 Dec figure.** As of 8 Dec it is **36 employers / 6,570 people**. The total also includes:
   - Dreyer's 1,543, which is temporary plant-upgrade shutdowns, probably double-counted (see candidate 0);
   - FedEx, which is matched to the wrong plan;
   - Levy, which is a false match.

---

## B. Per-candidate verdicts (38)

Key: **KEEP** = facts hold. **FIX** = right company but a fact, plan or label needs changing. **DROP** = wrong match, not a severance event, or plan gone.

| # | WARN company | Verdict | Same company? | Raw WARN re-read | 5500 re-check and better plan? | Public confirmation | Self-funding wording |
|---|---|---|---|---|---|---|---|
| 0 | Dreyer's Grand Ice Cream | **DROP** | Yes (Walnut Creek, Froneri) | Effective 19 Dec, but **Closure Temporary**. Rows: 715 Bakersfield (notice 19 Oct), 448 Tulare (19 Oct), 380 Bakersfield (20 Oct). The 380 row was filed the same day as "Randstad (Dreyer's)" 91 at Tulare. In September, Randstad had filed 426 at Bakersfield and Dreyer's 221. The 380 is probably Randstad temp staff, or an overlapping count. The 1,543 total double-counts Bakersfield. | Matches hist. UHC health (935 lives) and Kaiser (1,178) are insured, so the plan is mostly insured. | warntracker lists 1,543. The same plants file temporary "upgrade" shutdowns every autumn (2024, 2025). | Candidate already says "not provably self-funded". |
| 1 | 24 Hr Homecare | **DROP** | Yes (200 N PCH, El Segundo) | 875 (notice 1 Oct, effective 17 Dec) and 14 (effective 1 Jan). A 31 Aug notice of 738 (effective 15 Sep) may overlap. | Plan has 292 participants. The only "medical" carrier is Delta Dental (dental HMO); no medical contract is on Schedule A. Most of the 875 caregivers are not on the plan. | WARN only. | The "medical_carriers" list is a dental plan. |
| 2 | Fender Musical Instruments | **DROP** | Yes (Corona plant; sponsor Scottsdale AZ) | 533, **Closure Temporary**, effective 14 Dec. | "Flexible Benefit Plan", 4,102 participants but only 1,451 active. Kaiser covers 914. | WARN only. | A temporary closure is not a severance event. |
| 3 | Qualcomm | **FIX** | Yes (5775 Morehouse Dr is also the plan's address) | 442 San Diego plus 9 Santa Clara/San Jose rows (13, 15, 6, 12, 7, 2, 2, 3, 15) = **517**, all from the 13 Nov notice, effective 12 Jan 2027. One raw row says effective 2026-01-12, an EDD typo. | Matches hist. The UHC health contract covers only **60** people, so medical for about 14,000 is not insured, which means self-funded by elimination. No stop-loss (normal at this size). No other Qualcomm plan exists. | Newsweek; The Star (SD Union-Tribune) 18 Nov 2026; SDxCentral (517). | Say "self-funded (no insured medical contract beyond 60 people)". |
| 4 | Dole Packaged Foods | **FIX** | Yes (Itochu-owned; 1 Baxter Way, Westlake Village; separate from Dole plc) | 404, Closure Permanent, notice 17 Nov, effective 20 Jan 2027. Only the Atwater address is in WARN; the Livingston lab comes from press. | Matches hist. Kaiser covers only 70, so self-funded by elimination. The "stop-loss" line is Anthem, flagged STOP_LOSS **and** "accident, critical illness, hospital indemnity" for 325 people, so it is probably a mis-coded voluntary contract. Brokers: Mercer $75k **and NFP $65k**. Dole Food Co (Charlotte) plans are a different company. | Food Dive 25 Nov 2026; Supply Chain Dive; KMPH. Food Dive says operations end in **March**. | Do not cite stop-loss as proof. |
| 5 | Federal Express Corp | **FIX** | Yes | The candidate lists 5 rows (362). It misses Ridgecrest 5, Rowland Heights 142, Santa Fe Springs 106 and Gardena 78, all from the 30 Nov notice. The true total ahead is **693**. | **Wrong plan.** 710427007-526 is the "FedEx Corporation **Health Care Flexible Spending Account** Plan". Use 621721435-501 (FedEx Corporation, 222,748 participants, Cigna/Kaiser/HMSA). | WARN only. | The "SF-likely" label rests on an FSA. |
| 6 | Formagrid (Airtable) | **FIX** | Yes (1 Front St; plan "Formagrid dba Airtable Inc H&W Plan") | 190, notice 15 Oct, effective 15 Jan 2027. | Matches hist. **Aetna Life Insurance Co HEALTH contract covers 1,282 lives** plus Kaiser 137. That is insured medical, not self-funded. No stop-loss. | Acquisition closed 4 Sep 2026 ($1.28B, InformationWeek). Cuts announced Monday 12 Oct (dnyuz, Business Insider via aggregators). Staff left that week with "substantial separation packages", so severance is largely already set. | **Wrong:** the page says "Self-funded". |
| 7 | Cisco | **KEEP** | Yes | 61 Milpitas + 121 San Jose, notice 17 Nov, effective 19 Jan 2027. | Matches hist. Kaiser covers 12,015; the rest is self-funded by elimination. | WARN only. | Fine as "self-funded with Kaiser HMO". |
| 8 | Levy | **DROP** | **No.** WARN "Levy" at 7000 S Coliseum Way is Levy Restaurants (Compass Group), the Oakland Arena concessions. Matched to The Levy Company, Selma TX, highway construction. | 181, Closure Permanent, effective 31 Dec. | The matched plan is a "Wrap Plan" with a **final filing**, plan year ended 30 Apr 2025. The right sponsor is probably Compass Group USA 561874931-510, or a union multiemployer fund. | TicketNews (Nov 2026), KTVU/KQED on the 1,605 Coliseum and Arena layoffs. | n/a |
| 9 | Eclipse Advantage | **FIX** | Plausible (warehouse labour; Perris, Torrance) | 35 (effective 4 Jan) and 110 (effective 29 Jan) correct. | Only Reliance Standard limited-benefit and accident contracts plus Teladoc. This is not major medical; the label should say "limited benefit / MEC". | WARN only. | Not self-funded major medical. |
| 10 | TJX (T.J. Maxx) | **KEEP** | Yes | 77 Tarzana, 62 San Mateo, notice 10 Nov, effective 9 Jan 2027. | Matches hist. Small HMOs only; self-funded by elimination. | WARN only. | OK. |
| 11 | Synopsys | **KEEP** | Yes (675 Almanor = plan address) | 128, notice 31 Aug, effective 16 Dec. | Matches hist. Kaiser about 1,900; the rest is self-funded by elimination. | WARN only. | OK. |
| 12 | Neil Jones Food (Tomatek) | **DROP** | Yes | 116, **Layoff Temporary** (seasonal cannery), effective 14 Dec. | UHC HEALTH/PPO insured, covering 570, so fully insured. | WARN only. | Insured, and temporary. |
| 13 | Gate Gourmet | **FIX** | Yes (LAX kitchen) | 114, notice 19 Nov, effective 20 Jan 2027. | The "stop-loss" Cigna line is flagged DENTAL + HMO + STOP_LOSS, "prepaid dental": a mis-code. Self-funded by elimination (only HMSA 58). | WARN only. | Do not call it "SF-confirmed". |
| 14 | Weil, Gotshal & Manges | **FIX** (wording) | Yes | 22 LA + 7 SF + 78 Redwood Shores = 107, notice 10 Nov, effective 4 Feb 2027. | Matches hist. Clean stop-loss (UHC of NY, 1,558 lives). The **Cigna contract covers only 26** and is flagged "evacuation coverage", i.e. expat cover, so it is not the medical carrier. | Wind-down recommended 28 Oct 2026 (Bloomberg Law, Law360, Reuters); ABA Journal 2 Dec 2026: NY WARN 6 Nov, 888 people, by 4 Feb 2027; CA 107. | Self-funded is confirmed. |
| 15 | JVS SoCal | **FIX** | Yes | 4 rows, 106 people, effective 31 Dec. | Kaiser HEALTH covers 227 of 186 participants, so it is insured. | WARN only. | Insured. |
| 16 | Everidge | **DROP** | Yes, but now owned by KPS Global | 90, notice 25 Oct, effective 26 Feb 2027. | Plan 502 "Everidge Inc Employee Benefit Plan" filed a **final** 2025 return (0 active at year end). Plans 506 and 508 (accident/CI, FSA) are also final. No Schedule A in 2025. The current plan is probably KPS Global's, which is not in the files. | Everidge/KPS release 31 Jul 2026 (merger closed); whatnow.com on the 90 jobs. | The plan no longer exists. |
| 17 | Ellison Institute | **FIX** | Yes (12414 Exposition) | 88, effective 3 Jan 2027. | sf=0: Blue Cross 206 + Kaiser 64, fully insured. Should not be counted as self-funded. | WARN only. | Insured. |
| 18 | ServiceNow | **KEEP** | Yes | 2+18 (effective 14 Dec), 37+25 (effective 4 Jan 2027) = 82. | Matches hist. Kaiser 3,662; the rest is self-funded by elimination. | WARN only. | OK. |
| 19 | Comcast | **KEEP** | Yes (Livermore) | 82, effective 31 Dec. | Matches hist. Union flag 1. | WARN only. | OK. |
| 20 | ZOLL Medical | **KEEP** | Yes | 78, notice 11 Aug, effective 1 Feb 2027. | Matches hist. HMSA covers only 6, so self-funded by elimination. Vyaire Medical Payroll LLC had a 2024 plan (486), but the workers have been ZOLL's since 2024. | MassDevice (bought with Vyaire's ventilator assets in 2024; phased layoffs to Feb 2027; via search, page 403); gpsbusinessinsider; warntracker. An earlier Palm Springs WARN covered 96, effective 15 Dec 2025. | OK, but inferred. |
| 21 | Crinetics | **FIX** (drop from page) | Yes, now a **Vertex** subsidiary | 78, notice 3 Nov, effective 4 Jan 2027. | **Insured**: Cigna Health & Life PPO, 1,162 lives, $5,550,146 premium, $6,905,219 claims; Cigna HMO $407k. | Fierce Pharma: "Vertex lays off 78 Crinetics staffers amid $10B integration"; deal closed 1 Sep 2026. | **Wrong:** the page says "Self-funded". |
| 22 | Wedgewood Village Pharmacy | **KEEP** (minor wording) | Yes by exact LLC name. San Jose site not confirmed in press. | 71, notice 2 Nov, effective 4 Jan 2027. | Matches hist. Kaiser covers 115; the rest is self-funded by elimination. Stop-loss was filed in 2023 but **not in 2024 or 2025**. Plan year 1 Apr is correct. | WARN only (no press found). | Say "self-funded (no stop-loss filed 2025)". |
| 23 | LinkedIn | **KEEP** | Yes | 70, effective **12 Jul 2027**. | Clean Anthem stop-loss, 22,805 lives. | WARN only. | OK. |
| 24 | Crunchbase | **FIX** | Yes (564 Market St = plan address) | 67, notice 18 Nov, effective 17 Jan 2027. | Kaiser covers 29. No other medical contract and no stop-loss, so funding cannot be shown (possibly level-funded or a non-filing arrangement). | Aggregators only (layoff trackers). | Page says "Self-funded" and talks about "stop-loss price"; no stop-loss is on file. |
| 25 | Worldwide Flight Services | **KEEP** | Yes (San Diego airport) | 59, effective 4 Jan 2027. | Matches hist. Zurich limited-benefit + Kaiser 233; the rest is self-funded by elimination. | WARN only. | OK. |
| 26 | Step Up on Second Street | **FIX** (drop from page) | Yes | 58, notice 30 Nov, effective 31 Jan 2027. | 2024 filing (plan year 1 Jul 2024). **Kaiser 270 + UHC 96 HEALTH contracts** for 419 participants, so it is insured. | whatnow.com. | **Wrong:** the page says "Self-funded". |
| 27 | Menzies Aviation | **KEEP** | Yes (LAX) | 12 (effective 1 Jan) and 40 (effective 31 Jan). A 5 Oct notice of 137 has already passed. | Participants fell from 7,601 (2024) to 3,630 (2025). | WARN only. | OK. |
| 28 | Raley's | **FIX** | Yes | 40 Petaluma (effective **10 Dec**), 3 Rohnert Park (effective 13 Dec). Both are 2 to 5 days away. | Kaiser 1,291. Store staff are probably UFCW members on a multiemployer fund, not this plan. | WARN only. | Check union status. |
| 29 | AES | **KEEP** | Yes (Alamitos and Huntington Beach plants) | 28 + 13, effective 6 Jan 2027. | Clean Sun Life stop-loss, 3,525 lives. Plant staff may be IBEW members. | WARN only. | OK. |
| 30 | Avidity Biosciences | **FIX** | Yes, but a **Novartis** subsidiary since 27 Feb 2026 | 40, effective 31 Dec. | No Schedule A medical. The plan is probably being merged into Novartis. | Novartis release, 27 Feb 2026. | Buyer is Novartis. |
| 31 | Endeavors | **FIX** | Plausible (TX nonprofit, Chula Vista site) | 31, effective 31 Dec. | sf=0: UHC HEALTH covers 3,279, so it is insured. | WARN only. | Insured. |
| 32 | HD Supply | **KEEP** | Yes | 25, effective 15 Jan 2027. | Matches hist. | WARN only. | OK. |
| 33 | RTX | **KEEP** | Yes (Collins Aerospace, El Segundo) | 14, effective 31 Dec. The **same notice also appears as "Collins Aerospace" 14** (processed 10 Nov). Do not add both. | Matches hist. | WARN only. | OK. |
| 34 | Econolite | **FIX** | Yes | 13, effective 31 Dec. | UHC HEALTH/HMO/PPO covers 962 lives, so it is insured. | WARN only. | Insured. |
| 35 | Cayuga Home for Children | **KEEP** | Plausible (Cayuga Centers LA site) | 12, notice 5 Oct, effective 4 Jan 2027. | No Schedule A medical; self-funded by elimination. Stop-loss was filed in 2022 and 2023 only. | WARN only. | OK. |
| 36 | Blue Diamond Growers | **FIX** | Yes | 10, effective 29 Jan 2027. Earlier 2026 notices have passed. | Kaiser 1,149 + Sutter 719, so mostly insured HMO. | WARN only. | Mostly insured. |
| 37 | Corteva | **KEEP** | Yes | 4, effective 8 Jan 2027. | MetLife HEALTH/DRUG covers 5,918 (probably retiree cover). | WARN only. | OK, low value. |

**Totals: KEEP 15, FIX 17, DROP 6.**

Of the 10 companies on the page:
- **KEEP:** ZOLL and Wedgewood (Wedgewood needs a small wording change).
- **FIX:** Dole, Qualcomm, Airtable, Weil and Crunchbase.
- **Take off the page:** Everidge (DROP); Crinetics and Step Up (both FIX in the table, but insured and so wrong for a self-funded sample).

---

## C. Errors in `When sample/index.html`

**Header and statistics**

1. "639 layoff and closure notices filed with California between 1 July and 2 December 2026"
   - Problem: these are 639 site-level **rows**. The EDD title says the report is filtered by **processed** date, and 8 rows (242 workers) have notice dates before July, going back to Nov 2023. One notice can be several rows, and duplicates exist (Dreyer's/Randstad, RTX/Collins). The row types also include 2 "Relocation Permanent".
   - Fix: "639 WARN entries processed by California EDD from 1 July to 2 December 2026, covering 34,445 workers." 34,445 is correct and matches the EDD summary.
2. "80 of those employers run a self-funded health plan with 100+ people, where COBRA claims are paid from the employer's own plan"
   - Problem: 80 is the count of plans with any general-asset or trust benefit flag. Only 11 have a stop-loss contract. The 80 includes an FSA (FedEx), a false and terminated match (Levy), a finalised plan (Everidge) and several insured plans.
   - Fix: "80 matched to a health plan of 100+ people that pays at least some benefits from company assets". Or, better, re-screen and give a smaller, defensible number.
3. "38 of the 80 still have layoff dates ahead of them, covering 6,737 people. Severance terms for many of these are still open."
   - Problem: 38/6,737 was right only as of 6 Dec; on 8 Dec it is **36/6,570**. It includes Dreyer's 1,543 temporary-closure workers (probably double-counted), FedEx on the wrong plan, and Levy (a false match). "Severance terms ... still open" is unsupported: Airtable's packages were announced in October.
   - Fix: recompute after the drops and fixes, date-stamp the figure, and remove or soften the severance sentence.
4. "$2,378 ... at the average 2025 employer premium plus the 2% COBRA fee"
   - Problem: the arithmetic is right (9,325 × 1.02 / 4 = 2,378, and KFF 2025 confirms $9,325 single and $26,993 family). But $9,325 is the **total** premium for employer coverage, not the "employer premium".
   - Fix: "the average 2025 premium for single employer coverage (KFF)".

**Cards**

5. Card 01 Dole, "Broker on file: Mercer"
   - Problem: NFP was also paid $65k against Mercer's $75k.
   - Fix: "Mercer and NFP".
6. Card 01 Dole, "Plan: Self-funded"
   - Problem: acceptable only as inferred. The Schedule A "stop-loss" line is mixed with accident, critical illness and hospital indemnity cover, so it is not proof.
   - Fix: never cite it as stop-loss. Also note that Food Dive says operations end in March 2027, while the WARN effective date is 20 Jan.
7. Card 02 Qualcomm, "442 leaving", "$1.05M"
   - Problem: the same 13 Nov notice covers **517** people in California (75 more across 9 Santa Clara/San Jose sites).
   - Fix: "517 leaving (442 in San Diego)", $1.23M. Or keep 442 but say "San Diego only".
8. Card 03 Airtable, "Plan: Self-funded; Aetna, Kaiser HMO also offered"
   - Problem: Schedule A has an insured Aetna Life health contract covering 1,282 lives. This is not shown to be self-funded.
   - Fix: "Insured (Aetna); Kaiser HMO", or drop the card from a self-funded list.
9. Card 03 Airtable, angle "wants severance it can predict ..."
   - Problem: staff left the week of 12 Oct with "substantial separation packages" already announced.
   - Fix: reframe around the WARN pay-through date of 15 Jan, or drop the card.
10. Card 04 Weil, "Plan: Self-funded; Cigna, Kaiser HMO also offered"
    - Problem: Cigna covers only 26 people (an expat/evacuation contract). Stop-loss is with UHC of NY.
    - Fix: "Self-funded (UnitedHealthcare stop-loss on file); Kaiser HMO also offered".
11. Card 05 Everidge, the whole card ("374 (2025)", "Self-funded", "HR sits in Minnesota", "About a quarter of the plan")
    - Problem: the plan filed a **final** return for 2025 with 0 active participants. Everidge merged into KPS Global on 31 Jul 2026.
    - Fix: drop the card, or rewrite it as KPS Global with the plan unknown.
12. Card 06 Crinetics, "Plan: Self-funded; Cigna" and the angle
    - Problem: the plan is insured (Cigna, experience-rated, $5.55M premium). The company is owned by Vertex (closed 1 Sep 2026), and the cut is integration-driven.
    - Fix: drop the card, or rewrite it as Vertex/Crinetics with an insured plan.
13. Card 06 Crinetics, "415 (2025)"
    - Problem: 415 is the beginning-of-year count; active participants at year end were 574.
    - Fix: label it "start of 2025".
14. Card 07 ZOLL, "Plan: Self-funded"
    - Problem: correct only by elimination (no stop-loss on file). Everything else checks out (11 Aug, 78, 1 Feb 2027, Vyaire 2024, phases).
    - Fix: optional, add "no insured medical contract".
15. Card 08 Wedgewood, "Self-funded"
    - Problem: inferred; stop-loss was filed only in 2023.
    - Fix: optional caveat.
16. Card 09 Crunchbase, "Plan: Self-funded; Kaiser HMO also offered" and the angle "can move next year's stop-loss price"
    - Problem: no stop-loss is filed and funding is unproven.
    - Fix: remove "self-funded" and the stop-loss angle, or drop the card.
17. Card 10 Step Up, "Plan: Self-funded; Kaiser HMO also offered"
    - Problem: Kaiser (270) and UHC (96) health contracts cover the plan, so it is insured.
    - Fix: drop the card from a self-funded list, or relabel it "Insured (Kaiser, UnitedHealthcare)".

**Body text**

18. "We drop the matches that don't hold up, such as two different companies with the same name."
    - Problem: the code does no such check, and Levy is a live false match among the 80.
    - Fix: build the check (state, address, NAICS, final-filing flag, plan name, not an FSA) or delete the sentence.
19. "All 80 California employers are ranked the same way"
    - Problem: many are not California employers (FedEx TN, TJX MA, Weil NY), and the 80 will shrink after cleaning.
    - Fix: "All employers with California notices".
20. "Filings lag the plan year by up to 19 months"
    - Problem: unclear. A 5500 is due 7 months after plan-year **end**, 9.5 months with extension, so data is up to about 21 months old from plan-year start.
    - Fix: "Filings arrive up to 9.5 months after the plan year ends".
21. "6 December 2026" date line and "this month"
    - Problem: if the page is sent after 8 Dec, the figures are stale (see item 3).
    - Fix: re-date it.

## D. What I could not verify

- Whether any plan marked "self-funded by elimination" (Qualcomm, Dole, ZOLL, Wedgewood, Cisco, Synopsys and others) really is self-funded. Medical could sit in a separate plan number or a PEO arrangement. Schedule A only shows what is *insured*. Only Weil, LinkedIn and AES have clean stop-loss lines.
- Wedgewood's San Jose site and the reason for the cut (no press found). Crunchbase and Step Up are covered only by aggregator or minor sites.
- MassDevice and Fierce Pharma returned 403. Their content comes from search summaries, not a direct read.
- Whether the Dreyer's 380 row (20 Oct) is Randstad staff or an amendment of the 715. Whether the 24 Hr Homecare 875 overlaps the August 738.
- Union and multiemployer status at Raley's, AES and Comcast sites.
- Current (2026) plans for Everidge/KPS Global, Avidity/Novartis, Crinetics/Vertex and Airtable/Bending Spoons. These are not in any 5500 file yet.
- Public confirmation for most candidates not on the page is "WARN only". I did not web-check them.

## Sources

- ABA Journal, 2 Dec 2026: https://www.abajournal.com/news/article/weil-gotshal-manges-gives-notice-of-intent-to-lay-off-nearly-1000-employees-in-ny-and-ca
- Bloomberg Law on the Weil wind-down: https://news.bgov.com/us-law-week/weil-gotshal-to-wind-down-in-stunning-fall-for-heavyweight-firm
- InformationWeek, 15 Oct 2026: https://www.informationweek.com/it-strategy/airtable-s-post-acquisition-layoffs-put-vendor-risk-in-focus
- dnyuz, 12 Oct 2026: https://dnyuz.com/2026/10/12/airtables-new-owner-is-laying-off-a-large-part-of-its-team/
- Food Dive, 25 Nov 2026: https://www.fooddive.com/news/Dole-closing-plants-california-fruit-layoffs/875787/
- MassDevice: https://www.massdevice.com/zoll-medical-closing-california-facility/
- warntracker (ZOLL): https://www.warntracker.com/layoff/zoll-medical-corporation-2027-02-01
- Newsweek: https://newsweek.com/qualcomm-layoffs-california-12731574
- The Star: https://www.thestar.com.my/business/business-news/2026/11/18/qualcomm-is-laying-off-hundreds-of-workers-in-san-diego
- SDxCentral: https://www.sdxcentral.com/news/qualcomm-cuts-more-than-500-jobs-to-build-stronger-performance-culture/
- Fierce Pharma: https://www.fiercepharma.com/pharma/vertex-lays-78-crinetics-staffers-amid-10b-integration
- Everidge/KPS Global: https://www.everidge.com/kps-and-everidge-partnership/
- FE&M: https://www.fermag.com/articles/kps-global-everidge-finalize-merger/
- whatnow.com (Everidge): https://whatnow.com/los-angeles/local-news/family-owned-commercial-refrigeration-manufacturing-facility-in-california-is-set-to-close-affecting-90-workers/
- whatnow.com (Step Up): https://whatnow.com/?p=462073
- TicketNews: https://www.ticketnews.com/2026/11/legends-global-oakland-venue-layoffs-ovg/
- Novartis/Avidity, 27 Feb 2026: https://www.novartis.com/news/media-releases/novartis-successfully-completes-acquisition-avidity-biosciences-strengthening-late-stage-neuroscience-pipeline-and-advancing-xrna-strategy
- warntracker (Dreyer's): https://www.warntracker.com/layoff/dreyers-grand-ice-cream-2026-12-19
- KFF 2025 EHBS: https://www.kff.org/health-costs/report/2025-employer-health-benefits-survey/
- Local data: `warn/raw/warn_report1.xlsx`; `leads/hist/2024.json` and `2025.json`; `leads/dol-raw/F_5500_2025_Latest.zip`, `F_SCH_A_2025_Latest.zip` and the 2024 equivalents.

---

## Final check of v2 (8 Dec 2026)

Page: `When sample/index.html`, built by `engine/make_when_sample_v2.py`. I checked each line against:
- the raw EDD WARN sheet;
- `hist/2024.json` and `2025.json`;
- the raw 2025 F_5500, F_SCH_A and F_SCH_A_PART1 files (commission recipients summed per firm across all Schedule A contracts);
- the linked sources.

The page contains no em or en dashes.

### What passes

- **Header totals.**
  - 10 employers; 1,702 = 517+404+182+139+107+82+82+78+59+52.
  - Date range: the earliest effective date is ServiceNow's December 14, 2026 and the latest is Weil's February 4, 2027.
  - $2,378 = 9,325 × 1.02 / 4 (KFF 2025: $9,325 single, $26,993 family).
  - "processed between July 1 and December 2, 2026" matches the EDD title.
- **Every dollar figure.** All ten are people × $2,378, rounded to the nearest $1,000.
- **Every "Plan participants (2025 filing)" figure** matches the beginning-of-year count in 2025.json: 14,212; 881; 40,655; 296,100; 1,819; 14,853; 102,465; 5,338; 10,871; 3,630.
- **Every "Plan year starts January 1".** All ten 2025 filings begin 2025-01-01.
- **Every WARN date, count and address** matches the raw rows.
  - Qualcomm: 442 at 5775 Morehouse plus 75 across nine sites (eight in Santa Clara, one in San Jose), notice 11/13, effective 1/12/2027. One raw Qualcomm row reads "2026-01-12", an EDD typo. Nothing to change.
  - Dole: 11/17, Atwater, 1/20/2027.
  - Cisco: 11/17, 121 at 170 W Tasman and 61 at 560 McCarthy, 1/19/2027.
  - TJX: 11/10, 77 Tarzana and 62 San Mateo, 1/9/2027.
  - Weil: 11/10, 22 + 7 + 78 = 107, 2/4/2027.
  - ServiceNow: 2 + 18 (10/13, effective 12/14) and 37 + 25 (11/4, effective 1/4/2027).
  - Comcast: 10/29, 82 at 3011 Triad Dr, 12/31.
  - ZOLL: 8/11, 78, 2/1/2027.
  - WFS: 10/29, 59 at 3225 N Harbor Dr, 1/4/2027.
  - Menzies: 12 (11/13, effective 1/1/2027), 40 (12/2, effective 1/31/2027), and an earlier 137 (10/5, effective 11/19).
- **Dole.** The page no longer cites the Anthem line (flagged stop-loss but also "accident, critical illness, hospital indemnity"). "Kaiser HMO contract on file" plus "Mercer, NFP" is correct. "Close to half the plan" = 404/881 = 46%. Food Dive does say "next March". PASS.
- **Weil stop-loss.** "Stop-loss contract on file (self-funded); Kaiser HMO also offered" is correct: UnitedHealthcare Insurance Co of NY, STOP_LOSS only, 1,558 lives; Kaiser 43. The late-October wind-down is confirmed by Bloomberg Law. The ABA Journal (12/2/2026) attributes 888 in New York by 2/4/2027 to Bloomberg Law. PASS.
- **Comcast carriers.** "Blue Cross of California and Kaiser contracts on file, among others" is correct: Kaiser in 7 regions, Blue Cross of California 497, Four Ever Life 257, HMSA 19. PASS.
- **ZOLL.** "One small HMSA contract on file" is correct (6 lives). The ZOLL press release of 10/14/2024 confirms the Vyaire ventilator product lines. It does **not** mention Palm Springs; that link rests on MassDevice (and MedTech Dive's report that the deal included the Palm Springs plant). "Phases until February" is MassDevice. PASS. Optionally add the MedTech Dive link.
- **ServiceNow, WFS, Qualcomm.** Carrier and firm lines are correct. Qualcomm's third commission recipient, bswift, is an administrator, so leaving it out is fine. WFS also paid Hooray Health $40k; leaving it out is optional.
- **Footer self-funding rule** is applied consistently: only Weil is called self-funded.

### Required corrections

1. **Header:** "10 California employers with permanent layoffs or closures still ahead"
   - Problem: six of the ten are headquartered outside California (TJX MA, Weil NY, Comcast PA, ZOLL MA, WFS TX, Menzies TX).
   - Fix: "10 employers with permanent layoffs or closures still ahead in California".
2. **Card 10 Menzies:** "3,630 (7,601 a year earlier)" and "the plan roughly halved between the 2024 and 2025 filings"
   - Problem: the **same 2024 filing reports 8,750 active participants at the end of 2024**, so a start-of-2025 count of 3,630 cannot be a real halving across one New Year. It is almost certainly a change in how participants were counted, or a plan split; the filing gives no reason. Menzies has no other plan in the files.
   - Fix: "3,630 (2025 filing)". Drop "roughly halved" from the angle, e.g. "Three notices at one airport since October."
3. **Card 03 Cisco:** "Firms paid on the plan: Willis Towers Watson"
   - Problem: American Benefits and Compensation was paid $400,165 and AG Sieben $99,000 (WTW $1,074,222).
   - Fix: "Willis Towers Watson, American Benefits and Compensation".
4. **Card 07 Comcast:** "Firms paid on the plan: Willis Towers Watson"
   - Problem: American Benefits & Comp Sys / American Benefits Consulting received $854,168, more than WTW's $533,343.
   - Fix: "American Benefits and Compensation, Willis Towers Watson".
5. **Card 04 TJX:** "Firms paid on the plan: Mercer, Strategic Non-Medical Solutions"
   - Problem: Brown & Brown was paid $409,382 across three entities, more than Mercer's $247,064. Strategic Non-Medical Solutions received $944,572.
   - Fix: "Strategic Non-Medical Solutions, Brown & Brown, Mercer".
6. **Card 04 TJX:** "Aetna and Anthem contracts on file, among others"
   - Problem: true, but the pair is an alphabetical artefact of the extract. The largest medical contracts are Kaiser (849 + 1,580 in California, plus Georgia and Hawaii) and Geisinger (1,445). Aetna Health covers 339.
   - Fix: "Kaiser, Geisinger, Anthem and other HMO contracts on file".
7. **Card 05 Weil:** "Firms paid on the plan: EPIC (Edgewood Partners Insurance Center)"
   - Problem: American Benefits & Compensation Systems was also paid $41,063.
   - Fix: add it, or write "EPIC, among others".
8. **Card 05 Weil:** "and partners voted to dissolve"
   - Problem: the vote is reported by Law360, which is not linked. Bloomberg Law and ABA support "announced it would dissolve".
   - Fix: add the Law360 link (https://www.law360.com/spotlight/fall-of-weil), or say "and announced it will dissolve".
9. **Card 05 Weil angle:** "Every person leaving needs individual cover."
   - Problem: overstated; ABA reports hundreds have already joined other firms.
   - Fix: "Everyone leaving needs new cover, and those without a new employer need individual cover."
10. **Card 01 Qualcomm angle:** "twelve days into the new plan year"
    - Problem: January 12 is eleven days after a January 1 start.
    - Fix: "on January 12, less than two weeks into the new plan year".
11. **Card 03 Cisco angle:** "Reported as Cisco's third round of job cuts in 2026"
    - Problem: MSSP Alert says third, but Tech Times counts differently, and KRON4 (also linked) does not mention a round number. The MSSP Alert page returned 403 to me, so I confirmed it only through search.
    - Fix: "Cisco's latest of several 2026 rounds (MSSP Alert calls it the third)", or keep the line and accept the dispute.

### Optional, not blocking

- **Comcast angle**, "coverage runs out right as the new plan year begins": the coverage end date is set by plan rules. Suggest "coverage typically ends December 31, as the new plan year begins".
- **Light Reading (Comcast)** confirms "82 jobs in California" but not Livermore or the date. That is fine, because the EDD row carries those.
- **"2 independent checks on every account"** in the header: true as a statement of process, but it is not a data figure. Consider moving it into the method text.

**Verdict on v2: fix items 1 to 6 before sending; items 7 to 11 are short wording fixes. Everything else passes.**
