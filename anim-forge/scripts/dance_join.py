"""One clip from the shots of a cut video.

    python -I dance_join.py --name x --out x.ycd.xml --shot a.ycd.xml:0 --shot b.ycd.xml:3.64 ... --end 15.0 [--blend 0.24]

Each shot is one video_to_anim clip; the number is its start time in the video, so the dance stays on the music. At every cut both
sides bend toward the pose halfway between them over --blend seconds each, and the next shot is moved so that its feet stand where
the last one's stood. Prints the jump at each cut and the fastest bone there.
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
import anim_preview as ap  # noqa: E402
import video_to_anim as va  # noqa: E402


def mul(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0)
    bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def inv(a):
    return a * np.array([-1, -1, -1, 1.0])


def power(q, w):
    """q^w for one quaternion and weights (n,)."""
    q = q if q[3] >= 0 else -q
    s = np.linalg.norm(q[:3])
    h = np.arctan2(s, q[3])
    ax = q[:3] / max(s, 1e-12)
    return np.c_[np.sin(w * h)[:, None] * ax, np.cos(w * h)]


def feet(bones, tr, f):
    ix = [b['i'] for n in ('SKEL_L_Foot', 'SKEL_R_Foot', 'SKEL_L_Toe0', 'SKEL_R_Toe0') for b in bones if b['name'] == n]
    return ap.world_mats(bones, tr, f)[ix, :3, 3].mean(0)


def plant(bones, tr, F, fps, axes=(1,)):
    """Root path along these axes from the standing foot: it stays where it is, the body moves over it. A bent knee makes the dancer
    smaller in the picture, which reads as 0.4 m of depth; left and right (x) are seen and stay."""
    ix = [b['i'] for n in ('SKEL_L_Toe0', 'SKEL_R_Toe0') for b in bones if b['name'] == n]
    P = np.array([ap.world_mats(bones, tr, f)[ix, :3, 3] for f in range(F)])
    rel = P - tr[(0, 0)][:F, None]
    h = P[:, :, 2] - P[:, :, 2].min(1, keepdims=True)
    w = np.exp(-(h / 0.025) ** 2)
    w = k.lowpass2(w / w.sum(1, keepdims=True), fps, 5.0)
    w /= w.sum(1, keepdims=True)
    for c in axes:
        v = -(np.diff(rel[:, :, c], axis=0) * (w[1:] + w[:-1]) / 2).sum(1)
        x = np.r_[0, np.cumsum(v)]
        tr[(0, 0)][:F, c] = k.lowpass2((x + tr[(0, 0)][0, c])[:, None], fps, 6.0)[:, 0]


def join(bones, shots, starts, end, fps, blend):
    """shots: list of ({(tag, type): (F, n)}, F). -> tracks, frames, notes."""
    G = int(round(end * fps)) + 1
    cut = [int(round(s * fps)) for s in starts] + [G]
    rest = {b['tag']: (np.array(b['t'], float), np.array(b['r'], float) / np.linalg.norm(b['r'])) for b in bones}
    keys = sorted({kk for t, _ in shots for kk in t})
    parts, notes = [], []
    for i, (t, F) in enumerate(shots):
        n = cut[i + 1] - cut[i]
        ix = np.clip(np.arange(n), 0, F - 1)
        p = {}
        for kk in keys:
            x = np.asarray(t[kk], float) if kk in t else np.broadcast_to(rest[kk[0]][kk[1]], (F, 4 if kk[1] else 3))
            x = x if len(x) == F else np.broadcast_to(x[:1], (F, x.shape[1]))
            p[kk] = x[ix].copy()
        if i:
            d = feet(bones, parts[-1], len(parts[-1][(0, 0)]) - 1) - feet(bones, p, 0)
            p[(0, 0)] += d
        parts.append(p)
    nb = int(round(blend * fps))
    for i in range(1, len(parts)):
        A, B = parts[i - 1], parts[i]
        na, nb_ = min(nb, len(A[(0, 0)]) // 2), min(nb, len(B[(0, 0)]) // 2)
        sm = lambda x: x * x * x * (x * (6 * x - 15) + 10)
        wa, wb = sm(np.arange(1, na + 1) / na), sm(np.arange(nb_, 0, -1) / nb_)
        worst = 0.0
        for kk in keys:
            a, b = A[kk][-1].copy(), B[kk][0].copy()
            if kk[1] == 1:
                d = mul(inv(a), b)
                d = d if d[3] >= 0 else -d
                worst = max(worst, 2 * np.degrees(np.arctan2(np.linalg.norm(d[:3]), d[3])))
                h = power(d, np.array([0.5]))[0]
                A[kk][-na:] = mul(A[kk][-na:], power(h, wa))
                B[kk][:nb_] = mul(B[kk][:nb_], power(inv(h), wb))
            else:
                A[kk][-na:] += wa[:, None] * (b - a) / 2
                B[kk][:nb_] += wb[:, None] * (a - b) / 2
        notes.append('cut at %.2f s: largest turn of one bone %.0f deg' % (cut[i] / fps, worst))
    out = {}
    for kk in keys:
        x = np.concatenate([p[kk] for p in parts])
        if kk[1] == 1:
            x = k.continuous_quats(x)
        s = k.lowpass2(x, fps, 6.0)                            # only around the cuts
        w = np.zeros(G)
        for c in cut[1:-1]:
            w = np.maximum(w, np.clip(1.5 - np.abs(np.arange(G) - c) / (0.12 * fps), 0, 1))
        x = (1 - w[:, None]) * x + w[:, None] * s
        out[kk] = k.continuous_quats(x / np.linalg.norm(x, axis=1, keepdims=True)) if kk[1] == 1 else x
    return out, G, notes


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--name', required=True)
    a.add_argument('--out', required=True)
    a.add_argument('--shot', action='append', required=True)
    a.add_argument('--end', type=float, required=True)
    a.add_argument('--blend', type=float, default=0.24)
    a.add_argument('--keep-depth', action='store_true', help='the dancer really walks toward or away from the camera')
    a = a.parse_args()
    bones = k.read_skeleton_xml(va.PEDS['male']['skel'])
    shots, starts, fps = [], [], 60
    for s in a.shot:
        path, t = s.rsplit(':', 1)
        y = k.read_ycd_xml(path)
        v = k.clip_view(y, y['clips'][0], {b['tag'] for b in bones})
        fps = int(round((v['frames'] - 1) / v['duration']))
        shots.append((v['tracks'], v['frames']))
        starts.append(float(t))
    tr, G, notes = join(bones, shots, starts, a.end, fps, a.blend)
    if not a.keep_depth:
        plant(bones, tr, G, fps)
    print('\n'.join('JOIN ' + n for n in notes))
    k.write_ycd_xml(a.out, [{'name': a.name, 'frames': G, 'duration': (G - 1) / fps, 'fps': fps, 'tracks': [(t, c, x) for (t, c), x in sorted(tr.items())]}],
                    [{'name': a.name, 'anim': a.name}])
    print('JOIN %d shots -> %d frames %.2f s at %d fps -> %s' % (len(shots), G, (G - 1) / fps, fps, a.out))


if __name__ == '__main__':
    main()
