# Review A: When sample fact-check (8 Dec 2026)

Reviewer A, working independently. I did not open review_B.md.
Inputs: verify/when_candidates.json (38 candidates); the raw EDD file warn/raw/warn_report1.xlsx, re-read row by row (639 rows, 34,445 workers, processed 1 Jul to 2 Dec 2026); warn/ca_matched.json; engine/match_warn.py; engine/make_when_sample.py; When sample/index.html.
"Ahead" means an effective date after 8 Dec 2026.

## 0. Bottom line

| Verdict | Count | Candidates |
|---|---|---|
| KEEP | 15 | Cisco, TJX, Synopsys, Weil, JVS SoCal, ServiceNow, Comcast, Worldwide Flight Services, Menzies, AES, HD Supply, RTX, Econolite, Blue Diamond, Corteva |
| FIX | 18 | Qualcomm, Dole, FedEx, Airtable/Formagrid, Eclipse Advantage, Gate Gourmet, Everidge, Ellison, ZOLL, Crinetics, Wedgewood, LinkedIn, Crunchbase, Step Up, Raley's, Avidity, Endeavors, Cayuga |
| DROP | 5 | Dreyer's, 24 HR Homecare, Fender, Levy, Neil Jones |

KEEP means the entity match and the WARN facts check out. It does not mean the plan is self-funded. Only 5 of the 38 are SF-confirmed: Dole, Gate Gourmet, Weil, LinkedIn and AES.

### Most serious errors

1. **The sample calls 8 of its 10 accounts "Self-funded" without proof.** Only Dole and Weil have a stop-loss contract on Schedule A. Qualcomm, Airtable, Crinetics, ZOLL, Wedgewood, Crunchbase and Step Up all have insured medical contracts on Schedule A, so they are not provably self-funded. Everidge is only SF-likely: it has no Schedule A contracts at all, 0 active participants recorded and no broker.
2. **Header claim "80 of those employers run a self-funded health plan" is false.** The matcher's `sf` flag is set for nearly every plan. Of the 86 name-matched plans, only 12 show a stop-loss contract. The 80 also includes a wrong match (Levy) and a dental-only plan (24 HR Homecare).
3. **Header claim "38 of the 80 ... 6,737 people" is wrong.**
   - The figure was computed on 6 Dec. Two of those employers (Caribou, Beachbody) reached their effective date on 7 Dec.
   - The 38 in the candidate file include Ellison and Endeavors, which are not in the 80.
   - The 6,737 includes 2,192 people in temporary shutdowns (Dreyer's, Fender, Neil Jones) and 1,070 from a wrong match or a dental-only plan (Levy, 24 HR).
   - It misses 406 Qualcomm and FedEx workers whose WARN rows carry a site suffix in the company name.
   - Corrected: **33 employers, about 3,833 people ahead. Only 5 employers (736 people) are SF-confirmed.**
4. **Crinetics is presented as an independent "fast hiring wave followed by a trim".** In fact Vertex bought Crinetics for about $10B (closed 1 Sep 2026). These are integration layoffs, and Vertex is already offering severance. The 2025 Crinetics plan, broker and renewal data are likely stale.
5. **The Qualcomm card counts 442 people.** The same 13 Nov filing also covers 75 Santa Clara and San Jose workers, so the California total is 517.
6. **The Dole card says closure "from 20 January 2027".** That is the WARN effective date. Food Dive and Supply Chain Dive both report the closures for March 2027.
7. **The Airtable card's premise that severance is still open is contradicted by reporting.** Coverage says staff were told they would leave "by the end of the week with substantial separation packages".
8. **The "How we find them" section says "We drop the matches that don't hold up, such as two different companies with the same name".** The 80/38 list still contains exactly that case: Levy Restaurants (Oakland Coliseum) matched to The Levy Company, a highway contractor in Selma, TX.

## 1. Pipeline faults found (they cause several of the errors above)

- **Name-only matching** (`match_warn.py`, `norm()`, exact normalized name). There is no address, state or industry check. This produced Levy (food service at the Oakland Coliseum) matched to THE LEVY COMPANY, Selma TX, NAICS 237310 (highway construction).
- **Site suffixes block a match.** WARN names such as "Qualcomm Incorporated (3165 Kifer Road)" and "Federal Express Corporation - Gardena" don't normalize to the sponsor name, so those rows were silently dropped:
  - Qualcomm: 9 rows, 75 workers.
  - FedEx: Ridgecrest 5, Rowland Heights 142, Santa Fe Springs 106 and Gardena 78, so 331 workers.
- **The `sf` flag is not a funding test.** 80 of 86 plans carry sf=1, including plans whose only Schedule A medical contracts are insured (for example Qualcomm/UHC, Crunchbase/Kaiser) and a dental-only plan (24 HR / Delta Dental). Only `sl` (stop-loss) supports "self-funded".
- **"Raw rows with same first word" is useless when the first word is "The".** For TJX, Neil Jones, AES and Levy it returns USC, Vons and Constellis rows. The first word "Cisco" also matched "San Francisco" in my own regex check. This doesn't affect the facts, but the JSON's raw rows were not usable as a check; I re-read the xlsx directly.
- **The temporary/permanent field is never used.** Closure Temporary and Layoff Temporary rows (5,738 workers in the file) are counted as severance events.
- **Duplicates in the raw file:**
  - RTX 14 and Collins Aerospace 14 at 2000 E El Segundo Blvd: same notice date (29 Oct), same effective date (31 Dec), processed 30 Oct and 10 Nov. Almost certainly the same notice.
  - 99 Ranch Pleasanton, 54 workers, filed twice (Tawa Inc. and Welcome Market Inc.).
  - Dreyer's Bakersfield, 715 (19 Oct) and 380 (20 Oct): same site, same effective date. It may be an amendment and cannot be confirmed as additive. WARNTracker sums them to 1,095.
- **WARN data typo.** One Qualcomm row (3000 Oakmead Village Court, 2 people) has effective 2026-01-12, which is before its own notice date. It is almost certainly 2027-01-12.

## 2. Per-candidate verdicts

Format: WARN facts as re-read from the xlsx; then the 5500 plan; then entity match, plausibility, external source and verdict.

### 1. Dreyer's Grand Ice Cream: DROP
- **WARN rows ahead:** All "Closure Temporary", effective 19 Dec 2026.
  - Bakersfield, 7301 District Blvd: 715 (notice 19 Oct) and 380 (notice 20 Oct).
  - Tulare, 970 E Continental: 448 (notice 19 Oct).
  - Plus Randstad (Dreyer's) Tulare: 91 (notice 20 Oct).
  - Earlier in the file: September temporary closures (221 + 221, effective 19 Nov) and Randstad rows (426 + 90).
- **Entity:** Same company (Dreyer's Grand Ice Cream Inc., Walnut Creek; Froneri's US business).
- **Why drop:** These are temporary plant shutdowns that recur every year. WARNTracker shows Dreyer's temporary notices in Nov 2023, Nov 2024 and Nov 2025, and a local news story describes an earlier temporary shutdown "for upgrades". Workers return to work, so this is not a severance or COBRA event.
  - Randstad rows are agency temps, not on the Dreyer's plan.
  - The 715 and 380 Bakersfield rows may double count.
  - The 1,543 people ahead are 54% of the 2,841-person plan.
- **Sources:** https://www.warntracker.com/layoff/dreyers-grand-ice-cream-2026-12-19 ; https://www.turnto23.com/news/in-your-neighborhood/bakersfield/dreyers-grand-ice-cream-plant-in-bakersfield-to-shut-down-twice-for-upgrades-affecting-726-workers (older shutdown, year not confirmed).

### 2. 24 HR Homecare LLC: DROP
- **WARN rows ahead:** 875 (notice 1 Oct, effective 17 Dec) and 14 (notice 28 Oct, effective 1 Jan 2027), both Layoff Permanent at 200 N. PCH, El Segundo. An earlier row covers 738 (notice 31 Aug, effective 15 Sep).
- **Entity:** Same company (El Segundo HQ).
- **Why drop:** The matched plan 263224545-501 lists only Delta Dental on Schedule A. It is a dental plan, not a medical plan, and has 292 participants against 889 people ahead (1,627 in the file). Most of those laid off are hourly caregivers who are almost certainly not on any company medical plan.
  - Cause: Health Net is ending Personal Care and Homemaker Services on 1 Jan 2027.
  - Sources: https://homehealthcarenews.com/2026/09/24-hour-home-care-to-lay-off-over-700-employees/ ; https://labusinessjournal.com/healthcare/home-care-firm-lays-off-738/
- Do not present this plan as a self-funded medical plan.

### 3. Fender Musical Instruments: DROP
- **WARN:** 533, Closure Temporary, Corona (311 Cessna Circle); notice 15 Oct, effective 14 Dec.
- **Entity:** Same company (Scottsdale AZ HQ, Corona factory).
- **Why drop:** Fender says this is its usual holiday inventory shutdown, 14 to 31 Dec, and the plant reopens after 31 Dec. No one is losing a job.
- **Sources:** https://guitar.com/news/industry-news/fender-says-warn-notice-ahead-of-corona-factory-closure-is-part-of-normal-operating-procedure/ ; https://www.guitarworld.com/gear/electric-guitars/fender-warn-notice-response

### 4. Qualcomm: FIX (sample card 02)
- **WARN, all notice 13 Nov, Layoff Permanent, effective 12 Jan 2027:**
  - 442 at 5775 Morehouse Dr, San Diego.
  - 9 Santa Clara / San Jose site rows: 13 + 15 + 6 + 12 + 7 + 2 + 2 + 3 + 15 = 75. One row is typed as effective 2026-01-12.
  - California total: 517.
- **Entity:** Same company (EIN 95-3685934, San Diego).
- **Plan:** 14,212 participants. Schedule A shows UnitedHealthcare and no stop-loss, so it is **not provably self-funded**.
- **External:** Newsweek ("more than 500 ... including 442" in San Diego) and SD Union-Tribune via The Star (520 California). https://newsweek.com/qualcomm-layoffs-california-12731574 ; https://www.thestar.com.my/business/business-news/2026/11/18/qualcomm-is-laying-off-hundreds-of-workers-in-san-diego ; https://www.warntracker.com/layoff/qualcomm-2027-01-12
- **Fix:**
  - Remove "Self-funded".
  - Count 517, or keep 442 and say "plus 75 in Santa Clara and San Jose".
  - Remove the angle line "On a self-funded plan, the claims ... are paid from Qualcomm's own plan".
  - Add the external source.

### 5. Dole Packaged Foods: FIX (sample card 01)
- **WARN:** 404, Closure Permanent, 7916 Bellevue Rd, Atwater; notice 17 Nov, effective 20 Jan 2027. The Livingston lab is not a separate WARN row; news says the 404 covers both.
- **Entity:** Same company. Dole Packaged Foods LLC, Westlake Village, owned by Itochu and separate from fresh-produce Dole plc.
- **Plan:** SF-confirmed (Anthem stop-loss 2025). 881 participants. The plan's NAICS is coded 611000 (education), which is a filing error.
- **External:**
  - Food Dive, 25 Nov 2026: Atwater plant and Livingston Laboratory close, 404 jobs, "closures are planned for next March". https://www.fooddive.com/news/Dole-closing-plants-california-fruit-layoffs/875787/
  - Supply Chain Dive, 1 Dec 2026: frozen fruit processing and packing. https://www.supplychaindive.com/news/dole-packaged-foods-to-close-plants-to-streamline-supply-chain/875932/
- **Fix:** Say "layoffs begin 20 January 2027; both sites close by March 2027".
- **Plausibility caveat:** 404 is 46% of the plan. Hourly plant staff may be covered by a union plan instead; this is unverified, so soften "close to half of everyone on the plan" to "equal to close to half the plan's size".

### 6. FedEx (Federal Express Corporation): FIX
- **WARN, all Closure Permanent, notice 30 Nov:**
  - The JSON lists 362: Signal Hill 89, Los Angeles 126, SLO 37, Santa Maria 36, Oxnard 74.
  - It misses Rowland Heights 142, Santa Fe Springs 106, Gardena 78 and Ridgecrest 5.
  - True total ahead: **693**.
- **Entity:** Correct company.
- **Plan:** 526 (47,435 participants, active 47,845). This looks small for FedEx's main US medical plan. It may be a sub-plan; unverified. Funding is SF-likely only.
- **External:** LA Times via BizToc, 4 Dec 2026 ("closing several shipping facilities in LA County and along the Central Coast"). Exact sites not confirmed by press. https://biztoc.com/x/09aecf79fe56beb7
- **Fix:** Count 693, flag the plan number as needing confirmation, and do not say self-funded.

### 7. Airtable (Formagrid, Inc.): FIX (sample card 03)
- **WARN:** 190, Layoff Permanent, One Front St, San Francisco; notice 15 Oct, effective 15 Jan 2027.
- **Entity:** Same company. Formagrid Inc. dba Airtable.
- **Plan:** 611 participants. Aetna and Kaiser insured on Schedule A, **not provably self-funded**.
- **External:**
  - Bending Spoons completed the acquisition on 4 Sep 2026 ($1.285B). https://www.financialcontent.com/article/bizwire-2026-9-4-bending-spoons-completes-the-acquisition-of-airtable
  - Layoffs reported the week of 12 Oct; InformationWeek's "Monday" before 15 Oct is 12 Oct, so that date is OK. https://www.informationweek.com/it-strategy/airtable-s-post-acquisition-layoffs-put-vendor-risk-in-focus
  - Reports say staff leave "by the end of the week with substantial separation packages". https://runtimewire.com/article/bending-spoons-airtable-layoffs-product-reset
- **Fix:**
  - Remove "Self-funded".
  - Change "bought Airtable in 2026" to "completed its purchase of Airtable on 4 September 2026".
  - Severance packages are already set and staff left in October, likely paid through 15 Jan. Reframe the angle around the COBRA election and helping leavers find individual cover, not severance design.
  - The 2025 plan data predates the new owner, so the plan and broker may change.

### 8. Cisco Systems: KEEP
- **WARN:** 121 (170 W Tasman, San Jose) + 61 (560 McCarthy, Milpitas) = 182. Layoff Permanent; notice 17 Nov, effective 19 Jan 2027.
- **Entity:** Same company.
- **Plan:** Insured on Schedule A (Cigna, Kaiser, UHC). Do not call it self-funded.
- **External:** The 121 / 61 split is reported by KRON4 and MSSP Alert. https://www.kron4.com/news/technology-ai/linkedin-cisco-cut-jobs-in-latest-bay-area-tech-layoffs/amp/ ; https://www.msspalert.com/news/cisco-announces-third-round-of-job-cuts-in-2026

### 9. Levy: DROP (wrong match)
- **WARN:** "Levy", 181, Closure Permanent, 7000 S Coliseum Way, Oakland; notice 26 Oct, effective 31 Dec. Industry 72 (food service).
- **Who it is:** Levy Restaurants (a Compass Group unit), the Oakland Arena/Coliseum concessionaire. Its contract was extended only to 31 Dec 2026.
- **Why drop:** The 5500 sponsor is THE LEVY COMPANY, Selma TX, NAICS 237310 (highway and street construction), 196 participants, 0 active. That is a different company.
- **Sources:** https://www.warntracker.com/layoff/levy-2026-12-31 ; https://www.kqed.org/news/12108692/oakland-coliseum-and-arena-to-lay-off-entire-staff-more-than-1600-workers

### 10. Eclipse Advantage: FIX
- **WARN:** Perris 35 (Closure Permanent; notice 4 Nov, effective 4 Jan 2027) and Torrance 110 (Layoff Permanent; notice 30 Nov, effective 29 Jan 2027). Earlier row: Ontario 18.
- **Entity:** Same company. Eclipse Advantage LLC is a Melbourne FL warehouse-labor firm.
- **Funding label is wrong.** Schedule A lists only Reliance Standard (life/disability) and Teladoc, with no medical insurer, so "insured medical contract" is not supported. Whether plan 506 is a full medical plan is unverified.
- **External:** https://whatnow.com/news/layoff/california-company-to-lay-off-110-employees-at-torrance-facility/ ; https://www.warntracker.com/layoff/eclipse-advantage-2027-01-04
- **Fix:** Confirm what plan 506 is before using it.

### 11. TJX Companies (T.J. Maxx): KEEP
- **WARN:** Tarzana 77 and San Mateo 62, Closure Permanent; notice 10 Nov, effective 9 Jan 2027.
- **Entity:** Same company. The WARN filer is "TJX Companies, Inc. dba T.J. Maxx".
- **Plan:** Insured on Schedule A.
- No press found. Store staff may be offered transfers.

### 12. Synopsys: KEEP
- **WARN:** 128, Layoff Permanent, 675 Almanor Ave, Sunnyvale; notice 31 Aug, effective 16 Dec.
- **Entity:** Same company.
- **Plan:** Insured on Schedule A.
- **External:** Restructuring after the Ansys deal. https://www.warntracker.com/layoff/synopsys-2026-12-16 ; https://business-news-today.com/synopsys-just-lifted-its-outlook-so-why-are-128-engineers-and-researchers-losing-jobs/
- **Note:** Notice was 31 Aug, so severance terms are almost certainly already set.

### 13. The Neil Jones Food Company (Tomatek): DROP
- **WARN:** 116, **Layoff Temporary**, Firebaugh; notice 14 Oct, effective 14 Dec.
- **Entity:** Same company (Vancouver WA HQ).
- **Why drop:** A seasonal tomato-packing layoff, so not a severance event. https://www.warntracker.com/layoff/the-neil-jones-food-company-dba-tomatek-2026-12-14

### 14. Gate Gourmet: FIX (caveat)
- **WARN:** 114, Layoff Permanent, 6701 W Imperial Hwy (LAX kitchen; same address as its 2021 notice); notice 19 Nov, effective 20 Jan 2027.
- **Entity:** Same company.
- **Plan:** SF-confirmed (Cigna stop-loss).
- **Plausibility:** Gate Gourmet LAX hourly staff are commonly union members and may be covered by a union trust plan rather than this plan. Unverified, so confirm before claiming they are on this plan.
- No press found.

### 15. Weil, Gotshal & Manges: KEEP (sample card 04)
- **WARN:** Closure Permanent; notice 10 Nov, effective 4 Feb 2027.
  - LA (1999 Avenue of the Stars): 22.
  - SF (600 Montgomery): 7.
  - Redwood Shores: 78.
  - Total: 107. Sample correct.
- **Entity:** Same firm.
- **Plan:** SF-confirmed (UHC of NY stop-loss).
- **Dissolution is confirmed.**
  - Bloomberg Law, 28 Oct 2026: management committee recommended an orderly wind-down; partners later voted to dissolve.
  - Firm statement: https://www.weil.com/articles/an-open-letter-from-weil
  - ABA Journal, 2 Dec 2026: NY WARN filed 6 Nov, about 900 (888 per Bloomberg Law), effective 4 Feb 2027; 107 in CA. https://www.abajournal.com/news/article/weil-gotshal-manges-gives-notice-of-intent-to-lay-off-nearly-1000-employees-in-ny-and-ca
  - Bloomberg Law: https://news.bgov.com/us-law-week/weil-gotshal-to-wind-down-in-stunning-fall-for-heavyweight-firm
- **Legal point is right:** if the employer stops maintaining any group health plan, COBRA ends (absent a successor). The sample's line is defensible.
- **Wording:**
  - "The firm announced in late October that it will dissolve" is OK; "leadership recommended in late October that the firm wind down, and partners voted to dissolve" is more precise.
  - "lists 888 jobs" comes from Bloomberg Law. ABA itself says "about 900", so cite Bloomberg Law for 888.

### 16. JVS SoCal: KEEP
- **WARN:** Palmdale 63, Chatsworth 33, Canyon Country 5, Glendale 5, total 106. Layoff Permanent; notice 27 Oct, effective 31 Dec. These are GAIN program offices.
- **Entity:** Same organization.
- **Plan:** 186 participants (287 active). The layoff is 57% of the plan. Insured.
- **Source:** https://whatnow.com/?p=453463

### 17. Everidge: FIX (sample card 05)
- **WARN:** 90, Closure Permanent, 8886 White Oak Ave, Rancho Cucamonga; notice 25 Oct, effective 26 Feb 2027.
- **Entity:** Same company. Everidge HQ is 15600 37th Ave N, Plymouth MN; Rancho Cucamonga is its listed plant. https://www.everidge.com/about/
- **Plan:** 502 has 374 participants and **0 active**, no Schedule A contracts and no broker. That is only "SF-likely". It is not even confirmed to be a medical plan.
- No press found on the closure.
- **Fix:**
  - Remove "Self-funded".
  - Say "Funding not shown on the filing".
  - "About a quarter of the plan" is arithmetic on an unconfirmed plan, so hedge it.
  - "HR sits in Minnesota" is an inference; say "Headquarters is in Minnesota".

### 18. Ellison Institute (Ellison Medical Institute): FIX
- **WARN:** 88, Layoff Permanent, 12414 Exposition Blvd, LA; notice 4 Nov, effective 3 Jan 2027.
- **Entity:** Same organization.
- **Plan:** 134 participants (144 active). The layoff is 66% of the plan. Insured, and `sf`=0 in ca_matched.
- **Fix:** It is in the 38 but not in the "80 self-funded", so the header's "38 of the 80" is internally wrong.
- **External:** https://www.billionaires.africa/2026/11/12/american-billionaire-larry-ellisons-cancer-institute-to-cut-88-jobs-in-los-angeles/ (one report says 70 of the 88 are at the LA HQ).

### 19. ServiceNow: KEEP
- **WARN:** Two separate notices, not duplicates:
  - 13 Oct, effective 14 Dec: Santa Clara 2 + San Diego 18.
  - 4 Nov, effective 4 Jan 2027: Santa Clara 37 + San Diego 25.
  - Total 82. An earlier July notice (287) has passed.
- **Entity:** Same company.
- **Plan:** Insured on Schedule A. No press found for these rounds.

### 20. Comcast: KEEP
- **WARN:** 82, Layoff Permanent, 3011 Triad Dr, Livermore; notice 29 Oct, effective 31 Dec.
- **Entity:** Comcast Corporation plan. Fine.
- **Plan:** Insured on Schedule A.
- **External:** Light Reading, citing the Philadelphia Inquirer: 82 California jobs in the 29 Oct wave. https://lightreading.com/cable-technology/comcast-state-level-layoff-warnings-start-to-roll-in

### 21. ZOLL Medical: FIX (sample card 07)
- **WARN:** 78, Closure Permanent, 1100 Bird Center Dr, Palm Springs; notice 11 Aug, effective 1 Feb 2027.
- **Entity:** Same company.
- **Plan:** The only Schedule A medical contract is HMSA (Hawaii), insured. **Not provably self-funded.**
- **Vyaire claim is correct:** ZOLL closed its purchase of select Vyaire ventilator product lines in October 2024. https://www.zoll.com/en-en/about/news-and-events/press-releases/press-release/2024/10/14/zoll-announces-closing-of-acquisition-of-select-vyaire-ventilator-product-lines
- **"Phases" is supported** by MassDevice (layoffs from summer 2026 to Feb 2027). MassDevice returned 403 to me, so I confirmed it only via a search summary. That article reportedly misdates the notice as Nov 2024. https://www.massdevice.com/zoll-medical-closing-california-facility/
- **Fix:**
  - Remove "Self-funded".
  - Reword "the Palm Springs plant, bought from Vyaire in 2024" to "the Palm Springs ventilator plant that came with the Vyaire product lines ZOLL bought in 2024".

### 22. Crinetics Pharmaceuticals: FIX (sample card 06)
- **WARN:** 78, Layoff Permanent, 6055 Lusk Blvd, San Diego; notice 3 Nov, effective 4 Jan 2027.
- **Entity:** Same company.
- **Plan:** 415 participants (574 active), up from 124 three filings earlier (l3 = 124 in ca_matched). Cigna insured, **not provably self-funded**.
- **The sample misses the main fact.** Vertex closed its roughly $10.0B acquisition of Crinetics on 1 Sep 2026. Fierce Pharma frames the 78 cuts as Vertex integration, with severance, outplacement and career counselling already offered.
  - https://investors.vrtx.com/news-releases/news-release-details/vertex-completes-acquisition-crinetics-pharmaceuticals-and
  - https://www.fiercepharma.com/pharma/vertex-lays-78-crinetics-staffers-amid-10b-integration (403 to me; confirmed via search summary)
- **Fix:**
  - Remove "Self-funded".
  - Rewrite the "Why now" and angle around the Vertex integration.
  - Note that the decision-maker is now Vertex (Boston) and the 2025 Crinetics plan and broker may be merged.
  - Change "where" to "San Diego · biotech, owned by Vertex since September 2026".

### 23. Wedgewood Village Pharmacy: FIX (sample card 08)
- **WARN:** 71, Layoff Permanent, 17 Great Oaks Blvd, San Jose; notice 2 Nov, effective 4 Jan 2027.
- **Entity:** Same company (Swedesboro NJ; it advertises San Jose animal-pharmacy jobs).
- **Plan:** 989 participants, up from 742. Plan year starts 1 April (correct). Kaiser insured, **not provably self-funded**.
- No press found.
- **Fix:**
  - Remove "Self-funded".
  - "Leavers who stay on COBRA can affect the claims the renewal is priced on" only holds for experience-rated or self-funded plans, so soften it.

### 24. LinkedIn: FIX (unverified date)
- **WARN:** 10 (222 Second St, SF), 19 (1000 W Maude, Sunnyvale), 41 (700 E Middlefield, Mountain View), total 70. Layoff Permanent; notice 19 Nov, **effective 12 Jul 2027**.
- **Entity:** Same company.
- **Plan:** SF-confirmed (Anthem stop-loss).
- **Date problem:** An effective date almost 8 months after notice is unusual. LinkedIn's previous notice was effective 13 Jul 2026, so the year may be a typo in the EDD entry. I found no press for a November 2026 LinkedIn notice; the only coverage is of the May 2026 round. https://www.warntracker.com/company/linkedin
- **Fix:** Verify the date before use.

### 25. Crunchbase: FIX (sample card 09)
- **WARN:** 67, Layoff Permanent, 564 Market St, SF; notice 18 Nov, effective 17 Jan 2027.
- **Entity:** Same company.
- **Plan:** 176 participants. Kaiser insured, **not provably self-funded**.
- **External:** Only aggregators; no company statement.
- **Fix:**
  - Remove "Self-funded".
  - The angle says "On a small self-funded plan ... next year's stop-loss price". No stop-loss is on file, so remove it.
  - "More than a third of the plan" (38%) is OK as arithmetic.

### 26. Worldwide Flight Services: KEEP
- **WARN:** 59, Layoff Permanent, 3225 N Harbor Dr (San Diego airport); notice 29 Oct, effective 4 Jan 2027.
- **Entity:** Same company (Irving TX).
- **Plan:** Insured. No press found.

### 27. Step Up on Second Street: FIX (sample card 10)
- **WARN:** 58, Layoff Permanent, 290 North D St, San Bernardino; notice 30 Nov, effective 31 Jan 2027.
- **Entity:** Same organization (Santa Monica).
- **Plan:** 419 participants. The data is the 2024 filing (plan year from 1 Jul 2024). Kaiser and UHC insured, **not provably self-funded**.
- **Source:** https://whatnow.com/?p=462073 (one report).
- **Fix:** Remove "Self-funded". "Mental health nonprofit" is acceptable; the same report calls it a supportive-housing nonprofit.

### 28. Menzies Aviation: KEEP
- **WARN:** LAX (1 World Way), Layoff Permanent:
  - 12 (notice 13 Nov, effective 1 Jan 2027).
  - 40 (notice 2 Dec, effective 31 Jan 2027).
  - An earlier row of 137 has passed.
- **Entity:** Same company.
- **Plan:** Insured.

### 29. Raley's: FIX
- **WARN:** Petaluma 40 (effective 10 Dec) and Rohnert Park 3 (effective 13 Dec), Closure Permanent; notice 28 Oct.
- **Entity:** Same company.
- **External:** The company says Petaluma closes **26 Jan 2027** (about 48 jobs) and it will offer transfers. https://theshelbyreport.com/2026/08/24/raleys-confirms-store-closures-in-brentwood-elko-petaluma/ ; https://www.supermarketnews.com/store-closings/raley-s-plans-to-close-more-stores
- **Plausibility:** Store staff are largely union members, likely on a union trust plan rather than this 4,004-person plan. The effective date is 2 days away. Low value.

### 30. AES Corporation: KEEP
- **WARN:** "AES Corporation", Layoff Permanent; notice 3 Nov, effective 6 Jan 2027.
  - 28 at 690 N Studebaker Rd, Long Beach (Alamitos station).
  - 13 at 21730 Newland St, Huntington Beach (HB station).
- **Entity:** The WARN filer is AES Corporation itself, so it matches the sponsor.
- **Plan:** SF-confirmed (Sun Life stop-loss).
- No press found (unverified externally).

### 31. Avidity Biosciences: FIX
- **WARN:** 40, Layoff Permanent, 3020 Callan Rd, San Diego; notice 29 Oct, effective 31 Dec.
- **Entity:** Same company.
- **Plan:** SF-likely only (no Schedule A contracts).
- **Context:** Avidity was acquired by Novartis (reported closed early 2026; exact date unverified). https://www.cbinsights.com/company/avidity-nanomedicines ; https://www.guidechem.com/guideview/chempolicy/biopharma-layoffs-nov-2026.html
- **Fix:** Don't call it self-funded. The 2025 plan data may be pre-integration.

### 32. Endeavors: FIX
- **WARN:** 31, Layoff Permanent, 2300 Boswell Rd, Chula Vista; notice 29 Oct, effective 31 Dec.
- **Entity:** Same organization. Endeavors (Family Endeavors), San Antonio, filed multi-state WARNs on 29 Oct after an HHS unaccompanied-minors contract ended. https://sanantonioreport.org/240-workers-laid-off-san-antonio-surveillance-company-nonprofit/
- **Not confirmed:** I did not find the Chula Vista site in press.
- **Plan:** Insured, and `sf`=0. Like Ellison, it is in the 38 but not the "80".

### 33. HD Supply: KEEP
- **WARN:** 25, Closure Permanent, 1110 E Mill St, San Bernardino; notice 13 Nov, effective 15 Jan 2027.
- **Entity:** HD Supply, Inc. (a Home Depot subsidiary).
- **Plan:** Insured. No press found.

### 34. RTX: KEEP (note duplicate)
- **WARN:** 14 at "2000 E", El Segundo; notice 29 Oct, effective 31 Dec.
- **Duplicate:** A "Collins Aerospace" row of 14 at 2000 E El Segundo Blvd has the same notice and effective dates and was processed 10 Nov. Treat it as the same notice and never sum 28.
- **Entity:** RTX Corporation (plan administered from Farmington CT). Fine.
- **Plan:** Insured.

### 35. Econolite Control Products: KEEP
- **WARN:** 13, Layoff Permanent, Anaheim; notice 30 Oct, effective 31 Dec.
- **Entity:** Same company.
- **Plan:** 292 participants. Insured.

### 36. Cayuga Home for Children: FIX (unverified site)
- **WARN:** 12, Closure Permanent, 8616 La Tijera Blvd, LA; notice 5 Oct, effective 4 Jan 2027.
- **Entity:** The name exactly matches the EIN 15-0532087 sponsor (Cayuga Centers, Auburn NY), which runs federal unaccompanied-children programs. I could not confirm the LA site.
- **Plan:** SF-likely only.
- **Use:** Low value; use only with "site unconfirmed".

### 37. Blue Diamond Growers: KEEP
- **WARN:** 10, Closure Permanent, 1802 C St, Sacramento; notice 20 Nov, effective 29 Jan 2027.
- This is the last phase of the Sacramento plant closure announced June 2025, with work moving to Turlock and Salida. Earlier rows: 31, 53 and 3. https://www.capradio.org/articles/2025/06/06/sacramento-almond-giant-to-close-midtown-plant-move-jobs-south/
- **Plan:** Insured. Low value.

### 38. Corteva Agriscience: KEEP
- **WARN:** 4, Closure Permanent, Pittsburg; notice 12 Nov, effective 8 Jan 2027. Earlier rows: 2 and 2.
- **Entity:** Same company.
- **Plan:** Insured. Trivial size.

## 3. Errors in the current When sample page (index.html / make_when_sample.py)

### Header

1. **"639 layoff and closure notices filed with California between 1 July and 2 December 2026, covering 34,445 workers"**
   - The totals match the file, but the 639 are site rows in a report filtered by **processed** date, not separate notices.
   - Only about 310 distinct employer-and-date filings are behind them.
   - 8 rows have notice dates before 1 July (earliest 2023-11-03).
   - The rows include 2 relocations, 31 "not known" rows and 30 temporary rows (5,738 workers), plus at least two duplicate entries (99 Ranch 54; RTX/Collins 14).
   - **Correction:** "639 entries in California's WARN report processed between 1 July and 2 December 2026, covering 34,445 workers (5,738 of them in temporary shutdowns)."
2. **"80 of those employers run a self-funded health plan with 100+ people, where COBRA claims are paid from the employer's own plan"**: false.
   - The 80 is the matcher's loose `sf` flag.
   - Only 12 of 86 matched plans show stop-loss on Schedule A.
   - The 80 includes Levy (wrong company) and 24 HR (dental plan).
   - **Correction:** "86 of those employers matched to a federal health-plan filing; 12 of them show a stop-loss contract, the sign of a self-funded plan."
3. **"38 of the 80 still have layoff dates ahead of them, covering 6,737 people. Severance terms for many of these are still open."**: wrong set and wrong number.
   - The number was computed for 6 Dec.
   - Ellison and Endeavors aren't in the 80.
   - It includes the 5 drops (3,262 people) and misses 406 Qualcomm/FedEx workers.
   - "Severance terms ... still open" is unsupported. Airtable and Crinetics have announced packages, and most notices are 60+ days old.
   - **Correction (as of 8 Dec):** "33 still have layoff dates ahead, covering about 3,800 people; 5 of those plans are confirmed self-funded (736 people)." Drop the severance sentence.
4. **"$2,378 ... at the average 2025 employer premium plus the 2% COBRA fee"**
   - The math is right: 3 × 9,325 × 1.02 / 12 = 2,377.88.
   - KFF 2025 single premium $9,325 and family $26,993 are confirmed (https://www.kff.org/health-costs/2025-employer-health-benefits-survey/).
   - "Employer premium" reads as the employer's share, but $9,325 is the total premium (worker pays about $1,440 of it).
   - **Correction:** "the average 2025 premium for employer-sponsored single cover ($9,325, KFF), plus the 2% COBRA fee."
   - "Family cover is almost three times as much" is OK (2.9x).

### Intro and section titles

5. **H1 "Who is deciding severance health cover this month"** and the lede "whether the plan is self-funded": overstated for the reasons above. Notices filed in Aug to Oct (Synopsys, ZOLL, Airtable) mostly have terms set already.
6. **"How we find them": "We drop the matches that don't hold up, such as two different companies with the same name."** Not true of the current list (Levy). Keep the sentence only after the matcher checks address and industry.
7. **"The full list": "All 80 California employers are ranked the same way"**. The 80 contains wrong matches and is not "self-funded". Change it to the corrected count.

### Account cards

"Self-funded" without stop-loss appears on 8 cards. Change each to "Insured contracts on file (funding not confirmed)" or similar:

| Card | Current text |
|---|---|
| 02 Qualcomm | "Self-funded; UnitedHealthcare" |
| 03 Airtable | "Self-funded; Aetna, Kaiser HMO also offered" |
| 05 Everidge | "Self-funded" |
| 06 Crinetics | "Self-funded; Cigna" |
| 07 ZOLL | "Self-funded" |
| 08 Wedgewood | "Self-funded; Kaiser HMO also offered in California" |
| 09 Crunchbase | "Self-funded; Kaiser HMO also offered" |
| 10 Step Up | "Self-funded; Kaiser HMO also offered" |

Card by card:

- **01 Dole:** "close permanently, 404 jobs, from 20 January 2027". Correct to "layoffs from 20 January 2027; both sites close by March 2027 (Food Dive, 25 Nov)". Self-funded is OK (Anthem stop-loss). Broker "Mercer" is OK (NFP also listed).
- **02 Qualcomm:**
  - 442 understates the filing. Add "plus 75 in Santa Clara and San Jose, 517 in California" and the Newsweek source.
  - Angle "On a self-funded plan ... paid from Qualcomm's own plan" is unsupported; remove it.
- **03 Airtable:**
  - "which bought Airtable in 2026". Correct to "completed its purchase on 4 September 2026".
  - Angle "wants severance it can predict": packages were already announced with "substantial separation packages", so reframe.
- **04 Weil:** facts verified. For 888, cite Bloomberg Law; the ABA link says "about 900". Optional wording: "leadership recommended a wind-down on 28 October; partners voted to dissolve".
- **05 Everidge:** "Self-funded" is wrong (SF-likely only; no Schedule A, 0 active). "HR sits in Minnesota" is inference; use "headquarters is in Minnesota".
- **06 Crinetics:**
  - "Self-funded; Cigna" is wrong.
  - "A fast hiring wave followed by a trim. Severance terms set now become the template if more cuts follow." misreads the situation: these are Vertex post-acquisition integration cuts (closed 1 Sep 2026), and severance and outplacement are already offered.
  - The "where" line should say it is owned by Vertex.
- **07 ZOLL:**
  - "Self-funded" is wrong.
  - "bought from Vyaire in 2024" is OK in substance: ZOLL bought select Vyaire ventilator lines, closed Oct 2024.
  - "The layoffs run in phases until February" is supported only by MassDevice, which I could not open directly; the WARN shows one date.
- **08 Wedgewood:** "Self-funded" is wrong. "Leavers who stay on COBRA can affect the claims the renewal is priced on" assumes experience rating; soften it.
- **09 Crunchbase:** "Self-funded" is wrong. "a few high claims ... can move next year's stop-loss price" is wrong because there is no stop-loss on file.
- **10 Step Up:** "Self-funded" is wrong. "419 (2024)" is correct (2024 filing).
- **All cards:**
  - Dollar figures recompute correctly from the counts × $2,378.
  - Qualcomm becomes $1.23M at 517.

### Footer and other lines

- **"Filings lag the plan year by up to 19 months"** is imprecise. With extension, the filing is due 9.5 months after plan-year end, which is up to about 21.5 months after the plan year starts. Say "Filings can lag by up to about two years".
- **"the list updates every week as new notices are filed"** is a service promise. EDD posts twice a week. Fine only if Indux will actually run it weekly.
- **Ranking order:** cards are sorted by headcount, but the title says "Ten accounts to call first". After fixes, consider leading with the SF-confirmed accounts: Dole, Weil, Gate Gourmet, AES and LinkedIn once its date is confirmed.

## 4. Could not verify

- Whether WARN-listed workers are actually on each matched plan. This matters most for union populations: Gate Gourmet, Raley's, Dole Atwater, Menzies and Worldwide Flight Services.
- No press found for: Everidge closure, Wedgewood, Gate Gourmet 2026, AES, HD Supply, TJX, Worldwide Flight Services, Econolite, Corteva, ServiceNow Oct/Nov rounds.
- LinkedIn's 12 Jul 2027 effective date.
- Cayuga's and Endeavors' California sites.
- FedEx plan 526's scope.
- What Eclipse Advantage plan 506 covers.
- Avidity's exact Novartis close date.
- MassDevice and Fierce Pharma returned HTTP 403. Their claims are confirmed only through search-engine summaries.
- Whether the Dreyer's 380 Bakersfield row adds to or amends the 715.

---

## Final check of v2 (8 Dec 2026)

**Scope.** I checked the v2 page (When sample/index.html, built by engine/make_when_sample_v2.py) line by line against four sources:
- the raw EDD xlsx;
- the 2025 and 2024 Form 5500 records in Pitches/US HealthCenter lead/leads/hist/2025.json and 2024.json, the same plan keys as verify/when_candidates.json;
- my review above;
- every source link, which I fetched.

I did not read review_B.md.

**Result: NOT PASS.** The core facts are right. Nine wording and attribution corrections are required before sending.

### What is correct
- **Totals.** 10 employers. 517+404+182+139+107+82+82+78+59+52 = 1,702. All are permanent layoffs or closures. Effective dates run from December 14, 2026 (ServiceNow) to February 4, 2027 (Weil).
- **Cost per person.** $2,378 = 3 × $9,325 × 1.02 / 12. The KFF 2025 premiums ($9,325 single, $26,993 family) are confirmed. The note now correctly says the premium includes the employer and worker shares.
- **Per-card dollar figures.** All recompute correctly: $1,229,000; $961,000; $433,000; $331,000; $254,000; $195,000; $195,000; $185,000; $140,000; $124,000.
- **Notice details.** Every notice date, effective date, count and address matches the raw WARN rows:
  - Qualcomm: 442 at 5775 Morehouse, plus 75 across 9 sites (8 in Santa Clara, 1 in San Jose).
  - Dole: 404 at Atwater, notice Nov 17, effective Jan 20.
  - Cisco: 121 and 61, notice Nov 17, effective Jan 19.
  - TJX: 77 and 62, notice Nov 10, effective Jan 9.
  - Weil: 22, 7 and 78, notice Nov 10, effective Feb 4.
  - ServiceNow: 20 (notice Oct 13, effective Dec 14) and 62 (notice Nov 4, effective Jan 4).
  - Comcast: 82 at 3011 Triad, notice Oct 29, effective Dec 31.
  - ZOLL: notice Aug 11, effective Feb 1.
  - Worldwide Flight Services: 59 at 3225 N Harbor Dr, notice Oct 29, effective Jan 4.
  - Menzies: 12 (notice Nov 13, effective Jan 1), 40 (notice Dec 2, effective Jan 31), and an earlier 137 (notice Oct 5, effective Nov 19).
- **Plan facts.**
  - Participants match the 2025 filings for all ten, including Menzies' 7,601 in the 2024 filing.
  - All ten plan years start January 1.
  - The insurers named are on each Schedule A.
  - No card except Weil's claims self-funding. Weil's claim is backed by the UnitedHealthcare of NY stop-loss contract.
- **Format.** No em or en dashes. The page has noindex. Dates are in US order throughout.
- **Links.** DOL Form 5500 datasets, Newsweek, KRON4, Light Reading, Food Dive, Supply Chain Dive, ABA Journal and ZOLL all resolve. KRON4 confirms Cisco's 121 and 61. It also confirms LinkedIn's July 2027 date, which resolves my earlier doubt.

### Required corrections

1. **Method section: "Then two people check every match"**
   - Problem: false. The two checks were independent automated reviews, and the claim reads as a promise about every future update.
   - Fix: "Every match is checked twice, independently: same company, right sites, and dates and counts that match the state's WARN report."

2. **Stat tile: "2 independent checks on every account: same company, same sites, dates and counts read from the notice itself"**
   - Problem: the counts were read from the EDD WARN report spreadsheet, not the notices themselves.
   - Fix: "...dates and counts read from California's WARN report."

3. **Lede: "and matched each one to the employer's federal benefit filing"**
   - Problem: overstated. Only some employers have a matching filing: 86 of about 310 filings.
   - Fix: "...and matched them to the employers' federal benefit filings where one exists."

4. **Weil card: "Bloomberg Law reports a New York notice for 888 more on the same date."**
   - Problem 1: the linked Bloomberg Law story (October 28) does not mention 888 or a WARN notice in its readable text.
   - Problem 2: "on the same date" reads as filed on November 10. The New York notice was filed November 6.
   - Fix: "A New York notice filed November 6 covers 888 more, ending the same day (Bloomberg Law, via ABA Journal)."

5. **Weil card: "...and partners voted to dissolve."**
   - Problem: the linked Bloomberg Law page covers only the management committee's recommendation.
   - Fix: keep the sentence but add the firm's own statement as a source: https://www.weil.com/articles/an-open-letter-from-weil. That statement says the partnership approved a Plan of Liquidation.

6. **Weil angle: "Every person leaving needs individual cover."**
   - Problem: overstated. ABA Journal reports hundreds have already joined other firms, and they will have new employer cover.
   - Fix: "Anyone not moving straight to a new employer's plan needs individual cover."

7. **ZOLL card: "the Palm Springs ventilator plant, which came with the Vyaire product lines ZOLL bought in 2024"**
   - Problem: the cited ZOLL press release (October 14, 2024) names the product lines (bellavista, fabian, LTV, 3100 HFOV) but never mentions Palm Springs. The plant link rests only on MassDevice, which blocked my fetch, and on a search summary.
   - Fix: "the Palm Springs ventilator plant, which MassDevice links to the Vyaire product lines ZOLL bought in 2024." Alternatively, drop the Vyaire clause.

8. **ZOLL label: "One small HMSA contract on file"**
   - Problem: the data shows no size for this contract, so "small" cannot be verified.
   - Fix: "One HMSA (Hawaii) contract on file; no stop-loss filed."

9. **Dole label: "Kaiser HMO contract on file"**
   - Problem: Dole's 2025 Schedule A also carries an Anthem Blue Cross stop-loss contract for January 1 to December 31, 2025. That is the same evidence used for Weil. The footer says "We only call a plan self-funded when a stop-loss contract appears on the filing", so leaving Dole unlabelled contradicts the page's own rule.
   - Fix: "Anthem stop-loss contract on file (self-funded); Kaiser HMO also offered."
   - If the team has a reason to exclude Dole, change the footer rule instead. I know of no such reason.

### Should fix (overstated or incomplete; not false)

10. **"Firms paid on the plan" leaves out bigger-paid firms on three cards.** The figures below are amounts paid to each firm on the 2025 filing.

| Card | Firms missing from the page | Suggested line |
|---|---|---|
| Comcast | American Benefits & Compensation Systems (about $784k across two entries), the largest paid, above Willis Towers Watson ($533k) | "American Benefits & Compensation Systems, Willis Towers Watson" |
| TJX | Brown & Brown (about $379k), above Mercer ($247k) | "Strategic Non-Medical Solutions, Brown & Brown, Mercer" |
| Cisco | American Benefits & Compensation ($400k) and AG Sieben ($99k) | "Willis Towers Watson, American Benefits & Compensation, among others" |

    Add "among others" wherever a list is partial.

11. **Cisco angle: "Reported as Cisco's third round of job cuts in 2026."**
    - Problem: MSSP Alert blocked my fetch, and TechTimes numbers the May round as the fourth, so the count is disputed.
    - Fix: "Cisco's latest round of job cuts in 2026, after a larger round in May."

12. **Menzies angle: "...and the plan roughly halved between the 2024 and 2025 filings."**
    - Problem: the drop from 7,601 to 3,630 is correct. But the filing gives no reason, and it could be a plan restructuring rather than layoffs. Next to the layoff notices, the sentence implies a cause.
    - Fix: "...and the plan's participant count fell from 7,601 to 3,630 between the 2024 and 2025 filings (the filing does not say why)."

13. **Dole card: "both close by March 2027"**
    - Problem: Food Dive and Supply Chain Dive say "next March".
    - Fix: "both are set to close in March 2027".

14. **Dole angle: "so this is a company-wide severance decision, not a small one"**
    - Problem: an inference. Some plant staff may be on a different plan.
    - Fix: "The 404 jobs equal close to half the plan's size."

15. **Comcast angle: "so the leavers' coverage runs out right as the new plan year begins"**
    - Problem: it assumes coverage ends on the termination date.
    - Fix: "...so the leavers' coverage would typically end as the new plan year begins."

16. **Qualcomm angle: "twelve days into the new plan year"**
    - Problem: January 12 is 11 days after January 1. The phrase also assumes the 2027 plan year still starts January 1.
    - Fix: "on January 12, early in the new plan year".

17. **Stat tile: "10 California employers with permanent layoffs or closures still ahead"**
    - Problem: reads as if there are only ten. About 33 qualify.
    - Fix: "10 California employers selected from about 33 with permanent layoffs or closures still ahead."

Once items 1 to 9 are fixed, the page can PASS on facts. Items 10 to 17 are strongly recommended.
