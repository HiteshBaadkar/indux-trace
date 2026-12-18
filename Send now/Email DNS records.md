# DNS records for indux.studio (checked December 10, 2026; again December 17 and 18: SPF and DMARC still missing, MX, DKIM and the Google verification record unchanged)

Without these, Microsoft 365 and Proofpoint (used by many US companies) tend to junk or quarantine our cold emails.

## What's there now

| Record | State |
|---|---|
| MX (mail goes to Google Workspace) | OK: aspmx.l.google.com and alternates |
| DKIM (`google._domainkey`) | OK: a Google key is published |
| **SPF** | **Missing** |
| **DMARC** (`_dmarc`) | **Missing** |
| Nameservers | `ns-cloud-c1` to `c4.googledomains.com`: the DNS is managed where the domain was registered (Google Domains, now Squarespace Domains), not on Netlify |
| Website (A record) | 75.2.60.5, which is Netlify, still serving the old template |

## The three records to add (all in one place, December 18)

Where: the DNS settings for indux.studio. Its nameservers are `ns-cloud-c1` to `c4.googledomains.com`, so the records are edited where the domain is registered (Google Workspace Admin > Account > Domains > Manage domains, which hands over to Squarespace Domains; or Squarespace Domains directly). The login is yours.

| Type | Host / name | Value | TTL | Why |
|---|---|---|---|---|
| TXT | `@` (the root, indux.studio) | `v=spf1 include:_spf.google.com ~all` | 3600 | Email: Google may send for indux.studio |
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:xperience@indux.studio; fo=1` | 3600 | Email: what receivers do with failures, and reports to us |
| CNAME | `pipeline` | `indux-pipeline.netlify.app` | 3600 | The demo links and client dashboards at https://pipeline.indux.studio |

After the CNAME is in, one Netlify change is needed: add `pipeline.indux.studio` as a domain alias on the front-door site (indux-pipeline, 002 account). Netlify then issues the HTTPS certificate by itself within about an hour. Claude does this on your yes; it is not a deploy and uses no build credits. The Mac already accepts the new name (it is in tracer/private/public.json since December 18).

Check the pipeline address worked: `dig +short pipeline.indux.studio` shows `indux-pipeline.netlify.app.`, and a demo link opens over https.

## The two email records, in detail

Add both in the DNS settings of the account that owns indux.studio. If that's your friend's account, send them this section.

| Type | Host / name | Value | TTL |
|---|---|---|---|
| TXT | `@` (the root, indux.studio) | `v=spf1 include:_spf.google.com ~all` | 3600 |
| TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:xperience@indux.studio; fo=1` | 3600 |

Notes:
- **One SPF record only.** If another SPF record (`v=spf1 ...`) ever appears, merge the two instead of adding a second.
- `p=none` only monitors. After 2 to 4 weeks of clean reports, change it to `p=quarantine`.
- The existing `google-site-verification` TXT record stays as it is.

## Then, in Google Admin

Go to Apps > Google Workspace > Gmail > Authenticate email. Check that indux.studio says **"Authenticating email"**. If it says "Not authenticating", press **Start authentication** (the DKIM key is already in DNS).

## Check it worked (after about an hour)

```
nslookup -type=txt indux.studio
nslookup -type=txt _dmarc.indux.studio
```

Or send one email to a Gmail address. Open it, choose "Show original", and look for SPF: PASS, DKIM: PASS and DMARC: PASS.

## Before the first cold email

- Send from **xperience@indux.studio** (Google Workspace), not a personal Gmail with the name changed.
- For 3 to 5 days, send a few normal emails from that mailbox and get replies.
- Keep cold volume low at first: 10 to 20 a day.
