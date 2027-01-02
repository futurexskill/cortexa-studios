# Cortexa Site — AWS Deployment

Static one-page brand site, deployed to S3 + CloudFront, served on `https://thecortexa.com`.

## Live URLs
- **Primary:** https://thecortexa.com
- **WWW:** https://www.thecortexa.com
- **CloudFront domain:** https://d2duym3x769aj8.cloudfront.net

## AWS Resources

| Resource | ID / Value |
|---|---|
| AWS Account | 295470186437 |
| S3 Bucket | `cortexa-site-295470186437` (region: us-east-1, private, no public access) |
| CloudFront Distribution ID | `E3DH9XXDF3ABWC` |
| CloudFront Domain | `d2duym3x769aj8.cloudfront.net` |
| Origin Access Control | `E3S8E2CDMJKMMY` (name: `cortexa-oac`) |
| ACM Certificate ARN | `arn:aws:acm:us-east-1:295470186437:certificate/d12e1152-1ec7-4706-9567-48ff02ea7858` (covers `thecortexa.com` + `www.thecortexa.com`) |
| Route53 Hosted Zone | `Z06502662CPK8H3L5L77N` (thecortexa.com) |

## Architecture

```
Browser → thecortexa.com (Route53 A/AAAA alias)
        → CloudFront (E3DH9XXDF3ABWC, HTTPS via ACM cert)
        → S3 bucket (cortexa-site-295470186437, private, OAC-only access)
```

- The S3 bucket has all public access blocked. Only this specific CloudFront
  distribution can read objects, enforced via a bucket policy scoped to its
  distribution ARN.
- TLS is terminated at CloudFront using the ACM certificate (SNI, TLS 1.2+).
- HTTP requests are redirected to HTTPS at the CloudFront layer.
- Route53 has `A` and `AAAA` alias records for both `thecortexa.com` and
  `www.thecortexa.com` pointing at the CloudFront distribution (alias records
  are free and resolve directly to CloudFront's edge IPs — no extra DNS hop).

## What's deployed

Only the files the page actually references were uploaded (not the full
`branding/` folder of draft assets):
- `index.html`
- `branding/brand-wall3.png` (hero background)
- `branding/cortexa-new-profile.png` (Open Graph / Twitter share image)
- `icons/favicon-16x16.png`, `icons/favicon-32x32.png`, `icons/favicon-512.png`, `icons/apple-touch-icon.png`
- `robots.txt`, `sitemap.xml`

## SEO / analytics

- Title, meta description, and meta keywords target "short film," "AI film,"
  "film production" alongside the Cortexa brand name.
- Open Graph + Twitter Card tags use `cortexa-new-profile.png` as the share
  image, so links posted to social platforms show a proper preview card.
- JSON-LD `Organization` schema in the `<head>` links out to the Instagram,
  YouTube, and Facebook profiles for entity/knowledge-graph association.
- `robots.txt` allows all crawlers and points to `sitemap.xml`.
- Google Analytics (gtag.js) is wired up under measurement ID `G-E60LZQXRPR`.

## Redeploying after edits

From the `cortexa-studio` project folder:

```bash
# Sync changed files
aws s3 cp index.html s3://cortexa-site-295470186437/index.html --content-type "text/html"
# (repeat for any other file you change, e.g. a new background image)

# Invalidate CloudFront's cache so the new version serves immediately
aws cloudfront create-invalidation --distribution-id E3DH9XXDF3ABWC --paths "/*"
```

Without the invalidation step, CloudFront may keep serving the old cached
version at edge locations for a while.

## Making DNS/cert changes

- The hosted zone `thecortexa.com` was already present in this AWS account
  before this deployment — no registrar changes were needed, and no existing
  records (there were none besides NS/SOA) were touched or removed.
- If you ever move the domain to a different registrar or DNS provider, the
  four Route53 records to recreate there are `A`/`AAAA` for `thecortexa.com`
  and `www.thecortexa.com`, each pointed (via CNAME if outside Route53) at
  `d2duym3x769aj8.cloudfront.net`.

## Cost

Expect low single-digit dollars per month at most for a small site like this:
- S3: storage + GET requests (fractions of a cent for ~1.7 MB of assets)
- CloudFront: data transfer out (Price Class 100 = US/Canada/Europe edge
  locations only, chosen to keep cost down — switch to `PriceClass_All` in
  the distribution config if you need faster edge delivery in Asia/South
  America/Australia)
- ACM certificate: free
- Route53: hosted zone ($0.50/mo, likely already billed if the zone predates
  this deployment) + negligible query costs

## Rollback / teardown

If you ever need to remove this deployment:

```bash
aws cloudfront get-distribution-config --id E3DH9XXDF3ABWC   # get current ETag
aws cloudfront update-distribution --id E3DH9XXDF3ABWC --distribution-config file://disabled-config.json --if-match <ETag>  # set Enabled: false first
# wait for it to redeploy disabled, then:
aws cloudfront delete-distribution --id E3DH9XXDF3ABWC --if-match <ETag>
aws s3 rm s3://cortexa-site-295470186437 --recursive
aws s3api delete-bucket --bucket cortexa-site-295470186437
aws acm delete-certificate --certificate-arn arn:aws:acm:us-east-1:295470186437:certificate/d12e1152-1ec7-4706-9567-48ff02ea7858 --region us-east-1
# then remove the A/AAAA alias records for thecortexa.com and www.thecortexa.com from Route53
```

CloudFront distributions must be disabled before they can be deleted, and
disabling can take several minutes to propagate.

## 2026-12-12: Cortexa hub overhaul (live)

- `/` is now the Cortexa corporate hub, generated: edit `brands.json` (+ `hub.template.html`), run `python3 build.py`.
- The Films page moved to `/films.html`; privacy is `/privacy.html` (flat files: the distribution has no
  subfolder index rewrite, so `/films/` would 403).
- New assets: `branding/brands/*.webp` (brand logos), `branding/cortexa-og.png` (share image).
- Copyright: Cortexa Media Inc. Sister sites (futurexskills.com, cortexalpha.ai) carry "A Cortexa brand" footers.
- Rollback copies of the previous live files: `~/Desktop/AI-Street-archive/thecortexa-rollback-20261212/`
  (cortexalpha pages in `cortexalpha-rollback-20261212/`).

## 2026-12-12 (later): Hub v2 (live)

- Home = cinematic media hub: hero wall (film + finance + AI, click-to-load YouTube player), site cards for
  futurexskills.com + cortexalpha.ai, stats band (10M+ views, 100K+ followers, 4 brands), brands, about, contact.
- No separate Films page: the home page is the films page (`films.html` deleted 2026-12-21, user).
- Google Analytics (G-E60LZQXRPR) on every page EXCEPT the booking page (register). verify/unsubscribe send the path only (their links carry email + token).
- Pages: / (films + brands), /finance.html (Markets) + /finance/*, /ai.html, /register, /privacy.html. One menu on all: ops/nav.py.
- Content lives in `brands.json` (brands, showcase, featured_sites, stats, contact); `python3 build.py` regenerates.
- Posters: `branding/films/<youtube-id>.webp` (540x960, from i.ytimg.com/vi/<id>/oar2.jpg).
- Deploy: upload changed files with `aws s3 cp` + invalidate (see above). Rollback copies:
  `~/Desktop/AI-Street-archive/thecortexa-rollback-20261212b/`.
- Contact email still unset (`company.contact_email` in brands.json).

## 2026-12-13: Three brands (live)

- Cortexa Films, Cortex Alpha (Wall Street Mindset = its channel), Cortexa AI. FutureX Skills is still our brand but not highlighted here;
  futurexskills.com no longer carries the "A Cortexa brand" footer. Partnership/contact section removed (not ready yet). Stats unchanged.
- Rollback copies of both live sites: `~/Desktop/AI-Street-archive/sites-rollback-20261213/`.

## 2026-12-14: Two brands, finance removed (live)

- The site shows only Cortexa Films and Cortexa AI. The finance business is kept separate: no name, link, logo, video or show of it on
  thecortexa.com (user). This replaces the three-brand setup above. The "independent brands" counter was removed.
- Share image is now `branding/cortexa-og-v3.jpg`. Rollback copy: `~/Desktop/AI-Street-archive/thecortexa-rollback-20261214/`.

## Domain move to cortexa.media (2026-12-16)
- **Primary:** https://cortexa.media (Route 53 zone `Z00219192JZKVJCMKQ6V0`, A/AAAA alias for apex + www → `d2duym3x769aj8.cloudfront.net`).
- **Certificate:** `arn:aws:acm:us-east-1:295470186437:certificate/36c27fa6-2cf2-43c2-a275-51716f4943f7` covers cortexa.media, www.cortexa.media, thecortexa.com, www.thecortexa.com (replaces the old thecortexa-only cert, which can be deleted later).
- **Redirect:** CloudFront Function `redirect-to-cortexa-media` (viewer-request, source in `cloudfront/`) sends thecortexa.com, www.thecortexa.com and www.cortexa.media to https://cortexa.media + same path/query with a 301.
- Keep thecortexa.com registered for at least 1–2 years so links in published videos keep working.
- Everything above this section that says thecortexa.com is history; new links, canonicals, sitemap and share image (`branding/cortexa-og-v4.jpg`) use cortexa.media.

## AI Discovery Hour bookings (2026-12-16)

Page `https://cortexa.media/register` (S3 key `register`, also `register.html`) + `verify.html`, `unsubscribe.html`; privacy page updated.
Backend, all in account 295470186437 / us-east-1, tag `project=cortexa-discovery`:

| Resource | Value |
|---|---|
| Lambda | `cortexa-discovery` (python3.12 arm64, zip, `register/lambda/app.py`), Function URL `https://qkkemrtejmn2upnb37lr332tcy0ctpaw.lambda-url.us-east-1.on.aws/` (CORS: https://cortexa.media only) |
| DynamoDB | `cortexa-discovery` (pk/sk, on-demand, KMS-encrypted, deletion protection, TTL `ttl` = session + 90 days) |
| IAM role | `cortexa-discovery-lambda` (table + SES from *@cortexa.media + own logs only) |
| Secret | SSM SecureString `/cortexa/discovery/unsub-secret` (HMAC for captcha, verify + unsubscribe links) |
| SES | domain identity `cortexa.media` (Easy DKIM CNAMEs + `_dmarc` TXT in zone Z00219192JZKVJCMKQ6V0); SES production access granted 2026-12-16 (50,000/day) |
| Logs | `/aws/lambda/cortexa-discovery`, 30-day retention, no personal data logged |

Settings live in the CONFIG item, changed with `register/admin.py config …` (dates/ranges, hours, blocks, verify_email,
default_location, maps_url, notify). Admin: `cd ~/Desktop/AI-Street/video-engine && .venv/bin/python ../thecortexa/register/admin.py list`.
Redeploy Lambda: `cd register/lambda && zip -q /tmp/fn.zip app.py && aws lambda update-function-code --function-name cortexa-discovery --zip-file fileb:///tmp/fn.zip`.
Flyer with QR (`?from=flyer`): `flyer/cortexa-discovery-hour-flyer-qr.png`.

### Incoming mail for cortexa.media (2026-12-16)
MX `10 inbound-smtp.us-east-1.amazonaws.com` → SES receipt rule set `cortexa-inbound` (active), rule `forward-all`
(every address @cortexa.media, spam/virus scan) → S3 `cortexa-inbound-mail-295470186437/inbound/` (private, AES256,
deleted after 30 days) → Lambda `cortexa-mail-forwarder` (`register/forwarder/forward.py`) → owner's inbox
(env FORWARD_TO), From "<sender> via Cortexa <hello@cortexa.media>", Reply-To = original sender. Nothing bounces.

## 2026-12-21: markets.html, one footer, cortexalpha.ai redirects
- The Markets page is **markets.html** (was finance.html) and the screeners live in **/markets/** (was /finance/). `/finance.html` and `/finance/*` 301 to the new paths (CloudFront function redirect-to-cortexa-media, source in ops/cloudfront/).
- **One footer on every page**: `footer()` in ops/nav.py (Explore · Watch on YouTube: Cortexa Films / Cortexa AI / Wall Street Mindset · Cortexa Films Instagram/TikTok/Facebook · Legal). build.py and `python3 ops/nav.py` inject it as `<!--CXFOOT-->`; templates have no footer of their own.
- **cortexalpha.ai + wallstreetmindset.com** (distribution E136RWMV6JPH92, function redirect-wsm-to-cortexalpha): every page 301s to the matching cortexa.media page (home + unknown pages -> /markets.html, query kept). /etfs/*, /stocks/*, /market-brief/* data and static assets still serve.
- Function changes: update-function, test-function on DEVELOPMENT, then publish-function.

## 2026-12-25: long films rail, register fix, Santa feed
- Home "Watched by millions" rail now shows the LONG films (brands.json showcase items with `"long": true`, 16:9 tiles, wide player).
  Currently: Naina S1C1 (I7p1IFipN-s) + Mr. Vale: The Undercover Trillionaire (Dy84UOqnXkM). Shorts stay in the hero wall. Markets film tiles skip longs.
- Register page: script died on a missing footer `#y` element (city dropdown + times never loaded); guarded. Rollbacks in ~/Desktop/AI-Street-archive/{register,thecortexa}-rollback-20261225/.
- Markets "Watch the story" reads etfs/channelVideos.json (written by ai-street-etf-returns on market days only); refreshed by hand on the Dec 25 holiday for the Santa Rally video.

## 2026-12-30: AI page = AI filmmaking only (user)
- ai.html shows only the ids in brands.json `ai.filmmaking_only` (order kept); add each new filmmaking long there after `ops/ai_feed.py`. AI news, learning guides, Discovery Hour and the Udemy card were removed.
- No Cortexa AI Shorts anywhere (`ai.show_shorts: false`). Rollbacks: ~/Desktop/AI-Street-archive/thecortexa-rollback-20261230{,b}/.

## 2027-01-01: films + AI only (user closed Wall Street Mindset)
- All market content removed: Markets page, screeners, menu item, footer links, WSM brand, market-data routes and origin on E3DH9XXDF3ABWC. Menu = Films · AI. Terms of Use is now `/terms.html`. Share image `cortexa-og-v6.jpg`.
- Old /markets*, /finance*, /etfs/*, /stocks/*, /market-brief/* links 301 to the home page (function redirect-to-cortexa-media).
- cortexalpha.ai + wallstreetmindset.com (E136RWMV6JPH92) no longer redirect: every request gets a plain 404.
- Finance on AWS deleted for good (user: no cost, no backup): 10 Lambdas, 32 schedules, 9 ECR image sets, firewall `vibecoding-waf-protection`, old stock dashboard distribution E3LQACQDBFBYY1, finance logs, and everything in buckets cortexalpha-market-data and ai-street-site-295470186437 (empty buckets kept so nobody else can take the names). Secret perplexity-api-key is removed 2027-01-08. Site rollback: `~/Desktop/AI-Street-archive/thecortexa-rollback-20270101/`.

## 2027-01-01 (later): MOVIES ONLY (user closed Cortexa AI)
- Supersedes the "films + AI" entry above. AI page, Cortexa AI brand, AI videos and the Discovery Hour booking page removed; /ai*, /register, /verify 301 to the home page. Top bar = logo only, no menu links (user). Share image `cortexa-og-v7.jpg`.
- Bookings closed (CONFIG open=false). Kept: unsubscribe.html, Lambda cortexa-discovery, its table (old bookings auto-delete after 90 days) and the mail forwarder.
- Rollback: `~/Desktop/AI-Street-archive/thecortexa-rollback-20270101/films-and-ai/`.
