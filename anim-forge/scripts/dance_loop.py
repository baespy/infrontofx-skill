"""Make a finished dance clip ready for a looping emote: loops without a jump, stays near its spot.

    python -I dance_loop.py --ycd <run>/xml/video@x.ycd.xml --name x --out <dir> [--dict dance@x] [--seam 0.5] [--drift 0.25]
           [--peds male,female] [--no-preview]

video_to_anim's clip ends where the cut ends, and its path along the camera's depth can wander by a metre. An emote
plays with the loop flag, and the game does not blend the last key into the first. So this
 1. takes out the slow part of the body's walk (below 0.25 Hz) so far as it leaves --drift metres from the middle;
 2. adds --seam seconds that go from the last pose into the first with matching speed at both ends;
 3. puts the lower foot on the floor in every key (the game's own dances keep it within about 2 cm; a clip from a video floats
    6 to 9 cm because height and depth are mixed up), keeping short hops;
 4. builds it with anim_build (loop: true, motion: dance, 60 fps) for each ped and prints the gate and the sole heights.
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
import anim_preview as ap  # noqa: E402
from paths import REF_F  # noqa: E402
import video_to_anim as v2a  # noqa: E402


def hold_spot(p, fps, limit):
    """Root positions (F, 3): the slow walk in x and y pressed into +-limit (soft), the fast part kept."""
    p = p.copy()
    pad = int(3 * fps)
    for c in (0, 1):
        x = np.pad(p[:, c], pad, mode='edge')
        slow = k.lowpass2(x[:, None], fps, 0.25)[pad:-pad, 0]
        m = slow - np.median(slow)
        p[:, c] += limit * np.tanh(m / limit) - m - np.median(slow)
    return p


def seam(v, n, quat):
    """n keys between the last value and the first one, cubic with matching end speeds (speeds capped for the short gap)."""
    a, b = v[-1], v[0]
    if quat and a @ b < 0:
        b = -b
    d0, d1 = (v[-1] - v[-4]) / 3, (v[3] - v[0]) / 3
    if quat and v[-1] @ v[0] < 0:
        d1 = -d1
    s = np.arange(1, n + 1)[:, None] / (n + 1)
    h = n + 1
    m0, m1 = d0 * h, d1 * h
    lim = 1.5 * max(np.linalg.norm(b - a), 0.05)
    m0, m1 = (m * min(1.0, lim / max(np.linalg.norm(m), 1e-9)) for m in (m0, m1))
    q = (2 * s ** 3 - 3 * s ** 2 + 1) * a + (s ** 3 - 2 * s ** 2 + s) * m0 + (-2 * s ** 3 + 3 * s ** 2) * b + (s ** 3 - s ** 2) * m1
    return q / np.linalg.norm(q, axis=1, keepdims=True) if quat else q


def sole_height(bones, tracks, frames):
    """(F,) height in metres of the lower foot over where it is in the standing pose (toe or ankle, whichever is lower)."""
    ix = [b['i'] for n in ('SKEL_L_Toe0', 'SKEL_R_Toe0', 'SKEL_L_Foot', 'SKEL_R_Foot') for b in bones if b['name'] == n]
    rest = ap.world_mats(bones, None, 0)[ix, 2, 3]
    return np.array([(ap.world_mats(bones, tracks, f)[ix, 2, 3] - rest).min() for f in range(frames)])


def ground(h, fps, hop=0.08, peak=0.20):
    """What to take off the root height: h itself, without a real jump (more than `peak` over the floor of the 0.6 s around
    it; the part above `hop` stays). h is a loop (last key = first key)."""
    x = h[:-1]
    n, w = len(x), int(0.3 * fps)
    floor = np.min([np.roll(x, i) for i in range(-w, w + 1)], axis=0)
    jump = np.clip(x - floor - hop, 0, None)
    z = int(np.argmin(jump))                                                    # start the runs on the ground
    run = np.roll(jump, -z)
    e = np.flatnonzero(np.diff(np.r_[0, run > 0, 0]))
    for a, b in zip(e[::2], e[1::2]):
        if run[a:b].max() < peak - hop:
            run[a:b] = 0
    jump = np.roll(run, z)
    y = np.tile(x - jump, 3)
    y = k.lowpass2(y[:, None], fps, 6.0)[n:2 * n, 0]
    return np.append(y, y[0])


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--ycd', required=True)
    a.add_argument('--name', required=True)
    a.add_argument('--out', required=True)
    a.add_argument('--dict', default='')
    a.add_argument('--seam', type=float, default=0.5)
    a.add_argument('--drift', type=float, default=0.25)
    a.add_argument('--peds', default='male,female' if REF_F else 'male')
    a.add_argument('--no-preview', action='store_true')
    a = a.parse_args()
    dic = a.dict or 'dance@' + a.name
    os.makedirs(os.path.join(a.out, 'xml'), exist_ok=True)
    src = os.path.join(a.out, 'xml', dic + '.ycd.xml')
    fps = _build_py(a, src)
    bad = 0
    for ped in a.peds.split(','):
        p = v2a.PEDS[ped]
        out = os.path.join(a.out, ped)
        os.makedirs(out, exist_ok=True)
        spec = {'name': '%s-%s' % (a.name, ped), 'dict': dic, 'out': out, 'fps': fps, 'source': {'type': 'xml', 'path': src},
                'skeleton': {'xml': p['skel']}, 'clips': [{'name': a.name, 'anim': a.name, 'loop': True, 'ped': True}], 'motion': 'dance',
                'preview': {'mesh': p['mesh'], 'views': 'front,side,q34', 'frames': 8, 'size': 260, **({} if a.no_preview else {'mp4': 'q34'})}}
        json.dump(spec, open(os.path.join(out, 'spec.json'), 'w'), indent=1)
        r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'anim_build.py'), os.path.join(out, 'spec.json')], capture_output=True, text=True)
        print('\n'.join('%s %s' % (ped, ln) for ln in r.stdout.splitlines() if ln.startswith(('GATE', 'BUILD')) or 'FAIL' in ln or 'loop' in ln))
        bad += r.returncode != 0
        rb = os.path.join(out, 'readback', dic + '.ycd.xml')
        if os.path.exists(rb):
            bs = k.read_skeleton_xml(p['skel'])
            yy = k.read_ycd_xml(rb)
            w = k.clip_view(yy, yy['clips'][0], {b['tag'] for b in bs})
            z = sole_height(bs, w['tracks'], w['frames'])
            print('%s lower foot against standing: median %+.3f m, lowest %+.3f, highest %+.3f | %d keys %.2f s' % (ped, np.median(z), z.min(), z.max(), w['frames'], w['duration']))
    sys.exit(1 if bad else 0)


def _build_py(a, src):
    """Writes the loop clip to src, prints ROOT and FLOOR, returns fps."""
    bones = k.read_skeleton_xml(v2a.PEDS['male']['skel'])
    y = k.read_ycd_xml(a.ycd)
    v = k.clip_view(y, y['clips'][0], {b['tag'] for b in bones})
    fps = int(round((v['frames'] - 1) / v['duration']))
    n = int(round(a.seam * fps))
    tracks, F = [], v['frames']
    for (tag, ty), val in sorted(v['tracks'].items()):
        x = np.asarray(val, float)
        if len(x) != F:
            x = np.broadcast_to(x[:1], (F, x.shape[1])).copy()
        if ty == 1:
            x = k.continuous_quats(x)
        if (tag, ty) == (0, 0):
            before = np.ptp(x, 0)
            x = hold_spot(x, fps, a.drift)
            print('ROOT path before %s m, after %s m' % (np.round(before, 2).tolist(), np.round(np.ptp(x, 0), 2).tolist()))
        x = np.concatenate([x, seam(x, n, ty == 1), x[:1]])            # last key = first key
        tracks.append((tag, ty, k.continuous_quats(x) if ty == 1 else x))
    G = F + n + 1
    d = {(t_, y_): x for t_, y_, x in tracks}
    h = sole_height(bones, d, G)
    d[(0, 0)][:, 2] -= ground(h, fps)                                           # same array as in tracks
    h2 = sole_height(bones, d, G)
    print('FLOOR lower foot median %+.3f m (5%% %+.3f, 95%% %+.3f) -> %+.3f (%+.3f, %+.3f)' % (
        np.median(h), *np.percentile(h, (5, 95)), np.median(h2), *np.percentile(h2, (5, 95))))
    anim = {'name': a.name, 'frames': G, 'duration': (G - 1) / fps, 'fps': fps, 'tracks': tracks}
    k.write_ycd_xml(src, [anim], [{'name': a.name, 'anim': a.name}])
    return fps


if __name__ == '__main__':
    main()
