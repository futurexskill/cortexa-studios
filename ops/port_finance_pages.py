"""Port the market screeners from the retired Cortex Alpha site (../website) into cortexa.media/markets/.
User 2026-12-21: ETF returns, stock screener, popular stocks (and their detail pages) live on cortexa.media; nothing
links to cortexalpha.ai (that domain goes away in 2027); every ETF is listed (leveraged included) but leveraged funds are never highlighted in a card or featured video.
Run from thecortexa/: python3 ops/port_finance_pages.py   (rewrites markets/*.html; fails loudly if a rule stops matching)."""
import re, sys

SRC = "../website/"
PAGES = ["etf-returns.html", "etf.html", "stocks.html", "popular-stocks.html", "stock.html", "terms-of-use.html"]
LOCAL = "etf-returns|etf|stocks|stock|popular-stocks|terms-of-use"
GA_OLD, GA_NEW = "G-4NXSN8NDQZ", "G-E60LZQXRPR"


def must(pat, rep, s, name, flags=0, count=0):
    new, n = re.subn(pat, rep, s, count=count, flags=flags)
    if not n:
        sys.exit(f"rule '{name}' matched nothing")
    return new


def port(fn):
    s = open(SRC + fn).read()
    # shared header/theme -> Cortexa copies; the leveraged-data shim runs before every page script
    s = must(r'<head>', '<head>\n<script src="/markets/finance-data.js"></script>', s, "shim", count=1)
    s = must(r'\s*<script src="/cortex-nav.js"[^>]*></script>', "", s, "old nav script")   # shared menu: ops/nav.py
    s = s.replace('href="/cortex-header.css"', 'href="/markets/cortex-header.css"').replace('href="/cortex-theme.css"', 'href="/markets/cortex-theme.css"')
    s = s.replace(GA_OLD, GA_NEW)
    # icons / manifest
    s = re.sub(r'\s*<link rel="manifest"[^>]*>', "", s)
    for a, b in (("icon-16.png", "favicon-16x16.png"), ("icon-32.png", "favicon-32x32.png"), ("icon-48.png", "favicon-32x32.png"), ("icon-180.png", "apple-touch-icon.png")):
        s = s.replace("/icons/" + a, "/icons/" + b)
    s = s.replace("https://cortexalpha.ai/icons/og-image.png", "https://cortexa.media/branding/cortexa-og-v4.jpg")
    # absolute + internal links
    s = re.sub(r"https://(www\.)?cortexalpha\.ai/(" + LOCAL + r")\.html", r"https://cortexa.media/markets/\2.html", s)
    s = re.sub(r"https://(www\.)?cortexalpha\.ai/?", "https://cortexa.media/markets.html", s)
    s = re.sub(r"""(["'`(])/(""" + LOCAL + r""")\.html""", r"\1/markets/\2.html", s)
    s = re.sub(r"""(["'`])/(market-dashboard|insights|cortex-alpha-10|index)\.html""", r"\1/markets.html", s)
    s = re.sub(r"https://(www\.)?thecortexa\.com/?", "https://cortexa.media/", s)
    # footer: one company line
    s = s.replace('Cortex Alpha · <a href="https://cortexa.media/" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">A Cortexa brand</a>',
                  '<a href="/" style="color:inherit;text-decoration:underline">Cortexa</a> · <a href="/markets.html" style="color:inherit;text-decoration:underline">Cortexa Finance</a><br>Cortexa Films on <a href="https://www.instagram.com/cortexafilms/" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">Instagram</a> · <a href="https://www.tiktok.com/@cortexafilms" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">TikTok</a> · <a href="https://www.facebook.com/p/Cortexa-Films-61596012118510/" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">Facebook</a>')
    # old per-page footer -> only the data note; the shared Cortexa footer (ops/nav.py) is added after </body> handling
    s = must(r'<div class="footer">\s*(Market data may be delayed[^<]*)?(?:<br>)?\s*<div style="margin-top:10px;">[\s\S]*?</div>[\s\S]*?</div>',
             lambda m: '<div class="footer">' + (m.group(1) or "").strip() + "</div>" if m.group(1) else "", s, "old footer")
    # brand names
    s = s.replace("CORTEX ALPHA", "CORTEXA FINANCE").replace("Cortex Alpha", "Cortexa Finance").replace("cortexalpha.ai", "cortexa.media")
    # leveraged ETFs stay listed, never featured
    if fn == "etf-returns.html":
        s = must(r'\s*<section class="fv"[\s\S]*?</section>(\s*</div>\s*)<script>[\s\S]*?</script>', r"\1", s, "featured videos (TQQQ/SSO)")
    if fn == "terms-of-use.html":   # old brand mailbox goes away with the domain; cortexa.media has no public contact yet (user 2026-12-13)
        s = must(r'\s*<p>If you have any questions about these Terms of Use, please contact us at [^<]*</p>', "", s, "terms contact email")
    bad = re.findall(r"cortexalpha|Cortex Alpha|aidk6iF|8SBLPbmVk44", s)
    if bad:
        sys.exit(f"{fn}: leftovers {sorted(set(bad))}")
    open("markets/" + fn, "w").write(s)
    print(f"markets/{fn}: {len(s):,} chars")


for p in PAGES:
    port(p)
import subprocess; subprocess.check_call([sys.executable, "ops/nav.py"])
