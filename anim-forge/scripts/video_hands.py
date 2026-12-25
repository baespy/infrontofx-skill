"""Per-frame 21-point hands of the one person in a video, with MediaPipe Hand Landmarker.

    <pose venv python> -I video_hands.py --video in.mp4 --pose pose.npz --out hands.npz
        [--model hand_landmarker.task] [--mode crop|full|auto] [--crop 256] [--max-dist 0.3]

Runs in the pose venv (same as video_pose.py). The body model's hand points (17-22) are too coarse for wrist roll and
finger curl, so this finds the real hand skeleton around each body wrist of pose.npz (kp 15 = person's left, 16 = right).
Modes:
  crop (default) a square crop around each hand (side = 1.6 x forearm length elbow->wrist, min 64 px, centred on the
                 body wrist + hand points), upscaled to --crop px, Hand Landmarker in IMAGE mode, landmarks mapped back
                 to video pixels.
  full           whole frame, VIDEO (tracking) mode, 2 hands.
  auto           crop first, frames/hands it missed are filled from full.
Each detection goes to the left/right body wrist by the distance of its wrist landmark to the body wrist, not by the
handedness label (the label is stored in `label` and its disagreement is printed). A detection whose wrist landmark is
further than --max-dist x forearm length from the body wrist is dropped (wrong hand or wrong detection); one
detection is never given to both sides.
Writes hands.npz:
  kp     (F, 2, 21, 2) video pixels, [0 = left, 1 = right]; NaN where not found
  world  (F, 2, 21, 3) MediaPipe hand world landmarks, metres, origin at the hand's geometric centre, camera-aligned axes
                       (x right, y down, z away from the camera as in the model's convention); NaN where not found
  score  (F, 2)        hand presence/handedness score of the detection, NaN where not found
  ok     (F, 2) bool   a hand was found and kept
  wdist  (F, 2)        wrist landmark to body wrist distance / forearm length of the best candidate (NaN: no candidate)
  label  (F, 2) int8   model handedness label of the kept detection: 0 'Left', 1 'Right', -1 none
  votes  (F, 2) int8   number of views that found this hand (--multi)
  fps, size (W, H), frames
Model: MediaPipe Hand Landmarker (hand landmark full), Apache 2.0 (Google model card on Hugging Face litert-community,
checked 2026-12-02). Out of scope per the card: surveillance or identity recognition, human life-critical
decisions, counting hands in crowds, hands in gloves, occluded by objects or under heavy decorations. Limits: blur, heavy
self-occlusion and low light raise landmark error, fingertips worst; fingers of a hand below about 30 px are unreliable;
world landmarks' depth is a model guess; needs pose.npz (no person row -> no hands).
"""
import argparse
import os
import sys
import time

import numpy as np

SIDE_PTS = {0: (17, 19, 21), 1: (18, 20, 22)}
WRIST = {0: 15, 1: 16}
ELBOW = {0: 13, 1: 14}


def hand_box(kp, side, scale=1.6, min_side=64.0):
    """(cx, cy, side, forearm) of the crop around one hand, or None when the body wrist is missing."""
    w = kp[WRIST[side]]
    if not np.all(np.isfinite(w)):
        return None
    e = kp[ELBOW[side]]
    fore = float(np.linalg.norm(w - e)) if np.all(np.isfinite(e)) else 0.0
    tor = float(np.linalg.norm(kp[11:13].mean(0) - kp[23:25].mean(0)))
    if np.isfinite(tor):                                      # a forearm that points at the camera looks short; the hand does not
        fore = max(fore, 0.45 * tor)
    pts = kp[list(SIDE_PTS[side])]
    pts = pts[np.all(np.isfinite(pts), axis=1)]
    c = np.vstack([w[None], pts]).mean(axis=0)
    return float(c[0]), float(c[1]), max(scale * fore, min_side), fore


def label_of(cat):
    if not cat:
        return -1
    n = cat[0].category_name
    return 0 if n == 'Left' else 1 if n == 'Right' else -1


def parse(res, to_px):
    """List of dicts (px (21,2), world (21,3), score, label) for a HandLandmarkerResult; to_px maps normalised x, y."""
    out = []
    for i, lm in enumerate(res.hand_landmarks):
        px = np.array([to_px(q.x, q.y) for q in lm], float)
        wd = np.array([[q.x, q.y, q.z] for q in res.hand_world_landmarks[i]], float)
        cat = res.handedness[i] if i < len(res.handedness) else None
        out.append(dict(px=px, world=wd, score=float(cat[0].score) if cat else np.nan, label=label_of(cat)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', required=True)
    ap.add_argument('--pose', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--model', default=os.environ.get('INF_HAND_MODEL', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'hand_landmarker.task')))
    ap.add_argument('--mode', choices=('crop', 'full', 'auto'), default='crop')
    ap.add_argument('--crop', type=int, default=256, help='crop upscaled to this many px')
    ap.add_argument('--scale', type=float, default=1.6, help='crop side = scale x forearm length')
    ap.add_argument('--min-side', type=float, default=64.0)
    ap.add_argument('--max-dist', type=float, default=0.3, help='max wrist-landmark to body-wrist distance, x forearm')
    ap.add_argument('--conf', type=float, default=0.3, help='min hand detection / presence confidence')
    ap.add_argument('--multi', action='store_true', help='6 views per hand (3 crop sizes, mirrored); the view nearest to all others is kept')
    ap.add_argument('--sheet', default='', help='optional contact sheet jpg of 8 frames')
    a = ap.parse_args()
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python import vision

    pose = np.load(a.pose)
    pkp = pose['kp']
    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        raise SystemExit('cannot open %s' % a.video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    def make(mode):
        o = vision.HandLandmarkerOptions(base_options=BaseOptions(model_asset_path=a.model), running_mode=mode, num_hands=2,
                                         min_hand_detection_confidence=a.conf, min_hand_presence_confidence=a.conf,
                                         min_tracking_confidence=a.conf)
        return vision.HandLandmarker.create_from_options(o)

    lm_img = make(vision.RunningMode.IMAGE) if a.mode in ('crop', 'auto') else None
    lm_vid = make(vision.RunningMode.VIDEO) if a.mode in ('full', 'auto') else None
    kp = np.full((len(pkp), 2, 21, 2), np.nan)
    world = np.full((len(pkp), 2, 21, 3), np.nan)
    score = np.full((len(pkp), 2), np.nan)
    wdist = np.full((len(pkp), 2), np.nan)
    label = np.full((len(pkp), 2), -1, np.int8)
    ok = np.zeros((len(pkp), 2), bool)
    votes = np.zeros((len(pkp), 2), np.int8)
    sheet_rows = {}
    want = set(np.linspace(0, len(pkp) - 1, 8).astype(int).tolist()) if a.sheet else set()
    t_total, n_timed = 0.0, 0
    f = 0
    while f < len(pkp):
        okf, frame = cap.read()
        if not okf:
            break
        t0 = time.time()
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        boxes = {s: hand_box(pkp[f], s, a.scale, a.min_side) for s in (0, 1)}
        if not any(boxes.values()):
            f += 1
            if lm_vid is not None:  # keep the timestamps flowing; nothing to detect without a person
                pass
            continue
        cand = {0: [], 1: []}  # per side: list of detections (already in video px)
        crops = {}
        if lm_img is not None:
            for s, b in boxes.items():
                if b is None:
                    continue
                for mul, flip in (((0.8, 0), (0.8, 1), (1.05, 0), (1.05, 1), (1.4, 0), (1.4, 1)) if a.multi else ((1.0, 0),)):
                    cx, cy, side = b[0], b[1], b[2] * mul
                    k = a.crop / side
                    M = np.array([[k, 0, -(cx - side / 2) * k], [0, k, -(cy - side / 2) * k]], np.float32)
                    crop = cv2.warpAffine(rgb, M, (a.crop, a.crop), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
                    res = lm_img.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(crop[:, ::-1] if flip else crop)))
                    x0, y0 = cx - side / 2, cy - side / 2
                    got = parse(res, lambda x, y: (x0 + (1 - x if flip else x) * side, y0 + y * side))
                    if flip:
                        for g in got:
                            g['world'][:, 0] *= -1
                            g['label'] = 1 - g['label'] if g['label'] >= 0 else -1
                    cand[s] += got
                    crops.setdefault(s, (crop, x0, y0, side))
        if lm_vid is not None:
            res = lm_vid.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int(round(f * 1000.0 / fps)))
            full = parse(res, lambda x, y: (x * W, y * H))
            for s in (0, 1):
                cand[s] += full
        # pick per side the candidate whose wrist landmark is nearest the body wrist, never one detection for both sides
        best = {}
        for s, b in boxes.items():
            if b is None or not cand[s]:
                continue
            fore = max(b[3], 1.0)
            d = [float(np.linalg.norm(c['px'][0] - pkp[f, WRIST[s]])) / fore for c in cand[s]]
            i = int(np.argmin(d))
            near = [n for n in range(len(d)) if d[n] <= a.max_dist]
            if a.multi and len(near) > 2:                     # the answer nearest to all others
                P = np.array([cand[s][n]['px'] for n in near])
                i = near[int(np.median(np.linalg.norm(P[:, None] - P[None], axis=-1).mean(-1), axis=1).argmin())]
            votes[f, s] = len(near)
            best[s] = (cand[s][i], d[i])
            wdist[f, s] = d[i]
        if len(best) == 2:
            p0, p1 = best[0][0]['px'][0], best[1][0]['px'][0]
            if np.linalg.norm(p0 - p1) < 0.1 * max(boxes[0][3], boxes[1][3], 1.0):
                loser = 0 if best[0][1] > best[1][1] else 1
                del best[loser]
                wdist[f, loser] = np.nan
        for s, (c, d) in best.items():
            if d > a.max_dist:
                continue
            kp[f, s] = c['px']
            world[f, s] = c['world']
            score[f, s] = c['score']
            label[f, s] = c['label']
            ok[f, s] = True
        t_total += time.time() - t0
        n_timed += 1
        if f in want:
            sheet_rows[f] = (crops, {s: kp[f, s].copy() for s in (0, 1)}, boxes, rgb.copy())
        f += 1
        if f % 100 == 0:
            print('HANDS frame', f, flush=True)
    n = f
    kp, world, score, ok, wdist, label = kp[:n], world[:n], score[:n], ok[:n], wdist[:n], label[:n]
    if a.multi:                                               # one or two views alone were often wrong, or a hand on a poster behind
        ok &= (votes[:n] >= 3) & (wdist <= 0.24)
    if not ok.any():
        print('HANDS no hand found in any frame; nothing written (video_to_anim --no-hands makes the clip without them)')
        sys.exit(1)
    np.savez(a.out, votes=votes[:n], kp=kp, world=world, score=score, ok=ok, wdist=wdist, label=label, fps=fps, size=np.array([W, H]), frames=n)
    has = ~np.isnan(pkp[:n, 15, 0])
    print('HANDS mode=%s %d frames (person in %d), found left %.1f%% right %.1f%%, %.0f ms/frame -> %s' % (
        a.mode, n, int(has.sum()), 100.0 * ok[has, 0].mean(), 100.0 * ok[has, 1].mean(), 1000.0 * t_total / max(n_timed, 1), a.out))
    if a.sheet and sheet_rows:
        write_sheet(a.sheet, sheet_rows, cv2)
    sys.exit(0)


BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (0, 9), (9, 10), (10, 11), (11, 12), (0, 13), (13, 14),
         (14, 15), (15, 16), (0, 17), (17, 18), (18, 19), (19, 20), (5, 9), (9, 13), (13, 17)]


def write_sheet(path, rows, cv2, tile=320):
    """Contact sheet: one row per sampled frame, left and right hand crops with the landmarks drawn (thumb red, wrist white)."""
    cols = []
    for f in sorted(rows):
        crops, kps, boxes, rgb = rows[f]
        line = []
        for s in (0, 1):
            b = boxes[s]
            img = np.zeros((tile, tile, 3), np.uint8)
            if b is not None:
                cx, cy, side = b[0], b[1], max(b[2], 96.0)
                x0, y0 = cx - side / 2, cy - side / 2
                k = tile / side
                M = np.array([[k, 0, -x0 * k], [0, k, -y0 * k]], np.float32)
                img = cv2.cvtColor(cv2.warpAffine(rgb, M, (tile, tile), flags=cv2.INTER_CUBIC), cv2.COLOR_RGB2BGR)
                p = (kps[s] - np.array([x0, y0])) * k
                if np.all(np.isfinite(p)):
                    for i, j in BONES:
                        col = (0, 0, 255) if max(i, j) <= 4 else (0, 255, 255) if max(i, j) <= 8 else (0, 255, 0) if max(i, j) <= 12 else (255, 128, 0) if max(i, j) <= 16 else (255, 0, 255)
                        cv2.line(img, tuple(int(v) for v in p[i]), tuple(int(v) for v in p[j]), col, 2)
                    for q in p:
                        cv2.circle(img, (int(q[0]), int(q[1])), 3, (255, 255, 255), -1)
                    cv2.circle(img, (int(p[0][0]), int(p[0][1])), 6, (255, 255, 255), 2)
                else:
                    cv2.putText(img, 'no hand', (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
            cv2.putText(img, 'f%d %s' % (f, 'L' if s == 0 else 'R'), (6, tile - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            line.append(img)
        cols.append(np.hstack(line))
    # 2 columns of (L|R) pairs, 4 rows
    if len(cols) % 2:
        cols.append(np.zeros_like(cols[0]))
    grid = np.vstack([np.hstack(cols[i:i + 2]) for i in range(0, len(cols), 2)])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    cv2.imwrite(path, grid, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print('HANDS sheet ->', path)


if __name__ == '__main__':
    main()
