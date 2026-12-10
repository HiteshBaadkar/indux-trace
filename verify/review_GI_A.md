# Green Imaging sample v2: blind review A

Reviewer A, December 10, 2026. Did not open `review_GI_B.md` or any other reviewer's notes.

**Method.** I re-read every account from the raw DOL zips (`F_5500`, `F_SCH_A`, `F_SCH_A_PART1`, `F_SCH_C_PART1_ITEM2`, 2009 to 2025), pulling every filing for each sponsor EIN, every plan number, and linking each broker payment to its contract through `FORM_ID`. I also scanned the raw F_5500 files by name for sister plans (Apache, CEC, CDI/Tata, Sterling). I recomputed the universe and broker counts from `hist/2024.json` and `hist/2025.json`, the price table from `prices/raw`, and checked company status on the web.

**What holds up everywhere:** every participant count, plan-year start and stop-loss date printed on the cards matches the raw filings; every saving range is correct arithmetic for the stated formula; the universe (130 / 928 / 1,375 of 2,433) and broker counts replicate exactly; no dashes, no individuals named, noindex present, dates in US format.

**What does not:** one account is not self-funded at all, three companies changed owner or name, three "first self-funded year" angles are contradicted by the filings, and the saving formula counts people on life and disability cover as if they were on the medical plan.

## 1. Verdicts

| # | Account | Verdict | One-line reason |
|---|---|---|---|
| 1 | MCR | FIX | "Cigna and then Blue Cross" leaves out Aetna (2014) and UnitedHealthcare (2015 to 2018); stop-loss covers 1,294 people, not 2,980, so the saving is about 2.3 times too high. |
| 2 | Apache Industrial Holdings | FIX (major) | The jump to 4,012 is life and disability cover (MetLife 1,745 to 4,201); the stop-loss count fell from 1,298 to 953. The plan is new (first filing 2024). Saving about 4 times too high. |
| 3 | Rio Grande Pacific | FIX (minor) | Numbers correct; the contract is a Cigna medical and stop-loss contract, not stop-loss only, and USI has been part of Aon since November 16, 2026. |
| 4 | Burnco Texas | FIX | "First self-funded year" is contradicted: UnitedHealthcare was paid as a service provider in 2019 to 2021, with no insured medical contract since 2019. |
| 5 | Swiss-American CDMO | FIX (minor) | "In its first self-funded year" is stale tense; stop-loss covers 116 of 244 people, so the saving is about 2 times too high. |
| 6 | Whirlwind Steel Buildings | DROP | Not self-funded: the "stop-loss" is a Blue Cross health, drug and PPO contract that paid $6.54M of $6.77M premium in claims, and every filing's funding boxes say insurance only. |
| 7 | CEC Electrical | FIX (major) | Sold to Sterling Infrastructure (closed September 2, 2025); the 2025 filing is a short plan year to December 31, so "Plan year starts September 1" is wrong; Alliant is Sterling's broker. |
| 8 | Targa Resources | FIX | "The largest plan here" is false (Apache 4,012); the Blue Cross contract sat next to stop-loss covering the same 8,840 people, so it was not an insured contract; EPIC was paid from 2017, not 2019. |
| 9 | CDI Engineering Solutions | FIX (major) | Now Tata Consulting Engineers USA (bought January 2025); "a broker that arrived the year before" is false (HUB bought ANCO, the plan's broker since 2023); "firms paid" omits Marsh McLennan Agency. |
| 10 | REM Services | FIX | Business not described (it is a Houston staffing firm); "first self-funded years" not supported (2021 and 2022 show no medical contract). |

Net: 0 KEEP, 9 FIX, 1 DROP. The title says "Ten": replace Whirlwind with an account that passes the cleaned rule in section 3, and run both reviews on it, or retitle to nine.

## 2. Accounts

Notation: BOY = participants at the beginning of the plan year (`TOT_PARTCP_BOY_CNT`). "9a" = experience-rated premium (`WLFR_PREMIUM_RCVD_AMT`), "10a" = non-experience-rated premium (`WLFR_TOT_CHARGES_PAID_AMT`), "claims" = `WLFR_CLAIMS_PAID_AMT`, "covered" = `INS_PRSN_COVERED_EOY_CNT`.

A cross-cutting finding first. The card's "people on the plan" is BOY participants in any benefit on the wrap plan (life, disability, dental, vision), not people on the medical plan. The stop-loss contract's "persons covered" is a better guide to medical enrollment. Where it is lower:

| Account | Participants used | Stop-loss covers | Saving as published | Saving with stop-loss count |
|---|---|---|---|---|
| MCR | 2,980 | 1,294 | $62,000 to $166,000 | $27,000 to $72,000 |
| Apache | 4,012 | 953 | $8,000 to $127,000 | $2,000 to $30,000 |
| Swiss-American | 244 | 116 | $5,000 to $14,000 | $2,000 to $6,000 |
| CEC | 1,155 | 587 | $24,000 to $64,000 | $12,000 to $33,000 |
| CDI (Tata) | 516 | 356 | $1,000 to $16,000 | $1,000 to $11,000 |

(Rio Grande 590, Whirlwind 1,145, REM 440 are in line with participants; Burnco 973 and Targa 9,324 count members including family, so participants stand.)

### 01 MCR: FIX

**Checked.** EIN 20-5345817 plan 501, all filings 2014 to 2024 (2024 ACK 20260106114203NAL0002563523001; 2023 ACK 20250117164514NAL0013625619001), plus the 401(k) plan 001.

**Evidence.**
- Sponsor MCR INVESTORS LLC, 3200 Olympus Blvd, Dallas 75019 (2023 and 2024), earlier 1503 LBJ Freeway, Dallas. NAICS 523900 and 721110 (hotels). Both addresses tie to MCR Hotels: the Nareit profile lists MCR at 1503 LBJ Freeway Suite 300, and a Texas TDLR permit (TABS2024006733) for "MCR" covers 3200 Olympus Blvd Suite 400. MCR describes itself as the 3rd largest hotel owner-operator in the US with offices in New York City, London, Dallas, Chicago and Richmond and 189 hotel properties ([mcrhotels.com](https://mcrhotels.com/)). So the identity is right, but MCR is a New York-based national company and most plan members work in hotels across the country.
- BOY: 2023 1,451; 2024 2,980 (EOY active 3,140). Plan year June 1. 401(k) BOY 4,514 (2024).
- Stop-loss: UNITED HEALTHCARE, contract 417002416172, June 1, 2024 to May 31, 2025, 10a $1,980,599, covered **1,294**. No stop-loss row on any filing 2014 to 2023.
- Medical contracts by year: 2014 Aetna; 2015 to 2018 UnitedHealthcare; 2019 to 2020 Cigna; 2021 to 2022 Blue Cross. 2023: no medical contract (only UnitedHealthcare life/disability and dental/vision).
- Schedule C 2024: UMR, Inc. paid $692,668 (UnitedHealthcare's plan administrator), Express Scripts $39,445. This confirms self-funding.
- Firms 2024 (Part 1): Brown & Brown entities $239,225, The Plexus Groupe $111,120, Hays Companies $88,206 (Hays has been Brown & Brown since 2018). Firms line is right.

**Replacement text.**
- where: `Dallas office of MCR, the New York hotel owner and operator (MCR Investors LLC on the filing)`
- why 1: `The plan doubled to 2,980 people on the 2024 filing, from 1,451 a year earlier. Its stop-loss contract covers 1,294 people.`
- why 2: `The first stop-loss contract on file, with UnitedHealthcare, runs June 1, 2024 to May 31, 2025, and UMR, UnitedHealthcare's administrator, is paid to run the plan. The 2014 to 2022 filings show medical contracts with Aetna, then UnitedHealthcare, Cigna and Blue Cross, and no stop-loss.`
- why 3: keep.
- angle: `A large plan in its first self-funded years, so each MRI is paid from the company's own claims budget. MCR runs hotels across the country, and Green Imaging's network covers all 50 states.`
- saving: `$27,000 to $72,000` (1,294 people, Dallas prices).

### 02 Apache Industrial Holdings: FIX (major)

**Checked.** EIN 46-3497180 plan 501 (2024 ACK 20250826154738NAL0004527651001, marked initial filing; 2025 ACK 20260727080948NAL0018231281001), and a raw name scan for Apache and Skyway plans 2019 to 2025.

**Evidence (why the plan "grew").**
- 2024 is this plan's **first** filing (INITIAL_FILING_IND = 1). Apache Industrial Services, Inc. (EIN 27-0626868) plan 501 filed its **final** return for 2023, with 2,393 people at the start of 2023 (5,797 in 2020, 2,300 in 2022). So the 2024 figure of 1,373 is the first year of a new plan, not a baseline.
- 2025 BOY 4,012 vs 2024 EOY active 1,235: an overnight jump on January 1, 2025.
- Schedule A by contract, 2024 to 2025: MetLife life/AD&D/LTD covered 1,745 to **4,201**; MetLife dental 1,801 to 1,806; Berkshire Hathaway (Stealth) stop-loss covered **1,298 to 953**, 10a premium $1,296,552 to $1,130,478. The growth is in life and disability cover; the medical (stop-loss) count fell.
- Company: Apache Industrial Holdings is the parent of Apache Industrial Services and the Skyway brands since 2017 ([apacheip.com history](https://www.apacheip.com/about-apache/history)); Houston, 250 Assay St. No 2025 or 2026 sale found.
- Firms 2025: Marsh McLennan Agency $210,415 in total, Emerson Rogers LLC (Blue Bell, PA) $42,623. Emerson Rogers is a benefits wholesale general agency that works through brokers; USI's site presents it as its benefits wholesale arm ([inte.usi.com/benefits-wholesale](https://inte.usi.com/benefits-wholesale)).

**Replacement text.**
- why 1: `This plan's first filing is for 2024. A sister plan, Apache Industrial Services, filed its final return for 2023 with 2,393 people at the start of that year.`
- why 2: `The plan grew from 1,373 to 4,012 people on the 2025 filing, but the growth is in life and disability cover (1,745 to 4,201 people). The stop-loss, with Berkshire Hathaway (Stealth), covered 1,298 people in 2024 and 953 in 2025. The plan year starts January 1.`
- angle: `Ask how many crew members are on the medical plan. The stop-loss count fell while the plan grew.`
- firms: `Marsh McLennan Agency (Emerson Rogers, a benefits wholesaler, is also paid)`
- saving: `$2,000 to $30,000` (953 people, Houston prices). It no longer belongs at rank 2.

### 03 Rio Grande Pacific: FIX (minor)

**Checked.** EIN 75-2296427 plan 501, every filing 2006 to 2025 (2022 ACK 20231023092358NAL0009912994001; 2025 ACK 20261027095448NAL0008762291001).

**Evidence.**
- Sponsor RIO GRANDE PACIFIC CORPORATION, 6100 Southwest Blvd, Fort Worth 76109; NAICS 482110. Fort Worth holding company of short-line railroads, still independent ([rgpc.com](https://rgpc.com/about/)).
- BOY: 2022 493, 2023 461, 2024 495, 2025 556. Plan year April 1.
- Cigna contract 00635959 is flagged **health and stop-loss** on one Schedule A row: 9a $777,991 (April 1, 2022 to March 31, 2023), $987,865, $1,156,449, $1,385,820 (April 1, 2025 to March 31, 2026). Up 78.1% over three renewals: correct. Claims paid on the row: $1,945,078 to $2,939,310 (up 51%).
- 2018 to 2021: Blue Cross health contract 238565, 10a $2.25M to $3.00M, no stop-loss: insured, as the card says. (2006 to 2017 were also stop-loss years with Great-West, Cigna and Aetna.)
- Firms 2025: USI Southwest $266,564, USI Insurance Services $31,460, plus one individual agent (correctly not shown). Aon completed its purchase of USI on November 16, 2026; USI now trades as "USI, an Aon company" ([Business Insurance](https://www.businessinsurance.com/aon-completes-17-billion-usi-acquisition/)).

**Replacement text.**
- why 1: `The premium on its Cigna medical and stop-loss contract rose from $777,991 for the policy year starting April 1, 2022 to $1,385,820 for April 1, 2025, up 78% over three renewals, while the plan grew from 493 to 556 people.`
- why 2 and 3: keep.
- angle: `Claims paid through the contract rose from $1,945,078 to $2,939,310 over the same years, and the premium followed. Worth a conversation before the April 1 renewal.`
- firms: `USI (an Aon company since November 2026)`
- source line: `Dallas-Fort Worth hospital prices below`

### 04 Burnco Texas: FIX

**Checked.** EIN 98-1126161 plan 501, every filing 2015 to 2025, including the two 2016 and two 2024 filings (2025 ACK 20261021134753NAL0014293729001; 2024 full year ACK 20250925092710NAL0007497105001; 2024 short year ACK 20250925093252NAL0003446755001).

**Evidence.**
- BURNCO TEXAS, LLC, 8505 Freeport Parkway, Irving 75063; NAICS 327300. BURNCO sold only its Edmonton assets (to Heidelberg Materials, completed April 1, 2026, [GlobeNewswire](https://www.globenewswire.com/news-release/2026/04/01/3266903/0/en/Heidelberg-Materials-North-America-completes-acquisition-of-BURNCO-s-Edmonton-assets.html)); no sale of the Texas business found.
- 2025: BOY 481, plan year April 1, 2025 to March 31, 2026. The plan year moved from March 1 to April 1 through a one-month short plan year (March 1 to 31, 2025, BOY 572).
- 2025 stop-loss: Cigna contract 3346812, flagged dental, vision, stop-loss and indemnity on one row, 10a $1,249,380, covered 973. No stop-loss row 2015 to 2024: "first stop-loss contract" is literally true.
- **But not "first self-funded year":** funding boxes show general assets from 2019; no insured medical contract on any filing from 2019 to 2024; and Schedule C shows **UnitedHealthcare Services, Inc. paid as a service provider: $206,125 (2019 plan year), $178,786 (2020), $46,573 (2021)**. UnitedHealthcare's 2018 insured medical contract (914137, $3,493,401) reappears on the 2020 and 2021 filings flagged dental and vision only ($966,828 in 2021, far above a dental and vision premium; the 2019 dental and vision row is Aetna's). Everything points to self-funding with UnitedHealthcare from 2019.
- Firms 2025: Marsh McLennan Agency only, $97,767. Correct.

**Replacement text.**
- why 1: `First stop-loss contract in its filings back to 2015: Cigna, April 1, 2025 to March 31, 2026, on a Cigna contract that also covers dental and vision.`
- why 2: `UnitedHealthcare was paid as a service provider on the 2019 to 2021 filings, with no insured medical contract on file since 2019, so the plan may have been self-funded before the stop-loss appeared.`
- why 3: `The plan year moved from March 1 to April 1 in 2025, so the 2027 renewal is usually settled in January and February.`
- angle: `A new stop-loss carrier in 2025, with drivers and plant crews on the plan.`

### 05 Swiss-American CDMO: FIX (minor)

**Checked.** EIN 47-5678076 plans 501 and 502, 2022 to 2025 (2025 ACK 20261008143513NAL0037188050001), plus 401(k).

**Evidence.**
- SWISS-AMERICAN CDMO, LLC, 2055 Luna Road #126, Carrollton 75006; NAICS 325410. Topical skin care, sun care and OTC contract manufacturer in Carrollton ([GCI](https://www.gcimagazine.com/home/company/21170034/swissamerican-cdmo)). No sale found.
- BOY 2025 244 (plan year March 1, 2025 to February 28, 2026). Nationwide stop-loss NIS236101, March 1, 2025 to February 28, 2026, 10a $364,676, covered **116**. No stop-loss 2022 to 2024.
- 2022 to 2024: Cigna contract 00635609, health, dental and drug, 10a $512,598, $535,557, $410,627. Funding boxes: insurance only in 2022 and 2023; general assets added in 2024, so the 2024 Cigna contract may already have been level-funded. "Cigna medical contracts" is safe; "insured" is not certain for 2024.
- Firms 2025: Relation Insurance Services $10,812, Centro Benefits Research $3,605. Correct.
- "In its first self-funded year": the 2025 policy year ended February 28, 2026, so as of December 10, 2026 the plan is past it.

**Replacement text.**
- why 1: `First stop-loss contract on file: Nationwide, March 1, 2025 to February 28, 2026. The 2022 to 2024 filings show Cigna medical contracts.`
- why 2: keep.
- angle: `A plan of 244 people, 116 of them covered by the stop-loss, where a handful of high-cost scans shows up in the claims report.`
- saving: `$2,000 to $6,000` (116 people).

### 06 Whirlwind Steel Buildings: DROP

**Checked.** EIN 76-0366138 plan 504, every filing 2009 to 2024 (2024 ACK 20250717125731NAL0000310241001); no plan 504 filing exists for 2010 or 2025.

**Evidence.**
- The only medical contract every year is Health Care Service Corporation (Blue Cross Blue Shield of Texas) contract 081980, flagged **health, drug, stop-loss and PPO** on the same row. 2024: 9a premium $6,771,241, **claims paid $6,536,612 (96.5% of premium)**, plus 10a $2,005,007, covered 1,145. Same pattern every year since 2009.
- Funding and benefit boxes on every filing: **insurance only** (no general assets, no trust). The hist record itself has `sf: 0`.
- A carrier paying 96.5% of the premium back in claims, with no employer-funded arrangement ticked, is an insured (experience-rated) Blue Cross plan, not a self-funded plan with stop-loss. "The premium on its stop-loss contract" and "Self-funded on every filing since 2009" are both wrong. All three why bullets fail.
- Side notes: the highest-paid "firm" is an individual agent ($118,549); USI $100,421; Truveris $7,750. Whirlwind is family owned with plants in Houston and Tallapoosa, Georgia; no sale found.

### 07 CEC Electrical: FIX (major)

**Checked.** EIN 27-0387107 plan 502 2012 to 2025 (2024 ACK 20260324101919NAL0003895762001; 2025 ACK 20261014121920NAL0006948208001), the 401(k), and Sterling Infrastructure's own plan (EIN 25-1655321).

**Evidence.**
- **Sterling Infrastructure (NASDAQ: STRL), The Woodlands, completed its $505 million purchase of CEC Facilities Group on September 2, 2025** ([Sterling release via Finviz](https://finviz.com/news/155490/sterling-infrastructure-completes-acquisition-of-cec-facilities-group); [Dallas Innovates](https://dallasinnovates.com/irving-based-cec-facilities-group-to-be-acquired-by-the-woodlands-sterling-infrastructure-for-505m/)).
- The 2025 health filing is a **short plan year, September 1 to December 31, 2025** (SHORT_PLAN_YR_IND = 1, amended). So "Plan year starts September 1" is wrong going forward; the next year most likely starts January 1, 2026.
- The 2025 401(k) is now filed by a new employer entity, **CEC FACILITIES, LLC (EIN 33-4353685)**, with CEC Electrical named as the prior sponsor. The health plan may move the same way in 2026; no 2026 filing exists yet.
- Sterling's own health plan: January 1 plan year, Cigna and Symetra stop-loss, and **Alliant Insurance Services** (the same "Alliant Insurance Services Inc (GA)", Los Angeles) as its paid broker on the 2024 and 2025 filings. Alliant appearing on CEC in 2025 is the Sterling integration.
- 2025 firms, summed by family across all contracts: Alliant $35,298, Lockton $29,182 (both paid on the same Cigna, LINA and EyeMed contracts). "Alliant ahead of Lockton" is right, for a four-month year.
- Stop-loss: Tokio Marine, September 1, 2024 to August 31, 2025, 10a $816,714, covered 563; UnitedHealthcare Stop Loss, September 1 to December 31, 2025, 10a $316,021, covered **587**. Schedule C: UMR, Inc. paid $458,544 (2024) and $58,547 (2025), so self-funded with UMR.
- BOY 524 (2024) to 1,155 (2025): true, but LINA life covered 1,155 and then 1,072 people and EyeMed vision 936 and then 998, while the medical stop-loss count barely moved (563 to 587). "A plan that doubled" overstates the medical plan.
- Address: recent filings are 1275 Valley View Lane, Irving. Irving is right.

**Replacement text.**
- name: `CEC Facilities Group (CEC Electrical on the filing)`
- where: `Irving · electrical contracting, part of Sterling Infrastructure (NASDAQ: STRL) since September 2025`
- Plan year starts: `Likely January 1 from 2026 (the 2025 filing is a short plan year, September 1 to December 31, 2025)`
- why 1: `Sterling Infrastructure, based in The Woodlands, completed its purchase of CEC on September 2, 2025.`
- why 2: `The 2025 filing is a short plan year, September 1 to December 31, 2025, with a new stop-loss carrier (UnitedHealthcare, after Tokio Marine). Alliant, which is also Sterling's broker, became the highest-paid firm, ahead of Lockton.`
- why 3: `The plan grew from 524 to 1,155 people, mostly in life and vision cover. The stop-loss covered 563 and then 587 people.`
- angle: `Ask whether CEC's people stay on this plan in 2026 or move to Sterling's plan, which also runs on a January 1 plan year with Alliant.`
- saving: `$12,000 to $33,000` (587 people).
- If Hitesh cannot confirm where CEC's medical plan sits in 2026, drop it instead.

### 08 Targa Resources: FIX

**Checked.** EIN 14-1904332 plan 501, every filing 2009 to 2025 (2024 ACK 20250731133047NAL0008590896001; 2025 ACK 20260717084640NAL0006840368001).

**Evidence.**
- TARGA RESOURCES LLC, 811 Louisiana St, Houston 77002 (Targa's HQ). NYSE: TRGP, midstream gas gathering and processing. Correct.
- BOY 2025 3,351. **Apache's 2025 filing has 4,012**, so "The largest plan here (3,351 people)" is false.
- 2025 stop-loss: Berkshire Hathaway Specialty, contract 47MSL00084401, 9a **$3,750,242**, **claims paid $5,148,909** (137% of premium), covered 9,324. 2024 same contract: 10a $2,937,198 (up 28% into 2025). 2023 Sun Life $3,027,806; 2022 Symetra $2,071,074.
- The "Blue Cross insured contract": Blue Cross contract 002154, health only, 9a $30.7M (2022), $39.5M (2023), **$52.0M (2024)**, claims 93% to 95% of premium, covered 8,840 in 2024, **the same 8,840 the 2024 Berkshire stop-loss covers**. An employer does not buy stop-loss on a fully insured plan, so this is almost certainly the self-funded medical plan administered by Blue Cross, reported on Schedule A. Calling it "insured" is wrong, and its absence from the 2025 filing may only mean it was not reported, not that Blue Cross left.
- EPIC (Edgewood Partners Insurance Center) is paid on every filing **2017** to 2024 ($242,123 in 2017, $394,643 in 2018), not from 2019.
- 2025 Part 1: only Plexus Groupe, $541,357 (Prudential $529,510 plus VSP $11,847). The 2025 filing has no Schedule C attached (2022 to 2024 listed CVS Health, Prudential and others), so "only firm paid" holds for the insurance schedules only.

**Replacement text.**
- why 1: `Stop-loss with Berkshire Hathaway Specialty, with a premium of $3,750,242 on the 2025 filing, up 28% from $2,937,198 on the 2024 filing. Berkshire paid $5,148,909 in claims on it in 2025.`
- why 2: `The Blue Cross medical contract listed next to the stop-loss on the 2022 to 2024 filings (about $52 million in 2024) is not on the 2025 filing, so ask who runs the plan now. EPIC, paid on every filing from 2017 to 2024, is gone, and The Plexus Groupe is now the only firm paid.`
- angle: `A 3,351-person plan whose stop-loss paid out more than its premium in 2025, with one firm now paid on it.`

### 09 CDI Engineering Solutions: FIX (major)

**Checked.** EIN 83-2548871 plans 501, 502 and 004 (2025 health ACK 20260729090828NAL0021408977001; 2024 ACK 20250630110549NAL0028640738001; 2023 ACK 20240730162403NAL0012044211001; 2025 401(k) ACK 20261013130852NAL0001904803001).

**Evidence.**
- **Tata Consulting Engineers bought CDI Engineering Solutions from AE Industrial Partners; the deal closed in early January 2025** ([Staffing Industry Analysts](https://www.staffingindustry.com/news/global-daily-news/tata-consulting-engineers-buys-cdi-engineering-solutions); [Business Wire, January 6, 2025](https://businesswire.com/news/home/20250106313246/en)). The same EIN's 2025 401(k) filing (received October 13, 2026) is in the name **TATA CONSULTING ENGINEERS USA, LLC**, prior sponsor CDI Corporation. The health plan's 2025 filing still says CDI. As of December 2026 the company should be named as Tata Consulting Engineers USA.
- Health plan 502 starts in 2023 (initial filing); before that CDI's people were in a PEO (Insperity paid on the 2021 and 2022 life plan).
- Medical: 2023 Blue Cross contract 341847, 10a $4,800,646 (insured). 2024 Cigna contract **00652030**, health, 10a $1,179,584, covered 554. 2025 Cigna contract **00652030** (the same number), stop-loss, 10a $1,316,053, covered **356**. The 2024 "Cigna insured contract" is the same contract as the 2025 stop-loss, and $2,129 per covered person in 2024 is far below a fully insured premium. The plan was probably level-funded with Cigna from 2024, so "in its first self-funded year" is doubtful.
- Brokers: 2023 ANCO INSURANCE BRYAN $268,406 (Bryan, TX). 2024 ANCO Insurance Services of Bryan $257,116 (Cigna) and HUB International Texas $196,169, **address Bryan, TX** (Guardian). **HUB bought ANCO Insurance Managers, announced November 11, 2024** ([HUB release](https://www.hubinternational.com/media-center/press-releases/2024/11/hub-international-acquires-anco-insurance-managers-inc-in-texas/)). So HUB is the same Bryan team that has been on the plan since its first filing; it did not "arrive the year before".
- 2025 Part 1: HUB $163,007; Centro Benefits Group $45,917; Paycor $28,926; **Marsh McLennan Agency $14,558** (omitted from the card); one individual agent (correctly not shown). Paycor has been part of Paychex since April 14, 2025 ([Paychex](https://www.paychex.com/newsroom/news-releases/paycor-acquisition-complete)).

**Replacement text.**
- name: `Tata Consulting Engineers USA (CDI Engineering Solutions on the health plan filing)`
- where: `Houston · engineering services, bought by Tata Consulting Engineers in January 2025`
- why 1: `Tata Consulting Engineers completed its purchase of CDI Engineering Solutions in January 2025. The company's 2025 retirement plan filing already uses the name Tata Consulting Engineers USA, LLC.`
- why 2: `First stop-loss contract on file: Cigna, January 1 to December 31, 2025. The same Cigna contract appears on the 2024 filing as a medical contract, and the 2023 filing shows a Blue Cross one.`
- why 3: `HUB International is the highest-paid firm. It bought ANCO Insurance, the plan's broker since its first filing in 2023, in November 2024.`
- angle: `A new owner since January 2025, and a plan that moved from Blue Cross to Cigna in 2024 and added stop-loss in 2025.`
- firms: `HUB International, Centro Benefits, Paycor (a Paychex company), Marsh McLennan Agency`
- saving: `$1,000 to $11,000` (356 people).

### 10 REM Services: FIX

**Checked.** EIN 76-0559237 plan 501, filings 2014 to 2016 and 2020 to 2024 (no Form 5500 for 2017 to 2019 in the dataset; 2024 ACK 20260203085504NAL0003832416001).

**Evidence.**
- REM SERVICES, INC., 3730 Kirby Drive Suite 1200, Houston 77098; phone 713-666-7613; NAICS 561300 (employment services). Its website ([rsi-us.com](https://rsi-us.com)) carries the same phone number and describes a staffing and business consulting firm: administrative, healthcare (including in-home care), construction and weatherization, IT, and truck-driver staffing. The site gives 4606 FM 1960 Rd West, Suite 496, Houston 77069; the filing's Kirby Drive suite is shared by other companies.
- BOY 197 (2023) to 345 (2024), EOY active 440. Plan year September 1. Correct.
- Cigna contract 00633363, flagged health, stop-loss and other, from September 1, 2023: 10a $400,785 (covered 105) and $483,193 (covered 440). Schedule C: Cigna paid as a service provider ($72,531, $29,591), so self-funded or level-funded with Cigna.
- Insured medical contracts: 2014 Blue Cross, 2015 Aetna, 2016 Blue Cross, 2020 UnitedHealthcare (all 10a). **2021 and 2022 show no medical contract** (Guardian dental, vision and life only) with general-asset funding, so "first self-funded years" cannot be confirmed.
- Firms 2024: Marsh McLennan Agency $17,004 (Houston), McGriff $3,767 (plus $64,660 indirect on Schedule C). McGriff joined Marsh McLennan Agency in late 2024. Correct.

**Replacement text.**
- where: `Houston · staffing (healthcare, construction, IT and truck drivers)`
- why 2: `First stop-loss contract on file: Cigna, from September 1, 2023. Insured medical contracts on the 2014 to 2020 filings; the 2021 and 2022 filings show none.`
- why 1 and 3: keep.
- angle: `A small, fast-growing plan with Cigna stop-loss since September 2023.`
- saving: keep `$1,000 to $11,000`, or show the low end as `$700` (it is $690 before rounding to the nearest thousand).

## 3. Sample-level issues

**S1. Header stat "130 employers... with a stop-loss contract on their latest filing" (and the lede's "the clearest sign a plan is self-funded").** The count replicates, but it includes 3 plans whose 2025 filing is FINAL (the script drops final 2025 records and falls back to their 2024 data: Premier IT Solutions, Chesmar Homes, W.T. Byler) and 10 whose funding boxes say insurance only (Whirlwind; Citizens National Bank of Texas, whose "stop-loss" is also a Blue Cross contract with a $1,842,543 premium; and eight more). Excluding both: **117**. Fix: change the engine rule (skip employers with a final 2025 filing; skip stop-loss rows on plans with insurance-only funding), then print `117` in the stat, the CTA and the dashboard.

**S2. Header stat "928 more with no insured medical contract on file: likely self-funded".** This contradicts the footer ("We only call a plan self-funded when a stop-loss contract is on its filing") and Hitesh's December 8 rule. 40 of the 928 have insurance-only funding boxes. Replace with: `928 more with no insured medical contract on file. Funding not confirmed; we check it on the first call.`

**S3. Header stat "$1,253 to $2,647... what Blue Cross, Aetna, UnitedHealthcare and Cigna plans pay two Dallas hospitals".** At Methodist Dallas, Blue Cross MyBlue Health pays $836.61 and Aetna's exchange and CVS-branded plans $388.30, and one single-employer Cigna contract ("Custom Ink") pays $443.43. MyBlue Health is BCBSTX's individual-market HMO ([bcbstx.com](https://www.bcbstx.com/individual-family-health-insurance/myblue-health-plan)). The range only holds for employer networks. Replace with: `what the main Blue Cross, Aetna, UnitedHealthcare and Cigna employer networks pay two Dallas hospitals for a lumbar MRI, before the radiologist's fee`.

**S4. Price table.** Checked against the raw extracts (CPT 72148, facility, outpatient or "both"):
- UT Southwestern (file dated 2026-03-10, location "UT Southwestern University Hospital | William P. Clements Jr. University Hospital"): Aetna Whole Health $1,253.00, Aetna HMO/POS/EPO/PPO $1,566.00; UnitedHealthcare Commercial $1,957.00, W500 $2,054.81, Options Nexus $2,169.00; Cigna HMO-PPO $2,096.08; Blue Cross HMO $2,111.11, PPO $2,345.78, Traditional $2,647.10, **MyBlueHealth $1,519.42**. All match the card except the treatment of MyBlue Health.
- Methodist Dallas: Blue Cross PPO and Traditional $1,593.99, HMO $1,465.82, City of Dallas $1,435.53, Premier and High Performance $1,381.93, **MyBlue Health $836.61 (left out)**; Aetna $1,518 to $1,787 (exchange and CVS $388.30 left out). Match.
- Houston Methodist: Blue Cross all commercial $1,691.87; Aetna $504.52 and $520.29; UnitedHealthcare and Cigna rows are Medicare only. Match.
- **Fix the inconsistency:** MyBlue Health is in the UT Southwestern Blue Cross range but out of the Methodist Dallas one. Change the UT Southwestern Blue Cross cell from `$1,519 to $2,647` to `$2,111 to $2,647`. The Dallas range ($1,253 to $2,647) does not change.
- Add under the table: `Individual-market plans (MyBlue Health, Aetna exchange plans) and single-employer contracts are left out.`
- Methodist Dallas Cigna "not in dollars": the extract has one Cigna-labelled dollar rate ($443.43, single employer). The footnote above covers it.
- Note text: "which has already negotiated Houston Methodist down to about $520" should read `down to $505 to $520` (the table and the formula use $505).

**S5. Method note.** Two fixes:
- "people on the plan" counts participants in any benefit (life, disability, dental, vision). For MCR, Apache, Swiss-American, CEC and CDI the stop-loss covers 30% to 76% fewer people (table in section 2). Replace the formula's first term with: `people covered by the stop-loss contract (or plan participants, if fewer)`, and label the card fact `People on the plan (2024 filing, all benefits)` with a second line `Covered by the stop-loss`.
- Several plans are multi-state (MCR's hotels nationwide; Targa, Rio Grande Pacific, CEC and Apache operate in several states). Add: `People who work outside the metro are priced at the metro's hospital rates.` Also say `Dallas-Fort Worth` rather than `Dallas` (Rio Grande Pacific is in Fort Worth).
- OECD: "about 100 MRIs per 1,000 people a year" is a fair, conservative rounding. OECD places the US above 100 (110.8 for 2017 as cited by the Commonwealth Fund; about 108 as cited in Radiology, 2022). Keep.
- Green Imaging: greenimaging.net reads "Why pay $1,200 to $7,000 for a hospital MRI when ours cost as low as $425 (depending on region)?" and "no extra charge for the radiologist fee". Both uses are correct. Keep.
- Arithmetic: all ten published ranges are correct to the nearest $1,000 for the stated inputs (REM's low end is $690 rounded up to $1,000).

**S6. Broker table.** Counts replicate (29/310, 15/45, 15/69, 13/332, 10/68, 9/340, 7/102). Four fixes:
- Marsh McLennan Agency 310 includes 4 plans matched only through "MARSHBERRY CONNECT PLATFORM LLC" (an unrelated firm caught by the `MARSH` pattern). Correct row: `29 | 306 | 9%`. It also counts Marsh USA and Marsh Wortham rows (Marsh's other unit); label `Marsh McLennan Agency (with Marsh)` or exclude them.
- Avant Specialty Benefits is listed by Holmes Murphy as one of its companies ([holmesmurphy.com](https://www.holmesmurphy.com/businesses/avant-specialty-benefits/)), and 38 of its 45 plans also pay Holmes Murphy. Merge the two rows: `Holmes Murphy (including Avant Specialty Benefits) | 16 | 76 | 21%`.
- `USI` becomes `USI (an Aon company)`; Aon completed the purchase on November 16, 2026.
- `Willis Towers Watson` becomes `WTW` (its name since 2022).
- Replacement paragraph: `Brokers and consultants decide which carve-outs a self-funded client hears about. In these three metros, Marsh McLennan Agency is on the most stop-loss plans, while Holmes Murphy, with its Avant Specialty Benefits unit, has the highest share of its book on stop-loss. Lockton and USI, now part of Aon, have the largest books but few stop-loss plans on file.`

**S7. "2 independent checks on every account against the filings and the company's own public record".** It was not true of the version reviewed: three ownership changes, one wrong funding call and one undescribed company got through. Keep it only after both reviews' fixes are in, and reword: `2 independent checks of every account against the raw filings and company news`.

**S8. CTA.** "with the 928 likely ones alongside" becomes `with the 928 that have no insured medical contract on file alongside`. Update 130 to the recount.

**S9. Footer.** "Filings lag the plan year by up to 19 months" is wrong. A filing is due seven months after the plan year ends, nine and a half with an extension; MCR's latest filing covers a plan year that began 30 months ago. Replace with: `A filing is due seven months after its plan year ends, or nine and a half with an extension, so the newest filings here cover plan years that began between June 2024 and September 2025, and plan details may have changed since.` If acquisitions are cited, add `company news releases` to the source list.

**S10. Carrier names on the cards** are raw title-case: `Unitedhealthcare Stop Loss-United Health`, `United Healthcare`, `Cigna Health And Life Insurance Company`. Use `UnitedHealthcare` and `Cigna Health and Life Insurance Company`.

**S11. Engine notes (internal).** These caused the misses above and will recur:
- `build_history.py` reads stop-loss premium from line 9a only. Most stop-loss premiums are on line 10a (`WLFR_TOT_CHARGES_PAID_AMT`): MCR $1,980,599, Apache $1,130,478, CEC $816,714, Swiss-American $364,676, CDI $1,316,053 and Targa 2024 $2,937,198 all show as 0 in `gi_claims.json`.
- A row with both the health and stop-loss boxes goes to `sl` with no further test (Whirlwind). Check the funding boxes (`sf`) and claims as a share of premium.
- Deduplication prefers the later plan-year start, so a short-year filing replaces the full-year one (Burnco 2016 and 2024: hist 2024 is the one-month March 2025 filing with 572 people).
- The universe keeps 2024 data for plans with a final 2025 filing.
- The broker family pattern `MARSH` matches `MARSHBERRY`.
- Participants count everyone in any benefit; add the stop-loss persons-covered count to `hist`.

## 4. Could not verify

- Methodist Dallas (March 20, 2026) and Houston Methodist (April 1, 2026) file dates, and that the Houston extract is for Houston Methodist Hospital itself: the extracts carry no date or hospital name, and I did not download the full files.
- "Not in dollars" for UnitedHealthcare and Cigna at both Methodist hospitals: the extracts keep only rows with dollar amounts.
- The exact latest OECD US value: oecd.org and the Commonwealth Fund returned 403, and PMC served a bot check, which I skipped. I relied on cited values (110.8 for 2017; about 108).
- Where CEC's medical plan sits in 2026 (no 2026 filing yet), and whether it starts January 1, 2026.
- The exact date CDI's LLC was renamed Tata Consulting Engineers USA: sources say January 2025 or January 2026; the raw filing proves the name by October 2026.
- Legal ownership of Emerson Rogers by USI, and of Avant by Holmes Murphy: both are presented by the parent's website, but neither page states ownership.
- MCR's Dallas office address: a Texas permit names "MCR" at 3200 Olympus Blvd Suite 400, but MCR does not publish it. Also not on the filing: how many plan members work in Dallas.
- REM's current address (website: FM 1960 Rd West; filing: Kirby Drive).
- A 2026 sale of BURNCO's Texas business or of Swiss-American CDMO: none found in web searches, which are not exhaustive. PitchBook (Apache) returned 403.

## Final check of v3

Reviewer A, December 10, 2026. Checked `Green Imaging sample/index.html` (v3), `verify/gi_claims_v3.json` and `engine/make_gi_sample_v3.py`. Did not open `review_GI_B.md` or any other reviewer's notes. Did not edit the sample or scripts.

**Method.** Re-extracted every raw row (F_5500, Schedule A, Part 1, Schedule C, 2009 to 2025) for the five new sponsor EINs and for a second Mustang EIN found on the way (83-2688159). Linked each broker payment to its contract by `FORM_ID`. Recomputed the universe, the bundled count and the broker table from the rebuilt `data/hist`, then cross-checked the universe against raw `LAST_RPT_SPONS_EIN` links. Re-read the three price extracts. Web-checked identity and status for all five new companies.

**What holds up:** every participant count, plan-year start, stop-loss carrier, date and premium printed on the ten cards matches the raw filings (premiums are line 10a, except Targa 2025 on line 9a). Every saving range is correct arithmetic, and the order by midpoint is right. Universe 117 / 17 / 916 / 2,388 and the broker table replicate exactly from `data/hist`. No dashes, no individuals named, noindex present, US dates.

**What does not:** Mustang's latest filing (2025, filed under a new EIN) has no stop-loss contract. The universe counts 29 employers twice after EIN changes, including two of the 117. The Methodist Dallas Aetna cell mislabels a per-visit MRI price. The Marsh McLennan Agency count misses its "AND" spellings. And one broker sentence reads as if Lockton were part of Aon.

### Verdicts

| Account | Verdict | One-line reason |
|---|---|---|
| Exeter Finance (new) | FIX (minor) | Numbers right; the $1,917,194 Cigna contract also carries the indemnity box; owner Warburg Pincus reported weighing a sale (March 2026); BASG is a general agent, not an advisor. |
| Madix (new) | FIX (minor) | Numbers right; Madix also has plants in Alabama, so Dallas-Fort Worth prices fit only part of the workforce. |
| Mustang Cat (new) | DROP | Its 2025 filing (new EIN 83-2688159, 1,267 people) has no stop-loss and no medical contract, so it fails the page's own rule; the card is built on the old EIN's 2024 filing. |
| Baker Botts (new) | FIX (minor) | Numbers right; "None paid" leaves out Aon Consulting, paid on its separate life and disability plans. |
| CyrusOne (new) | FIX (minor) | Numbers right; it also has data centers in Japan (joint venture), and its staff sit at sites in several states. |
| MCR (kept) | FIX (minor) | "Insured" is not certain for the 2019 and 2020 Cigna contract (claims of $3.32M against about $1.70M of premiums in 2020); say "medical contracts". |
| Rio Grande Pacific (kept) | KEEP | Every sentence matches the filings and the public record. |
| Burnco Texas (kept) | FIX (minor) | The angle says it "changed... its stop-loss in 2025", but no earlier stop-loss is on file. |
| CEC Facilities Group (kept) | KEEP | Every sentence matches the filings, the Sterling release and Sterling's own filing (January 1 plan year, Alliant). |
| Targa Resources (kept) | KEEP | Every sentence matches; the FY2025 10-K confirms North Dakota (Badlands), Lake Charles and Mont Belvieu. |

### New accounts

**Exeter Finance: FIX (minor).** EIN 11-3779713 plan 501 (2025 ACK 20260715145242NAL0003218961001).
- Verified: EXETER FINANCE LLC (Exeter Finance Corp. until 2023), 2101 W John Carpenter Fwy, Irving 75063, NAICS 522220. BOY 1,603 (2023), 1,723 (2024), 1,807 (2025). Plan year January 1. Funding boxes: insurance plus general assets.
- No stop-loss row on any filing 2012 to 2024; 2012 was an insured Connecticut General contract. Schedule C: Aetna Life paid every year 2016 to 2023 (spelled "AETA" in 2016), then Cigna $846,524 (2024) and $1,333,084 (2025).
- 2025 Cigna contract 3345762 is flagged **stop-loss and indemnity** on one row: 10a $1,917,194, covered 3,165. On it, Alliant (GA) is paid $122,667 commission and Benefit Advisors Services Group $87,623 described as "service/general agent fees".
- Web: Bloomberg reported in March 2026 that Warburg Pincus, owner since 2021, is weighing a $2.5 to $3 billion sale or an IPO ([Bloomberg Law](https://news.bloomberglaw.com/private-equity/warburg-said-to-eye-2-5-billion-plus-sale-of-auto-lender-exeter); [Auto Finance News](https://www.autofinancenews.net/allposts/risk-management/warburg-eyes-2-5-billion-plus-sale-of-auto-lender-exeter/)). No completed sale found.
- Replacement text:
  - why 1: `First stop-loss contract on its filings: Cigna, January 1 to December 31, 2025, on a contract that also includes indemnity cover, with a premium of $1,917,194.`
  - add why 4: `Bloomberg reported in March 2026 that its owner, Warburg Pincus, is weighing a sale or a public listing.`
  - firms: `Alliant (Benefit Advisors Services Group is paid as general agent on the stop-loss)`
  - Keep why 2, why 3, the angle and the saving ($52,000 to $87,000).

**Madix: FIX (minor).** EIN 75-1094810 plan 501 (2025 ACK 20260615144550NAL0000118513001).
- Verified: MADIX, INC., 500 Airport Road, Terrell 75160. BOY 1,460 (2024), 1,754 (2025), up 20%. Plan year January 1. Funding: general assets.
- Blue Cross stop-loss contract 218589: 10a $812,869 (2024), $981,002 (2025), up 21%.
- Stop-loss carriers 2017 to 2025: Unimerica, HM Life (2018 to 2021), QBE (2022), Blue Cross (2023 to 2025), which is four. Stop-loss is also on 2014 and 2015 (BCS); the 2016 "stop-loss" row is RxBenefits, a pharmacy consultant, so "since at least 2017" is a fair, cautious phrase.
- Firms 2025: Holmes Murphy $221,579 and Avant $81,998, partly paid on the stop-loss itself. The firms line is right.
- Web: Madix's own site lists Texas and Alabama numbers and roots in both states ([madixinc.com/about](https://www.madixinc.com/about/)); a directory lists plants in Terrell, Goodwater (AL), Eclectic (AL) and North Brookfield (MA). No sale found.
- Replacement text:
  - where: `Terrell · store fixture manufacturing, with plants in Texas and Alabama`
  - angle: `Head count and stop-loss cost both rose about a fifth in one year. Its Alabama plants are outside Dallas-Fort Worth, so local prices will vary.`
- Engine note: on the 2023 Blue Cross row, line 9a carries $9,759,625 of plan totals (claims $8,889,117) and line 10a the $693,687 stop-loss premium. The new builder adds them ($10,453,312). Not on the card, but the 9a + 10a rule will mislead on rows like this.

**Mustang Cat: DROP.**
- The 2024 filing appears under two EINs: 20-0421611 (Mustang Machinery Company, LLC until 2023) and **83-2688159 (Mustang Tractor & Equipment Company, Ltd)**. The new EIN also re-filed 2020, 2021 and 2023 in May 2025, naming the old EIN as prior sponsor.
- The **2025 filing exists under the new EIN** (ACK 20260713145259NAL0000255779001, received July 13, 2026): BOY 1,267, general-asset funding, and Schedule A for LINA, Guardian, VSP and National Union only. **No stop-loss contract and no medical contract.** Blue Cross contract 327519 (stop-loss on 2022 to 2024) is gone.
- The card shows the old EIN's 2024 filing as the latest: "People on the plan (2024 filing)", the 2022 to 2024 premium trend and "Blue Cross (since 2022)" are all stale.
- Under the page's own rule (stop-loss on the latest filing), Mustang does not qualify. Employer-owned stop-loss is not always reported, so it may still be self-funded, but the page cannot say so.
- Side notes, moot after dropping: the 2022 Blue Cross row was flagged health plus stop-loss, so the 78% is measured across a change in how the row was reported. PBIRx, paid $41,584 commission on the stop-loss, is a Connecticut pharmacy benefit consultant.

**Baker Botts: FIX (minor).** EIN 74-1195457 plan 501, "Baker & Botts L.L.P. Employee Health Care Trust" (2025 ACK 20261014170839NAL0003262595001).
- Verified: 910 Louisiana Street, Houston. BOY 1,105 (2025). Plan year January 1. Funding: trust (benefits from trust, insurance and general assets).
- UnitedHealthcare stop-loss contract 743059: 10a $751,561 (2023), $918,125 (2024), $1,371,491 (2025), up 49% in one year; covered 843.
- Schedule C: UnitedHealthcare Services paid every year 2017 to 2025 ($590,893 in 2025); 2016 lists only banks. Stop-loss is on file 2019 to 2025 (and 2009 to 2011 with Connecticut General). Both statements are literally true.
- The covered count fell from 1,870 (2023) to 853 (2024) on the same contract, so the carrier changed how it counts. The card makes no per-person comparison, so no error.
- No Part 1 firm on the health plan. But **Aon Consulting (Houston) is paid on Baker Botts' separate 2025 life and accident plans (502, 503) and LTD plan (507)**: $14,525 and $14,747.
- Web: no firm merger found; the firm's 2026 news page is active ([bakerbotts.com](https://www.bakerbotts.com/news/2026/12/baker-botts-adds-private-equity-and-ma-dealmaker-todd-hartis)).
- Replacement text, firms: `None on the health plan; Aon is paid on its separate life and disability plans`

**CyrusOne: FIX (minor).** EIN 27-4286158 plan 501 (2025 ACK 20260622104707NAL0007896384001).
- Verified: CYRUSONE LLC, 2850 N Harwood St Suite 2200, Dallas 75201. BOY 354 (2023), 456 (2024), 509 (2025), up 44%. Plan year January 1. Funding: general assets.
- Blue Cross contract 108295: 10a $907,078 (2023), $1,334,074 (2024), $1,578,543 (2025), up 74%; on every filing since 2016 except 2017 (HM Life). The 2016 to 2022 rows were also flagged health; 2023 to 2025 are stop-loss only. The card's figures use only the clean years.
- Firms 2025: Holmes Murphy $200,841 and Avant $73,301, including $116,165 commission and $53,363 fees on the stop-loss itself.
- Web: owned by KKR and GIP since 2022. Its Japan joint venture with Kansai Electric topped out OSK1 in November 2026, and it has campuses in several US states.
- Replacement text:
  - where: `Dallas · data centers in the US, Europe and Japan`
  - angle: `Stop-loss cost is rising faster than head count. Its staff work at data centers in several states, so local prices will vary.`

### Kept accounts

- **MCR, FIX (minor).** Everything checks except "insured" in why 2. The 2019 and 2020 Cigna contract reports premiums on both line 9a and 10a, and in 2020 shows claims paid of $3,323,650 against $427,184 plus $1,274,094 of premiums. That is not a plain insured contract. Replace "The 2014 to 2022 filings show insured medical contracts with Aetna, UnitedHealthcare, Cigna and then Blue Cross." with `The 2014 to 2022 filings show medical contracts with Aetna, UnitedHealthcare, Cigna and then Blue Cross, and no stop-loss.` Saving $37,000 to $62,000 is correct.
- **Rio Grande Pacific, KEEP.** Per person: $777,991 / 461 = $1,688 and $1,385,820 / 590 = $2,349, using the stop-loss row's own counts. "On one contract with health cover" is shown in the funding line. USI's Aon note is correct.
- **Burnco Texas, FIX (minor).** Everything checks (the 2024 full-year filing is now used, BOY 434). Angle: replace "that changed its plan year and its stop-loss in 2025" with `that changed its plan year and put stop-loss on file in 2025`.
- **CEC Facilities Group, KEEP.** "January 1 from 2026" follows from the short year ending December 31, 2025, and matches Sterling's own January 1 plan year. "January 2028 renewal" is the next one still open.
- **Targa Resources, KEEP.** "The largest medical plan here" holds by both participants (3,351) and covered members (9,324). The footprint line is confirmed by the FY2025 10-K ([via Boardroom Alpha](https://www.boardroomalpha.com/sec/trgp-10-k-2026-02-19-0001193125-26-059296)): Badlands in North Dakota, Lake Charles in Louisiana, Mont Belvieu and Galena Park in Texas, about 3,570 employees.

### Page-level fixes

1. **Universe double counts employers whose plan moved to a new EIN.**
   - 47 filings from 2024 or 2025 name an EIN in the universe as the prior sponsor. In 29 cases the old EIN stays in the universe on its 2024 data while the new EIN has a 2025 filing; examples are Mustang, Orion Group Holdings, Fertitta Entertainment and Select Water Solutions.
   - Two of these are in the 117: Mustang (its new 2025 filing has no stop-loss) and Orion Group Holdings (self-funded under both EINs, counted twice).
   - Corrected counts: **115 self-funded, 17 bundled, 904 with no insured medical contract, of 2,359 employers.**
   - Fix in the engine: drop a plan when a later filing names it in `LAST_RPT_SPONS_EIN` / `LAST_RPT_PLAN_NUM`.
   - Then update the stat tile (`115`), the second tile (`904`), the CTA (`All 115 employers... with the 904 whose funding...`) and the footer (`For 17 of the 115, stop-loss shares a contract with health cover`).
2. **Methodist Dallas Aetna cell.** "per diem rate, not a scan price" is wrong. The file's CPT 72148 row for Aetna HMO PPO says: "Paid contractual rate of $1,787.00 per visit. Visits identified by unique service date... Estimated Allowed Amount: 1787". A single outpatient MRI is one visit, so this is the scan price.
   - Set the cell to `$1,787`.
   - Add to the note: `Aetna pays Methodist Dallas a flat rate per MRI visit.`
   - The Dallas-Fort Worth range ($1,566 to $2,346) does not change.
   - "Not listed" for UnitedHealthcare and Cigna at Methodist Dallas is supported: the extract keeps rows with no dollar amount, and those payers show only exchange, Medicare and one single-employer plan.
3. **Broker table.**
   - The Marsh McLennan Agency pattern strips "&" but not "AND", so it misses "MARSH AND MCLENNAN AGENCY" (34 rows) and "MARSH MMA - DFW" (4). On the v3 universe the row is 26 / 292 / 9%, not 26 / 264 / 10%.
   - On the corrected universe (fix 1) the table is: `Marsh McLennan Agency 25 | 288 | 9%`, `Holmes Murphy (including Avant Specialty Benefits) 15 | 75 | 20%`, `Lockton 13 | 318 | 4%`, `WTW 10 | 66 | 15%`, `USI (an Aon company) 7 | 329 | 2%`, `HUB International 7 | 101 | 7%`. Every sentence still holds.
   - Fix the paragraph. "Lockton and USI, now part of Aon, are paid on the most plans overall" reads as if Lockton were part of Aon; my v2 wording had the same flaw. Replace with: `USI (now part of Aon) and Lockton are paid on the most plans overall, but few of those plans have stop-loss on file.`
   - Optional: the column "Plans with stop-loss on file" counts only plans that also have employer funding, so `Self-funded plans` is more exact.
4. **Method note.** "Family members are not counted" cannot be guaranteed for the three accounts priced on the stop-loss count (MCR, CEC, Baker Botts). Carriers count differently: Baker Botts' count went from 1,870 to 853 on the same contract. Replace with: `Family members are not counted where the filing separates them; carriers count stop-loss members in different ways.`
5. **Title and count.** With Mustang dropped the page has nine accounts. Either retitle (`Nine self-funded Texas employers...`, `Nine accounts to call first`) or add a replacement that passes both reviews.
6. **Engine notes (internal).**
   - The 9a + 10a premium sum double counts when a carrier reports plan totals on 9a (Madix 2023). Prefer 10a when it is present, or flag rows where claims exceed half of 9a.
   - Within a year, deduplication still prefers the original filing over an amendment.

### Could not verify

- Houston Methodist "not listed" for UnitedHealthcare and Cigna: that extract carries only rows with dollar amounts, so "not listed" cannot be told apart from "not in dollars".
- Exeter's sale status after the March 2026 Bloomberg report: no completed deal found.
- Madix's current plant list: the city list is from an undated directory; Madix's own page names only Texas and Alabama.
- Whether Mustang still buys stop-loss outside the plan's filing.
- How many CyrusOne, Madix and Targa plan members work inside each metro.
