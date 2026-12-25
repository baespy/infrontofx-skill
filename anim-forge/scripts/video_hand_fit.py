"""wrist turn and fingers of a video clip from MediaPipe Hand Landmarker points (video_hands.py).

    python -I video_hand_fit.py --ycd in.ycd.xml --pose pose.npz --hands hands.npz --fit fit.json --out out.ycd.xml
           [--skel mp_m_freemode_01.yft.xml]

Post-process of the clip video_fit made (it does not touch the arm chain): for each frame the hand's palm frame
(wrist -> middle knuckle, index knuckle - pinky knuckle) from the 21 hand world points, turned from camera axes into
clip space with the fit's camera, replaces SKEL_*_Hand (RB_*_ForeArmRoll is not keyed: no game dance clip keys it, the game drives it from the hand);
the fingers are
fitted inside the game's own finger poses (video_fingers.py). Frames without a hand: the hand's pose relative to the forearm is
interpolated between detections; gaps over GAP_S blend back to the clip's own hand and a relaxed hand. Limits: wrist
bend <= WRIST_MAX deg off the forearm, wrist turn within TWIST[side]. Zero-phase
low-pass, then quaternions written at the clip's frame rate (60 fps rule).
Licence of the hand model: Apache 2.0 (MediaPipe Hand Landmarker card). What it cannot see: hands hidden behind the
body or the other arm (about 30-50% of the frames of a test clip), fingertip error is the largest (model card).
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
import video_fingers as vg  # noqa: E402
import video_fit as vf  # noqa: E402
from paths import SKEL_M, need_skel  # noqa: E402

GAP_S, WRIST_MAX, CUTOFF = 0.6, 60.0, 5.0
FINGER_ERR_MAX, FINGER_GAP_S, FINGER_CUTOFF = 35.0, 0.5, 4.0
# wrist turn about the forearm, relative to the rest local (deg): game dance/celebration clips p1..p99 L -87..68, R -63..81
# (4,774 keys each); bend p99 57
TWIST = {'L': (-90.0, 75.0), 'R': (-75.0, 90.0)}


def fk_rot(bones, tracks, F):
    """World rotations and positions (F, nb, 3, 3), (F, nb, 3) from {(tag, type): (F, n)}."""
    nb = len(bones)
    R = np.zeros((F, nb, 3, 3))
    P = np.zeros((F, nb, 3))
    for b in bones:
        n, p = b['i'], b['parent']
        t = tracks.get((b['tag'], 0))
        q = tracks.get((b['tag'], 1))
        t = np.broadcast_to(np.asarray(b['t'], float), (F, 3)) if t is None else np.asarray(t, float)[:F]
        q = np.broadcast_to(np.asarray(b['r'], float), (F, 4)) if q is None else np.asarray(q, float)[:F]
        lr = np.array([k.qmat(qq / np.linalg.norm(qq)) for qq in q])
        if p < 0:
            R[:, n], P[:, n] = lr, t
        else:
            R[:, n] = R[:, p] @ lr
            P[:, n] = P[:, p] + np.einsum('fij,fj->fi', R[:, p], t)
    return R, P


def hand_points(kp, world):
    """Hand points in camera axes (metres, relative to the wrist) whose picture matches the 2D landmarks: x, y from the
    image (pixels over this frame's pixels-per-metre at the hand, from the 2D spread against the world spread), depth
    from the hand model's world points. The world points alone disagreed with the picture: fingers matched them within
    4-6 deg but missed the 2D by 0.3-0.4 hand lengths on a test clip, the same depth trouble as the body."""
    kp = np.asarray(kp, float)
    w = np.asarray(world, float)
    d2 = np.linalg.norm(kp - kp.mean(0), axis=1).sum()
    dw = np.linalg.norm(w[:, :2] - w[:, :2].mean(0), axis=1).sum()
    ppm = d2 / max(dw, 1e-6)
    out = np.zeros((21, 3))
    out[:, :2] = (kp - kp[0]) / ppm
    out[:, 2] = w[:, 2] - w[0, 2]
    return out


def palm(a_vec, l_vec):
    """Orthonormal palm frame from forward (wrist -> middle knuckle) and lateral (index - pinky knuckle)."""
    return vf.basis(a_vec, l_vec)


def _slerp(qa, qb, w):
    qa, qb = np.asarray(qa, float), np.asarray(qb, float)
    if qa @ qb < 0:
        qb = -qb
    d = min(1.0, max(-1.0, float(qa @ qb)))
    th = math.acos(d)
    if th < 1e-6:
        return qa
    return (math.sin((1 - w) * th) * qa + math.sin(w * th) * qb) / math.sin(th)


def fill_quats(Q, ok, rate, fallback):
    """Interpolate quaternions across frames without a detection; long gaps ease to the fallback."""
    F = len(Q)
    out = np.array(Q, float)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return np.array(fallback, float)
    gap = int(GAP_S * rate)
    ease = max(1, int(0.25 * rate))
    for f in range(F):
        if ok[f]:
            continue
        a = idx[idx < f]
        b = idx[idx > f]
        fa = a[-1] if len(a) else None
        fb = b[0] if len(b) else None
        if fa is not None and fb is not None and fb - fa <= gap:
            out[f] = _slerp(Q[fa], Q[fb], (f - fa) / (fb - fa))
            continue
        # long gap or an end: ease from the nearest detection to the fallback
        da = f - fa if fa is not None else 1 << 30
        db = fb - f if fb is not None else 1 << 30
        near = fa if da <= db else fb
        w = min(1.0, min(da, db) / ease)
        out[f] = _slerp(Q[near], fallback[f], w)
    return k.continuous_quats(out)


def apply(bones, tracks, F, fps, cam, pose, hands, seg, speed, log=None, opts=None):
    opts = opts or {}
    """Returns (new tracks dict, stats). tracks: {(tag, type): (F, n)} of the read-back clip (local values)."""
    log = log if log is not None else {}
    by = {b['name']: b for b in bones}
    rig = vf.Rig(bones)
    R, P = fk_rot(bones, tracks, F)
    fps_v = float(pose['fps'])
    s, e = seg
    vid = s + np.arange(F) / fps * fps_v / speed            # video frame of each clip frame
    hk_ok = np.asarray(hands['ok'], bool)
    hw = np.asarray(hands['world'], float)
    rate = fps
    Cr = np.asarray(cam['R'], float)
    new = dict(tracks)
    stats = {}
    for side, si in (('L', 0), ('R', 1)):
        fa, ha = by['SKEL_%s_Forearm' % side], by['SKEL_%s_Hand' % side]
        nf, nh = fa['i'], ha['i']
        P0 = rig.P0
        a0 = P0[by['SKEL_%s_Finger20' % side]['i']] - P0[nh]
        l0 = P0[by['SKEL_%s_Finger10' % side]['i']] - P0[by['SKEL_%s_Finger40' % side]['i']]
        B0 = palm(a0, l0)
        # measured palm frame per clip frame (nearest video frame; NaN-free only where detected)
        j = np.clip(np.round(vid).astype(int), 0, len(hk_ok) - 1)
        ok = hk_ok[j, si] & np.isfinite(hw[j, si, 0, 0])
        Qrel = np.zeros((F, 4))
        Qcur = np.zeros((F, 4))
        for f in range(F):
            Rf = R[f, nf]
            Qcur[f] = k._mat_to_quat(Rf.T @ R[f, nh])             # the clip's own hand relative to the forearm
            if not ok[f]:
                continue
            w = hand_points(hands['kp'][j[f], si], hw[j[f], si]) if opts.get('hand_2d', True) else hw[j[f], si]
            a = Cr @ (w[9] - w[0])
            lv = Cr @ (w[5] - w[17])
            Bm = palm(a, lv)
            D = Bm @ B0.T                                     # rest palm -> measured palm (clip space)
            Rh = D @ rig.R0[nh]
            Qrel[f] = k._mat_to_quat(Rf.T @ Rh)
        # a palm that turns > 60 deg away from its neighbours' median is a flipped detection (front/back of the hand
        # confused): drop it before filling. Kept, it made the hand jump 151 deg between keys on a test clip.
        idx = np.where(ok)[0]
        if len(idx) > 4:
            Qc = k.continuous_quats(Qrel[idx])
            med = vf._median(Qc, max(3, int(0.15 * rate)))
            med /= np.linalg.norm(med, axis=1, keepdims=True)
            dev = np.degrees(2 * np.arccos(np.clip(np.abs(np.sum(Qc * med, 1)), 0, 1)))
            ok[idx[dev > 60.0]] = False
            log.setdefault('palm_flips', {})[side] = int((dev > 60.0).sum())
        Qrel_f = fill_quats(np.where(ok[:, None], Qrel, Qcur), ok, rate, Qcur)
        # limits relative to the forearm: bend (swing of the hand's length axis) and turn about it
        lim_hits = 0
        tw_prev = 0.0
        for f in range(F):
            Mrel = k.qmat(Qrel_f[f] / np.linalg.norm(Qrel_f[f]))
            Lrest = k.qmat(np.asarray(ha['r'], float) / np.linalg.norm(ha['r']))
            d = Lrest.T @ Mrel                                # relative to the rest local
            dq = k._mat_to_quat(d)
            hx = vf.unit(d @ np.array([1.0, 0, 0]))
            bend = math.degrees(math.acos(max(-1.0, min(1.0, hx[0]))))
            tw = 2 * math.degrees(math.atan2(dq[0], dq[3]))
            tw = (tw + 180) % 360 - 180
            lo, hi = TWIST[side]
            if bend > WRIST_MAX or not lo <= tw <= hi:
                lim_hits += 1
                sw = vf.rot_between(np.array([1.0, 0, 0]), hx)
                sw = vf.slerp_m(np.eye(3), sw, min(1.0, WRIST_MAX / max(bend, 1e-6)))
                # past the range: hold the limit on the side the hand was last on (a turn wrapping past 180 deg
                # otherwise jumped from one limit to the other in one key)
                twc_d = tw if lo <= tw <= hi else (lo if abs(tw_prev - lo) <= abs(tw_prev - hi) else hi)
                tw_prev = twc_d
                d = sw @ vf.axis_angle([1.0, 0, 0], math.radians(twc_d))
                Qrel_f[f] = k._mat_to_quat(Lrest @ d)
            else:
                tw_prev = tw
        Qrel_f = k.continuous_quats(Qrel_f)
        Qrel_f = k.lowpass2(Qrel_f, rate, CUTOFF)
        Qrel_f /= np.linalg.norm(Qrel_f, axis=1, keepdims=True)
        new[(ha['tag'], 1)] = Qrel_f
        # fingers: the most likely of the game's own finger poses for the measured segment directions (video_fingers.py)
        hd = vg.Hand(rig, side)
        okf = hk_ok[j, si] & np.isfinite(hw[j, si]).all((1, 2))
        fi_ = np.where(okf)[0]
        c = np.repeat(hd.relaxed()[None], F, 0)
        bad = 0
        seg_err = None
        if len(fi_) > 2:
            M = hd.measured(hw[j[fi_], si])
            ci = hd.solve(M)
            e = np.median(hd.err(ci, M), axis=1)
            good = e < FINGER_ERR_MAX                          # no hand shape fits: the detector read the hand back to front
            bad = int((~good).sum())
            seg_err = float(np.median(hd.err(ci[good], M[good]))) if good.any() else None
            fi_, ci = fi_[good], ci[good]
        if len(fi_) > 2:
            t_ = np.arange(F)
            raw = np.stack([np.interp(t_, fi_, ci[:, n]) for n in range(ci.shape[1])], 1)
            dist = np.min(np.abs(t_[:, None] - fi_[None, :]), axis=1) / rate
            w = np.clip((dist - FINGER_GAP_S) / 0.4, 0, 1)[:, None]        # far from any detection: the game's relaxed hand
            c = raw * (1 - w) + c * w
            c = k.lowpass2(vf._median(c, 0.2 * rate), rate, FINGER_CUTOFF)
        for bn, q in hd.quats(c).items():
            new[(by[bn]['tag'], 1)] = q
        stats[side] = {'detected_pct': float(ok.mean() * 100), 'limit_frames': lim_hits, 'finger_bad_frames': bad, 'finger_seg_err_deg': seg_err}
    log.update(stats)
    return new, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ycd', required=True)
    ap.add_argument('--pose', required=True)
    ap.add_argument('--hands', required=True)
    ap.add_argument('--fit', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--skel', default=SKEL_M)
    a = ap.parse_args()
    bones = k.read_skeleton_xml(a.skel)
    ycd = k.read_ycd_xml(a.ycd)
    clip = ycd['clips'][0]
    v = k.clip_view(ycd, clip, {b['tag'] for b in bones})
    fit = json.load(open(a.fit))
    cam = {kk: (np.asarray(vv, float) if isinstance(vv, list) else vv) for kk, vv in fit['cam'].items()}
    pose = dict(np.load(a.pose))
    hands = dict(np.load(a.hands))
    F = v['frames']
    tracks, stats = apply(bones, {kk: np.asarray(vv, float) for kk, vv in v['tracks'].items()}, F, fit['fps'], cam, pose,
                          hands, fit['segment'], fit['speed'])
    cname = clip['hash']                                     # 'soda_pop' ('name' is 'pack:/soda_pop.clip')
    anim = {'name': v['anim'], 'frames': F, 'duration': v['duration'], 'fps': fit['fps'],
            'tracks': [(t, ty, val) for (t, ty), val in sorted(tracks.items())]}
    k.write_ycd_xml(a.out, [anim], [{'name': cname, 'anim': v['anim']}])
    print(json.dumps(stats))


if __name__ == '__main__':
    main()
