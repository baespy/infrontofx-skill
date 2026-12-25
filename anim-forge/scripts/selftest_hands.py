"""Self-test of the finger fit (video_fingers.py) and of the arm choice (video_pose_multi.arms).

    python -I selftest_hands.py        about 20 s, no MediaPipe needed

Fingers: hand poses drawn from the game's own spread -> segment directions with 15 deg noise -> solve. The joints must come
back closer than the relaxed hand does, and a hand whose fingers are swapped must give a clearly worse fit.
Arms: a drawn person swings a bare arm in front of a red wall with somebody else's arm beside it. In some frames most
views name the wrong arm, in others all do. The chosen wrist must stay on the right arm; two mutants must fail.
"""
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from paths import SKEL_M as SKEL  # noqa: E402


def fingers():
    import animkit as k
    import video_fingers as vg
    import video_fit as vf
    if not os.path.exists(SKEL) or not os.path.isfile(vg.PRIOR):
        return [], 'fingers skipped (needs PED_REF_M and finger_prior.json)'
    rig = vf.Rig(k.read_skeleton_xml(SKEL))
    rng, fails, note = np.random.default_rng(5), [], []
    for side in 'LR':
        hd = vg.Hand(rig, side)
        c = rng.normal(0, 1, (60, len(hd.pr['sd']))) * hd.pr['sd']
        M = hd.dirs(c) + rng.normal(0, np.radians(15.0) / np.sqrt(2), (60, 15, 3))
        M /= np.linalg.norm(M, axis=-1, keepdims=True)
        s = hd.solve(M)
        V = [(hd.pr['mean'] + x @ hd.pr['basis']).reshape(-1, 15, 3) for x in (c, s, np.repeat(hd.relaxed()[None], 60, 0))]
        R = [vg.exp(v) for v in V]

        def ang(a, b):
            return np.degrees(np.arccos(np.clip((np.einsum('fnij,fnij->fn', a, b) - 1) / 2, -1, 1))).mean()
        e, e0 = ang(R[0], R[1]), ang(R[0], R[2])
        swap = hd.err(hd.solve(M[:, [12, 13, 14, 9, 10, 11, 6, 7, 8, 3, 4, 5, 0, 1, 2]]), M[:, [12, 13, 14, 9, 10, 11, 6, 7, 8, 3, 4, 5, 0, 1, 2]]).mean()
        good = hd.err(s, M).mean()
        if not e < 0.75 * e0:
            fails.append('%s fingers: joint error %.1f deg, relaxed hand %.1f' % (side, e, e0))
        if not swap > 1.5 * good:
            fails.append('%s fingers: a hand with swapped fingers fits as well (%.1f against %.1f)' % (side, swap, good))
        note.append('%s joints %.1f deg (relaxed %.1f)' % (side, e, e0))
    return fails, ', '.join(note)


def arms():
    import cv2
    import video_pose_multi as vm
    F, T, fps, n = 90, 100.0, 30.0, vm.NC
    rng = np.random.default_rng(3)
    wall, skin, shirt = (40, 40, 190), (130, 160, 215), (35, 30, 30)
    kp = np.zeros((F, 33, 2))
    kp[:, 11], kp[:, 12], kp[:, 23], kp[:, 24] = (250, 150), (170, 150), (240, 250), (180, 250)
    ph = 0.5 + 0.5 * np.sin(np.arange(F) / fps * 2 * np.pi * 0.8)                 # right arm: down .. up
    a = np.radians(80 - 160 * ph)
    u = np.stack([-np.cos(a), np.sin(a)], 1)
    kp[:, 14], kp[:, 16] = kp[:, 12] + 45 * u, kp[:, 12] + 90 * u
    kp[:, 13], kp[:, 15] = (262, 195), (265, 240)
    for j, w in ((17, 15), (19, 15), (21, 15), (18, 16), (20, 16), (22, 16)):
        kp[:, j] = kp[:, w]
    truth = kp.copy()
    other = np.array([[148.0, 190.0], [132.0, 232.0]])                            # somebody else's forearm beside the person
    path = os.path.join(tempfile.mkdtemp(prefix='arms_'), 'a.avi')
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*'MJPG'), fps, (420, 420))
    for f in range(F):
        im = np.full((420, 420, 3), wall, np.uint8)
        cv2.line(im, (136, 215), (132, 232), skin, 16)
        cv2.rectangle(im, (168, 140), (252, 260), shirt, -1)
        for s, e, w in ((11, 13, 15), (12, 14, 16)):
            cv2.polylines(im, [truth[f, [s, e, w]].astype(np.int32)], False, skin, 18)
        vw.write(np.clip(im + rng.normal(0, 4, im.shape), 0, 255).astype(np.uint8))
    vw.release()
    K = truth[:, None] + rng.normal(0, 1.5, (F, n, 33, 2))
    first = truth.copy()
    up = np.where(ph > 0.93)[0]
    allbad = up[up < up[0] + 12]                                                  # one swing: no view is right
    most = np.arange(60, 66)                                                      # most views are wrong
    for f in allbad:
        K[f][:, [14, 16]] = other + rng.normal(0, 1.5, (n, 2, 2))
        first[f, [14, 16]] = other
    for f in most:
        K[f, :n - 2][:, [14, 16]] = other + rng.normal(0, 1.5, (n - 2, 2, 2))
        K[f, :n - 2, 14], K[f, :n - 2, 16] = other[0], other[1]
        first[f, [14, 16]] = other
    for f in allbad:
        K[f, :, 14], K[f, :, 16] = other[0], other[1]

    def err(first=first, K=K, **kw):
        q = first.copy()
        W, V = np.zeros((F, n, 33, 3)), np.ones((F, n, 33))
        vm.arms(path, q, K, [(0, F)], np.full(F, T), np.zeros((F, 33, 3)), W, np.ones((F, 33)), V, fps, **kw)
        return np.linalg.norm(q[:, 16] - truth[:, 16], axis=1) / T
    fails = []
    e = err()
    if not (e.max() < 0.35 and np.median(e) < 0.05):
        fails.append('arms: wrist off by %.2f torso at worst (frame %d), median %.3f' % (e.max(), e.argmax(), np.median(e)))
    m1, m2 = err(skip=1e6), np.linalg.norm(first[:, 16] - truth[:, 16], axis=1) / T
    if not m1.max() > 0.6:
        fails.append('arms mutant: without leaving frames out the wrong arm should win in %d frames, worst %.2f' % (len(allbad), m1.max()))
    if not m2.max() > 0.6:
        fails.append('arms mutant: the first pass should be wrong here')
    # nobody found for longer than the search looks back: what came before the hole must stay right
    f2, K2 = first.copy(), K.copy()
    f2[30:56], K2[30:56] = np.nan, np.nan
    e2 = np.delete(err(f2, K2), np.arange(30, 56))
    if not (np.isfinite(e2).all() and e2.max() < 0.35):
        fails.append('arms: after a hole of 26 frames the wrist is off by %.2f torso' % np.nanmax(e2))
    # for 30 frames most views hold the other arm, which does not move: only the colour can tell
    f3, K3 = truth.copy(), truth[:, None] + rng.normal(0, 1.5, (F, n, 33, 2))
    f3[40:70, [14, 16]] = other
    K3[40:70, :n - 3, 14], K3[40:70, :n - 3, 16] = other[0], other[1]
    apart = np.linalg.norm(truth[:, 16] - other[1], axis=1) / T > 0.5               # where the true arm lies on the other one nothing can tell them apart
    e3, m3 = err(f3, K3)[apart], err(f3, K3, wt_col=0.0)[apart]
    if not e3.max() < 0.35:
        fails.append('arms: 30 frames with the other arm in most views, wrist off by %.2f torso' % e3.max())
    if not m3.max() > 0.6:
        fails.append('arms mutant: without the colour the other arm should win (worst %.2f)' % m3.max())
    return fails, 'arm choice worst %.2f torso (first pass %.2f, no leaving out %.2f), %d frames with no right view; hole %.2f; other arm for 30 frames %.2f (no colour %.2f)' % (e.max(), m2.max(), m1.max(), len(allbad), np.nanmax(e2), e3.max(), m3.max())


def loops():
    """dance_loop: the floor step takes out slow floating, keeps a jump, and the seam meets both ends."""
    import dance_loop as dl
    fps, n = 60, 600
    t = np.arange(n) / fps
    flo = 0.07 + 0.05 * np.sin(2 * np.pi * t / 5)                                # floats 2 to 12 cm, closes after 10 s
    jump = np.where((t > 4.0) & (t < 4.5), 0.35 * np.sin((t - 4.0) / 0.5 * np.pi), 0)
    h = np.append(flo + jump, flo[0])
    r = h - dl.ground(h, fps)
    still = np.append((t < 3.8) | (t > 4.7), True)
    fails = []
    if np.abs(r[still]).max() > 0.02:
        fails.append('dance_loop: the foot stays %.3f m off the floor' % np.abs(r[still]).max())
    if not 0.2 < r.max() < 0.4:
        fails.append('dance_loop: a 0.35 m jump comes out as %.2f m' % r.max())
    if abs(r[0] - r[-1]) > 1e-6:
        fails.append('dance_loop: the floor step opens the loop')
    q = np.array([[0, 0, np.sin(a / 2), np.cos(a / 2)] for a in np.linspace(0, 2.0, 60)])
    for name, v in (('turn', q), ('turn stored with the other sign at its end', q)):
        v = v if name == 'turn' else np.concatenate([q[:50], -q[50:]])
        w = np.concatenate([v[-1:], dl.seam(v, 30, True), v[:1] * np.sign(v[-1] @ v[0] or 1)])
        step = np.degrees(2 * np.arccos(np.clip(np.abs((w[1:] * w[:-1]).sum(1)), 0, 1)))
        if step.max() > 12:
            fails.append('dance_loop: the seam of a %s jumps %.1f deg in one key' % (name, step.max()))
    return fails, 'loop: floor within %.1f cm, 35 cm jump kept as %.0f cm' % (100 * np.abs(r[still]).max(), 100 * r.max())


def helpers():
    """anim_preview moves the helper bones as the game does (mp_freemode.expr); without it a thigh looks caved in."""
    import animkit as k
    import anim_preview as ap
    if not os.path.exists(SKEL):
        return [], 'helpers skipped (no skeleton file)'
    bs = k.read_skeleton_xml(SKEL)
    ix = {b['name']: b['i'] for b in bs}
    th = bs[ix['SKEL_R_Thigh']]
    fails, tw, sw = [], np.radians(40.0), np.radians(50.0)
    for x, what in ((0.0, 'bent'), (tw, 'bent and twisted')):
        tr = {(th['tag'], 1): np.array([k.qmul(np.array(th['r'], float), ap.from_euler(x, 0.2, sw))])}
        W, W0 = ap.world_mats(bs, tr, 0), ap.world_mats(bs, tr, 0, helpers=False)
        a, b, b0 = W[ix['SKEL_R_Thigh'], :3, :3], W[ix['RB_R_ThighRoll'], :3, :3], W0[ix['RB_R_ThighRoll'], :3, :3]

        def along(m):
            return np.degrees(np.arccos(np.clip(a[:, 0] @ m[:, 0], -1, 1)))
        turn = np.degrees(np.arccos(np.clip((np.trace(a.T @ b) - 1) / 2, -1, 1)))
        if along(b) > 0.1 or abs(turn - np.degrees(x) / 2) > 0.1:
            fails.append('helpers: %s thigh, roll bone %.1f deg off its direction, %.1f deg off its twist' % (what, along(b), turn))
        if along(b0) < 40:
            fails.append('helpers mutant: without the rule the roll bone should stay behind')
    rest = {(th['tag'], 1): np.array([th['r']], float)}
    if np.abs(ap.world_mats(bs, rest, 0) - ap.world_mats(bs, None, 0)).max() > 1e-3:
        fails.append('helpers: the standing pose changes')
    return fails, 'helper bones follow the thigh at half twist'


if __name__ == '__main__':
    bad, notes = [], []
    for fn in (fingers, arms, loops, helpers):
        f_, n_ = fn()
        bad += f_
        notes.append(n_)
    print('\n'.join('FAIL ' + x for x in bad))
    print(('selftest_hands FAIL' if bad else 'selftest_hands ok') + ': ' + ' | '.join(notes))
    sys.exit(1 if bad else 0)
