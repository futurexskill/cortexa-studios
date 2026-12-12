"""Render the Cortexa hub (index.html) from brands.json + hub.template.html.
Run: python3 build.py   (no dependencies). Edit brands.json, never the generated index.html.
Add a brand: append to "brands" (status active) with a category id; a new category = add to "categories".
Add media (film/finance/AI/tech): append to "showcase"; hero:true puts it in the hero wall."""
import json, html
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
    if m.get("youtube"):
        url, data = f'https://www.youtube.com/shorts/{m["youtube"]}', f' data-yt="{e(m["youtube"])}" data-title="{e(m["title"])}"'
    elif m.get("instagram"):
        url, data = f'https://www.instagram.com/p/{m["instagram"]}/', f' data-ig="{e(m["instagram"])}" data-title="{e(m["title"])}"'
    else:
        url, data = m["url"], ""
    plat = f' · {e(m["platform"])}' if m.get("platform") else ""
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return (f'        <a class="tile" href="{e(url)}"{ext(url)}{data} aria-label="{e(b["name"])}: {e(m["title"])} (play video)">'
            f'<img src="{e(m["poster"])}" alt="" width="540" height="960" {load} decoding="async">{PLAY}'
            f'<span class="meta"><span class="tag">{e(m["kind"])} · {e(b["name"])}{plat}</span><span class="t">{e(m["title"])}</span></span></a>')

def card(b):
    dom = urlparse(b["primary"]["url"]).netloc.replace("www.", "") or "thecortexa.com"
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
hero = [m for m in show if m.get("hero")][:5]
stats = "\n".join(f'      <li><b>{e(s["value"].replace("{brand_count}", str(len(live))))}</b><span>{e(s["label"])}</span></li>' for s in R["stats"])

jsonld = {"@context": "https://schema.org", "@type": "Organization", "@id": C["hub"] + "#organization",
          "name": C["name"], "url": C["hub"], "logo": C["hub"] + "branding/cortexa-new-profile.png",
          "description": "Independent digital media and technology company creating original entertainment, practical education and data-driven financial intelligence.",
          "foundingLocation": {"@type": "Place", "name": "Vancouver, British Columbia, Canada"},
          "subOrganization": [{"@type": "Organization", "name": b["name"],
                               "url": b["primary"]["url"] if b["primary"]["url"].startswith("http") else C["hub"]} for b in live],
          "sameAs": sorted({s["url"] for b in live for s in b.get("socials", [])} | {b["primary"]["url"] for b in live if b["primary"]["url"].startswith("http")})}
if C["copyright_name"].rstrip(".").endswith("Inc"):
    jsonld["legalName"] = C["copyright_name"]
email = C.get("contact_email")
if email:
    jsonld["contactPoint"] = {"@type": "ContactPoint", "contactType": "business enquiries", "email": email}

topics = "\n".join(f'        <li><strong>{e(x["title"])}</strong><span>{e(x["text"])}</span></li>' for x in C["contact_topics"])
contact_text = (f'For collaborations and brand partnerships, write to us at <a href="mailto:{e(email)}?subject=Partnership%20enquiry">{e(email)}</a>.'
                if email else "For collaborations and brand partnerships, reach out through any of our brand channels.")
subject = "Partnership%20enquiry"
close = f'<p class="close">{e(C["contact_close"])}</p>\n        ' if C.get("contact_close") else ""
contact_btn = (close + f'<p class="mail"><a class="btn primary" href="mailto:{e(email)}?subject={subject}">{e(C["contact_button"])}</a>'
               f'<a class="addr" href="mailto:{e(email)}">{e(email)}</a></p>') if email else close

foot = "\n".join(f'      <li><a href="{e(b["primary"]["url"])}"{ext(b["primary"]["url"])}>{e(b["name"])}</a></li>' for b in live)
LINE = {"futurexskills": "AI engineering, data and cloud courses with hands-on labs",
        "cortex-alpha": "Market dashboards, ETF and stock research tools"}
sites = "\n".join(
    f'        <a class="site" href="{e(byid[i]["primary"]["url"])}"{ext(byid[i]["primary"]["url"])}><img src="{e(byid[i]["logo"])}" alt="" width="56" height="56">'
    f'<span><span class="n">{e(byid[i]["name"])}</span><span class="d">{e(LINE.get(i, byid[i]["description"]))}</span>'
    f'<span class="u">{e(urlparse(byid[i]["primary"]["url"]).netloc.replace("www.", ""))}</span></span><span class="arr" aria-hidden="true">→</span></a>'
    for i in R.get("featured_sites", []) if i in byid)
pre = f'<link rel="preload" as="image" href="{e(hero[0]["poster"])}">' if hero else ""

t = open("hub.template.html").read()
for k, v in {"{{BRANDS}}": "\n".join(blocks), "{{JSONLD}}": json.dumps(jsonld, indent=2, ensure_ascii=False),
             "{{COPYRIGHT}}": e(C["copyright_name"].rstrip(".") + "."), "{{HERO}}": "\n".join(tile(m, i < 2) for i, m in enumerate(hero)),
             "{{RAIL}}": "\n".join(tile(m) for m in show if m not in hero), "{{STATS}}": stats, "{{SITES}}": sites, "{{PRELOAD}}": pre,
             "{{CONTACT_TEXT}}": contact_text, "{{FOOTER_LINKS}}": foot}.items():
    assert k in t, k
    t = t.replace(k, v)
assert "{{" not in t
t = t.replace('<html lang="en">', '<html lang="en">\n<!-- GENERATED by build.py from brands.json + hub.template.html. Do not edit by hand. -->', 1)
open("index.html", "w").write(t)
print("index.html:", len(t), "chars;", len(live), "brands;", len(hero), "hero;", len(show), "showcase; contact email:", bool(email))
