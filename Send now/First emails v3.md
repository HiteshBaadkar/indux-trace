# First emails, v3 (December 18, 2026)

Replaces v2. Each email leads with one fact from the prospect's own sample, and every fact quoted has been cleared by two blind reviewers. Each email links to a **demo link made for that prospect alone**: it opens their sample with no sign-in, names them in a bar at the bottom, and has two buttons ("Start a pilot", "Ask a question"). We get a Mac notification when a link is opened or a button is pressed. **Nothing goes out until Hitesh says yes to the exact text.**

The links are not in this file because this folder is in the public GitHub repo. The same emails with the real links filled in are in `tracer/private/emails-ready.md`. Copy from there. `python3 tracer/demo.py list` shows who opened what.

## Before sending (all needed)

1. **Postal address** in the signature (US anti-spam law). A virtual mailbox works.
2. **SPF and DMARC on indux.studio** (`Email DNS records.md`). Both are still missing as of December 18.
3. **The pipeline address.** Add the `pipeline` CNAME in the indux.studio DNS (`Email DNS records.md`), then say yes to one Netlify change that adds pipeline.indux.studio to the front-door site. Until both are done, the pipeline.indux.studio links will not open: use the netlify.app links in the private file instead.
4. **Send from xperience@indux.studio** (Google Workspace). The Gmail connected to Claude is a personal Gmail, so no drafts were made there. Connect the Workspace mailbox if you want drafts made for you.
5. **The morning of each send:** open the prospect's link once on your phone, and re-read the fact in the email against the dashboard. If the account has dropped off the list, don't send that email.

No attachments: the link is the sample. A PDF from an unknown sender looks like phishing.

## 1. When

- **To:** Brook West, Chief Revenue Officer, through the contact form https://www.forwhen.com/explore/contact (no public inbox).
- **Fact checked:** New York and California WARN rows (cleared). Weil's 2025 Form 5500: stop-loss on Schedule A, Edgewood Partners Insurance Center paid on the plan.

**Subject:** Weil Gotshal: 995 people leave on February 4

Hi Brook,

Weil, Gotshal & Manges filed WARN notices in New York and California for 995 people at five offices, all leaving on February 4. Its latest Form 5500 shows a self-funded health plan with stop-loss, and Edgewood Partners (EPIC) is the broker paid on it.

We match every state layoff notice and SEC filing to the employer's own benefits filing, then rank who to call this week. Here is a live sample we built for When. Every account in it was checked against its source by two reviewers:

[demo link: When]

No sign-in needed. If it's useful, we can set up the full version for your team within a day.

The Indux Studio team
xperience@indux.studio · indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 2. Careerminds

- **To:** John Riley, Chief Revenue Officer, through https://careerminds.com/speak-with-an-expert (or https://careerminds.com/contact).
- **Fact checked:** five California WARN rows dated December 3 (8 + 4 + 60 + 13 + 41 = 126, all from February 2, 2027) and the 8-K of December 4 (Item 2.05).

**Subject:** Archer Aviation: 126 San Jose layoffs from February 2

Hi John,

Archer Aviation filed California WARN notices on December 3 for 126 people in San Jose, leaving from February 2. The next day it reported restructuring costs in an SEC 8-K.

We match every state layoff notice and SEC filing to the employer, add its health plan, the broker paid on it and the person who signed its benefits filing, then rank who to call this week. Here is a live sample we built for Careerminds. Every account in it was checked against its source by two reviewers:

[demo link: Careerminds]

No sign-in needed. If it's useful, we can set up the full version for your team within a day.

The Indux Studio team
xperience@indux.studio · indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 3. Heritage Global Partners

- **To:** Nick Dove, President, through https://www.hgpauction.com/contact-us/ (main line 1-858-847-0659).
- **Fact checked:** Washington WARN row (Silgan Unicep Packaging, notice December 8, closure, 90, effective February 6, 2027) and New York WARN row (Goodyear, 5500 Goodyear Drive, Niagara Falls, closure, 51, effective December 30, 2026).

**Subject:** Silgan's Spokane site closes February 6

Hi Nick,

Silgan Unicep Packaging filed a Washington WARN notice on December 8: its Spokane site closes for good on February 6, and 90 people leave. Goodyear's site in Niagara Falls, New York closes on December 30.

Every week we read each state's closure notices and the SEC's 8-K filings, match them to the employer, and rank the closures worth a call before the equipment is spoken for. Here is a live sample we built for Heritage Global Partners. Every account in it was checked against its source by two reviewers:

[demo link: Heritage Global Partners]

No sign-in needed. If it's useful, we can set up the full version for your team within a day.

The Indux Studio team
xperience@indux.studio · indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 4. Avante

- **To:** Kevin Varadian, Chief Revenue Officer (named on https://www.avante.ai/company), through the demo form https://www.avante.ai/request-a-demo. No public inbox.
- **Fact checked:** Fitness International's Form 5500 (2,477 participants, plan year begins June 1, stop-loss on Schedule A). Avante sells to employers of about 1,000 people and up, mostly self-funded.

**Subject:** Fitness International's health plan renews June 1

Hi Kevin,

Fitness International in Irvine runs a self-funded health plan for 2,477 participants, with a stop-loss contract on its latest Form 5500. Its plan year renews on June 1.

We read every Form 5500 filing, state layoff notice and SEC filing, and rank the self-funded employers worth a call this week, each with a dated reason and the person who signed the plan's filing. Here is a live sample we built for Avante. Every account in it was checked against its source by two reviewers:

[demo link: Avante]

No sign-in needed. If it's useful, we can set up the full version for your team within a day.

The Indux Studio team
xperience@indux.studio · indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 5. DisclosedRx

- **To:** sales@disclosedrx.com (the contact page lists it for brokers and advisors). Address it to Brian Schram, VP of Sales and Client Success (named on https://disclosedrx.com/our-founders-story/).
- **Fact checked:** Day & Ross USA's Form 5500 filings (259 participants, then 945), stop-loss on Schedule A, its largest insurance contract running from May 1, and the three firms paid on the plan.

**Subject:** Day & Ross USA: health plan grew to 945, renews May 1

Hi Brian,

Day & Ross USA's health plan grew from 259 to 945 participants between its last two Form 5500 filings, and the latest shows a stop-loss contract. Its largest insurance contract renews on May 1. Marsh McLennan Agency, Cypress Benefits Group and Mark III Brokerage are paid on the plan.

We read every Form 5500 filing and rank the self-funded employers worth a call this week, with the brokers on each plan and the person who signed its filing. Here is a live sample we built for DisclosedRx. Every account in it was checked against its source by two reviewers:

[demo link: DisclosedRx]

No sign-in needed. If it's useful, we can set up the full version for your team within a day.

The Indux Studio team
xperience@indux.studio · indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 6. Green Imaging

- **To:** support@greenimaging.net (their contact page routes business inquiries there). Address it to Carmen Freeman, National Director of Sales (named on https://greenimaging.net/staff/).
- **Fact checked:** MCR Investors' 2024 Form 5500 (2,980 participants, plan year begins June 1, stop-loss on Schedule A, Brown & Brown and The Plexus Groupe paid). **Hold this one until MCR's plan item clears its review** (it went back for one check on December 18, after Hays Companies was shown as part of Brown & Brown). If it doesn't clear, use International Bancshares in Laredo (1,438 participants, renews June 1) instead.

**Subject:** MCR's Dallas health plan renews June 1

Hi Carmen,

MCR Investors in Dallas runs a self-funded health plan for 2,980 participants, with a stop-loss contract on its latest Form 5500. Its plan year renews on June 1, and Brown & Brown and The Plexus Groupe are the brokers paid on it.

We match every self-funded employer based in Texas to its renewal date and brokers, then rank who to call this week. Here is a live sample we built for Green Imaging. Every account in it was checked against its source by two reviewers:

[demo link: Green Imaging]

No sign-in needed. If it's useful, we can set up the full version for your team within a day.

The Indux Studio team
xperience@indux.studio · indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## When someone presses a button or replies

- **"Start a pilot"** opens their own email to xperience@indux.studio with the subject "Pilot for <company>". Reply within the hour with the pilot terms ($2,500 for the first month, then $3,000 a month) and two times for a 20-minute call.
- **"Ask a question"** opens an email with the subject "Question about the sample for <company>". Answer it, then offer the call.
- **A link stops working** after 60 days (December 18 links run to February 16, 2027). `python3 tracer/demo.py add <slug> "<company>"` makes a new one; `python3 tracer/demo.py revoke <first 8 characters>` ends one early.
