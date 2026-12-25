"""Per-frame body keypoints of the one person in a video, with MediaPipe Pose Landmarker.

    <pose venv python> -I video_pose.py --video in.mp4 --out pose.npz [--model pose_landmarker_heavy.task]

Runs in the pose venv (mediapipe is not in the system Python; see video_to_anim.py). Writes pose.npz:
  kp     (F, 33, 2) image pixels (x right, y down)
  vis    (F, 33)    visibility 0..1 (NaN rows: no person found in that frame)
  world  (F, 33, 3) MediaPipe world landmarks, metres, origin between the hips, camera-aligned axes (x right, y down,
                    z away from the camera). The depth is a model guess ("Z is not metric", model card), used only to
                    pick front or back for each limb.
  fps, size (W, H), frames
Model: BlazePose GHUM 3D heavy, Apache 2.0 (Google model card, checked 2026-12-02). Single person only; the
model card puts people further than 4 m from the camera out of scope.
"""
import argparse
import os
import sys

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--video', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--model', default=os.environ.get('INF_POSE_MODEL', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'models', 'pose_landmarker_heavy.task')))
    a = ap.parse_args()
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python import vision

    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        raise SystemExit('cannot open %s' % a.video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    W = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    H = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    opts = vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=a.model),
                                        running_mode=vision.RunningMode.VIDEO, num_poses=1,
                                        min_pose_detection_confidence=0.5, min_pose_presence_confidence=0.5,
                                        min_tracking_confidence=0.5)
    kp, vis, world = [], [], []
    with vision.PoseLandmarker.create_from_options(opts) as lm:
        f = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int(round(f * 1000.0 / fps)))
            if res.pose_landmarks:
                p = res.pose_landmarks[0]
                w = res.pose_world_landmarks[0]
                kp.append([[q.x * W, q.y * H] for q in p])
                vis.append([q.visibility if q.visibility is not None else 1.0 for q in p])
                world.append([[q.x, q.y, q.z] for q in w])
            else:
                kp.append(np.full((33, 2), np.nan))
                vis.append(np.full(33, np.nan))
                world.append(np.full((33, 3), np.nan))
            f += 1
            if f % 100 == 0:
                print('POSE frame', f, flush=True)
    kp, vis, world = np.array(kp, float), np.array(vis, float), np.array(world, float)
    miss = int(np.isnan(vis[:, 0]).sum())
    np.savez(a.out, kp=kp, vis=vis, world=world, fps=fps, size=np.array([W, H]), frames=len(kp))
    print('POSE %d frames %dx%d at %.2f fps, no person in %d frames -> %s' % (len(kp), W, H, fps, miss, a.out))
    sys.exit(0 if miss < len(kp) else 1)


if __name__ == '__main__':
    main()
