"""Render the Cortexa hub (index.html) from brands.json + hub.template.html.
Run: python3 build.py   (no dependencies). Edit brands.json, never the generated index.html.
Add a brand: append to "brands" (status active) with a category id; a new category = add to "categories".
Add media (film/AI/tech): append to "showcase"; hero:true puts it in the hero wall."""
import json, html, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ops"))
from nav import inject, inject_footer
nav = lambda h, *a: inject_footer(inject(h, *a))
from urllib.parse import urlparse

R = json.load(open("brands.json"))
C = R["company"]
live = [b for b in R["brands"] if b["status"] == "active"]
byid = {b["id"]: b for b in live}
e = html.escape
PLAY = '<span class="play" aria-hidden="true"><svg viewBox="0 0 10 12"><path d="M0 0l10 6-10 6z"/></svg></span>'

def ext(u):
    return ' target="_blank" rel="noopener"' if u.startswith("http") else ""

def tile(m, eager=False):
    b = byid[m["brand"]]
    if m.get("youtube") and m.get("long"):
        url, data = f'https://www.youtube.com/watch?v={m["youtube"]}', f' data-yt="{e(m["youtube"])}" data-long="1" data-title="{e(m["title"])}"'
    elif m.get("youtube"):
        url, data = f'https://www.youtube.com/shorts/{m["youtube"]}', f' data-yt="{e(m["youtube"])}" data-title="{e(m["title"])}"'
    elif m.get("instagram"):
        url, data = f'https://www.instagram.com/p/{m["instagram"]}/', f' data-ig="{e(m["instagram"])}" data-title="{e(m["title"])}"'
    else:
        url, data = m["url"], ""
    plat = f' · {e(m["platform"])}' if m.get("platform") else ""
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    wide = m.get("long")
    return (f'        <a class="tile{" wide" if wide else ""}" href="{e(url)}"{ext(url)}{data} aria-label="{e(b["name"])}: {e(m["title"])} (play video)">'
            f'<img src="{e(m["poster"])}" alt="" width="{960 if wide else 540}" height="{540 if wide else 960}" {load} decoding="async">{PLAY}'
            f'<span class="meta"><span class="tag">{e(m["kind"])} · {e(b["name"])}{plat}</span><span class="t">{e(m["title"])}</span></span></a>')

def card(b):
    dom = urlparse(b["primary"]["url"]).netloc.replace("www.", "") or "cortexa.media"
    links = [f'<a class="go" href="{e(b["primary"]["url"])}"{ext(b["primary"]["url"])}>{e(b["primary"]["label"])} →</a>']
    if b.get("secondary"):
        links.append(f'<a class="go" href="{e(b["secondary"]["url"])}"{ext(b["secondary"]["url"])}>{e(b["secondary"]["label"])}</a>')
    links += [f'<a class="soc" href="{e(s["url"])}"{ext(s["url"])}>{e(s["label"])}</a>' for s in b.get("socials", [])
              if s["url"] != b["primary"]["url"]]
    return (f'        <article class="card">\n          <div class="cardcat">{e(CAT[b["category"]])}</div>\n          <div class="top"><img src="{e(b["logo"])}" alt="" width="52" height="52" loading="lazy">'
            f'<div><h4>{e(b["name"])}</h4><div class="dom">{e(dom)}</div></div></div>\n'
            f'          <p>{e(b["description"])}</p>\n          <div class="links">{" ".join(links)}</div>\n        </article>')

CAT = {c["id"]: c["title"] for c in R["categories"]}
order = [b for c in R["categories"] for b in live if b["category"] == c["id"]]   # grouped by category, one grid
blocks = ['      <div class="grid">\n' + "\n".join(card(b) for b in order) + "\n      </div>"]

show = [m for m in R["showcase"] if m["brand"] in byid]
hero = [m for m in show if m.get("hero") and not m.get("long")][:5]
longs = [m for m in show if m.get("long")]   # user 2026-12-25: the "Watched by millions" rail shows our long films
stats = "\n".join(f'      <li><b>{e(s["value"].replace("{brand_count}", str(len(live))))}</b><span>{e(s["label"])}</span></li>' for s in R["stats"])

jsonld = {"@context": "https://schema.org", "@type": "Organization", "@id": C["hub"] + "#organization",
          "name": C["name"], "url": C["hub"], "logo": C["hub"] + "branding/cortexa-new-profile.png",
          "description": "Independent digital media and technology company creating original films and AI filmmaking education.", "alternateName": "Cortexa Media",
          "foundingLocation": {"@type": "Place", "name": "Vancouver, British Columbia, Canada"},
          "subOrganization": [{"@type": "Organization", "name": b["name"],
                               "url": b["primary"]["url"] if b["primary"]["url"].startswith("http") else C["hub"]} for b in live],
          "sameAs": sorted({s["url"] for b in live for s in b.get("socials", [])} | {b["primary"]["url"] for b in live if b["primary"]["url"].startswith("http")})}
if C["copyright_name"].rstrip(".").endswith("Inc"):
    jsonld["legalName"] = C["copyright_name"]
email = C.get("contact_email")
if email:
    jsonld["contactPoint"] = {"@type": "ContactPoint", "contactType": "business enquiries", "email": email}

foot = "\n".join(f'      <li><a href="{e(b["primary"]["url"])}"{ext(b["primary"]["url"])}>{e(b["name"])}</a></li>' for b in live)
soc = [x for x in byid["cortexa-films"]["socials"] if x["label"] in ("Instagram", "TikTok", "Facebook")]
films_social = ('    <ul class="soc" aria-label="Cortexa Films on social media"><li>Cortexa Films on</li>' + "".join(
    f'<li><a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["label"])}</a></li>' for x in soc) + "</ul>")
LINE = {"cortexa-films": "Original films, microdramas and series",
        "cortexa-ai": "The art and technology of AI filmmaking",
        "wall-street-mindset": "The market, read daily: data, history and stories"}
sites = "\n".join(
    f'        <a class="site" href="{e(byid[i]["primary"]["url"])}"{ext(byid[i]["primary"]["url"])}><img src="{e(byid[i]["logo"])}" alt="" width="56" height="56">'
    f'<span><span class="n">{e(byid[i]["name"])}</span><span class="d">{e(LINE.get(i, byid[i]["description"]))}</span>'
    f'<span class="u">{e(urlparse(byid[i]["primary"]["url"]).netloc.replace("www.", "") or "cortexa.media" + byid[i]["primary"]["url"].replace(".html", ""))}</span></span><span class="arr" aria-hidden="true">→</span></a>'
    for i in R.get("featured_sites", []) if i in byid)
pre = f'<link rel="preload" as="image" href="{e(hero[0]["poster"])}">' if hero else ""

t = open("hub.template.html").read()
for k, v in {"{{BRANDS}}": "\n".join(blocks), "{{JSONLD}}": json.dumps(jsonld, indent=2, ensure_ascii=False),
             "{{COPYRIGHT}}": e(C["copyright_name"].rstrip(".") + "."), "{{HERO}}": "\n".join(tile(m, i < 2) for i, m in enumerate(hero)),
             "{{RAIL}}": "\n".join(tile(m) for m in (longs or [m for m in show if m not in hero])), "{{STATS}}": stats, "{{SITES}}": sites, "{{PRELOAD}}": pre,
             "{{FOOTER_LINKS}}": foot, "{{FILMS_SOCIAL}}": films_social}.items():
    assert k in ('{{FOOTER_LINKS}}','{{FILMS_SOCIAL}}','{{COPYRIGHT}}') or k in t, k
    t = t.replace(k, v)
assert "{{" not in t
t = t.replace('<html lang="en">', '<html lang="en">\n<!-- GENERATED by build.py from brands.json + hub.template.html. Do not edit by hand. -->', 1)
open("index.html", "w").write(nav(t))
print("index.html:", len(t), "chars;", len(live), "brands;", len(hero), "hero;", len(show), "showcase; contact email:", bool(email))

# ---- finance.html: the daily market read (user 2026-12-21: finance consolidates into cortexa.media) ----
F = R["finance"]
films = [m for m in show if m["brand"] == "cortexa-films" and not m.get("long")][:6]   # no Cortexa AI Shorts (user 2026-12-30)
ft = open("finance.template.html").read()
for k, v in {"{{FILMS}}": "\n".join(tile(m) for m in films), "{{COPYRIGHT}}": e(C["copyright_name"].rstrip(".") + "."),
             "{{FOOTER_LINKS}}": foot, "{{FILMS_SOCIAL}}": films_social, "{{DATA_BASE}}": F["data_base"], "{{SCREENER_BASE}}": F["screener_base"],
             "{{ETF_URL}}": e(F["etf_url"]), "{{STOCK_URL}}": e(F["stock_url"]), "{{POPULAR_URL}}": e(F["popular_url"]),
             "{{WSM_YT}}": e(F["wsm_youtube"]), "{{CAI_URL}}": e(byid["cortexa-ai"]["primary"]["url"]),
             "{{FALLBACK_VIDEOS}}": ",".join(json.dumps(v, ensure_ascii=False).replace("</", "<\\/") for v in F["fallback_videos"])}.items():
    assert k in ft or k in ("{{FOOTER_LINKS}}", "{{FILMS_SOCIAL}}", "{{COPYRIGHT}}", "{{ETF_URL}}", "{{STOCK_URL}}", "{{POPULAR_URL}}"), k  # tool tiles removed 2026-12-21 (sub-bar has them)
    ft = ft.replace(k, v)
assert "{{" not in ft
ft = ft.replace('<html lang="en">', '<html lang="en">\n<!-- GENERATED by build.py from brands.json + finance.template.html. Do not edit by hand. -->', 1)
open("markets.html", "w").write(nav(ft, "markets", "/markets.html"))
print("markets.html:", len(ft), "chars;", len(films), "Cortexa tiles;", len(F["fallback_videos"]), "fallback videos")

# ---- ai.html: what is happening in AI (user 2026-12-21). Videos: ops/ai_feed.py ----
A = R["ai"]
AI_YT = "https://www.youtube.com/@TheCortexaAI"
FEAT = A.get("featured")
longs = [v for v in A["videos"] if not v["short"] and (not FEAT or v["id"] != FEAT["id"])]
if FEAT: longs = [FEAT] + longs
ORDER = A["filmmaking_only"]   # user 2026-12-30: filmmaking videos only
longs = sorted((v for v in longs if v["id"] in ORDER), key=lambda v: ORDER.index(v["id"]))
assert len(longs) == len(ORDER), "a filmmaking video is missing from ai.videos"
shorts = [v for v in A["videos"] if v["short"]][:10]
PL = '<span class="pl"><svg viewBox="0 0 10 12"><path d="M0 0l10 6-10 6z"/></svg></span>'
def when(d):
    import datetime
    return datetime.date.fromisoformat(d).strftime("%b %-d")
def avid(v, big=False):
    q = "maxresdefault" if big else "hqdefault"
    return (f'      <a class="vid{" big" if big else ""}" href="https://youtu.be/{e(v["id"])}" target="_blank" rel="noopener" data-yt="{e(v["id"])}" data-title="{e(v["title"])}">'
            f'<div class="th"><img src="https://i.ytimg.com/vi/{e(v["id"])}/{q}.jpg" onerror="this.onerror=null;this.src=\'https://i.ytimg.com/vi/{e(v["id"])}/hqdefault.jpg\'" alt="" loading="{"eager" if big else "lazy"}">{PL}</div>'
            f'<div class="t">{("<span class=tag>FEATURED</span><br>" if FEAT else "<span class=tag>NEW</span><br>") if big else ""}{e(v["title"])}{('<span class="when">' + when(v["published"]) + '</span>') if v.get("published") else ""}</div></a>')
ss = "\n".join(f'        <a class="sv" href="https://www.youtube.com/shorts/{e(v["id"])}" target="_blank" rel="noopener" data-yt="{e(v["id"])}" data-title="{e(v["title"])}">'
                f'<img src="https://i.ytimg.com/vi/{e(v["id"])}/oar2.jpg" onerror="this.onerror=null;this.src=\'https://i.ytimg.com/vi/{e(v["id"])}/hqdefault.jpg\'" alt="" loading="lazy"><span class="m">{e(v["title"])}</span></a>' for v in shorts)
at = open("ai.template.html").read()
if not A.get("show_shorts"):
    import re
    at, n = re.subn(r"<!--SHORTS-->.*?<!--/SHORTS-->\n", "<!--{{SHORTS}}-->", at, flags=re.S); assert n == 1; shorts, ss = [], "no shorts"
def plsec(p):
    vids = "\n".join(avid(dict(v, published="")) for v in p["videos"])
    return (f'  <section class="sec">\n    <div class="wrap">\n      <div class="sh"><h2>{e(p["title"])}</h2><a class="s" href="https://www.youtube.com/playlist?list={e(p["id"])}" target="_blank" rel="noopener">Open the playlist →</a></div>\n'
            f'      <p class="plx"><b>{e(p["sub"])}</b> · {e(p["text"])}</p>\n      <div class="rail vids">\n{vids}\n      </div>\n    </div>\n  </section>\n')
pls = "\n".join(plsec(p) for p in A.get("playlists", []))
for k, v in {"{{LATEST}}": avid(longs[0], True), "{{RAIL}}": "\n".join(avid(v) for v in longs[1:8]), "{{SHORTS}}": ss,
             "{{AI_YT}}": AI_YT, "{{AI_DESC}}": e(byid["cortexa-ai"]["long_description"]), "{{AI_LD}}": json.dumps({"@context": "https://schema.org", "@type": "Organization", "@id": C["hub"] + "ai.html#cortexa-ai", "name": "Cortexa AI", "slogan": byid["cortexa-ai"]["tagline"], "description": byid["cortexa-ai"]["long_description"], "url": C["hub"] + "ai.html", "sameAs": [AI_YT], "knowsAbout": ["AI filmmaking", "AI video generation", "AI image generation", "Character consistency", "Cinematic storytelling", "AI voice generation", "Film production workflows"], "parentOrganization": {"@type": "Organization", "@id": C["hub"] + "#organization", "name": "Cortexa Media"}}, indent=2), "{{PLAYLIST}}": e(A["playlist"]), "{{MADE}}": "\n".join(avid({"id": m["youtube"], "title": m["title"]}) for m in show if m.get("long") and m["brand"] == "cortexa-films"),
             "{{COPYRIGHT}}": e(C["copyright_name"].rstrip(".") + "."), "{{FOOTER_LINKS}}": foot, "{{FILMS_SOCIAL}}": films_social}.items():
    assert k in ('{{FOOTER_LINKS}}','{{FILMS_SOCIAL}}','{{COPYRIGHT}}') or k in at, k
    at = at.replace(k, v)
assert "{{" not in at
at = at.replace('<html lang="en">', '<html lang="en">\n<!-- GENERATED by build.py from brands.json + ai.template.html. Do not edit by hand. -->', 1)
open("ai.html", "w").write(nav(at, "ai"))
print("ai.html:", len(at), "chars;", len(longs), "long,", len(shorts), "shorts")
