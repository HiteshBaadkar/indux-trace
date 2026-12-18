# First emails, v3 (December 18, 2026; revised the same day after the creative review)

Replaces v2. Each email leads with one fact from the prospect's own sample that two blind reviewers cleared against its public source. Each links to a **demo link made for that prospect alone**:
- It opens their sample with no sign-in.
- The account the email names comes first, tagged "In our email".
- A bar at the bottom names them and has two buttons: "Get this every Monday" and "Ask a question".
- We get a Mac notification when a link is opened or a button is pressed.

**Nothing goes out until Hitesh says yes to the exact text.**

The links are not in this file, because this folder is in the public GitHub repo. The same emails with the real links filled in are in `tracer/private/emails-ready.md`. Copy from there. `python3 tracer/demo.py list` shows who opened what.

## When to send

**Tuesday January 5 or Wednesday January 6, 2027, 8 to 10am in the reader's time zone.** Next week is the US holiday shutdown. That morning, re-run the six samples (Runs page, or `run_week.py`) so "this week" is true, open each link once on your phone, and check the email's fact against the dashboard. If the account has left the list, don't send that email.

## Before sending (all needed)

1. **Postal address** in the signature (US anti-spam law). A virtual mailbox works.
2. **SPF and DMARC on indux.studio** (`Email DNS records.md`). Both are still missing as of December 18.
3. **The pipeline address.** Add the `pipeline` CNAME in the indux.studio DNS (`Email DNS records.md`), then say yes to one Netlify change that adds pipeline.indux.studio to the front-door site. Don't send the netlify.app links in a cold email: to a spam filter and to a reader, an unknown sender with a netlify.app link looks like phishing.
4. **Send from xperience@indux.studio** (Google Workspace). Optional: a `pipeline@indux.studio` alias reads more clearly to a US sales leader. The Gmail connected to Claude is a personal Gmail, so no drafts were made there.
5. **Keep the Mac awake and on power for two weeks after sending.** The demo is served from it, and US readers open email while it is night in Dubai. Test once: Mac in its normal overnight state, open a link from your phone on mobile data.
6. **Contact forms** (When, Careerminds, Heritage, Avante): test each form's length limit (each email is about 800 characters with the signature). Paste the first line exactly as written: forms drop the subject.

No attachments: the link is the sample.

## 1. When

- **To:** Brook West, Chief Revenue Officer, through the contact form https://www.forwhen.com/explore/contact (no public inbox).
- **Fact checked:** New York rows (731 at 767 Fifth Avenue, 157 at 600 Madison Avenue) and California rows (22, 7, 78), all closures effective February 4, 2027: 995. Weil's 2025 Form 5500: stop-loss on Schedule A, Edgewood Partners Insurance Center paid on the plan. The cause is confirmed in the press: the firm is dissolving (Bloomberg, December 1; Law.com, November 16), so these are real job losses, not a transfer.

**Subject:** Weil Gotshal: 995 people leave on February 4

For Brook West, Chief Revenue Officer.

Hi Brook,

Weil, Gotshal & Manges filed WARN notices in New York and California for 995 people at five offices, all leaving on February 4. Its latest Form 5500 lists a stop-loss contract, so the plan is self-funded, and Edgewood Partners (EPIC) is the broker paid on it.

We find employers like this every week. We match layoff notices from eight states and SEC 8-K filings to each employer's own benefits filing, then rank who to call first. Here is a sample we built for When. Every fact in it links to its public filing:

[demo link: When]

No sign-in. If you want a list like this for your team every Monday, reply "yes" and we'll send how a pilot month works.

The Indux Studio team
Indux Pipeline · xperience@indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 2. Careerminds

- **To:** John Riley, Chief Revenue Officer, through https://careerminds.com/speak-with-an-expert (or https://careerminds.com/contact).
- **Fact checked:** five California WARN rows dated December 3, all at San Jose addresses (8 + 4 + 60 + 13 + 41 = 126, all from February 2, 2027), and the 8-K of December 4 (Item 2.05).

**Subject:** Archer Aviation: 126 San Jose layoffs from February 2

For John Riley, Chief Revenue Officer.

Hi John,

Archer Aviation filed California WARN notices on December 3 for 126 people in San Jose, leaving from February 2. The next day it reported restructuring costs in an SEC 8-K.

We find employers like this every week. We match layoff notices from eight states and SEC 8-K filings to the employer, add its health plan, the broker paid on it and the person who signed its benefits filing, then rank who to call first. Here is a sample we built for Careerminds. Every fact in it links to its public filing:

[demo link: Careerminds]

No sign-in. If you want a list like this for your team every Monday, reply "yes" and we'll send how a pilot month works.

The Indux Studio team
Indux Pipeline · xperience@indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 3. Heritage Global Partners

- **To:** Nick Dove, President, through https://www.hgpauction.com/contact-us/ (main line 1-858-847-0659).
- **Fact checked:** Washington WARN row: Silgan Unicep Packaging, Spokane, received December 8, closure, permanent, 90 people, effective February 6, 2027.

**Subject:** Silgan's Spokane site closes February 6

For Nick Dove, President.

Hi Nick,

Silgan Unicep Packaging filed a Washington WARN notice on December 8: its Spokane site closes for good on February 6, and 90 people leave.

Every week we read closure notices from eight states and SEC 8-K filings, match them to the employer, and rank the closures worth a call before the equipment is spoken for. Here is a sample we built for Heritage Global Partners. Every fact in it links to its public filing:

[demo link: Heritage Global Partners]

No sign-in. If you want a list like this for your team every Monday, reply "yes" and we'll send how a pilot month works.

The Indux Studio team
Indux Pipeline · xperience@indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 4. Avante

- **To:** Kevin Varadian, Chief Revenue Officer (named on https://www.avante.ai/company), through the demo form https://www.avante.ai/request-a-demo. No public inbox. The form is for demo requests, so the first line says this is not one.
- **Fact checked:** Fitness International's Form 5500 (2,477 participants, plan year begins June 1, stop-loss on Schedule A). Fitness International, LLC is the Irvine company that runs LA Fitness (its own press releases; Wikipedia).

**Subject:** LA Fitness parent: self-funded, renews June 1

For Kevin Varadian. Not a demo request: a sample account list we built for Avante's sales team.

Hi Kevin,

Fitness International (LA Fitness) in Irvine has 2,477 people on its health plan, and its latest Form 5500 lists a stop-loss contract, so the plan is self-funded. Its plan year renews on June 1.

We read every Form 5500 filing, plus layoff notices from eight states and SEC 8-K filings, and rank the self-funded employers worth a call this week, each with a dated reason and the person who signed the plan's filing. Here is a sample we built for Avante. Every fact in it links to its public filing:

[demo link: Avante]

No sign-in. If you want a list like this for your team every Monday, reply "yes" and we'll send how a pilot month works.

The Indux Studio team
Indux Pipeline · xperience@indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 5. DisclosedRx

- **To:** sales@disclosedrx.com (the contact page lists it for brokers and advisors). Address it to Brian Schram, VP of Sales and Client Success (named on https://disclosedrx.com/our-founders-story/).
- **Fact checked:** Day & Ross USA's Form 5500 filings (259 participants, then 945), stop-loss on Schedule A, its largest insurance contract running from May 1, and the three firms paid on the plan.

**Subject:** Day & Ross USA plan: 259 to 945 participants

Hi Brian,

Day & Ross USA's health plan grew from 259 to 945 participants between its last two Form 5500 filings, and the latest lists a stop-loss contract. Its largest insurance contract renews on May 1. Marsh McLennan Agency, Cypress Benefits Group and Mark III Brokerage are paid on the plan.

We read every Form 5500 filing and rank the self-funded employers worth a call this week, with the brokers on each plan and the person who signed its filing. Here is a sample we built for DisclosedRx. Every fact in it links to its public filing:

[demo link: DisclosedRx]

No sign-in. If you want a list like this for your team every Monday, reply "yes" and we'll send how a pilot month works.

The Indux Studio team
Indux Pipeline · xperience@indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## 6. Green Imaging

- **To:** support@greenimaging.net (their contact page routes business inquiries there; look once more for a sales address before sending). Address it to Carmen Freeman, National Director of Sales (named on https://greenimaging.net/staff/).
- **Fact checked:** International Bancshares' Form 5500 (1,438 participants, plan year begins June 1, stop-loss on Schedule A). Based in Laredo, Texas (IBC Bank). MCR Investors was dropped as the lead: its filing address is Dallas, but MCR presents itself as based in New York.

**Subject:** International Bancshares: 1,438 on its plan, renews June 1

Hi Carmen,

International Bancshares in Laredo has 1,438 people on its health plan, and its latest Form 5500 lists a stop-loss contract, so the plan is self-funded. Its plan year renews on June 1.

We find self-funded employers based in Texas from their Form 5500 filings, add each one's renewal date and brokers, then rank who to call first. Here is a sample we built for Green Imaging. Every fact in it links to its public filing:

[demo link: Green Imaging]

No sign-in. If you want a list like this for your team every Monday, reply "yes" and we'll send how a pilot month works.

The Indux Studio team
Indux Pipeline · xperience@indux.studio
[Postal address]
Not relevant? Reply "no" and we won't write again.

## When someone replies or presses a button

- **"yes", or "Get this every Monday"** (that button opens their own email to xperience@indux.studio, subject "Pilot for <company>"): reply within the hour with how a pilot month works ($2,500 for the first month, then $3,000 a month, both approved) and two times for a 20-minute call.
- **"Ask a question"** opens an email with the subject "Question about the sample for <company>". Answer it, then offer the call.
- **A link stops working** after 60 days (December 18 links run to February 16, 2027). `python3 tracer/demo.py add <slug> "<company>" --lead <EIN>` makes a new one; `python3 tracer/demo.py revoke <first 8 characters>` ends one early.
