# Pipeline test before any art: 10 cm grid + one label per panel.  python testgrid.py <car> <map>.npz <out.png>   font: LIVERY_FONT=<ttf>
import os, sys, numpy as np
if len(sys.argv) != 4:
    sys.exit("usage: testgrid.py <car> <map>.npz <out.png>")
sys.path.insert(0, __import__("os").path.dirname(__file__)); from livery import Canvas, text_img
car, npz, out = sys.argv[1:4]
F = os.environ.get("LIVERY_FONT") or "C:/Windows/Fonts/arialbd.ttf"
cv = Canvas(npz, "#DDDDDD")
pal = ["#E6194B", "#3CB44B", "#FFE119", "#0082C8", "#F58230", "#911EB4", "#46F0F0", "#F032E6", "#D2F53C", "#FABEBE", "#008080", "#AA6E28", "#800000"]
for i, n in enumerate(cv.names):
    cv.fill(cv.mask(n), pal[i % len(pal)], 0.35)
p = cv.pos
g = (np.abs(((p[..., 1] + 5) % 0.1) - 0.05) > 0.046) | (np.abs(((p[..., 2] + 5) % 0.1) - 0.05) > 0.046) | (np.abs(((p[..., 0] + 5) % 0.1) - 0.05) > 0.046)
cv.fill(g & cv.island, "#111111", 0.8)
cv.fill(cv.shared.astype(bool) & cv.island, "#FF00FF", 0.85)  # mirrored/overlapping UV: decals there show twice or reversed
for n in cv.names:
    m = cv.mask(n)
    if m.sum() < 3000: continue
    ys, xs = np.nonzero(m); P = cv.pos[ys, xs]; N = cv.nrm[ys, xs]
    for side in ([1], [-1]) if n == "bodyshell" else ([0],):
        sel = (np.sign(P[:, 0]) == side[0]) & (np.abs(N[:, 0]) > 0.7) if side[0] else np.ones(len(P), bool)
        if sel.sum() < 500: continue
        c = np.median(P[sel], 0); nn = N[sel].mean(0)
        k = np.argmax(np.abs(nn))
        up = (0, 1, 0) if k == 2 else (0, 0, 1)
        lab = text_img(f"{n} UP", F, 120, "#000000")
        st = cv.stamp(lab, m, c, 0.45, up, normal=nn, label=n)
        print(n, side, "stretch", None if st is None else round(st, 3))
cv.dilate(16); cv.save(out); print("warn", cv.warn)
