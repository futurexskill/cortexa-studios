"""Port the market screeners from the retired Cortex Alpha site (../website) into cortexa.media/finance/.
User 2026-12-21: ETF returns, stock screener, popular stocks (and their detail pages) live on cortexa.media; nothing
links to cortexalpha.ai (that domain goes away in 2027); no leveraged/inverse/volatility ETF content.
Run from thecortexa/: python3 ops/port_finance_pages.py   (rewrites finance/*.html; fails loudly if a rule stops matching)."""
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
    s = must(r'<head>', '<head>\n<script src="/finance/no-leverage.js"></script>', s, "shim", count=1)
    s = s.replace('src="/cortex-nav.js"', 'src="/finance/finance-nav.js"')
    s = s.replace('href="/cortex-header.css"', 'href="/finance/cortex-header.css"').replace('href="/cortex-theme.css"', 'href="/finance/cortex-theme.css"')
    s = s.replace(GA_OLD, GA_NEW)
    # icons / manifest
    s = re.sub(r'\s*<link rel="manifest"[^>]*>', "", s)
    for a, b in (("icon-16.png", "favicon-16x16.png"), ("icon-32.png", "favicon-32x32.png"), ("icon-48.png", "favicon-32x32.png"), ("icon-180.png", "apple-touch-icon.png")):
        s = s.replace("/icons/" + a, "/icons/" + b)
    s = s.replace("https://cortexalpha.ai/icons/og-image.png", "https://cortexa.media/branding/cortexa-og-v4.jpg")
    # absolute + internal links
    s = re.sub(r"https://(www\.)?cortexalpha\.ai/(" + LOCAL + r")\.html", r"https://cortexa.media/finance/\2.html", s)
    s = re.sub(r"https://(www\.)?cortexalpha\.ai/?", "https://cortexa.media/finance.html", s)
    s = re.sub(r"""(["'`(])/(""" + LOCAL + r""")\.html""", r"\1/finance/\2.html", s)
    s = re.sub(r"""(["'`])/(market-dashboard|insights|cortex-alpha-10|index)\.html""", r"\1/finance.html", s)
    s = re.sub(r"https://(www\.)?thecortexa\.com/?", "https://cortexa.media/", s)
    # footer: one company line
    s = s.replace('Cortex Alpha · <a href="https://cortexa.media/" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline">A Cortexa brand</a>',
                  '<a href="/" style="color:inherit;text-decoration:underline">Cortexa</a> · <a href="/finance.html" style="color:inherit;text-decoration:underline">Cortexa Finance</a>')
    # brand names
    s = s.replace("CORTEX ALPHA", "CORTEXA FINANCE").replace("Cortex Alpha", "Cortexa Finance").replace("cortexalpha.ai", "cortexa.media")
    # no leveraged-ETF content
    s = s.replace(", leveraged ETF returns", "").replace('"leveraged ETF", ', "")
    if fn == "etf-returns.html":
        s = must(r'\s*<section class="fv"[\s\S]*?</section>(\s*</div>\s*)<script>[\s\S]*?</script>', r"\1", s, "featured videos (TQQQ/SSO)")
        s = must(r'\n\s*leveraged: "Leveraged",\n\s*inverse: "Inverse",', "", s, "category pills lev/inv")
        s = must(r'\n\s*volatility: "Volatility",', "", s, "category pill vol")
    if fn == "terms-of-use.html":   # old brand mailbox goes away with the domain; cortexa.media has no public contact yet (user 2026-12-13)
        s = must(r'\s*<p>If you have any questions about these Terms of Use, please contact us at [^<]*</p>', "", s, "terms contact email")
    bad = re.findall(r"cortexalpha|Cortex Alpha|TQQQ|aidk6iF|8SBLPbmVk44", s)
    if bad:
        sys.exit(f"{fn}: leftovers {sorted(set(bad))}")
    open("finance/" + fn, "w").write(s)
    print(f"finance/{fn}: {len(s):,} chars")


for p in PAGES:
    port(p)
