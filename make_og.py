"""Share image (Open Graph / X) for cortexa.media: headline + the hero's film and AI posters.
Run: python3 make_og.py  -> branding/cortexa-og-v4.jpg (1200x630)."""
import json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1200, 630
BG, TEXT, DIM, ACC = (7, 8, 11), (243, 241, 236), (180, 179, 186), (233, 184, 114)
HN = "/System/Library/Fonts/HelveticaNeue.ttc"
f = lambda size, idx: ImageFont.truetype(HN, size, index=idx)   # idx 1 = bold, 0 = regular
im = Image.new("RGB", (W, H), BG)

# soft warm glow behind the posters
glow = Image.new("L", (W, H), 0)
ImageDraw.Draw(glow).ellipse((620, 80, 1260, 640), fill=60)
im.paste(Image.new("RGB", (W, H), (233, 184, 114)), mask=glow.filter(ImageFilter.GaussianBlur(120)).point(lambda v: v // 3))

# posters: film / AI / film
R = json.load(open("brands.json"))
hero = [m for m in R["showcase"] if m.get("hero")]
pick = [hero[0], next(m for m in hero if m["kind"] == "AI"), [m for m in hero if m["kind"] != "AI"][-1]]   # film / AI / last film
pw, ph = 168, 299
x0, y0 = 600, 150
for i, m in enumerate(pick):
    p = Image.open("." + m["poster"]).convert("RGB").resize((pw, ph), Image.LANCZOS)
    mask = Image.new("L", (pw, ph), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw - 1, ph - 1), 14, fill=255)
    y = y0 + (36 if i == 1 else 0)
    im.paste(p, (x0 + i * (pw + 16), y), mask)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x0 + i * (pw + 16), y, x0 + i * (pw + 16) + pw - 1, y + ph - 1), 14, outline=(60, 60, 66), width=1)
    d.text((x0 + i * (pw + 16), y + ph + 12), m["kind"].upper(), font=f(15, 1), fill=ACC)

d = ImageDraw.Draw(im)
d.text((72, 92), "C O R T E X A", font=f(24, 1), fill=TEXT)
d.text((72, 168), "Stories.", font=f(72, 1), fill=TEXT)
d.text((72, 246), "Knowledge.", font=f(72, 1), fill=TEXT)
d.text((72, 324), "Intelligence.", font=f(72, 1), fill=TEXT)
d.text((74, 432), "Independent digital media & technology", font=f(24, 0), fill=DIM)
d.text((74, 466), "Films  ·  Artificial intelligence", font=f(24, 0), fill=DIM)
d.text((74, 540), "cortexa.media", font=f(20, 1), fill=ACC)
im.save("branding/cortexa-og-v4.jpg", quality=88)
print("branding/cortexa-og-v4.jpg", im.size)
