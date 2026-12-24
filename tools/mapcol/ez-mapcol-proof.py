"""walkproof.py <ybn dump xml> <ox> <oy> <oz> <step> [zones...]
Reads every GeometryBVH child of a CodeWalker ybn dump (vertices are relative to GeometryCenter), casts vertical rays on a grid over the
whole footprint and checks every flat up-facing hit (a walk face): the next hit below must be >= 0.5 m lower, and no down-facing hit may lie
within 1.0 m under it. Named zones (name:cx:cy:r:zlocal) report separately: first hit from zlocal+3 must be an up face at zlocal (+-1 cm)."""
import re, sys, collections
import numpy as np

f, ox, oy, oz, step = sys.argv[1], *map(float, sys.argv[2:6])
zones = [z.split(":") for z in sys.argv[6:]]
s = open(f, encoding="utf-8").read()
Vs, Ts = [], []
for m in re.finditer(r'<GeometryCenter x="([-\d.E]+)" y="([-\d.E]+)" z="([-\d.E]+)" />.*?<Vertices>(.*?)</Vertices>.*?<Polygons>(.*?)</Polygons>', s, re.S):
    c = np.array([float(m.group(i)) for i in (1, 2, 3)])
    V = np.array([[float(x) for x in l.split(",")] for l in m.group(4).strip().splitlines()]) + c
    base = sum(len(v) for v in Vs)
    Vs.append(V)
    for t in re.findall(r'<Triangle m="\d+" v1="(\d+)" v2="(\d+)" v3="(\d+)"', m.group(5)):
        Ts.append([base + int(t[0]), base + int(t[1]), base + int(t[2])])
V = np.vstack(Vs) - np.array([ox, oy, oz])
T = np.array(Ts)
A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
N = np.cross(B - A, C - A)
nl = np.linalg.norm(N, axis=1) + 1e-12
nz = N[:, 2] / nl
ok = np.abs(nz) > 0.05
xmin = np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0]); xmax = np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])
ymin = np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1]); ymax = np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1])
print("tris", len(T), "verts", len(V), "z range %.3f..%.3f" % (V[:, 2].min(), V[:, 2].max()))


def stack(px, py):
    m = ok & (xmin <= px) & (xmax >= px) & (ymin <= py) & (ymax >= py)
    out = []
    for i in np.nonzero(m)[0]:
        a, b, c = A[i], B[i], C[i]
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / d
        l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / d
        l3 = 1 - l1 - l2
        if min(l1, l2, l3) >= -1e-7:
            out.append((float(l1 * a[2] + l2 * b[2] + l3 * c[2]), nz[i] > 0, abs(nz[i]) > 0.999))
    out.sort(key=lambda h: -h[0])
    ded = []
    for h in out:
        if ded and abs(ded[-1][0] - h[0]) < 1e-3 and ded[-1][1] == h[1]:
            continue
        ded.append(h)
    return ded


x0, x1 = V[:, 0].min(), V[:, 0].max()
y0, y1 = V[:, 1].min(), V[:, 1].max()
nwalk = 0
fails = collections.Counter()
bb = {}
ex = {}
for x in np.arange(np.floor(x0), x1, step):
    for y in np.arange(np.floor(y0), y1, step):
        st = stack(x + 0.137, y + 0.211)
        for k, h in enumerate(st):
            if not (h[1] and h[2]):
                continue
            nwalk += 1
            lvl = round(h[0], 1)
            below = st[k + 1:]
            if below and h[0] - below[0][0] < 0.5:
                fails[("next<0.5", lvl)] += 1
                q = bb.setdefault(("next<0.5", lvl), [1e9, 1e9, -1e9, -1e9]); q[0] = min(q[0], x); q[1] = min(q[1], y); q[2] = max(q[2], x); q[3] = max(q[3], y)
                ex.setdefault(("next<0.5", lvl), (round(x, 1), round(y, 1), [(round(b[0], 3), "up" if b[1] else "DOWN") for b in below[:3]]))
            elif any((not b[1]) and h[0] - b[0] <= 1.0 for b in below):
                fails[("down<=1m", lvl)] += 1
                q = bb.setdefault(("down<=1m", lvl), [1e9, 1e9, -1e9, -1e9]); q[0] = min(q[0], x); q[1] = min(q[1], y); q[2] = max(q[2], x); q[3] = max(q[3], y)
                ex.setdefault(("down<=1m", lvl), (round(x, 1), round(y, 1)))
print("walk hits", nwalk, "FAIL points", sum(fails.values()), "levels", len(fails))
for k, v in sorted(fails.items(), key=lambda kv: -kv[1])[:12]:
    print("  ", k, v, "xy box", [round(float(t)) for t in bb[k]])
for name, cx, cy, r, zl in zones:
    cx, cy, r, zl = float(cx), float(cy), float(r), float(zl)
    n = bad = 0
    firstz = collections.Counter()
    for x in np.arange(-r, r + 1e-6, 0.5):
        for y in np.arange(-r, r + 1e-6, 0.5):
            if x * x + y * y > r * r:
                continue
            st = [h for h in stack(cx + x + 0.031, cy + y + 0.047) if h[0] <= zl + 3]
            n += 1
            if not st or not st[0][1] or abs(st[0][0] - zl) > 0.011:
                bad += 1
            else:
                firstz[round(st[0][0], 3)] += 1
    print("zone", name, "rays", n, "not-first-up-at-z", bad, "first z", dict(firstz))
