"""Make a new car's own texture dictionary: <name>_interior (charcoal leather grain with stitched panels) and
<name>_lights (lens zones: top-left white headlight, top-right red tail/brake, bottom-left amber indicator, bottom-right
white reversing; car_build.LIGHT_UV maps each light into its quadrant). Everything else comes from vehshare.

    python -I car_textures.py <name> <out dir> [--size 512] [--interior <png>] [--lights <png>]

Writes <out>/<name>_interior.png/.dds, <out>/<name>_lights.png/.dds, <out>/<name>.ytd.xml and <out>/<name>.ytd
(CodeWalker through prop pipeline cw.ps1), then reads the ytd back and checks both textures and their mip chains.
Pass your own PNGs to replace the generated ones (same names in the ytd).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
# textures.py and cw.ps1 come from the prop pipeline installed beside this one
PROP = os.environ.get("PROP_SCRIPTS") or os.path.join(HERE, "..", "..", "prop-forge", "pipeline", "scripts")
if not os.path.isfile(os.path.join(PROP, "textures.py")):
    sys.exit("prop pipeline scripts not found in %s: copy that skill beside this one or set PROP_SCRIPTS" % PROP)
sys.path.insert(0, PROP)
from textures import write_dds  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("out")
ap.add_argument("--size", type=int, default=512)
ap.add_argument("--interior")
ap.add_argument("--lights")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
N, S = a.name.lower(), a.size
rng = np.random.default_rng(347)


def interior(path):
    n = rng.normal(0, 1, (S, S))
    img = Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.2))
    g = np.asarray(img, dtype=float) / 255.0
    base = 0.16 + 0.05 * (g - 0.5)
    yy, xx = np.mgrid[0:S, 0:S]
    base = np.where(((xx % (S // 4)) < 2) | ((yy % (S // 4)) < 2), 0.30, base)
    Image.fromarray((np.clip(np.stack([base, base * 0.97, base * 0.95], -1), 0, 1) * 255).astype("uint8")).save(path)


def lights(path):
    h = S // 2
    L = np.zeros((S, S, 3))
    zones = {(0, 0): (0.95, 0.96, 1.0), (0, 1): (0.85, 0.05, 0.04), (1, 0): (1.0, 0.55, 0.05), (1, 1): (0.92, 0.92, 0.92)}
    ribs = 0.85 + 0.15 * np.cos(np.mgrid[0:h, 0:h][1] / h * np.pi * 24) ** 2
    for (r, c), col in zones.items():
        L[r * h:(r + 1) * h, c * h:(c + 1) * h] = np.ones((h, h, 3)) * col * ribs[..., None]
    Image.fromarray((np.clip(L, 0, 1) * 255).astype("uint8")).save(path)


items = []
for kind, maker, given in (("interior", interior, a.interior), ("lights", lights, a.lights)):
    png = os.path.join(a.out, "%s_%s.png" % (N, kind))
    if given:
        shutil.copy2(given, png)
    else:
        maker(png)
    info = write_dds(png, os.path.join(a.out, "%s_%s.dds" % (N, kind)), S)
    items.append(info)
xml = ['<?xml version="1.0" encoding="UTF-8"?>', "<TextureDictionary>"]
for it in items:
    nm = it["file"][:-4]
    xml.append('  <Item><Name>%s</Name><FileName>%s</FileName><Width value="%d" /><Height value="%d" /><MipLevels value="%d" />'
               '<Format>D3DFMT_%s</Format><Usage>DIFFUSE</Usage><UsageFlags>NOT_HALF, X4</UsageFlags><ExtraFlags value="0" /></Item>'
               % (nm, it["file"], it["size"][0], it["size"][1], it["mips"], it["format"]))
xml.append("</TextureDictionary>")
open(os.path.join(a.out, N + ".ytd.xml"), "w", encoding="utf-8").write("\n".join(xml) + "\n")
cw = [shutil.which('powershell') or shutil.which('pwsh') or 'powershell', "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(PROP, "cw.ps1")]
subprocess.run(cw + ["frombin", os.path.join(a.out, N + ".ytd.xml"), os.path.join(a.out, N + ".ytd")], check=True, capture_output=True)
rb = os.path.join(a.out, "readback")
subprocess.run(cw + ["toxml", os.path.join(a.out, N + ".ytd"), rb], check=True, capture_output=True)
back = open(os.path.join(rb, N + ".ytd.xml"), encoding="utf-8").read()
names = sorted(re.findall(r"<Name>([^<]+)</Name>", back))
mips = re.findall(r'<MipLevels value="(\d+)"', back)
ok = names == sorted(it["file"][:-4] for it in items) and all(int(m) > 1 for m in mips)
print("TEXTURES %s ytd %s textures %s mips %s" % ("ok" if ok else "FAIL", os.path.join(a.out, N + ".ytd"), names, mips))
sys.exit(0 if ok else 1)
