"""Second pass over a video's body points for fast arms and crowded pictures.

    <pose venv python> -I video_pose_multi.py --video in.mp4 --pose pose.npz --out pose2.npz [--range 0:768,900:1200]
    <python with cv2>  -I video_pose_multi.py --video in.mp4 --pose pose.npz --cand pose2.cand.npz --out pose2.npz   (arms again only)

video_pose.py tracks (VIDEO mode): after a fast arm swing it can hold on to somebody else's arm in the background for
several frames. This pass
 1. asks the detector about every frame on its own (IMAGE mode, up to 3 people) in many views of the person that
    pose.npz found (crop sizes, mirrored, tilted), keeps the answers whose hips are at that person's hips, and takes the
    middle of them for the body and legs;
 2. picks each arm (elbow + wrist) from all answers over the whole range at once: the arm must look like this person's
    arm (colour learnt from the frames where all views agree) and must move on smoothly (Viterbi).
Writes the same keys as pose.npz plus spread (F, 33) and arm_cost (F, 2); all answers go to <out>.cand.npz.
"""
import argparse
import os

import numpy as np

SWAP = [0, 4, 5, 6, 1, 2, 3, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17, 20, 19, 22, 21, 24, 23, 26, 25, 28, 27, 30, 29, 32, 31]
# (crop side in torso lengths, mirrored, tilt in degrees)
VIEWS = [(4.2, 0, 0), (4.2, 1, 0), (5.2, 0, 0), (5.2, 1, 0), (6.2, 0, 0), (4.8, 0, 25), (4.8, 0, -25), (4.8, 1, 40), (4.8, 0, -40)]
ARM = {0: (11, 13, 15, 17, 19, 21), 1: (12, 14, 16, 18, 20, 22)}
NC = len(VIEWS)


def middle(P):
    """Geometric median of (n, J, d) over n."""
    m = np.median(P, 0)
    for _ in range(12):
        w = 1.0 / np.maximum(np.linalg.norm(P - m, axis=-1, keepdims=True), 1e-4)
        m = (P * w).sum(0) / w.sum(0)
    return m


def ranges(text, F):
    return [tuple(int(v) for v in r.split(':')) for r in text.split(',')] if text else [(0, F)]


def body_track(kp, fps):
    hip, sh = kp[:, 23:25].mean(1), kp[:, 11:13].mean(1)
    mid, tor = hip * 0.6 + sh * 0.4, np.linalg.norm(hip - sh, axis=1)
    F = len(kp)
    w, w2 = int(0.15 * fps), int(1.0 * fps)
    cen = np.array([np.nanmedian(mid[max(0, f - w):f + w + 1], 0) for f in range(F)])
    T = np.array([np.nanpercentile(tor[max(0, f - w2):f + w2 + 1], 75) for f in range(F)])
    hipm = np.array([np.nanmedian(hip[max(0, f - 6):f + 7], 0) for f in range(F)])
    return cen, T, hipm


def ask(a, kp, fps, spans):
    """Every answer of every view: K (F, NC, 33, 2), V (F, NC, 33), Wd (F, NC, 33, 3); NaN = none."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    F, N = len(kp), 640
    cen, T, hipm = body_track(kp, fps)
    K, V, Wd = np.full((F, NC, 33, 2), np.nan, np.float32), np.full((F, NC, 33), np.nan, np.float32), np.full((F, NC, 33, 3), np.nan, np.float32)
    lm = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=a.model), running_mode=vision.RunningMode.IMAGE, num_poses=3,
        min_pose_detection_confidence=0.25, min_pose_presence_confidence=0.25))
    cap = cv2.VideoCapture(a.video)
    want = np.zeros(F, bool)
    for s, e in spans:
        want[s:e] = True
    for f in range(F):
        if not want[f]:
            cap.grab()
            continue
        ok, im = cap.read()
        if not ok:
            break
        if not np.isfinite(cen[f]).all():
            continue
        rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        for n, (s, flip, tilt) in enumerate(VIEWS):
            k = N / (s * T[f])
            M = cv2.getRotationMatrix2D((float(cen[f, 0]), float(cen[f, 1])), tilt, k)
            M[:, 2] += N / 2 - cen[f]
            crop = cv2.warpAffine(rgb, M, (N, N), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
            res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop[:, ::-1] if flip else crop)))
            best = 0.4 * T[f]
            for i, lms in enumerate(res.pose_landmarks):
                q = np.array([[p.x, p.y] for p in lms])
                v = np.array([p.visibility if p.visibility is not None else 1.0 for p in lms])
                w = np.array([[p.x, p.y, p.z] for p in res.pose_world_landmarks[i]])
                if flip:
                    q[:, 0], w[:, 0] = 1 - q[:, 0], -w[:, 0]
                    q, v, w = q[SWAP], v[SWAP], w[SWAP]
                q = cv2.transform((q * N)[None], cv2.invertAffineTransform(M))[0]
                if tilt:                                      # the picture was turned by +tilt (counter-clockwise on screen)
                    c_, s_ = np.cos(np.radians(tilt)), np.sin(np.radians(tilt))
                    w = np.stack([c_ * w[:, 0] - s_ * w[:, 1], s_ * w[:, 0] + c_ * w[:, 1], w[:, 2]], 1)
                d = np.linalg.norm(q[23:25].mean(0) - hipm[f])
                if d < best:
                    best, K[f, n], V[f, n], Wd[f, n] = d, q, v, w
        if f % 100 == 0:
            print('POSE2 frame', f, flush=True)
    return K, V, Wd


def along(p, q, n=7, lo=0.15, hi=1.0):
    t = np.linspace(lo, hi, n)[:, None]
    return p + (q - p) * t


def arms(video, kp, K, spans, T, world, Wd, vis, V, fps=30.0, wt_col=1.0, wt_move=2.0, skip=0.6, gap=20):
    """Choose each arm from the answers: looks like this person's arm, moves on smoothly. Edits kp, world, vis."""
    import cv2
    F = len(kp)
    cost_out = np.full((F, 2), np.nan)
    cap = cv2.VideoCapture(video)
    lab = {}
    need = np.zeros(F, bool)
    for s, e in spans:
        need[s:e] = True
    for f in range(F):
        if not need[f]:
            cap.grab()
            continue
        ok, im = cap.read()
        if not ok:
            break
        h, w = im.shape[:2]
        sm = cv2.cvtColor(cv2.resize(im, (w // 2, h // 2), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB)
        lab[f] = cv2.GaussianBlur(sm, (0, 0), 1.2)

    def look(f, pts):
        im = lab[f]
        x = np.clip((pts[:, 0] / 2).astype(int), 0, im.shape[1] - 1)
        y = np.clip((pts[:, 1] / 2).astype(int), 0, im.shape[0] - 1)
        return im[y, x].astype(float)

    def bins(c):
        return (c[:, 0] / 32).astype(int), np.clip((c[:, 1] - 96) / 3, 0, 31).astype(int), np.clip((c[:, 2] - 96) / 3, 0, 31).astype(int)

    for side, idx in ARM.items():
        sh, el, wr = idx[:3]
        # how much more a colour is this arm than what lies beside the arm (log ratio of two histograms), from the
        # frames where the views agree
        hp, hn = [np.full((8, 32, 32), 0.02) for _ in (0, 1)], [np.full((8, 32, 32), 0.02) for _ in (0, 1)]
        for f in sorted(lab):
            P = K[f][np.isfinite(K[f, :, 0, 0])]
            if len(P) < 4:
                continue
            m = np.median(P, 0)
            if np.median(np.linalg.norm(P[:, (el, wr)] - m[[el, wr]], axis=-1)) < 0.06 * T[f]:
                for g, (p, q, lo) in enumerate(((m[sh], m[el], 0.35), (m[el], m[wr], 0.1))):
                    np.add.at(hp[g], bins(look(f, along(p, q, n=9, lo=lo))), 1)
                    u = np.array([p[1] - q[1], q[0] - p[0]]) / max(np.linalg.norm(q - p), 1.0)
                    for o in (-0.45, -0.3, 0.3, 0.45):
                        np.add.at(hn[g], bins(look(f, along(p, q, n=9, lo=lo) + o * T[f] * u)), 1)
        llr = []
        for g in (0, 1):
            x, y = (cv2.GaussianBlur(h.reshape(8 * 32, 32).astype(np.float32), (3, 1), 0).reshape(8, 32, 32) + 0.02 for h in (hp[g], hn[g]))
            llr.append(np.clip(np.log(x / x.sum()) - np.log(y / y.sum()), -3, 3))

        def armlike(f, p, q, g, lo):
            """-3 .. 3: do the points of this segment look like the arm? The detector's line may lie up to 0.07 torso beside it."""
            u = np.array([p[1] - q[1], q[0] - p[0]]) / max(np.linalg.norm(q - p), 1.0)
            return max(llr[g][bins(look(f, along(p, q, n=9, lo=lo) + o * T[f] * u))].mean() for o in (-0.07, 0.0, 0.07))

        for s0, e0 in spans:
            fr = [f for f in range(s0, min(e0, F)) if f in lab]
            cand, unary = [], []
            for f in fr:
                S0 = kp[f, sh]
                seen = np.isfinite(S0).all() and np.isfinite(T[f])          # no shoulder: the frame has no candidates
                P = [kp[f, (el, wr), :]] if seen and np.isfinite(kp[f, el, 0]) else []
                tag = [-1] if P else []
                for n in range(NC):
                    if seen and np.isfinite(K[f, n, el, 0]):
                        P.append(K[f, n][[el, wr]] + (S0 - K[f, n, sh]) * 0.5)
                        tag.append(n)
                u = []
                for p in P:
                    c = np.mean([np.clip(1.0 - armlike(f, S0, p[0], 0, 0.35), 0, 3), np.clip(1.0 - armlike(f, p[0], p[1], 1, 0.1), 0, 3)])
                    others = np.array([np.linalg.norm(q - p, axis=1).mean() for q in P])
                    c += 0.3 * (1 - (others < 0.15 * T[f]).mean())      # few views agree
                    u.append(wt_col * c)
                cand.append((np.array(P) - S0 if P else np.zeros((0, 2, 2)), tag))      # relative to the shoulder
                unary.append(np.array(u))
            # Viterbi over frames; it may leave out a run of frames (cost `skip` each) that no
            # view got right. An elbow and wrist that cross 18 torso lengths a second did not move: another arm was found
            n_f, acc, back = len(fr), [], []
            far = None                                               # best state more than `gap` frames back: (cost - skip * frame, frame, n)
            for i in range(n_f):
                u = unary[i]
                if i > gap and len(acc[i - gap - 1]):
                    v = (acc[i - gap - 1].min() - skip * (i - gap - 1), i - gap - 1, int(acc[i - gap - 1].argmin()))
                    far = v if far is None or v < far else far
                if len(u) == 0:
                    acc.append(np.zeros(0))
                    back.append([])
                    continue
                best, bk = np.full(len(u), skip * i), [None] * len(u)
                if far is not None:                                  # a gap longer than `gap` must not throw away what came before it
                    c0 = far[0] + skip * (i - 1) + wt_move
                    for n in np.where(c0 < best)[0]:
                        best[n], bk[n] = c0, (far[1], far[2])
                for j in range(1, min(i, gap) + 1):
                    if len(acc[i - j]) == 0:
                        continue
                    d = np.linalg.norm(cand[i][0][:, None] - cand[i - j][0][None], axis=-1).mean(-1) / T[fr[i]]
                    c = acc[i - j][None] + skip * (j - 1) + wt_move * np.clip(d - 0.03 * j, 0, 1.0) + 8.0 * np.clip(d - 18.0 / fps * j, 0, 1.0)
                    m = c.argmin(1)
                    for n in np.where(c.min(1) < best)[0]:
                        best[n], bk[n] = c[n, m[n]], (i - j, int(m[n]))
                acc.append(u + best)
                back.append(bk)
            ends = [(acc[i].min() + skip * (n_f - 1 - i), i, int(acc[i].argmin())) for i in range(n_f) if len(acc[i])]
            if not ends:
                continue
            _, i, n = min(ends)
            pick = {}
            while True:
                pick[i] = n
                if back[i][n] is None:
                    break
                i, n = back[i][n]
            good = sorted(pick)
            rel = {}
            for i in good:
                f = fr[i]
                P, tag = cand[i]
                near = [q for q in range(len(P)) if np.linalg.norm(P[q] - P[pick[i]], axis=1).mean() < 0.12 * T[f]]
                src = [tag[q] for q in near if tag[q] >= 0]
                cost_out[f, side] = unary[i][pick[i]]
                q = np.full((len(idx) - 1, 2), np.nan)
                q[:2] = np.median(P[near], 0)
                w3 = world[f, list(idx[1:])] - world[f, sh]
                if src:
                    q[2:] = np.median(K[f][src][:, list(idx[3:])] - K[f][src][:, [wr]], 0) + q[1]
                    w3 = np.median(Wd[f][src][:, list(idx[1:])] - Wd[f][src][:, [sh]], 0)
                    vis[f, list(idx[1:])] = np.median(V[f][src][:, list(idx[1:])], 0)
                else:
                    q[2:] = kp[f, list(idx[3:])] - kp[f, sh]
                rel[i] = (q, w3)
            x = np.array(good)
            Q, W3 = np.array([rel[i][0] for i in good]), np.array([rel[i][1] for i in good])
            for i, f in enumerate(fr):
                if i in pick:
                    q, w3 = rel[i]
                else:                                         # left out: the straight line between the good frames around it
                    q = np.array([[np.interp(i, x, Q[:, m, n]) for n in range(2)] for m in range(Q.shape[1])])
                    w3 = np.array([[np.interp(i, x, W3[:, m, n]) for n in range(3)] for m in range(W3.shape[1])])
                    vis[f, list(idx[1:])] = np.minimum(vis[f, list(idx[1:])], 0.4)
                kp[f, list(idx[1:])] = q + kp[f, sh]
                world[f, list(idx[1:])] = w3 + world[f, sh]
            out = [fr[i] for i in range(n_f) if i not in pick]
            if out:
                runs = np.split(np.array(out), np.where(np.diff(out) > 1)[0] + 1)
                print('POSE2 %s arm: no view was right in %d frames, filled: %s' % ('left' if side == 0 else 'right', len(out), ' '.join('%d-%d' % (r[0], r[-1]) for r in runs)))
    return cost_out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', required=True)
    ap.add_argument('--pose', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--range', default='')
    ap.add_argument('--cand', default='')
    ap.add_argument('--no-arms', action='store_true')
    ap.add_argument('--model', default=os.environ.get('INF_POSE_MODEL', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'pose_landmarker_heavy.task')))
    a = ap.parse_args()
    p = dict(np.load(a.pose))
    kp, vis, world = (np.array(p[k], float) for k in ('kp', 'vis', 'world'))
    F, fps = len(kp), float(p['fps'])
    spans = ranges(a.range, F)
    if a.cand:
        c = np.load(a.cand)
        K, V, Wd = c['K'].astype(float), c['V'].astype(float), c['Wd'].astype(float)
    else:
        K, V, Wd = ask(a, kp, fps, spans)
        np.savez_compressed(a.out.replace('.npz', '') + '.cand.npz', K=K, V=V, Wd=Wd)
    _, T, _ = body_track(kp, fps)
    spread, n_used, few = np.full((F, 33), np.nan), [], 0
    first = kp.copy()
    for s, e in spans:
        for f in range(s, min(e, F)):
            g = np.isfinite(K[f, :, 0, 0])
            n_used.append(g.sum())
            if g.sum() < 2:
                few += 1
                continue
            m = middle(K[f, g])
            spread[f] = np.median(np.linalg.norm(K[f, g] - m, axis=-1), 0) / T[f]
            body = [j for j in range(33) if j not in ARM[0][1:] + ARM[1][1:]] if not a.no_arms else list(range(33))
            mw = middle(Wd[f, g])
            kp[f, body], world[f, body], vis[f, body] = m[body], mw[body], np.median(V[f, g], 0)[body]
    out = dict(p, kp=kp, vis=vis, world=world, spread=spread)
    if not a.no_arms:
        out['arm_cost'] = arms(a.video, kp, K, spans, T, world, Wd, vis, V, fps)
        mv = [np.concatenate([np.linalg.norm(first[s:e, w] - kp[s:e, w], axis=1) > 0.3 * np.nanmedian(T) for s, e in spans]).mean() for w in (15, 16)]
        print('POSE2 wrist moved by over 0.3 torso against the first pass: left %.1f%% right %.1f%% of frames' % (100 * mv[0], 100 * mv[1]))
    np.savez(a.out, **out)
    print('POSE2 %d frames, answers per frame %.1f of %d, kept the first pass in %d -> %s' % (len(n_used), np.mean(n_used), NC, few, a.out))


if __name__ == '__main__':
    main()
