# Getting started

A short guide, in plain words, for running Indux Pipeline week to week. The details are in [README.md](README.md), [HANDOFF.md](HANDOFF.md) and [verify/REVIEW_GUIDE.md](verify/REVIEW_GUIDE.md).

## What it does

Indux Pipeline reads free US government data: layoff notices (WARN), SEC filings, trade news and the Form 5500 health plan filings. Each week it picks the companies with a fresh reason to buy and ranks them for each client. Each account shows why now, how many people, the money at stake, the firms already paid on the health plan, an opening line and every source.

Two reviewers check every fact before a client sees it. The software never sends anything. Emails stay drafts.

## Open the console

The console is the control panel. Everything is hosted on your Mac (since December 14): it runs in the background and restarts by itself.

1. Open **https://indux-pipeline.netlify.app/login**. Clients use the same page.
2. Sign in with your admin email and password. They are in `tracer/private/sign-ins.txt` (private, never committed). You land in the console, and the browser keeps you signed in for 30 days. **Sign out** is at the top right.
3. On this Mac you can also use **http://127.0.0.1:8095/login**.

**It is online only while the Mac is open, awake and on the internet.** Closing the lid takes it offline; it comes back when you open it. Keep it plugged in while you host.

If the link stops working, check it: `python3 deploy/mac/frontdoor.py check`. With Tailscale Funnel on (`frontdoor.py funnel`, December 17) the Mac keeps one address, so the link comes back by itself when the Mac wakes. Before Funnel, the Mac's tunnel got a new address on every restart and the Netlify link needed a redeploy each time (`python3 deploy/mac/frontdoor.py relink`, a deploy, so it gets your yes first). Stop hosting: `python3 deploy/mac/setup.py stop`. Start again: `python3 deploy/mac/setup.py install`.

Another person on the Indux team gets their own admin login: `python3 tracer/users.py add console <their email> --name "<name>"` (it prints their password once). The admin key still works, at `/console/key`, as a fallback.

It has five pages: Overview, Review, Clients, Statuses and Runs.

## Every Monday

1. **Runs:** press **Run week (dry run)**. The first run takes about half an hour. Later runs take a few minutes.
2. **Overview:** look at data freshness. Green is fine. Amber needs a look. Red is stale or failed. Indiana and North Carolina fail from Dubai: that is expected until the US server.
3. **Review:** both reviewers work through the queue (below).
4. **Runs:** pick the client and press **Rebuild client**. Then open **Client dashboard** on the Overview and read it as the client would. This link works even when the client's own address asks for a sign-in.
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

Logins for the client's team come later, once their accounts are cleared (below).

## Review

Two people check every fact. They never see each other's answers.

1. **Review:** pick the client and type your reviewer name. Use the same name every week.
2. Press **Load my queue**. Each card is one claim: what the client will read, the facts and the source.
3. Press **Open source** and check the claim yourself.
4. Pick **ok**, **wrong** or **unsure**. Wrong and unsure need a note: what is wrong and where you looked.
5. Press **Save verdict**. The counter shows how many you have done. **Change** lets you fix a verdict later: the newest one counts.
6. When both reviewers are done, press **Rebuild this client**. It says how many accounts are now cleared.

Close the tab when you finish, so the next person on this computer starts blank. Never mark ok on something you did not open. If a site asks for a login or shows a bot check, mark unsure. How to check each kind of claim: [verify/REVIEW_GUIDE.md](verify/REVIEW_GUIDE.md).

## Send a prospect their sample (a demo link)

A prospect gets one link of its own. It opens their sample with no sign-in, shows only accounts two reviewers have cleared, and has two buttons at the bottom: **Start a pilot** and **Ask a question**. Both open an email to xperience@indux.studio. You get a Mac notification when they open it or press a button.

1. Make the link: `python3 tracer/demo.py add <client slug> "<Company name>"` (it lasts 45 days; add `--days 60` for longer). One link per prospect: never reuse one.
2. See who opened what: `python3 tracer/demo.py list`.
3. End a link: `python3 tracer/demo.py revoke <first 8 characters of it>`.

The six links for the first emails are in `tracer/private/demo-links.txt`, and the emails with the links filled in are in `tracer/private/emails-ready.md`. Never paste a link into a file in the repo: the repo is public. They open at https://pipeline.indux.studio once the DNS record is in (`Send now/Email DNS records.md`); until then use the indux-pipeline.netlify.app version.

## Give a client's team their logins

Each person at the client gets their own login: their email and a password. This needs the US server. Until it exists, no client gets access.

1. Two reviewers have cleared the client's accounts.
2. You say yes to the people, the message and the sign-in address.
3. **Clients:** find the client's card and its **Team logins**. Type the person's email and, if you like, their name. Press **Add login**.
4. The password shows once, with **Copy password** and **Copy sign-in details**. Copy it now. Nobody can see it again, not even you. Press **Done**.
5. Send the sign-in address and their email in one message, and the password in a separate one. Send them privately, to that person only.

On the server the same works in Terminal. The console's Team logins work there once the console is on ([deploy/README.md](deploy/README.md), section 5).
```
sudo -u pipeline python3 /opt/indux-pipeline/tracer/users.py add <client> <email> --name "<their name>"
```

**Forgot their password:** press **Reset password** twice (or `users.py reset <email>`), then send the new one. A reset signs them out everywhere and lifts any pause on their email.

**Someone leaves:** press **Disable** (or `users.py disable <email>`). They are signed out at once. **Enable** brings the login back.

**Locked out:** five wrong passwords pause sign-in for that email for 15 minutes. They can wait, or you can reset their password.

**Older key links** (one link per client company) still work, but logins are the way in now. Each person has their own password, the team sees who set each status, and you can turn one person off alone. A draft message for the client is in [deploy/README.md](deploy/README.md), section 4.

Never put a password anywhere else: not in a doc, a shared chat or the repo.

## What the client sees

1. **Sign in:** the Indux Pipeline logo, Email, Password and **Sign in**. A wrong password says "That email and password don't match." If they forget it, the page tells them to ask us.
2. **Their dashboard**, with their company's name and their own name at the top. They stay signed in on that browser for 30 days, or until they sign out.
3. Three tabs:
   - **Accounts:** this week's numbers, a search box, a Signals filter, New this week, sort and Export CSV. Click an account to see why now, the people and money at stake, the firms on the plan, the play (with **Copy play**) and the sources. They set a status: Contacted, Meeting, Won or Not a fit. Their team sees it with their name.
   - **Monday digest:** the same sentences as the Monday email.
   - **Settings:** their name and email, **Change password** (12 characters or more, not their email), **Sign out**, what we watch for them, their reference customers, how the score works and their team's statuses.
4. **Sign out** (in the menu under their name, or in Settings) ends the session. The page then says "You are signed out." Pressing Back does not show the accounts again.

They only ever see their own company's dashboard. On a phone, an account opens full screen, with a Back button.

## Waiting on you

| What | Why |
|---|---|
| pipeline.indux.studio | The Mac's address is fixed since December 17 (Tailscale Funnel behind indux-pipeline.netlify.app). To use our own domain: add the `pipeline` CNAME in the indux.studio DNS (`Send now/Email DNS records.md`), then say yes to one Netlify change. Six WARN states also need a US network, which the Mac in Dubai isn't |
| Contacts provider | Until you pick one, clients bring their own contacts. Apollo's terms likely bar resale. People Data Labs is built for this |
| Postal address | Every cold email needs one by US law (CAN-SPAM) |
| Your yes to each first email | `Send now/First emails v3.md`; copy the versions with links from `tracer/private/emails-ready.md` |
| The visa-filing files | Put the four LCA_Disclosure_Data_FY2026 files back from the Trash into Downloads, so reviewers can check the named contacts from them |
| SPF and DMARC on indux.studio | So our emails don't land in spam. The records: `Send now/Email DNS records.md` |
| Deploy approvals | The public page (`tracer-site/dist`), the renamed team preview (`tracer-preview/dist`) and its address, and the server itself |
| Client logins | Who at each client gets one, and the message that goes with it (draft in [deploy/README.md](deploy/README.md), section 4) |

Nothing is sent, deployed or published without your yes.
