# Getting started

One page, in plain words, for running Indux Pipeline week to week. The details are in [README.md](README.md), [HANDOFF.md](HANDOFF.md) and [verify/REVIEW_GUIDE.md](verify/REVIEW_GUIDE.md).

## What it does

Indux Pipeline reads free US government data: layoff notices (WARN), SEC filings, trade news and the Form 5500 health plan filings. Each week it picks the companies with a fresh reason to buy and ranks them for each client. Each account shows why now, how many people, the money at stake, the firms already paid on the health plan, an opening line and every source.

Two reviewers check every fact before a client sees it. The software never sends anything. Emails stay drafts.

## Open the console

The console is the control panel. Run it on your Mac.

1. Open Terminal and type:
   ```
   cd ~/Desktop/"INDUX STUDIO"/Pitches/"Indux Pipeline"/tracer
   python3 serve.py
   ```
2. Open **http://127.0.0.1:8095/console/** in Chrome.
3. Keep the Terminal window open while you work. Ctrl+C stops it.

On your Mac no key is needed. It only answers this Mac. If an admin key is set, the page asks for it once, and the browser remembers you for 30 days.

It has five pages: Overview, Review, Clients, Statuses and Runs.

## Every Monday

1. **Runs:** press **Run week (dry run)**. The first run takes about half an hour. Later runs take a few minutes.
2. **Overview:** look at data freshness. Green is fine. Amber needs a look. Red is stale or failed. Indiana and North Carolina fail from Dubai: that is expected until the US server.
3. **Review:** both reviewers work through the queue (below).
4. **Runs:** pick the client and press **Rebuild client**. Then open **Client dashboard** on the Overview and read it as the client would.
5. Only when a client really gets this week's list: **Run week (deliver)**, then confirm. Tick **Skip the data refresh** if you ran the week earlier today. It records what each client got. It still sends nothing.

News feeds forget old items after a few days. Until the server does it daily, fetch the news on most days. In Terminal, in the `tracer` folder:
```
python3 rss_events.py
```

## Add a client

1. **Clients:** press **New client**.
2. Fill in the name, a short slug (the file name, like `when`), what they sell, the signals to watch, the states, a few reference customers and the opening line.
3. Press **Save client**. The console checks everything first and lists any problem. It never overwrites a client that exists.
4. **Runs:** pick the client and press **Team preview**. It shows every account, those still in review too. It is for the team only.
5. Review the queue, then press **Rebuild client**.

Two reviews are always required. The form doesn't let anyone change that.

## Review

Two people check every fact. They never see each other's answers.

1. **Review:** pick the client and type your reviewer name. Use the same name every week.
2. Press **Load my queue**. Each card is one claim: what the client will read, the facts and the source.
3. Press **Open source** and check the claim yourself.
4. Pick **ok**, **wrong** or **unsure**. Wrong and unsure need a note: what is wrong and where you looked.
5. Press **Save verdict**. The counter shows how many you have done. **Change** lets you fix a verdict later: the newest one counts.
6. When both reviewers are done, press **Rebuild this client**. It says how many accounts are now cleared.

Close the tab when you finish, so the next person on this computer starts blank. Never mark ok on something you did not open. If a site asks for a login or shows a bot check, mark unsure. How to check each kind of claim: [verify/REVIEW_GUIDE.md](verify/REVIEW_GUIDE.md).

## Send a client their dashboard

This needs the US server. Until it exists, no client gets a link.

1. Two reviewers have cleared the client's accounts.
2. You say yes to the message and the link.
3. On the server, one line makes the key and prints the link:
   ```
   sudo python3 /opt/indux-pipeline/deploy/keys.py add <client>
   ```
4. Send the link privately to the client's named contact. It works like a password.
5. If it leaks, or someone leaves: `keys.py rotate <client>`, then send the new link.

A draft message is in [deploy/README.md](deploy/README.md), section 4.

## Waiting on you

| What | Why |
|---|---|
| US server account | Six WARN states, the daily news, the Monday run and every client link need it. Suggested: DigitalOcean, Basic 2 GB, New York, $12 a month. It also needs a name: one under indux.studio (needs DNS access) or a new domain (about $12 a year). Setup steps: [deploy/README.md](deploy/README.md) |
| Contacts provider | Until you pick one, clients bring their own contacts. Apollo's terms likely bar resale. People Data Labs is built for this |
| Postal address | Every cold email needs one by US law (CAN-SPAM) |
| SPF and DMARC on indux.studio | So our emails don't land in spam. The records: `Send now/Email DNS records.md` |
| Deploy approvals | The public page (`tracer-site/dist`), the renamed team preview (`tracer-preview/dist`) and its address, and the server itself |

Nothing is sent, deployed or published without your yes.
