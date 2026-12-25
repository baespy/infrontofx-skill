"""hold a hand in a set pose over a time range, where the video hid or misread it (blur, behind the body).
Run after video_to_anim (on its read-back) and before dance_loop.

    python -I hand_keys.py --ycd in.ycd.xml --out out.ycd.xml --key R:2.5:3.45:fist [--key L:4.8:5.3:bridge] [--ease 0.15]
           [--skel mp_m_freemode_01.yft.xml]

Poses: fist = fingers of the game's own tightest fists (median of the 50 most curled keys,
finger_prior.json "fist", built by make_finger_prior.py); relaxed = the game's relaxed hand; bridge = SKEL_*_Hand and fingers slerped straight from the
clip's own key at the start to the one at the end (drops a misread stretch between two good ones; no ease needed).
fist/relaxed ease in and out over --ease seconds (slerp per bone). Look at close-ups before
and after: a pose here is chosen by eye from the video, nothing measures it.
"""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
import video_fingers as vg  # noqa: E402
import video_hand_fit as vh  # noqa: E402
from paths import SKEL_M, need_skel  # noqa: E402


def weight(F, fps, t0, t1, ease):
    t = np.arange(F) / fps
    up = np.clip((t - (t0 - ease)) / max(ease, 1e-6), 0, 1)
    down = np.clip(((t1 + ease) - t) / max(ease, 1e-6), 0, 1)
    w = np.minimum(up, down)
    return w * w * (3 - 2 * w)                                  # smoothstep: no velocity jump at the ends


def targets(bones, side, pose):
    """{bone name: local quaternion} of the pose."""
    by = {b['name']: b for b in bones}
    pr = vg.prior()[side]
    rv = pr['fist'] if pose == 'fist' else pr['relaxed']
    out = {}
    for j, nm in enumerate('SKEL_%s_Finger%d%d' % (side, i, jj) for i in range(5) for jj in range(3)):
        r = np.asarray(by[nm]['r'], float)
        out[nm] = k._mat_to_quat(k.qmat(r / np.linalg.norm(r)) @ vg.exp(np.asarray(rv[j * 3:j * 3 + 3], float)))
    return out


def apply(bones, tracks, F, fps, keys, ease):
    by = {b['name']: b for b in bones}
    new = dict(tracks)
    for side, t0, t1, pose in keys:
        f0, f1 = int(round(t0 * fps)), min(F - 1, int(round(t1 * fps)))
        names = ['SKEL_%s_Hand' % side] + ['SKEL_%s_Finger%d%d' % (side, i, j) for i in range(5) for j in range(3)]
        tg = {nm: None for nm in names} if pose == 'bridge' else targets(bones, side, pose)
        w = (np.arange(F) >= f0) & (np.arange(F) <= f1) if pose == 'bridge' else weight(F, fps, t0, t1, ease)
        for nm, q in tg.items():
            tag = by[nm]['tag']
            cur = new.get((tag, 1))
            cur = np.repeat(np.asarray(by[nm]['r'], float)[None], F, 0) if cur is None else np.asarray(cur, float)
            if pose == 'bridge':
                out = np.array([vh._slerp(cur[f0], cur[f1], (f - f0) / max(1, f1 - f0)) if w[f] else cur[f] for f in range(F)])
            else:
                out = np.array([vh._slerp(cur[f], q, w[f]) if w[f] > 0 else cur[f] for f in range(F)])
            new[(tag, 1)] = k.continuous_quats(out / np.linalg.norm(out, axis=1, keepdims=True))
    return new


def parse_key(s):
    side, t0, t1, pose = s.split(':')
    assert side in ('L', 'R') and pose in ('fist', 'relaxed', 'bridge') and float(t0) < float(t1), s
    return side, float(t0), float(t1), pose


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ycd', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--key', action='append', required=True, type=parse_key)
    ap.add_argument('--ease', type=float, default=0.15)
    ap.add_argument('--skel', default=SKEL_M)
    a = ap.parse_args()
    bones = k.read_skeleton_xml(a.skel)
    ycd = k.read_ycd_xml(a.ycd)
    clip = ycd['clips'][0]
    v = k.clip_view(ycd, clip, {b['tag'] for b in bones})
    F = v['frames']
    fps = (F - 1) / v['duration'] if v['duration'] else 60.0
    tracks = apply(bones, {kk: np.asarray(vv, float) for kk, vv in v['tracks'].items()}, F, fps, a.key, a.ease)
    anim = {'name': v['anim'], 'frames': F, 'duration': v['duration'], 'fps': round(fps),
            'tracks': [(t, ty, val) for (t, ty), val in sorted(tracks.items())]}
    k.write_ycd_xml(a.out, [anim], [{'name': clip['hash'], 'anim': v['anim']}])
    print('hand_keys: %d frames at %.1f fps, %s' % (F, fps, ', '.join('%s %.2f-%.2f s %s' % kk for kk in a.key)))


def _selftest():
    """The weight eases 0 -> 1 -> 0 and the fist bends the fingers far from the relaxed hand."""
    w = weight(121, 60, 0.5, 1.0, 0.15)
    assert w[0] == 0 and w[-1] == 0 and w[45] == 1 and w[60] == 1 and 0 < w[25] < 1, w
    bones = k.read_skeleton_xml(need_skel())
    for side in 'LR':
        f, r = targets(bones, side, 'fist'), targets(bones, side, 'relaxed')
        d = [math.degrees(2 * math.acos(min(1, abs(float(f[n] @ r[n]))))) for n in f if n.endswith('1')]
        assert np.mean(d) > 40, (side, d)                       # middle joints of a fist bend far past relaxed
    print('hand_keys selftest ok')


if __name__ == '__main__':
    _selftest() if sys.argv[1:] == ['--selftest'] else main()
