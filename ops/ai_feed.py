"""Refresh the Cortexa AI page's video list from the channel's public feed (public videos only; unlisted never appear).
Run before build.py: python3 ops/ai_feed.py && python3 build.py   (writes brands.json "ai"."videos")."""
import json, re, urllib.request, html
CH = "UCeHrp6yAcxSQBI2xjM97Ixg"   # @TheCortexaAI
x = urllib.request.urlopen(f"https://www.youtube.com/feeds/videos.xml?channel_id={CH}", timeout=20).read().decode()
vids = []
for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
    link = re.search(r'<link rel="alternate" href="(.*?)"', e).group(1)
    vids.append({"id": re.search(r"<yt:videoId>(.*?)<", e).group(1), "title": html.unescape(re.search(r"<title>(.*?)</title>", e).group(1)),
                 "published": re.search(r"<published>(.*?)<", e).group(1)[:10], "short": "/shorts/" in link})
R = json.load(open("brands.json"))
R.setdefault("ai", {})["videos"] = vids
json.dump(R, open("brands.json", "w"), indent=2, ensure_ascii=False); open("brands.json", "a").write("\n")
print(len(vids), "videos;", sum(not v["short"] for v in vids), "long")
