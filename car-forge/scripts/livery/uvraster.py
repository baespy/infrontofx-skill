"""rasterize uvpos.py output into texel maps at size S:
  <out>.npz: obj (int16, -1 = no island), pos (float32 xyz car space), nrm (float32), names
  <out>_panels.png: islands coloured per object with edges, for the painter.
python uvraster.py <pos.json> <out_prefix> [S=2048]"""
import json, sys
import numpy as np
from PIL import Image, ImageDraw

js, out = sys.argv[1:3]
S = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
R = json.load(open(js))
names = sorted({r[1] for r in R})
obj = np.full((S, S), -1, np.int16)
pos = np.zeros((S, S, 3), np.float32)
nrm = np.zeros((S, S, 3), np.float32)
shared = np.zeros((S, S), bool)  # texel painted by two parts or two car sides (mirrored / stacked UV): no text there
for _, name, uv, xyz, n in R:
    oi = names.index(name)
    P = np.array([(u * S, (1 - v) * S) for u, v in uv], np.float64)
    X = np.array(xyz, np.float64)
    for k in range(1, len(P) - 1):  # fan triangulation
        a, b, c = P[0], P[k], P[k + 1]
        xa, xb, xc = X[0], X[k], X[k + 1]
        x0, x1 = int(max(0, np.floor(min(a[0], b[0], c[0])))), int(min(S - 1, np.ceil(max(a[0], b[0], c[0]))))
        y0, y1 = int(max(0, np.floor(min(a[1], b[1], c[1])))), int(min(S - 1, np.ceil(max(a[1], b[1], c[1]))))
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        yy, xx = np.nonzero(m)
        yy += y0; xx += x0
        P3 = (w0[m, None] * xa + w1[m, None] * xb + w2[m, None] * xc)
        prev = obj[yy, xx]
        clash = (prev >= 0) & ((prev != oi) | (np.linalg.norm(pos[yy, xx] - P3, axis=1) > 0.05))
        shared[yy[clash], xx[clash]] = True
        obj[yy, xx] = oi
        pos[yy, xx] = P3
        nrm[yy, xx] = n
np.savez_compressed(out + ".npz", obj=obj, pos=pos, nrm=nrm, shared=shared, names=np.array(names))
pal = np.array([[230, 25, 75], [60, 180, 75], [255, 225, 25], [0, 130, 200], [245, 130, 48], [145, 30, 180], [70, 240, 240],
                [240, 50, 230], [210, 245, 60], [250, 190, 212], [0, 128, 128], [220, 190, 255], [170, 110, 40], [128, 0, 0]], np.uint8)
img = np.zeros((S, S, 3), np.uint8)
for i in range(len(names)):
    img[obj == i] = pal[i % len(pal)]
im = Image.fromarray(img)
d = ImageDraw.Draw(im)
for i, nm in enumerate(names):
    ys, xs = np.nonzero(obj == i)
    if len(xs):
        d.text((int(np.median(xs)), int(np.median(ys))), nm, fill=(0, 0, 0))
im.save(out + "_panels.png")
print("RASTER", S, {nm: int((obj == i).sum()) for i, nm in enumerate(names)})
print("SHARED", {nm: round(float((shared & (obj == i)).sum()) / max(1, int((obj == i).sum())), 3) for i, nm in enumerate(names) if (shared & (obj == i)).any()})
