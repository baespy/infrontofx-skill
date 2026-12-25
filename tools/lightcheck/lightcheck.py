"""Night light coverage: how much light every up-facing surface of the land gets from the placed lights (gen/lights.props.json + lights/spec*.json).
Game falloff saturate((1-d)/(1+d^2*exp)), d = dist/range, spot cone inner..outer; no shadows (our lights cast none in game either).
Level = intensity * falloff * cos(angle to the surface normal). Calibration from in-game night pictures: 0.04 (hall floor) reads black, about 2.5 (pool under a court flood) reads white.
In game, a court floor at median 4.05 with white walls read as too bright (blown out). So a big area must also stay UNDER MAXMED.
python -I tools/lightcheck.py [out.png]    exit 1 when less than NEED of the surface samples reach MIN, or a piece of 200+ samples has a median over MAXMED"""
import sys, json, glob, math, os
import numpy as np
B = (sys.argv[2] if len(sys.argv) > 2 else os.environ.get('INF_BUILD', '.')).rstrip('/') + '/'; MIN, NEED, STEP, MAXMED = 0.5, 0.97, 1.5, 1.8
spec = {}
for f in glob.glob(B + 'lights/spec*.json'): spec.update({k: v['lights'] for k, v in json.load(open(f))['models'].items()})
Ls = []                                                     # world pos, world dir, intensity, range, exp, cos inner, cos outer (point: cos -2)
for p in json.load(open(B + 'gen/lights.props.json')):
    h = math.radians(p['heading']); c, s = math.cos(h), math.sin(h)
    for L in spec[p['archetype']]:
        x, y, z = L['pos']; dx, dy, dz = L.get('dir', (0, 0, -1)); n = math.sqrt(dx * dx + dy * dy + dz * dz); spot = L['type'] == 'spot'
        Ls.append((p['x'] + x * c - y * s, p['y'] + x * s + y * c, p['z'] + z, (dx * c - dy * s) / n, (dx * s + dy * c) / n, dz / n, L['intensity'], L['range'], L['falloff_exp'],
                   math.cos(math.radians(L['cone_inner'])) if spot else -2.0, math.cos(math.radians(L['cone_outer'])) if spot else -2.0))
Ls = np.array(Ls)
P, tag, Nn = [], [], []
for f in sorted(glob.glob(B + 'gen/*.col.json')):
    piece = os.path.basename(f).split('.')[0]
    if piece in ('dressing', 'interior', 'ceil'): continue    # prop boxes and ceilings are not surfaces people look at from above
    d = json.load(open(f)); fr = d['frame']; h = math.radians(fr['heading']); c, s = math.cos(h), math.sin(h); V = np.array(d['verts'], float)
    Wd = np.c_[fr['origin'][0] + V[:, 0] * c - V[:, 1] * s, fr['origin'][1] + V[:, 0] * s + V[:, 1] * c, fr['origin'][2] + V[:, 2]]; T = Wd[np.array(d['tris'], int)]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = 0.5 * np.linalg.norm(n, axis=1); kp = (n[:, 2] > 0.7 * 2 * np.maximum(a, 1e-9)) & (a > 0.05); T, n, a = T[kp], n[kp] / (2 * a[kp, None]), a[kp]
    k = np.ceil(a / STEP ** 2).astype(int); i = np.repeat(np.arange(len(T)), k); rng = np.random.default_rng(1); u = rng.random(len(i)); v = rng.random(len(i)); fl = u + v > 1; u[fl] = 1 - u[fl]; v[fl] = 1 - v[fl]
    P.append(T[i, 0] + u[:, None] * (T[i, 1] - T[i, 0]) + v[:, None] * (T[i, 2] - T[i, 0])); tag += [piece] * len(i); Nn.append(n[i])
P = np.vstack(P); tag = np.array(tag); Nn = np.vstack(Nn)
def level(P, Ls=None, N=None):
    Ls = globals()['Ls'] if Ls is None else Ls; N = Nn if N is None else N; E = np.zeros(len(P))
    for x, y, z, dx, dy, dz, I, R, ex, ci, co in Ls:
        D = P + (0, 0, 0.05) - (x, y, z); r = np.linalg.norm(D, axis=1); d = r / R; f = np.clip((1 - d) / (1 + d * d * ex), 0, 1)
        if ci > -1.5: t = np.clip(((D[:, 0] * dx + D[:, 1] * dy + D[:, 2] * dz) / np.maximum(r, 1e-6) - co) / max(ci - co, 1e-6), 0, 1); f = f * t * t * (3 - 2 * t)
        E += I * f * np.clip(-(D * N).sum(1) / np.maximum(r, 1e-6), 0, 1)
    return E
if __name__ == '__main__':
    assert abs(level(np.array([[0, 0, -4.05]]), np.array([[0, 0, 0, 0, 0, -1, 10, 8, 8, 0.9, 0.5]]), np.array([[0, 0, 1.0]]))[0] - 10 * 0.5 / 3) < 1e-9, 'falloff self-check'
    E = level(P); ok = E >= MIN
    print('lights %d, surface samples %d (%.0f m2), reach %.1f: %.1f%%, median %.2f, p10 %.2f' % (len(Ls), len(P), len(P) * STEP ** 2, MIN, 100 * ok.mean(), np.median(E), np.percentile(E, 10)))
    hot = [t for t in sorted(set(tag)) if (tag == t).sum() >= 200 and np.median(E[tag == t]) > MAXMED]
    for t in sorted(set(tag)): m = tag == t; print('  %-8s %5d samples  lit %5.1f%%  median %5.2f  p10 %5.2f' % (t, m.sum(), 100 * ok[m].mean(), np.median(E[m]), np.percentile(E[m], 10)))
    if len(sys.argv) > 1:
        from PIL import Image
        x0, y0 = P[:, 0].min(), P[:, 1].min(); w, hgt = int((P[:, 0].max() - x0) / 0.5) + 6, int((P[:, 1].max() - y0) / 0.5) + 6; im = np.zeros((hgt, w, 3), np.uint8); o = np.argsort(P[:, 2])
        g = np.clip(E / 3.0, 0, 1) ** 0.5 * 255; col = np.where(ok[:, None], np.c_[g, g, g * 0.9], np.c_[np.full(len(P), 200), g * 0, g * 0]).astype(np.uint8)
        for dx in (0, 1, 2):
            for dy in (0, 1, 2): im[((P[o, 1] - y0) / 0.5).astype(int) + dy, ((P[o, 0] - x0) / 0.5).astype(int) + dx] = col[o]
        Image.fromarray(im[::-1]).resize((w * 2, hgt * 2), Image.NEAREST).save(sys.argv[1])
    if hot: print('TOO BRIGHT (median over %.1f): %s' % (MAXMED, hot))
    sys.exit(0 if ok.mean() >= NEED and not hot else 1)
