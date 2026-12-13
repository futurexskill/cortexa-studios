"""Header mark: the Cortexa globe without the wordmark (it is unreadable at 40 px and the name stands next to it).
Run: python3 make_mark.py -> branding/cortexa-mark.webp (needs Pillow + numpy)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

im = Image.open("branding/cortexa-new-profile.png").convert("RGB")
w = im.size[0]
a = np.asarray(im).astype(float)
# wordmark band -> the star texture right above it, feathered
y0, y1, x0, x1 = (int(w * v) for v in (.452, .582, .115, .915))
h = y1 - y0
src = a.copy()
src[y0:y1] = a[y0 - h:y0][::-1]
m = Image.new("L", (w, w), 0)
ImageDraw.Draw(m).rectangle((x0, y0, x1, y1), fill=255)
m = np.asarray(m.filter(ImageFilter.GaussianBlur(w * .008))).astype(float)[..., None] / 255
a = a * (1 - m) + src * m
# brighter, with a soft glow so the ring reads when small
a = 255 * (np.clip(a / 255, 0, 1) ** .72)
b = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
g = np.asarray(b.filter(ImageFilter.GaussianBlur(w * .012))).astype(float)
a = np.clip(np.asarray(b).astype(float) * 1.15 + g * .75, 0, 255)
b = Image.fromarray(a.astype(np.uint8))
cx, cy, r = w * .505, w * .49, w * .455
b = b.crop((int(cx - r), int(cy - r), int(cx + r), int(cy + r))).convert("RGBA")
n = min(b.size)
b = b.resize((n, n), Image.LANCZOS)
k = Image.new("L", (n, n), 0)
ImageDraw.Draw(k).ellipse((n * .02, n * .02, n * .98, n * .98), fill=255)
b.putalpha(k.filter(ImageFilter.GaussianBlur(n * .012)))
b.resize((160, 160), Image.LANCZOS).save("branding/cortexa-mark.webp", quality=94)
