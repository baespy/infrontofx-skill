# Review sheet: 6 renders (fl, rr, side, rside, front, top) + optional reference image, with a header.
#   python livery_sheet.py <render prefix> <out.jpg> <title> [reference.jpg] [reference caption]      font: LIVERY_FONT=<ttf>
import os
import sys
if len(sys.argv) < 4 or sys.argv[1] in ("-h", "--help"):
    sys.exit("usage: livery_sheet.py <render prefix> <out.jpg> <title> [reference.jpg] [reference caption]")
from PIL import Image, ImageDraw, ImageFont
pre, out, title = sys.argv[1:4]; ref = sys.argv[4] if len(sys.argv) > 4 else None
F = ImageFont.truetype(os.environ.get("LIVERY_FONT") or "C:/Windows/Fonts/arialbd.ttf", 34)
views = ["fl", "rr", "side", "rside", "front", "top"]
W, H = 960, 600
cols = 3; rows = 2 + (1 if ref else 0)
s = Image.new("RGB", (W * cols, 60 + H * rows), (24, 26, 30)); d = ImageDraw.Draw(s)
d.text((20, 12), title, font=F, fill=(255, 140, 26))
for i, v in enumerate(views):
    im = Image.open(f"{pre}_{v}.png").convert("RGB").resize((W, H))
    if v == "top": im = im.rotate(180)  # front of the car up
    s.paste(im, ((i % cols) * W, 60 + (i // cols) * H)); d.text(((i % cols) * W + 12, 60 + (i // cols) * H + 8), v, font=F, fill=(20, 20, 20))
if ref:
    r = Image.open(ref).convert("RGB"); r = r.resize((int(H * r.width / r.height), H))
    s.paste(r, (0, 60 + 2 * H)); d.text((12 + r.width, 60 + 2 * H + 8), sys.argv[5] if len(sys.argv) > 5 else "reference", font=F, fill=(200, 200, 200))
s.save(out, quality=90)
