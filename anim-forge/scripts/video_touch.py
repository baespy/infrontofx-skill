"""Hands that rest on the head, put there on purpose.

    python -I video_touch.py --ycd in.ycd.xml --out out.ycd.xml --touch '[{"hand":"L","at":"side","t0":1.7,"t1":3.6,"ramp":0.25}]'

A hand on the head or cheek is hidden or half hidden for the detectors, so the ped's hand floats over the head or stays down.
Each entry holds one hand against the skull from t0 to t1 (seconds of the clip, full contact; the ramps lie outside).
at: side | top | cheek, or a list [[t, share of top], ...] that moves the hand between side and top.
The arm follows by two-bone IK with the elbow as near as possible to where it was; the forearm stays a pure hinge, as in the game.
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
import video_fit as vf  # noqa: E402
import video_hand_fit as vh  # noqa: E402
from paths import SKEL_M, need_skel  # noqa: E402

# contact on the skull from the head bone, its outward normal, where the fingers point; left hand, axes of the resting game ped
# (left +x, forward -y, up +z); measured on head_000_r: half width 0.09 at 5 cm, crown at 0.174 over the bone
SPOTS = {'side': ((0.086, 0.0, 0.075), (0.97, 0.0, 0.2), (-0.25, 0.15, 1.0)),
         'top': ((0.045, -0.02, 0.163), (0.42, -0.1, 0.9), (-0.9, 0.2, 0.35)),
         'cheek': ((0.062, -0.085, 0.015), (0.8, -0.6, 0.0), (0.0, 0.1, 1.0))}
PALM = 0.07                                                  # wrist -> middle of the palm
THICK = 0.028                                                # half a hand


def unit(v):
    return v / max(float(np.linalg.norm(v)), 1e-9)


def spot(name, side):
    c, n, f = (np.array(v, float) for v in SPOTS[name])
    if side == 'R':
        c, n, f = (v * [-1, 1, 1] for v in (c, n, f))
    n = unit(n)
    return c, n, unit(f - (f @ n) * n)


def weights(F, fps, t0, t1, ramp):
    t = np.arange(F) / fps
    s = np.clip(np.minimum((t - (t0 - ramp)) / ramp, ((t1 + ramp) - t) / ramp), 0, 1)
    return s * s * (3 - 2 * s)


def apply(bones, tracks, F, fps, touches):
    """tracks {(tag, type): (F, n)} -> new dict, stats."""
    new = dict(tracks)
    by = {b['name']: b['i'] for b in bones}
    tag = {b['name']: b['tag'] for b in bones}
    stats = []
    rig = vf.Rig(bones)
    R0, P0 = vh.fk_rot(bones, {}, 1)
    R0, P0 = R0[0], P0[0]
    for e in touches:
        s = e['hand']
        ua, fa, ha, hd = (by[n] for n in ('SKEL_%s_UpperArm' % s, 'SKEL_%s_Forearm' % s, 'SKEL_%s_Hand' % s, 'SKEL_Head'))
        par = bones[ua]['parent']
        R, P = vh.fk_rot(bones, new, F)
        w = weights(F, fps, float(e['t0']), float(e['t1']), float(e.get('ramp', 0.25)))
        tf, th = np.array(bones[fa]['t'], float), np.array(bones[ha]['t'], float)
        La, Lb = np.linalg.norm(tf), np.linalg.norm(th)
        Lf = k.qmat(np.array(bones[fa]['r'], float) / np.linalg.norm(bones[fa]['r']))
        # forearm hinge: local rotation at flex angle a = rest * Rz(a); shoulder -> wrist distance for every angle
        ang = np.radians(np.arange(0.0, 156.0, 0.25))
        loc = np.array([Lf @ vf.axis_angle(np.array([0, 0, 1.0]), a) for a in ang])
        reach = np.linalg.norm(tf + loc @ th, axis=1)
        if reach[-1] > reach[0]:                                # the elbow closes the other way
            loc = np.array([Lf @ vf.axis_angle(np.array([0, 0, 1.0]), -a) for a in ang])
            reach = np.linalg.norm(tf + loc @ th, axis=1)
        top = int(reach.argmax())
        fwd0 = unit(P0[by['SKEL_%s_Finger20' % s]] - P0[ha])
        lat0 = P0[by['SKEL_%s_Finger10' % s]] - P0[by['SKEL_%s_Finger40' % s]]
        palm0 = np.cross(fwd0, lat0) * (1 if s == 'L' else -1)
        B0 = vf.basis(fwd0, palm0)
        qu, qf, qh = (np.array(new[(tag[n], 1)], float).copy() for n in ('SKEL_%s_UpperArm' % s, 'SKEL_%s_Forearm' % s, 'SKEL_%s_Hand' % s))
        miss, bend = [], []
        for f in np.where(w > 0)[0]:
            at = e['at']
            if isinstance(at, str):
                c, n, g = spot(at, s)
            else:                                              # between side and top
                m = float(np.interp(f / fps, [a[0] for a in at], [a[1] for a in at]))
                (c0, n0, g0), (c1, n1, g1) = spot('side', s), spot('top', s)
                c, n, g = (1 - m) * c0 + m * c1, unit((1 - m) * n0 + m * n1), (1 - m) * g0 + m * g1
                g = unit(g - (g @ n) * n)
            H = R[f, hd] @ R0[hd].T
            T = P[f, hd] + H @ (c + THICK * n - PALM * g)
            Rh = vf.basis(H @ g, H @ -n) @ B0.T @ R0[ha]
            S = P[f, ua]
            Tm = (1 - w[f]) * P[f, ha] + w[f] * T
            d = np.linalg.norm(Tm - S)
            i = top + int(np.abs(reach[top:] - d).argmin())
            x = unit(Tm - S)
            r = min(d, reach[top])
            # elbow: on its circle, nearest to where it was
            ca = np.clip((La * La + r * r - Lb * Lb) / (2 * La * r), -1, 1)
            E0 = P[f, fa] - S
            if 'elbow' in e:                                   # push, ped axes of the chest: e.g. [0.3, 0, 0.2] = out and up
                v = np.array(e['elbow'], float) * ([1, 1, 1] if s == 'L' else [-1, 1, 1])
                ch = by['SKEL_Spine3']
                E0 = E0 + w[f] * (R[f, ch] @ R0[ch].T @ v)
            o = unit(E0 - (E0 @ x) * x)
            E = La * (ca * x + math.sqrt(1 - ca * ca) * o)
            # upper arm: takes local (elbow, wrist) to (E, Tm - S)
            a1, b1 = tf, tf + loc[i] @ th
            Ru = vf.basis(E, S + r * x - S) @ vf.basis(a1, b1).T
            Rfw = Ru @ loc[i]
            qu[f] = k._mat_to_quat(R[f, par].T @ Ru)
            qf[f] = k._mat_to_quat(loc[i])
            Rhw = vf.slerp_m(R[f, ha], Rh, float(w[f]))
            rel = Rfw.T @ Rhw
            Lh = k.qmat(np.array(bones[ha]['r'], float) / np.linalg.norm(bones[ha]['r']))
            lim = vf.limit(Lh.T @ rel, 75 + 30 * (1 - w[f]))
            bend.append(math.degrees(math.acos(max(-1, min(1, (np.trace(Lh.T @ rel) - 1) / 2)))))
            qh[f] = k._mat_to_quat(Lh @ lim)
            miss.append(np.linalg.norm(S + Ru @ b1 - Tm))
        for n, q in (('SKEL_%s_UpperArm' % s, qu), ('SKEL_%s_Forearm' % s, qf), ('SKEL_%s_Hand' % s, qh)):
            q = k.continuous_quats(q)
            on = np.clip(k.lowpass2((w > 0).astype(float)[:, None], fps, 4.0) * 2, 0, 1)
            sm = k.lowpass2(q, fps, 7.0)
            q = (1 - on) * q + on * sm
            new[(tag[n], 1)] = k.continuous_quats(q / np.linalg.norm(q, axis=1, keepdims=True))
        hand = vg.Hand(rig, s)                                 # a relaxed, nearly flat hand on the skull
        for bn, q in hd_quats(hand, F).items():
            old = k.continuous_quats(np.array(new.get((tag[bn], 1), q), float))
            q = np.where((np.sum(old * q, 1) < 0)[:, None], -q, q)
            m = (1 - w[:, None]) * old + w[:, None] * q
            new[(tag[bn], 1)] = k.continuous_quats(m / np.linalg.norm(m, axis=1, keepdims=True))
        stats.append({'hand': s, 'frames': int((w > 0).sum()), 'wrist_miss_cm': round(100 * float(np.max(miss)), 1), 'wrist_turn_p95': round(float(np.percentile(bend, 95)), 0)})
    return new, stats


def hd_quats(hand, F):
    return hand.quats(np.repeat(hand.relaxed()[None], F, 0))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--ycd', required=True)
    a.add_argument('--out', required=True)
    a.add_argument('--touch', required=True)
    a = a.parse_args()
    import json
    import video_to_anim as va
    bones = k.read_skeleton_xml(va.PEDS['male']['skel'])
    y = k.read_ycd_xml(a.ycd)
    v = k.clip_view(y, y['clips'][0], {b['tag'] for b in bones})
    F = v['frames']
    tr = {kk: (np.asarray(x, float) if len(x) == F else np.broadcast_to(np.asarray(x, float)[:1], (F, np.asarray(x).shape[1])).copy()) for kk, x in v['tracks'].items()}
    fps = (F - 1) / v['duration']
    new, st = apply(bones, tr, F, fps, json.loads(a.touch))
    name = y['clips'][0]['name']
    k.write_ycd_xml(a.out, [{'name': name, 'frames': F, 'duration': v['duration'], 'fps': int(round(fps)), 'tracks': [(t, c, x) for (t, c), x in sorted(new.items())]}],
                    [{'name': name, 'anim': name}])
    print('TOUCH', st)


if __name__ == '__main__':
    main()
