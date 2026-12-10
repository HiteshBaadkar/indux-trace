# Green Imaging sample v2: blind review B

Reviewer B, December 10, 2026. I read `Green Imaging sample/index.html` as a skeptical Green Imaging sales director, then checked it against `verify/gi_claims.json`, `engine/make_gi_sample_v2.py`, `prices/raw/*`, the `hist/` extracts and the raw DOL zips (F_5500, F_SCH_A, F_SCH_A_PART1, 2009 to 2025; the 2025 file holds filings received through November 24, 2026). I worked independently and did not open any other reviewer's notes.

**Bottom line: do not send this version.** 0 KEEP, 7 FIX, 3 DROP. Several numbers are right, but five problems run through the page:

1. **"People on the plan" is not the number of people on medical.** For 5 of the 10 accounts the stop-loss contract covers 24% to 69% of the head count, so their savings are overstated by 1.5 to 4 times.
2. **Stop-loss premiums are wrong or missing.** The extract never reads the field where 112 of the 138 stop-loss contracts on the 130 plans report their premium. Where a "premium" does appear, it can be a whole health premium.
3. **"First self-funded year" can't be read from a filing, and is wrong or unsupported in 4 of 5 uses.**
4. **Two of the ten companies have changed owner and a third replaced its plan.** The page mentions none of this.
5. **The price table mixes per diem rates and inconsistent plan choices.** It also contradicts its own "lowest to highest" rule.

---

## 1. Verdict table

| # | Account | Verdict | One-line reason |
|---|---|---|---|
| 01 | MCR | FIX | Insurer history is wrong (it leaves out Aetna in 2014 and UnitedHealthcare from 2015 to 2018). Stop-loss covers 1,294 people, not 2,980, so the saving is about 2.3 times too high. |
| 02 | Apache Industrial Holdings | DROP | "Almost three times the size" comes from a plan restructuring. The old Apache Industrial Services plan (2,393 people) filed its final return for 2023, and stop-loss headcount fell from 1,298 to 953. |
| 03 | Rio Grande Pacific | FIX | The figures check out, but the Cigna contract covers health and stop-loss together, and the 78% rise is 39% per person covered. |
| 04 | Burnco Texas | FIX | "First self-funded year" is very likely wrong: no insured medical contract has appeared since the 2018 filing. The card also misses the real 2025 change (plan year moved from March 1 to April 1). |
| 05 | Swiss-American CDMO | FIX | "First self-funded year" is unsupported, because the 2022 to 2024 Cigna health contract cost about $1,900 to $3,400 per person, far below full-insurance prices. Stop-loss covers 116 people, not 244. |
| 06 | Whirlwind Steel Buildings | DROP | The "stop-loss premium" figures are total premiums on a Blue Cross health, drug and stop-loss contract that track paid claims. The funding box says insurance only, so "self-funded" can't be confirmed. |
| 07 | CEC Electrical | FIX | This is CEC Facilities Group, bought by Sterling Infrastructure (closed September 2, 2025). The plan year is now January 1 (the 2025 filing is a short year), and stop-loss headcount stayed at about 580, so medical did not double. |
| 08 | Targa Resources | FIX | The "Blue Cross insured contract" was Blue Cross reporting the self-funded plan's claims. "Largest plan here" contradicts Apache's 4,012 on the same page, and EPIC was paid from 2017, not 2019. |
| 09 | CDI Engineering Solutions | FIX | Tata Consulting Engineers bought it on January 6, 2025, and it now files as Tata Consulting Engineers USA. The "new broker" HUB is ANCO Insurance's Bryan office, which HUB bought in November 2024. |
| 10 | REM Services | DROP | Public records disagree on what the business does (medical transportation broker or staffing). "First self-funded years" is unsupported, and the saving is only $1,000 to $11,000. |

Saving arithmetic was checked for all ten: every range on the page matches its formula exactly. The problem is the inputs, not the arithmetic.

---

## 2. Per account

Notation: "at start" means participants at the beginning of the plan year (TOT_PARTCP_BOY_CNT, which is what the page uses). "At end" means the end-of-year subtotal. "Covered" means INS_PRSN_COVERED_EOY_CNT on the stop-loss contract.

### 01 MCR: FIX

**Checked:** raw filings 2014 to 2024 for 20-5345817-501, the MCR 401(k) (20-5345817-001), every Schedule A contract and its brokers, and the public record.

**Evidence**
- **Identity:** MCR Investors LLC files the health plan (NAICS 523900) and the "MCR 401(K) PLAN" (NAICS 721110, hotels). Its address was 1503 LBJ Freeway, Dallas (2019 to 2022 filings) and 3200 Olympus Blvd, Dallas 75019 (2023 and 2024). MCR's site lists offices in New York City, London, Dallas, Chicago and Richmond, and the press calls it headquartered in New York City and Dallas, with hotels in many states (https://mcrhotels.com/, https://rebusinessonline.com/mcr-development-acquires-national-marriott-hilton-hotel-portfolio-for-206m/). The "Dallas, hotel ownership" line is fair, but staff work at hotels across the US.
- **2024 filing** (ACK 20260106114203NAL0002563523001, June 1, 2024 to May 31, 2025):
  - Head count: 2,980 at start (correct) and 3,140 at end.
  - Stop-loss: Schedule A "UNITED HEALTHCARE" (NAIC 79413), stop-loss box only, June 1, 2024 to May 31, 2025 (correct). It covers **1,294** people and the premium is **$1,980,599**; the extract shows 0 because it doesn't read line 10a.
  - Paid on the stop-loss contract: Hays Companies, The Plexus Groupe and Brown & Brown (firm list correct).
- **2023 filing** (ACK 20250117164514NAL0013625619001): 1,451 at start (correct) and 2,980 at end. There is **no medical contract and no stop-loss**; only UnitedHealthcare life, disability, voluntary, dental and vision contracts appear.
- **Insurer history** on raw Schedule A: Aetna in 2014, UnitedHealthcare from 2015 to 2018, Cigna in 2019 and 2020, Blue Cross Blue Shield of Texas in 2021 and 2022. The page's "with Cigna and then Blue Cross" is **wrong**. The build check passed it only because it tests that *some* insured carrier existed each year.
- **Why the head count doubled:** on the 2024 filing, life covers 3,140 people, short-term disability 3,062, dental 1,722, vision 1,566 and stop-loss 1,294. The 401(k) grew only from 4,192 to 4,514 participants at start (2023 to 2024), so eligibility widened; the workforce did not double.
- **Saving:** the page uses 2,980 people and shows $62,000 to $166,000 (arithmetic correct). With 1,294 people it is **$27,000 to $72,000**.

**Replacement text**
- Where: `Dallas · hotel owner-operator with hotels across the US (MCR Investors LLC on the filing)`
- Saving: `$27,000 to $72,000`
- People on the plan (2024 filing): `2,980 (1,294 on the stop-loss contract)`
- Funding: `Stop-loss contract on file: UnitedHealthcare, June 1, 2024 to May 31, 2025`
- Why now:
  1. `The plan's head count doubled to 2,980 on the 2024 filing, from 1,451 a year earlier. Its stop-loss contract covers 1,294 people, so fewer are on medical.`
  2. `The 2014 to 2022 filings show insured medical contracts with Aetna, UnitedHealthcare, Cigna and then Blue Cross. The 2023 filing has no medical contract, and the 2024 filing is the first with stop-loss.`
  3. Keep: `The plan year starts June 1. Renewal decisions usually close 60 to 90 days before the plan year, so in March and April 2027.`
- Angle: `Self-funded with UnitedHealthcare stop-loss, so each MRI is paid from MCR's own claims budget. Its people work at hotels in many states, so local prices will vary.`

### 02 Apache Industrial Holdings: DROP

**Checked:** raw filings for 46-3497180-501 and the predecessor plan 27-0626868-501/001, the stop-loss and other contracts, and the public record.

**Evidence**
- **The old plan:** "Apache Industrial Services, Inc. Employee Benefits Plan" (27-0626868-501, 250 Assay Street, Houston) had 2,300 people at start of 2022 and 2,393 at start of 2023. **The 2023 filing is marked final.**
- **The new plan:** "Apache Industrial Holdings, Inc. Welfare Benefit Plan" first filed for 2024 (ACK 20250826154738NAL0004527651001, **marked initial**). It had 1,373 at start and 1,235 at end of 2024. The 2025 filing (ACK 20260727080948NAL0018231281001) shows 4,012 at start and 3,727 at end. The jump happened overnight, from 1,235 on December 31, 2024 to 4,012 on January 1, 2025.
- **Stop-loss** (Berkshire Hathaway (Stealth), NAIC 22276): covered 1,298 people in 2024 (premium $1,296,552) and **953 in 2025** (premium $1,130,478).
- **Other cover:** MetLife dental was flat (1,801 to 1,806 people), while MetLife life, AD&D and LTD rose from 1,745 to 4,201. The growth is in life cover; **medical enrollment fell.**
- **Workforce:** the 401(k) shows 2,931 active participants at end of 2023 and 3,121 at end of 2024.
- **Public record:** a Houston multi-craft industrial services firm, owned by Quantum Capital since 2017 and combined with Skyway Canada (https://www.porterhedges.com/newsroom-news-Porter_Hedges_Represents_Quantum_Capital_in_the_Acquisition_of_Apache_Industrial_Services, https://www.privateequityinternational.com/3433946/). I found no 2024 to 2026 deal that would triple the workforce.
- **Firms:** Marsh McLennan Agency and Emerson Rogers (a benefits enrollment firm) are paid only on MetLife life, dental and voluntary contracts. Nothing is paid on the stop-loss.
- **Consequences:**
  - "Almost three times the size" is false in substance.
  - "The filing doesn't say why the plan grew, so it's a good opening question" would embarrass the rep: the filings do say.
  - The saving of $8,000 to $127,000 rests on 4,012 people. With 953 it is **$2,000 to $30,000**.

**If you keep it anyway (replacement text)**
- Where: `Houston · multi-craft industrial services`; Saving: `$2,000 to $30,000`; People: `4,012 (953 on the stop-loss contract)`
- Why now:
  1. `Apache Industrial Holdings filed its first plan return for 2024, after the Apache Industrial Services plan (2,393 people at January 1, 2023) filed its last.`
  2. `Stop-loss with Berkshire Hathaway Specialty on both filings, covering 1,298 people for 2024 and 953 for 2025.`
  3. `The plan year starts January 1.`
- Angle: `A rebuilt plan with fewer people on medical than its head count suggests. Ask how medical enrollment has moved.`

### 03 Rio Grande Pacific: FIX

**Checked:** raw filings 2009 to 2025 for 75-2296427-501, the Schedule A contract details, and the public record.

**Evidence**
- **2025 filing** (ACK 20261027095448NAL0008762291001): 556 at start (correct) and 590 at end.
  - The contract: Cigna Health and Life, with the **health and stop-loss boxes on one experience-rated contract**, April 1, 2025 to March 31, 2026 (dates correct). It covers 590 people.
  - Money: premium received **$1,385,820** (correct) and claims paid $2,939,310. USI Southwest was paid $203,294 in commission plus $63,270 in fees.
- **Earlier years:**
  - 2022 (ACK 20231023092358NAL0009912994001): premium **$777,991** (correct), claims paid $1,945,078, 461 people covered.
  - 2023 premium $987,865; 2024 premium $1,156,449.
  - The 78% rise is correct (1,385,820 / 777,991 = 1.78). Per person covered it went from **$1,688 to $2,349, up 39%**.
- **Claims paid exceed the "premium" every year,** by 2.1 to 2.5 times. The contract reports more than a pure stop-loss policy would. "Its stop-loss contract" and "Stop-loss premiums follow claims" overstate what the filing shows.
- **History:** Blue Cross Blue Shield of Texas health contracts appear from 2018 to 2021 (correct; for example $3,000,064 for 493 people in 2021). Stop-loss appears every year from 2009 to 2017.
- **Public record:** a Fort Worth holding company for short lines (Nebraska Central, New Orleans & Gulf Coast, Idaho Northern & Pacific, Wichita Tillman & Jackson). It is active and backed the UP and NS merger on August 26, 2025 (https://www.businesswire.com/news/home/20250826858453/en/Rio-Grande-Pacific-Corporation-Endorses-Union-PacificNorfolk-Southern-Merger). I found no acquisition.

**Replacement text**
- Where: `Fort Worth · short-line railroads in several states`
- Funding: `Stop-loss on file: Cigna, on one contract with health cover, April 1, 2025 to March 31, 2026`
- Why now:
  1. `The premium on its Cigna health and stop-loss contract rose from $777,991 for the policy year starting April 2022 to $1,385,820 for April 2025, up 78% over three renewals. Per person covered, it rose from about $1,690 to about $2,350.`
  2. Keep: `Self-funded with Cigna stop-loss since April 2022, after Blue Cross insured contracts on the 2018 to 2021 filings.`
  3. Keep: `The plan year starts April 1, so the 2027 renewal is usually settled in January and February.`
- Angle: `A cost line that has risen this fast is worth a conversation before April. Its railroads run in several states, so local prices will vary.`

### 04 Burnco Texas: FIX

**Checked:** raw filings 2015 to 2025 for 98-1126161-501, the funding boxes, short plan years, and the public record.

**Evidence**
- **2025 filing** (ACK 20261021134753NAL0014293729001): 481 at start (correct) and 449 at end. One Cigna contract carries the **dental, vision, stop-loss and indemnity** boxes, April 1, 2025 to March 31, 2026 (dates correct). It covers 973 people and cost $1,249,380. Marsh McLennan Agency was paid $39,716 (firm correct).
- **2018 filing** (ACK 20190927062712P030041338423001): the **last insured medical contract**, UnitedHealthcare, $3,493,401 for 741 people. The funding box that year says insurance only.
- **2019 onward:** no medical contract appears on Schedule A, and the funding boxes add **general assets from 2019**. That is the usual footprint of a self-funded plan whose stop-loss is held by the employer rather than the plan. "In its first self-funded year" is very likely **wrong**.
- **Missed news:** the 2024 data holds two filings. One runs March 1, 2024 to February 28, 2025; the other is a **short plan year, March 1 to March 31, 2025** (ACK 20250925093252NAL0003446755001, short-year box ticked). So the plan year moved from March 1 to April 1 in 2025, a dated change the page doesn't use.
- **Public record:** BURNCO (Calgary) bought Gateway Concrete of Texas in 2013, creating BURNCO Texas LLC, with ready-mix plants across Dallas-Fort Worth (https://newswire.ca/news-releases/burnco-acquires-gateway-concrete-of-texas-512878501.html). I found no 2025 or 2026 news.
- **Saving:** correct at $10,000 to $27,000.

**Replacement text**
- Where: `Irving · ready-mix concrete, plants across Dallas-Fort Worth`
- Funding: `Stop-loss on file: Cigna, April 1, 2025 to March 31, 2026`
- Plan year starts: `April 1 (moved from March 1 in 2025)`
- Why now:
  1. `Stop-loss appears on its filing for the first time in 2025: Cigna, April 1, 2025 to March 31, 2026. No insured medical contract has been on its filings since 2018.`
  2. `The plan moved its plan year from March 1 to April 1 in 2025, with a one-month short plan year in March 2025.`
  3. Keep: `The plan year starts April 1, so the 2027 renewal is usually settled in January and February.`
- Angle: `A self-funded plan with drivers and plant crews that changed its plan year and its stop-loss in 2025.`

### 05 Swiss-American CDMO: FIX

**Checked:** raw filings 2022 to 2025 (plans 501 and 502, and the 401(k)) and the public record.

**Evidence**
- **2025 filing** (ACK 20261008143513NAL0037188050001): 244 at start (correct) and 209 at end. Nationwide Life stop-loss (stop-loss box only), March 1, 2025 to February 28, 2026 (correct). It covers **116 people**, premium $364,676. There is no Cigna health contract.
- **2022 to 2024:** a Cigna contract with the health, dental and drug boxes:
  - $512,598 for 198 people in 2022, $535,557 for 188 in 2023, and $410,627 for 215 in 2024.
  - That is **about $1,900 to $3,400 per person a year**, far below what fully insured medical costs, and commissions ran at 16% to 18% of the premium.
  - The pattern fits Cigna level funding (self-funded with stop-loss built in), and the 2024 funding boxes already add general assets. "First self-funded year" is **unsupported**, and "Cigna insured contracts" invites challenge.
- **Head count is falling:** the plan went from 244 to 209, and 401(k) actives from 254 at start of 2024 to 196 at end of 2025.
- **Public record:** "Swiss American CDMO" (the press spelling has no hyphen) is a Carrollton contract developer and manufacturer of topical skin and wound care products (https://dallasinnovates.com/swiss-american-cdmo-nearly-doubles-manufacturing-and-distribution-with-new-131k-sf-carrollton-facility/). I found no 2025 or 2026 news.
- **Saving:** with 116 people it is **$2,000 to $6,000** (the page shows $5,000 to $14,000).

**Replacement text**
- Name: `Swiss American CDMO`; Where: `Carrollton · contract manufacturing of skin care and wound care products`
- Saving: `$2,000 to $6,000`; People: `244 (116 on the stop-loss contract)`
- Why now:
  1. `First stop-loss contract on file: Nationwide, March 1, 2025 to February 28, 2026, covering 116 people. The 2022 to 2024 filings show a Cigna health contract instead.`
  2. `The plan year starts March 1, so the 2027 renewal is being settled now.`
- Angle: `A small plan that moved off its Cigna contract in 2025. Worth asking who administers its claims now.`

### 06 Whirlwind Steel Buildings: DROP

**Checked:** raw filings 2009 to 2025 for 76-0366138-504 and the 401(k) (-003), and the public record.

**Evidence**
- **2024 filing** (ACK 20250717125731NAL0000310241001): 1,253 at start (correct) and 1,145 at end.
- **The one Schedule A contract:** Health Care Service Corporation (Blue Cross and Blue Shield of Texas, NAIC 70670), with the **health, drug, stop-loss and PPO** boxes, experience-rated.
  - Premiums received $6,771,241 (matches the page), claims paid **$6,536,612**, retention $234,631.
  - It also carries $2,005,007 in the non-experience-rated "total premiums paid" field.
- **Same pattern every year:** 2022 premium $3,291,035 against claims $3,122,536; 2023 premium $5,162,355 against claims $4,916,417.
  - The "premium" equals claims plus about 4% retention, so it is the plan's **total health premium, not a stop-loss premium**.
  - A $6.77 million stop-loss premium on 1,145 people would be about $5,900 per person, which no Texas buyer will believe.
- **Funding:** the boxes say **insurance only** on every filing (no general assets, no trust). With an experience-rated Blue Cross contract, the plan may be fully insured on an experience-rated basis or a minimum-premium arrangement. "Self-funded on every filing since 2009" can't be confirmed. Four of the 130 "stop-loss" plans share this pattern.
- **Head count fell during 2024**, from 1,253 to 1,145, and 401(k) actives fell from 878 to 680. "The plan grew from 798 to 1,253 people" is out of date.
- **No 2025 health filing yet:** the 401(k)'s 2025 return arrived October 12, 2026, but the health plan's has not (its 2023 return was also late).
- **Firms:** the largest payee on the 2024 filing is an individual agent ($118,549). Leaving him out is correct under the firms-only rule, but "USI, Truveris" then hides who holds the relationship. Truveris runs pharmacy-benefit contract bidding, not brokerage (https://www.businesswire.com/news/home/20240919617040/en).
- **Public record:** a family-owned Houston metal building maker with plants in Texas and Georgia; I found no sale.

**If you keep it as "funding to confirm" (replacement text)**
- Funding: `Blue Cross and Blue Shield of Texas: one contract for health, drugs and stop-loss, January 1 to December 31, 2024. Funding to confirm.`
- Why now:
  1. `Claims paid on its Blue Cross contract rose from $3,122,536 (2022) to $6,536,612 (2024), while people covered rose from 880 to 1,145, so claims per person rose from about $3,550 to about $5,710.`
  2. `The plan's head count fell from 1,253 to 1,145 during 2024.`
- Firms: `USI, Truveris (pharmacy contract bidding) and an independent agent`

### 07 CEC Electrical: FIX

**Checked:** raw filings 2012 to 2025 for 27-0387107-502, the 401(k) sponsors for 2024 and 2025, Sterling's plans, and the public record.

**Evidence**
- **Who it is:** CEC Facilities Group, an Irving specialty electrical and mechanical contractor at 1275 Valley View Lane. **Sterling Infrastructure agreed to buy it for $505 million and completed the purchase on September 2, 2025** (https://dallasinnovates.com/irving-based-cec-facilities-group-to-be-acquired-by-the-woodlands-sterling-infrastructure-for-505m/, https://finviz.com/news/155490/sterling-infrastructure-completes-acquisition-of-cec-facilities-group).
- **Filing traces:** the 2025 401(k) is now sponsored by **CEC Facilities, LLC** (EIN 33-4353685, last reported sponsor CEC Electrical, Inc.). Sterling runs its own calendar-year welfare plan (25-1655321-501, The Woodlands).
- **2025 filing** (ACK 20261014121920NAL0006948208001):
  - It is **amended and marked as a short plan year, September 1 to December 31, 2025**.
  - Head count: 1,155 at start (correct) and 1,090 at end.
  - Stop-loss: "UNITEDHEALTHCARE STOP LOSS-UNITED HEALTH" (NAIC 79413), September 1 to December 31, 2025 (correct), covering 587 people, premium $316,021.
- **2024 filing** (ACK 20260324101919NAL0003895762001): 524 at start (correct). Tokio Marine stop-loss, September 1, 2024 to August 31, 2025 (correct), covering 563 people, premium $816,714.
- **Medical did not double:** stop-loss headcount went from 563 to 587. The doubling of the head count comes from life cover (1,155 people).
- **Firms:** in the short year, Alliant and Lockton are paid **on the same contracts** (Cigna dental, for example: Alliant $8,345 and Lockton $2,652). Totals are about $35,300 for Alliant and $29,200 for Lockton. "Alliant became the highest-paid firm" is correct, but it is a hand-over in progress.
- **What's wrong on the card:**
  - "Plan year starts September 1" is **wrong**: it is now January 1. The filing itself marks the short year, so "worth confirming on the first call" is unnecessary.
  - "A plan that doubled" is **wrong** for medical.
  - The change of owner is missing.
  - With a January 1 plan year, the January 2027 renewal is already settled.
- **Saving:** with 587 people it is **$12,000 to $33,000** (the page shows $24,000 to $64,000).

**Replacement text**
- Name: `CEC Facilities Group`; Where: `Irving · electrical and mechanical contracting, owned by Sterling Infrastructure since September 2025 (CEC Electrical, Inc. on the filing)`
- Saving: `$12,000 to $33,000`; People (2025 filing): `1,155 (587 on the stop-loss contract)`
- Funding: `Stop-loss contract on file: UnitedHealthcare, September 1 to December 31, 2025`
- Plan year starts: `January 1 (moved from September 1 in 2025)`
- Why now:
  1. `Sterling Infrastructure completed its $505 million purchase of CEC Facilities Group on September 2, 2025.`
  2. `The 2025 filing is a short plan year, September 1 to December 31, 2025, so the plan now runs on the calendar year. Stop-loss moved from Tokio Marine to UnitedHealthcare, and Alliant was paid more than Lockton.`
  3. `The plan's head count rose from 524 to 1,155, but stop-loss covered 563 people in 2024 and 587 in 2025, so medical enrollment held steady.`
- Angle: `New owner, new advisor and new stop-loss in one quarter. Ask whether the plan stays on its own or moves to Sterling's before the January 2028 renewal.`

### 08 Targa Resources: FIX

**Checked:** raw filings 2009 to 2025 for 14-1904332-501, every Schedule A contract, and the public record.

**Evidence**
- **2025 filing** (ACK 20260717084640NAL0006840368001): 3,351 at start (correct) and 3,582 at end.
  - Stop-loss: Berkshire Hathaway Specialty, January 1 to December 31, 2025 (correct). Premium **$3,750,242** (correct).
  - The stop-loss **paid out $5,148,909** in claims and covers **9,324 people** (employees and family members).
  - The Plexus Groupe ($541,357, on the Prudential life, disability and voluntary contracts and VSP vision) is the only firm paid (correct).
- **2024 filing** (ACK 20250731133047NAL0008590896001):
  - The Berkshire stop-loss premium was **$2,937,198**; it sits in line 10a, which the extract missed.
  - The "Blue Cross" contract shows premiums of $52,024,793, claims paid of $49,450,901 and admin of $2,667,072 for 8,840 people. 2023 shows $39.5 million and $37.3 million; 2022 shows $30.7 million and $28.7 million.
  - Premium equals claims plus admin. **This is Blue Cross reporting the self-funded plan's claims and fees, not an insured contract.** The plan reports general-asset funding throughout.
- **Stop-loss carriers:** Symetra in 2022 ($2,071,074), Sun Life in 2023 ($3,027,806), then Berkshire Hathaway Specialty in 2024 and 2025.
- **EPIC** was paid on every filing **from 2017 to 2024**; the page's "from 2019" understates it. The Plexus Groupe arrived on the 2023 filing and was already the main firm in 2024 ($507,187 against EPIC's $55,468).
- **"The largest plan here (3,351 people)" is false on the page itself:** Apache shows 4,012.
- **Public record:** Targa (NYSE: TRGP) gathers and processes gas in the Permian Basin and fractionates at Mont Belvieu and Galena Park, with a site at Lake Charles. Job postings list Midland, Odessa, Jal (NM), Watford City (ND), Mont Belvieu and Houston (https://targaresources.gcs-web.com/about-us). Houston prices fit only part of the plan.
- **Saving:** arithmetic correct at $7,000 to $106,000.

**Replacement text**
- Where: `Houston · natural gas gathering, processing and NGL logistics (NYSE: TRGP), with staff also in the Permian Basin, Mont Belvieu, Louisiana and North Dakota`
- Why now:
  1. `Stop-loss with Berkshire Hathaway Specialty. The premium rose from $2,937,198 on the 2024 filing to $3,750,242 on the 2025 filing, and the policy paid $5,148,909 in claims for 2025, more than its premium.`
  2. `Three stop-loss carriers in four years: Symetra (2022), Sun Life (2023), Berkshire Hathaway Specialty (2024 and 2025).`
  3. `The Plexus Groupe replaced EPIC, which was paid on every filing from 2017 to 2024, and is the only firm paid on the 2025 filing.`
  4. Optional: `Blue Cross and Blue Shield of Texas reported the plan's claims on the 2022 to 2024 filings ($49,450,901 paid for 2024) but not on the 2025 filing, so confirm who administers it now.`
- Angle: `The largest medical plan here, with about 9,300 people covered counting family members, and a stop-loss policy that paid out more than it took in for 2025. Houston prices apply to only part of its workforce.`

### 09 CDI Engineering Solutions: FIX (weak account; replace it if a stronger one is available)

**Checked:** raw filings for 83-2548871 (plans 501, 502 and 004) and the public record.

**Evidence**
- **2025 filing** (ACK 20260729090828NAL0021408977001): 516 at start (correct) and 483 at end. Cigna stop-loss (stop-loss box only), January 1 to December 31, 2025 (correct), covering **356 people**, premium $1,316,053.
- **Rename:** the same EIN's 2025 401(k) (ACK 20261013130852NAL0001904803001, received October 13, 2026) is filed by **"TATA CONSULTING ENGINEERS USA, LLC"**, with last reported sponsor CDI Corporation.
- **Public record:** Tata Consulting Engineers bought CDI Engineering Solutions from AE Industrial Partners on **January 6, 2025**, and said it would run as "CDI Engineering Solutions, LLC, a TCE Company" while the brands align (https://businesswire.com/news/home/20250106313246/en, https://tce.co.in/wp-content/uploads/2025/01/TCE-CDI-Press-Release.pdf).
- **2024 filing** (ACK 20250630110549NAL0028640738001): a Cigna health contract cost $1,179,584 for 554 people (about $2,130 each), and ANCO was paid $257,116 on it. That fits level funding, and the funding boxes include general assets. 2023 shows a Blue Cross health contract ($4,800,646 for 872 people), with ANCO Insurance (Bryan) paid.
- **The "new broker" isn't new:** HUB International Texas (Bryan, TX) first appears on the 2024 filing alongside "ANCO Insurance Services of Bryan". HUB announced on **November 11, 2024** that it had bought ANCO Insurance Managers of Bryan, Texas (https://www.hubinternational.com/media-center/press-releases/2024/11/hub-international-acquires-anco-insurance-managers-inc-in-texas/). "A broker that arrived the year before" is **wrong**: it is the same office under a new owner.
- **Firms on the 2025 filing:** HUB $163,007, Centro Benefits $45,917, Paycor $28,926 and **Marsh McLennan Agency $14,558**, which the page leaves out. Paycor has been part of Paychex since April 14, 2025 (https://www.paychex.com/newsroom/news-releases/paycor-acquisition-complete).
- **Saving:** with 356 people it is **$1,000 to $11,000**.

**Replacement text**
- Name: `CDI Engineering Solutions (Tata Consulting Engineers USA)`; Where: `Houston · engineering, owned by Tata Consulting Engineers since January 2025`
- Saving: `$1,000 to $11,000`; People: `516 (356 on the stop-loss contract)`
- Firms: `HUB International (formerly ANCO Insurance), Centro Benefits, Paycor (now Paychex), Marsh McLennan Agency`
- Why now:
  1. `Tata Consulting Engineers bought CDI Engineering Solutions on January 6, 2025. The company's latest 401(k) filing uses the name Tata Consulting Engineers USA, LLC.`
  2. `First stop-loss contract on file: Cigna, January 1 to December 31, 2025, covering 356 people. The 2024 filing shows a Cigna health contract, and 2023 a Blue Cross one.`
  3. `HUB International's Bryan, Texas office, which was ANCO Insurance until HUB bought it in November 2024, is the main firm paid, as ANCO was in 2023.`
- Angle: `A new owner aligning the brand. Ask whether benefits move to a Tata plan next.`

### 10 REM Services: DROP

**Checked:** raw filings 2014 to 2024 for 76-0559237-501 and the public record.

**Evidence**
- **2024 filing** (ACK 20260203085504NAL0003832416001): 345 at start (correct) and 440 at end.
  - One Cigna contract carries the **health and stop-loss boxes plus voluntary accident, critical illness and hospital cover**, September 1, 2024 to August 31, 2025 (correct).
  - It covers 440 people at $483,193, about $1,100 each, which is not a full medical premium.
- **2023 filing** (ACK 20250325134913NAL0014161281001): the same structure, starting September 1, 2023 (correct).
- **2021 and 2022 filings:** **no medical contract at all** (only Guardian dental, vision and life), with general-asset funding. 2020 shows a UnitedHealthcare health contract. "Insured contracts on the filings to 2020" is correct, but "first self-funded years" is unsupported: the plan may have been self-funded since 2021.
- **Firms:** McGriff (now part of Marsh McLennan Agency) and Marsh McLennan Agency (correct).
- **Public record conflicts:**
  - The NPI registry lists REM Services, Inc. (NPI 1669839668) as a healthcare transportation broker with an in-home supportive care code (https://npiprofile.com/npi/1669839668).
  - Crunchbase and D&B describe staffing and business consulting (https://www.crunchbase.com/organization/rem-services-inc). The filing's NAICS code is 561300, employment services.
- **Why it can't stay:** the card's "where" line is just "Houston", and a director won't call a company the page can't describe. The saving is $1,000 to $11,000.

---

## 3. Sample-level issues and exact fixes

### S1. Head count is not medical enrollment (the biggest number problem)
"People on the plan" is the welfare plan's whole head count, which includes everyone with only life, disability, EAP or dental cover. Across the 130 stop-loss plans, the stop-loss contract covers under 60% of the head count in 19. Four of the ten sample accounts are among them: MCR (43%), Apache (24%), Swiss American (48%) and CEC (51%). CDI is at 69%. Because the ten were picked by head count, the list leans toward exactly these inflated plans.

**Fix (engine):** people = the plan's head count, or the stop-loss contract's covered number when it is lower and the contract is stand-alone. Show both on the card: `2,980 (1,294 on the stop-loss contract)`.

Corrected savings, using the current price ranges:

| Account | Saving |
|---|---|
| MCR | $27,000 to $72,000 |
| Rio Grande Pacific | $12,000 to $31,000 |
| Burnco Texas | $10,000 to $27,000 |
| Swiss American CDMO | $2,000 to $6,000 |
| CEC Facilities Group | $12,000 to $33,000 |
| Targa Resources | $7,000 to $106,000 |
| CDI Engineering Solutions | $1,000 to $11,000 |

### S2. The extract misses most stop-loss premiums and mislabels bundled contracts
- 112 of the 138 stop-loss contracts on the 130 plans report their premium only in `WLFR_TOT_CHARGES_PAID_AMT` (Schedule A line 10a, non-experience-rated). `data/build_history.py` never reads that field, so those premiums show as 0. Examples: MCR $1,980,599; Targa 2024 $2,937,198; CDI $1,316,053.
- 22 of the 130 put stop-loss on the same contract as health or drug cover. There, the experience-rated "premium" can be the whole health premium (Whirlwind) or a mix (Rio Grande Pacific).

**Fix:** in `build_history.py`, read line 10a and keep, per contract, the benefit boxes, people covered and claims paid. Flag contracts where stop-loss shares a policy with health or drug cover. Never call a bundled contract's premium a "stop-loss premium".

### S3. "First self-funded year" cannot be read from a filing
A missing stop-loss contract on Schedule A does not mean the plan was insured. Employers often hold stop-loss outside the plan, and Cigna level-funded plans file a "health" contract. The claim is wrong or unsupported for Burnco, Swiss American, CDI and REM, and MCR's 2023 filing already had no medical contract.

**Rule:** write "first stop-loss contract on its filing". Write "first self-funded year" only when the previous filing shows an insured medical contract at a fully insured price (several thousand dollars per person or more) and no general-asset funding.

### S4. No status check against the public record
- Two of the ten changed owner: CEC was bought by Sterling Infrastructure (closed September 2, 2025), and CDI by Tata Consulting Engineers (January 6, 2025; it now files as Tata Consulting Engineers USA, LLC).
- One replaced its plan: Apache.

**Fix:** add a status step for every account. Check the initial and final flags, `LAST_RPT_SPONS_NAME`, and sponsor names on other plans under the same EIN, and run a news search for "acquired", "renamed" and "merger" since 2024.

### S5. The price table
**Problems**
- **a. Per diem rates shown as scan prices.** Methodist Dallas's Aetna figures ("$1,518 to $1,787") are per diem amounts (the file says "Per diem ($1,787).") and are **identical** for a lumbar MRI (72148), a knee MRI (73721) and a brain MRI with and without contrast (70553). An imaging company will spot this at once.
- **b. Inconsistent plan choices.** Blue Cross MyBlueHealth is included at UT Southwestern, where at $1,519 it is the Blue Cross low end, but left out at Methodist Dallas, where it is **$837**. Methodist Dallas also lists a Cigna-administered plan for one employer at **$443**. So "from the lowest to the highest published rate in its metro" and the $1,253 Dallas low end are false as written.
- **c. Mismatched low end.** The text says "down to about $520", but the formula uses $505.
- **d. "Not in dollars" is unsupported.** The extracts hold no UnitedHealthcare or Cigna commercial rows for Methodist Dallas or Houston Methodist, apart from the single-employer Cigna plan above. Houston Methodist also has an unidentified "Uae, All Commercial Plans" rate of $958.76. Say "not listed".
- **e. Thin Houston baseline.** The Houston range rests on one hospital.

**Recommended fix (Option A): show each insurer's main PPO rate.** This is the network most self-funded plans use. All values are from the extracts.

| Hospital | Blue Cross | Aetna | UnitedHealthcare | Cigna |
|---|---|---|---|---|
| UT Southwestern, Clements University Hospital (Dallas) | $2,346 | $1,566 | $1,957 | $2,096 |
| Methodist Dallas Medical Center | $1,594 | per diem, not a scan price | not listed | not listed |
| Houston Methodist Hospital | $1,692 | $520 | not listed | not listed |

Ranges: Dallas-Fort Worth $1,566 to $2,346; Houston $520 to $1,692. (UT Southwestern's Blue Cross "Traditional" row is $2,647; I used the PPO row.)

Savings under Option A, using the people counts from S1:

| Account | Saving |
|---|---|
| MCR | $37,000 to $62,000 |
| Rio Grande Pacific | $16,000 to $27,000 |
| Burnco Texas | $14,000 to $23,000 |
| Swiss American CDMO | $3,000 to $6,000 |
| CEC Facilities Group | $17,000 to $28,000 |
| Targa Resources | $8,000 to $106,000 |
| CDI Engineering Solutions | $1,000 to $11,000 |

**Option B:** keep every commercial product at both Dallas hospitals consistently. The Dallas range then becomes $837 to $2,647.

**Replacement intro paragraph:**
`These are the rates each insurer's main PPO network has negotiated with the hospital for a lumbar MRI without contrast (CPT 72148, outpatient), from the hospitals' own price files. The radiologist's reading fee, about $100 to $230 at UT Southwestern, is billed on top. Green Imaging's prices include it.`
(UT Southwestern's own professional reading fees in the extract run from $100.26 to $226.21.)

**Replacement range paragraph:**
`A self-funded plan's network isn't on its filing, so each account shows a range: from the lowest to the highest rate in this table for its metro. In Houston the low end is Aetna, which has already negotiated Houston Methodist down to about $520, so confirm the network on the first call.`

**f. Optional improvement:** when stop-loss comes from Cigna, UnitedHealthcare or Blue Cross, the plan usually uses that insurer's network too. This is industry practice; check it with Green Imaging. Priced at that insurer's rate, using S1 people counts:

| Account | Network signal | Saving |
|---|---|---|
| MCR | UnitedHealthcare | about $50,000 to $56,000 |
| CEC Facilities Group | UnitedHealthcare | about $22,000 to $26,000 |
| Rio Grande Pacific | Cigna | about $23,000 |
| Burnco Texas | Cigna | about $20,000 |
| Targa Resources | Blue Cross | about $106,000 |

Pricing each plan on its own network is the kind of judgment a buyer trusts.

### S6. Method note
- $425 is confirmed on greenimaging.net: "Why pay $1,200 to $7,000 for a hospital MRI when ours cost as low as $425 (depending on region)?" It is a best-case price, though. Using it for every Dallas and Houston scan is the best case for the saving.
- OECD's MRI rate covers the whole US population, so it is not specific to working adults.
- The hospital outpatient baseline is the high case and should be called that.

**Replacement:**
`Estimated yearly saving = people covered × about 100 MRIs per 1,000 people a year (OECD figure for the whole US population, each priced as a lumbar MRI) × one in four moved to Green Imaging × (the metro's hospital price minus $425, the lowest MRI price on Green Imaging's website, which varies by region). People covered is the plan's head count, or the number on its stop-loss contract when that is lower, because a plan's head count includes people with only life or dental cover. Family members are not counted. Dallas-Fort Worth: $1,566 to $2,346. Houston: $520 to $1,692. It assumes each scan would otherwise be done at a hospital outpatient department, so it is the high case: scans that already go to freestanding centers save less.`

### S7. Stats tiles
- **"130" and "928":** these reproduce exactly from the extracts (130 / 928 / 1,375 across 2,433 employers). Keep both.
- **"$1,253 to $2,647":** wrong as written (see S5). Replace with: `$1,566 to $2,346` | `what the main PPO networks of Blue Cross, Aetna, UnitedHealthcare and Cigna pay UT Southwestern for a lumbar MRI, before the radiologist's fee`.
- **"2 independent checks on every account...":** delete this tile. A process claim shown as a hero number invites the question, and this version would not pass such checks.

### S8. Broker table
**Problems**
- **One firm shown as two.** Avant Specialty Benefits is a Holmes Murphy company: its voluntary-benefits unit, which also runs a stop-loss service practice (https://www.holmesmurphy.com/coverages/specialty-benefits, https://www.holmesmurphy.com/businesses/avant-specialty-benefits/). Combined, it is on 16 stop-loss plans out of 76 (21%).
- **Wrong firms counted as Marsh McLennan Agency.** The code matches any name starting with "MARSH", so the count includes Marsh USA (a separate Marsh McLennan business, 17 plans) and MarshBerry (an unrelated firm, 4 plans). MMA plus McGriff alone is on 29 stop-loss plans out of 300 (10%).
- **Old name.** "Willis Towers Watson" has been WTW since 2022.
- **Wrong column header.** "All plans paying the firm" is backwards: insurers pay the firm. Schedule A shows commissions and fees that insurers pay, mostly on life, dental, vision and voluntary contracts; Holmes Murphy's and Avant's payments are almost all on those lines. Consultants paid only by the employer do not appear.
- **Wrong metro count.** "In these three metros": Dallas-Fort Worth and Houston are two.

**Replacement table:**

| Firm | Plans with stop-loss on file | Plans where an insurer pays the firm | Share |
|---|---|---|---|
| Marsh McLennan Agency | 29 | 300 | 10% |
| **Holmes Murphy (including Avant Specialty Benefits)** | 16 | 76 | **21%** |
| Lockton | 13 | 332 | 4% |
| WTW | 10 | 68 | 15% |
| USI | 9 | 340 | 3% |
| HUB International | 7 | 102 | 7% |

**Replacement intro:**
`Brokers and consultants decide which carve-outs a self-funded client hears about. In Dallas-Fort Worth and Houston, Marsh McLennan Agency is paid on the most stop-loss plans, and Holmes Murphy, with its Avant Specialty Benefits unit, has the highest share of its book on stop-loss. Lockton and USI are paid on the most plans overall but few with stop-loss on file.`

**Replacement note:**
`Employers with 150 to 5,000 people headquartered in the Dallas-Fort Worth and Houston areas, latest filing. A firm counts when an insurer on the plan pays it a commission or fee (Schedule A), most often on life, dental or voluntary cover. Consultants paid only by the employer do not appear, so these counts are a floor.`

### S9. Footer
- **"Filings lag the plan year by up to 19 months" is wrong.** Whirlwind's newest health filing covers a plan year that ended December 31, 2024, 23 months before this sample's date.
  Replace with: `A plan's newest filing can describe a plan year that ended more than a year ago (for MCR, June 1, 2024 to May 31, 2025), so plan details may have changed since.`
- **"We only call a plan self-funded when a stop-loss contract is on its filing."** Add: `For 22 of the 130, stop-loss shares a contract with health cover; we flag those to confirm.`

### S10. Header and closing section
- **Headline count:** after three drops, either add three new accounts or retitle `Seven self-funded Texas employers to call about imaging`.
- **Lede:** change "in the Dallas, Fort Worth and Houston areas" to `headquartered in the Dallas-Fort Worth and Houston areas`. Staff of MCR, Targa, Apache and Rio Grande Pacific work far beyond them. Green Imaging's site says its network reaches all 50 states (6,800+ centers), so the pitch still works, but the hospital price baseline differs outside the two metros.
- **"Ranked the same way":** the ten follow no stated order (not by saving, not by renewal date). Replace with: `All 130 employers with stop-loss on file come with the same detail, with the 928 likely ones alongside: the firms on the plan, renewal month, estimated saving and a dated reason to call, kept current in a private dashboard for your team.`

### S11. Tone and lines that read as machine-written or as guesswork
- **Raw legal names copied from filings:** "Cigna Health And Life Insurance Company" (4 times), "Unitedhealthcare Stop Loss-United Health", "United Healthcare" and "Health Care Service Corporation". Use Cigna, UnitedHealthcare, Blue Cross and Blue Shield of Texas, Berkshire Hathaway Specialty and Nationwide.
- **Repeated templates:**
  - "The plan year starts X, so the 2027 renewal is usually settled in ..." appears 3 times.
  - "first self-funded year(s)" appears 5 times, and is mostly unsupported.
- **Guesswork stated as fact:**
  - "with one advisor now running it" (Targa: Plexus is paid on life, disability and vision, and the medical consultant may be paid directly)
  - "A new advisor" (CEC: the hand-over is still in progress)
  - "where a handful of high-cost scans shows up in the claims report" (Swiss American)
  - "Stop-loss premiums follow claims" (Rio Grande Pacific: the contract includes health cover)
- **Template line to cut:** "That is the conversation an imaging carve-out fits into."
- **Firm lists:**
  - Truveris (pharmacy-benefit bidding) and Emerson Rogers (enrollment) are not brokers; label them or drop them.
  - Paycor is now part of Paychex.
  - Relation Insurance Services is fine as named; BayPine agreed to buy it from Aquiline in 2026 and the brand continues.
- **Checked and correct:** no em or en dashes; all dates in US format; no individual broker is named anywhere on the page.

### S12. Engine notes (internal, not for the page)
- **Unread fields:** `build_history.py` ignores line 10a premiums and per-contract people covered (S1, S2).
- **Head count measure:** `l` is the count at the start of the plan year. Show the end-of-year subtotal too, since it is newer.
- **Firm matching:** prefix matching pulls MarshBerry and Marsh USA into Marsh McLennan Agency.
- **Headquarters is not workforce:** the metro is taken from the headquarters ZIP, not from where staff work.
- **Duplicate filings:** the dedupe keeps an original over an amendment for the same plan year (`(cur['py'], cur['amd'] == 0) >= (py, AMENDED_IND != '1')`). It rarely matters in the "Latest" files, but it should prefer the amendment.
- **Fact checks only confirm:** the `chk` lambdas test the facts a sentence asserts, never the facts that contradict it. That is how MCR's "Cigna and then Blue Cross" passed. Add checks that the carrier list for each year matches the sentence.
- **Firm cities:** `gi_claims.json` firm cities come from a global last-seen map, not from the filing (Apache's MMA appears as Conshohocken, PA; the filing says Houston, TX). Never use them on the page.

---

## 4. Could not verify
- **OECD's latest US MRI rate.** oecd.org returned 403 to automated requests (both the indicator page and Health at a Glance 2025), and I did not try to get around it. Health at a Glance 2019 (via search) puts the US above 100 MRI exams per 1,000 people, so "about 100" is consistent but not checked against the latest year.
- **Green Imaging's actual Dallas and Houston price for a lumbar MRI.** The site gives only "as low as $425 (depending on region)".
- **Hospital price files:**
  - The file dates for Methodist Dallas (March 20, 2026) and Houston Methodist (April 1, 2026).
  - Which facility `hm_scans.json` comes from (the extract has no header).
  - Whether UnitedHealthcare and Cigna rates exist as percentages in the full files.
  - Who "Uae" is ($958.76, all commercial plans).
  - I checked the saved extracts only, not the live files.
- **What REM Services does.** Public records disagree.
- **Apache's life-cover jump.** Why it reached 4,012 people on January 1, 2025; I found no news.
- **Plans that may move:** whether CEC's plan now files under CEC Facilities, LLC or joins Sterling's plan (its first calendar-year filing isn't due until 2027), and whether CDI's benefits move to a Tata plan.
- **"People covered" on stop-loss contracts:** whether each carrier counts employees or members. Targa's 9,324 must include family members.
- **Whirlwind's funding:** the Blue Cross contract is experience-rated, the funding box says insurance only, and there is no 2025 filing yet.
- **Current status of Swiss American CDMO and Burnco Texas.** I found no 2025 or 2026 news either way and assume both are active.
- **Targa's 2025 employee count and where staff sit.** I did not read the 10-K; the plan shows 3,556 active at the end of 2025.
- **The network rule in S5f** (stop-loss from Cigna, UnitedHealthcare or Blue Cross usually means that insurer's network). This is industry practice I did not check against a source.

---

## Final check of v3

Reviewer B, December 10, 2026. I re-read `Green Imaging sample/index.html` (v3) as the buyer, then checked `verify/gi_claims_v3.json`, `engine/make_gi_sample_v3.py` and the rebuilt `data/hist` against the raw DOL zips (F_5500, F_SCH_A, F_SCH_A_PART1, F_SCH_C_PART1_ITEM2) and the public record. I did not open any other reviewer's notes.

**Bottom line: send after the fixes below.** 8 KEEP, 1 FIX, 1 DROP.
- **v3 fixed everything I raised.** Every number on the ten cards matches the filings, the price table holds up, and no raw carrier names, individuals or dashes remain.
- **One new account fails the page's own rule.** Mustang Cat refiled under a new EIN, and its 2025 filing has no stop-loss.
- **That refiling also inflates the headline counts.** Plans that changed EIN are counted twice or on stale filings, so 117 should be 115.

### Verdicts

| # on page | Account | Verdict | One-line reason |
|---|---|---|---|
| 01 | Exeter Finance | FIX | Numbers check out. Aetna ran the plan from 2016, not 2017, "new stop-loss" is an inference, and the second firm is the stop-loss general agent. |
| 02 | Madix | KEEP | Every figure matches the raw filings, and the firm paid on the stop-loss is correct. |
| 03 | Targa Resources | KEEP | Now says only what the filings show. |
| 04 | MCR | KEEP | Corrected history checks out, and UMR is on the 2024 Schedule C as claims processor ($673,667). |
| 05 | CEC Facilities Group | KEEP | The Sterling deal, NASDAQ: STRL, the short year and "Alliant, also Sterling's broker" are all confirmed. |
| 06 | Rio Grande Pacific | KEEP | Numbers, bundled-contract wording and "USI (an Aon company since November 2026)" are all confirmed. |
| 07 | Mustang Cat | DROP | Its newest filing (2025, under new EIN 83-2688159) has no stop-loss contract, so it fails the page's self-funded rule. The 78% compares a bundled 2022 contract with stand-alone ones. |
| 08 | CyrusOne | KEEP | Stand-alone Blue Cross stop-loss all three years, and the numbers are exact. Adding Japan to the "where" line is optional. |
| 09 | Burnco Texas | KEEP | Unchanged facts still hold. |
| 10 | Baker Botts | KEEP | Trust-funded plan with UnitedHealthcare stop-loss and claims processing, and the numbers are exact. Rewording the firms line is optional. |

### New accounts: evidence

**Exeter Finance (11-3779713-501): FIX**
- **Public record:**
  - An Irving subprime auto lender, owned since 2021 by an investor group led by Warburg Pincus (https://dallasnews.com/business/2021/06/28/exeter-finance-to-be-acquired-by-private-equity-firm-warburg-pincus).
  - **Rep note, not for the page:** Bloomberg reported in March 2026 that Warburg Pincus was exploring a sale valued at $2.5 to $3 billion. I saw only secondary summaries (https://peinsights.substack.com/p/warburg-pincus-explores-3bn-deal) and found no outcome. A June 2026 data-incident notice was also filed in Massachusetts. Either may change the timing of a call.
- **2025 filing** (ACK 20260715145242NAL0003218961001):
  - Head count: 1,807 at start (correct), 1,942 at end. Funding includes general assets.
  - Stop-loss: Cigna, with the stop-loss and indemnity boxes, January 1 to December 31, 2025. Premium $1,917,194 in line 10a (correct); it covers 3,165 people, so family members are included.
  - Paid on the stop-loss: Alliant $122,667 in commission, and Benefit Advisors Services Group $87,623 labeled "SERVICE/GEN.AGENT FEES". BASG is the general agent, not Exeter's broker.
  - Schedule C: Cigna is paid $1,333,084 as contract administrator.
- **History:**
  - No stop-loss on any filing from 2012 to 2024 (correct).
  - Schedule C names Aetna Life Insurance Company as contract administrator from **2016** (filed as "AETA LIFE INSURANCE COMPANY", $463,480) through 2023 ($829,018). Cigna takes over in 2024 ($846,524).
  - Head count went from 1,603 (2023) to 1,807 (2025) (correct).
- **Saving:** $52,000 to $87,000 is correct for 1,807 people at Dallas-Fort Worth rates. With Cigna as administrator, Cigna's UT Southwestern rate ($2,096) would give about $75,000.
- **Replacement text:**
  - Firms: `Alliant; Benefit Advisors Services Group (general agent on the stop-loss)`
  - Why now 2: `Cigna replaced Aetna as the plan's contract administrator on the 2024 filing. Aetna held that role on every filing from 2016 to 2023.`
  - Angle: `A new administrator in 2024, and stop-loss reported on the plan for the first time in 2025.`

**Madix (75-1094810-501): KEEP**
- **Public record:** a store fixture maker headquartered at 500 Airport Road, Terrell; I found no 2025 or 2026 ownership change.
- **2025 filing** (ACK 20260615144550NAL0000118513001): 1,754 at start (correct). Blue Cross and Blue Shield of Texas stop-loss, stop-loss box only, $981,002 in line 10a (correct), covering 2,093 people. Fees on it go to Avant ($32,515) and Holmes Murphy ($8,298).
- **2024 filing** (ACK 20250804161511NAL0000818419001): 1,460 at start (correct); stop-loss premium $812,869 (correct).
- **Percentages:** a 20% rise in head count and a 21% rise in premium are both correct.
- **Carriers:** Unimerica (2017), HM Life (2018 to 2021), QBE (2022) and Blue Cross (2023 to 2025), so "four carriers" is correct.
- **Engine trap, not on the page:** the rebuilt extract's 2023 premium of $10,453,312 adds Blue Cross's whole-plan claims report ($9,759,625 received, $8,889,117 claims paid) to the real stop-loss premium in line 10a ($693,687). The like-for-like series is $693,687, then $812,869, then $981,002.

**Mustang Cat (20-0421611-505): DROP**
- **Public record:** a Caterpillar dealer, private since 1952, with its headquarters at 12800 Northwest Freeway, Houston, and about 17 branches in southeast Texas. No ownership change found.
- **The plan moved to a new EIN:**
  - It refiled under **EIN 83-2688159, PN 505**, same plan name and address.
  - Amended 2020, 2021, 2023 and 2024 returns were received between May and July 2025, each naming 20-0421611 as the last sponsor EIN.
  - The **2025 filing** (ACK 20260713145259NAL0000255779001, received July 13, 2026) shows 1,267 at start and 1,182 at end.
  - Its Schedule A holds only Cigna life and disability, Guardian dental, AIG AD&D and VSP vision: **no stop-loss and no medical contract.**
- **Why it fails:** under the page's own rule, stop-loss on the latest filing, Mustang does not qualify. The card's "2024 filing, 1,151 people" is stale.
- **The 78% compares unlike contracts:** the 2022 base ($1,639,782) is a Blue Cross contract with the **health and stop-loss boxes both ticked**, while 2023 and 2024 are stop-loss only. Like for like, the premium went from $2,257,498 to $2,916,135, up 29% in one year.
- **Firms:** PBIRx is a pharmacy-benefit consulting and auditing firm in Milford, CT; Centro Benefits is now paid "general agency fees". Both are moot after the drop.

**Baker Botts (74-1195457-501): KEEP**
- **Public record:** a Houston law firm with US and overseas offices and no firm-level merger (its 2026 news releases cover client deals and lateral hires only).
- **The health plan** is "Baker & Botts L.L.P. Employee Health Care Trust", funded by a trust.
- **2025 filing** (ACK 20261014170839NAL0003262595001):
  - Head count 1,105 at start (correct).
  - UnitedHealthcare stop-loss, stop-loss box only: $1,371,491 in line 10a, covering 843 people (correct).
  - Schedule C: UnitedHealthcare Services, claims processor, $590,893.
- **Earlier years:** 2024 premium $918,125 and 2023 premium $751,561 (correct). Up 49% (correct).
- **"Since 2017" and "since 2019":** UnitedHealthcare Services is on the plan's Schedule C in 2012 to 2015 and 2017 to 2025, but not 2016, so "every filing since 2017" is correct. Stop-loss appears from 2019 (correct).
- **Firms:** no Schedule A brokers (correct).
- **Saving:** $2,000 to $27,000 (correct).
- **Optional wording** for the firms line: `No broker paid through its insurance contracts`

**CyrusOne (27-4286158-501): KEEP**
- **Public record:** a Dallas data center operator, private since March 2022 (KKR and GIP). It also has a 50:50 joint venture in Japan, CyrusOne KEP, whose first Osaka site is being built (https://www.businesswire.com/news/home/20230522005135/en).
- **2025 filing** (ACK 20260622104707NAL0007896384001): 509 at start (correct), 579 at end. Stand-alone Blue Cross stop-loss of $1,578,543, covering 1,103 people. Holmes Murphy ($119,445) and Avant ($53,363) are paid on it (firms correct).
- **History:**
  - Stand-alone stop-loss in 2023 ($907,078) and 2024 ($1,334,074) as well, so the 74% rise is like for like (correct).
  - Head count went from 354 to 509, up 44% (correct).
  - From 2016 to 2022 the Blue Cross row also ticked health, so the stop-loss history before 2023 isn't comparable. The page doesn't use it.
- **Optional "where":** `Dallas · data centers in the US and Europe, with a joint venture in Japan`

### Kept accounts: recheck
- **MCR:** everything matches. The 2024 Schedule C (ACK 20260106114203NAL0002563523001) lists UMR, Inc. as claims processor ($673,667 direct), and Hays Companies, The Plexus Groupe and Brown & Brown as brokers.
- **CEC Facilities Group:**
  - Sterling Infrastructure trades on NASDAQ as STRL, with its headquarters in The Woodlands.
  - Sterling's own plan (25-1655321-501) pays Alliant as its main firm: about $529,000 on the 2024 filing and $468,000 on 2025. "Alliant, also Sterling's broker" holds.
  - The short year, stop-loss counts (563 and 587) and plan-year text are correct.
- **Rio Grande Pacific:** rgpc.com describes four wholly owned short lines over 700 route miles in six states. Aon completed its $17 billion purchase of USI on November 16, 2026 (https://www.businessinsurance.com/aon-completes-17-billion-usi-acquisition/). All figures are correct.
- **Burnco Texas and Targa Resources:** unchanged and correct.
- **Savings under Option A:** correct for all ten.

### Page-level fixes still needed

1. **Plans that changed EIN are double-counted or stale.**
   - 35 universe plans later filed under a new EIN, and 31 of them appear under both numbers.
   - Two are in the 117: Mustang (stale 2024 filing counted as self-funded) and Orion Group Holdings (counted under both 71-0945404-505 and 26-0097459-505).
   - **Fix (engine):** drop any plan whose newer filing names it in `LAST_RPT_SPONS_EIN` and `LAST_RPT_PLAN_NUM`, then use the newest filing.
   - **Corrected figures:** 2,357 employers, **115** self-funded (17 bundled), **902** with no medical contract.
   - Replace `117` with `115` in the stat tile, the call-to-action ("All 115 employers ...") and the footer ("For 17 of the 115"). Replace `916` with `902` in the stat tile and the call-to-action.
2. **Headline count:** with Mustang dropped, change it to `Nine self-funded Texas employers to call about imaging`, or add a tenth only after the same two-reviewer check.
3. **The network sentence contradicts the cards.** "A self-funded plan's network isn't on its filing" sits next to cards that name the administrator from Schedule C (MCR: UMR; Exeter: Cigna; Baker Botts: UnitedHealthcare).
   Replace with: `A plan's network is not always on its filing, so each account shows a range: from the lowest to the highest rate in this table for its metro. Where Schedule C names the plan's administrator, the card says so. Dallas-Fort Worth: $1,566 to $2,346. Houston: $520 to $1,692, where the low end is Aetna, so confirm the network on the first call.`
4. **"Accounts are in order of estimated saving" implies these are the largest.** By the page's own method, Vizient, Overhead Door, Lifespace, Sabre Industries and others rank above Exeter.
   Replace with: `We picked these nine because each has a dated reason to call, not because they are the largest. They are listed by the midpoint of their estimated saving.`
5. **The broker paragraph reads as if Lockton belonged to Aon.** Replace "Lockton and USI, now part of Aon, are paid on the most plans overall but few with stop-loss on file." with: `USI, now part of Aon, and Lockton are paid on the most plans overall but few with stop-loss on file.`
6. **The broker table under-counts Marsh McLennan Agency.** The v3 matcher requires the exact prefix "MARSH MCLENNAN AGENCY", so it misses "MARSH AND MCLENNAN AGENCY", "MARSH & MCLENNAN" and similar spellings. Corrected rows, also with fix 1 applied:

   | Firm | Plans with stop-loss on file | Plans where an insurer pays the firm | Share |
   |---|---|---|---|
   | Marsh McLennan Agency | 26 | 291 | 9% |
   | Holmes Murphy (including Avant Specialty Benefits) | 15 | 75 | 20% |
   | Lockton | 13 | 317 | 4% |
   | WTW | 10 | 66 | 15% |
   | HUB International | 7 | 101 | 7% |
   | USI (an Aon company) | 7 | 328 | 2% |

   The paragraph's claims still hold: MMA has the most stop-loss plans and Holmes Murphy the highest share.
7. **Engine (not on the page): don't add the experience-rated premium to line 10a on the same stop-loss row.** When a carrier reports a self-funded plan's claims on the stop-loss row, the sum is the whole plan's funding (Madix 2023 above; also Vizient's $63 million and Enbridge's $57 million rows). Use line 10a when both are present, or flag the row. The "bundled" flag only checks the health, PPO and HMO boxes, so it misses these rows.
8. **Optional:** link CEC's source to Sterling's own release instead of finviz. Apply the Exeter, Baker Botts and CyrusOne wording above.

**Rechecked and holding up:**
- The price table (Option A, with Methodist Dallas Aetna shown as a per diem rate).
- The method note and its high-case wording.
- The "$425, the lowest MRI price on Green Imaging's website" basis.
- The two price stat tiles and the footer.
- Tone: no machine-style legal names, no unsupported "first self-funded" claims, no individuals named, US dates and no em or en dashes.
- Accepted known limits, all disclosed on the page: one Houston hospital, the $425 best-case price, and the hospital outpatient baseline.

### Still unverified
- **Exeter:** the outcome of the reported sale process.
- **CyrusOne:** whether its Japan site is operating yet.
- **Mustang:** whether its stop-loss moved outside the plan or was dropped.
- **The live hospital files,** which I did not re-download (I checked the saved extracts only).
