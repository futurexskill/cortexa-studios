"""One top menu for every cortexa.media page (user 2026-12-21): Cortexa logo (home), Markets, AI, the same links on phones
(no burger, user 2026-12-21). Markets pages also get a slim sub-bar for the finance tools.
build.py calls inject() on index.html + finance.html; static pages: python3 ops/nav.py (from thecortexa/)."""
import re, sys

AI_URL = "/ai.html"
SUB = [("/finance.html", "Market Read"), ("/finance/etf-returns.html", "ETF Returns"),
       ("/finance/stocks.html", "Stock Screener"), ("/finance/popular-stocks.html", "Popular Stocks")]
STATIC = {"privacy.html": None, "register.html": None, "unsubscribe.html": None, "verify.html": None,
          "finance/etf-returns.html": "/finance/etf-returns.html", "finance/etf.html": "/finance/etf-returns.html",
          "finance/stocks.html": "/finance/stocks.html", "finance/stock.html": "/finance/stocks.html",
          "finance/popular-stocks.html": "/finance/popular-stocks.html", "finance/terms-of-use.html": "markets"}

CSS = """<style id="cxn-css">
.cxn{position:sticky;top:0;z-index:90;background:rgba(7,8,11,.9);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border-bottom:1px solid rgba(255,255,255,.09);font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif}
.cxn *{box-sizing:border-box}
.cxn .cxn-bar{width:min(1200px,100% - 40px);margin:0 auto;height:64px;display:flex;align-items:center;justify-content:space-between;gap:16px}
.cxn .cxn-logo{display:flex;align-items:center;gap:10px;color:#f3f1ec!important;text-decoration:none!important;font-weight:800;letter-spacing:.18em;font-size:15px;line-height:1}
.cxn .cxn-logo img{width:38px;height:38px;display:block}
.cxn .cxn-links{display:flex;gap:6px;list-style:none;margin:0;padding:0}
.cxn .cxn-links a{display:block;padding:8px 16px;border-radius:999px;font-size:14.5px;font-weight:600;color:#b4b3ba!important;text-decoration:none!important}
.cxn .cxn-links a:hover{color:#f3f1ec!important;background:rgba(255,255,255,.06)}
.cxn .cxn-links a.on{color:#f3f1ec!important;background:rgba(233,184,114,.14)}
.cxn .cxn-burger{display:none;width:42px;height:42px;border:1px solid rgba(255,255,255,.16);border-radius:10px;background:transparent;cursor:pointer;padding:0;align-items:center;justify-content:center;flex-direction:column;gap:5px}
.cxn .cxn-burger span{display:block;width:18px;height:2px;background:#f3f1ec;border-radius:1px;transition:transform .2s,opacity .2s}
.cxn.open .cxn-burger span:nth-child(1){transform:translateY(7px) rotate(45deg)}
.cxn.open .cxn-burger span:nth-child(2){opacity:0}
.cxn.open .cxn-burger span:nth-child(3){transform:translateY(-7px) rotate(-45deg)}
.cxn .cxn-menu{display:none;border-top:1px solid rgba(255,255,255,.09);padding:8px 20px 14px}
.cxn.open .cxn-menu{display:block}
.cxn .cxn-menu a{display:block;padding:13px 6px;font-size:16px;font-weight:600;color:#f3f1ec!important;text-decoration:none!important;border-bottom:1px solid rgba(255,255,255,.06)}
.cxn .cxn-menu a:last-child{border-bottom:0}
.cxn .cxn-menu a.on{color:#e9b872!important}
.cxn .cxn-sub{border-top:1px solid rgba(255,255,255,.06)}
.cxn .cxn-sub div{width:min(1200px,100% - 40px);margin:0 auto;display:flex;gap:4px;overflow-x:auto;scrollbar-width:none;height:44px;align-items:center}
.cxn .cxn-sub div::-webkit-scrollbar{display:none}
.cxn .cxn-sub a{white-space:nowrap;padding:6px 12px;border-radius:8px;font-size:13px;font-weight:600;color:#8b8a93!important;text-decoration:none!important}
.cxn .cxn-sub a:hover{color:#f3f1ec!important}
.cxn .cxn-sub a.on{color:#e9b872!important;background:rgba(233,184,114,.1)}
.cxn a:focus-visible,.cxn button:focus-visible{outline:2px solid #e9b872;outline-offset:2px}
@media (max-width:640px){.cxn .cxn-bar{width:calc(100% - 28px);height:58px;gap:10px}.cxn .cxn-logo{gap:8px;letter-spacing:.14em;font-size:14px}.cxn .cxn-logo img{width:32px;height:32px}.cxn .cxn-links{gap:2px}.cxn .cxn-links a{padding:8px 12px;font-size:14.5px}.cxn .cxn-sub div{width:calc(100% - 28px)}}
@media (max-width:640px){.cxn .cxn-sub a.cxn-desk{display:none}}
@media (max-width:350px){.cxn .cxn-logo span{display:none}}
@media (min-width:641px){.cxn .cxn-menu{display:none!important}}
html{scroll-padding-top:84px}
</style>"""

JS = """<script>(function(){var h=document.getElementById("cxn"),b=h.querySelector(".cxn-burger");
b.addEventListener("click",function(){var o=!h.classList.contains("open");h.classList.toggle("open",o);b.setAttribute("aria-expanded",o?"true":"false");});
document.addEventListener("keydown",function(e){if(e.key==="Escape"){h.classList.remove("open");b.setAttribute("aria-expanded","false");}});})();</script>"""


def header(section=None, sub=None):
    """section: 'markets', 'ai' or None; sub: the path of the finance tool to mark (Markets pages only)."""
    m = ' class="on" aria-current="page"' if section == "markets" else ""
    a = ' class="on" aria-current="page"' if section == "ai" else ""
    items = [("/", "Cortexa", ""), ("/finance.html", "Markets", m), (AI_URL, "AI", a)]
    ext = lambda u: ' target="_blank" rel="noopener"' if u.startswith("http") else ""
    top = "".join(f'<li><a href="{u}"{c}{ext(u)}>{t}</a></li>' for u, t, c in items[1:])
    menu = "".join(f'<a href="{u}"{c}{ext(u)}>{t}</a>' for u, t, c in items)
    subbar = ""
    if section == "markets":
        subbar = '<nav class="cxn-sub" aria-label="Markets"><div>' + "".join(
            f'<a href="{u}"{" aria-current=\"page\"" if u == sub else ""} class="{"on " if u == sub else ""}{"cxn-desk" if u == "/finance.html" else ""}">{t}</a>' for u, t in SUB) + "</div></nav>"
    pad = "<style>html{scroll-padding-top:128px}</style>" if section == "markets" else ""
    return ("<!--CXNAV-->" + CSS + pad +
            '<header class="cxn" id="cxn"><div class="cxn-bar">'
            '<a class="cxn-logo" href="/" aria-label="Cortexa home"><img src="/branding/cortexa-mark.webp" alt="" width="38" height="38"><span>CORTEXA</span></a>'
            f'<nav aria-label="Main"><ul class="cxn-links">{top}</ul></nav>'
            f'</div>{subbar}</header>' + "<!--/CXNAV-->")


def inject(html, section=None, sub=None):
    block = header(section, sub)
    if "<!--CXNAV-->" in html:
        return re.sub(r"<!--CXNAV-->[\s\S]*?<!--/CXNAV-->", lambda _: block, html, count=1)
    new, n = re.subn(r"(<body[^>]*>)", lambda mm: mm.group(1) + "\n" + block, html, count=1)
    if not n:
        sys.exit("no <body> to put the menu in")
    return new


if __name__ == "__main__":
    for fn, sub in STATIC.items():
        s = open(fn).read()
        sec = "markets" if fn.startswith("finance/") else None
        open(fn, "w").write(inject(s, sec, sub if sub and sub.startswith("/") else None))
        print("menu:", fn)
