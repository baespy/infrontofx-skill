"""Video part of the anim-forge self-test: the video route recovers a known motion.

    python -I selftest_video.py            fast (called by selftest.py, ~10 s): synthetic keypoints
    python -I selftest_video.py --video    slow (~3-5 min): the known clip rendered to an mp4, MediaPipe, fit, compare

A known ped clip (CMU chicken dance 18_15 retargeted, first 4 s) is put in front of a pinhole camera that is
turned and tilted. The test makes MediaPipe-style input itself: 2D pixels of the joints (+2 px noise) and camera-axis
"world" landmarks around the hips with a depth error, using its own forward kinematics and its own joint table (it
does not reuse video_fit's mapping or constants). video_fit.fit must then give back
  - limb directions (upper arm, forearm, thigh, calf) in the camera frame: mean < LIMB_MEAN, worst frame < LIMB_MAX deg
  - thigh orientation including twist: mean < TWIST_MEAN deg (the chicken's knees bend about the game's knee axis)
  - elbows bend about the game's own elbow axis: forearm local rotation axis within HINGE_MEAN deg of local Z
    (measured on 27k frames of the game's nightclub dance clips: forearm local axis (0, 0, 1), spread 0.005;
    the chicken read-back itself bends 30 deg off it, a bvh.py retarget artefact, so its upper-arm twist is no truth)
  - joints reprojected onto the input pixels: mean < REPROJ_PCT % of the image body height
Mutants that must fail: left/right swapped, depth choice flipped, twist dropped, camera->game matrix mirrored.
Skipped (with a note) when PED_REF_M or CMU_18_15 is not set.
"""
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
from paths import PARTS, REF_M, SKEL_M  # noqa: E402

FREEMODE = SKEL_M
CMU_18_15 = os.environ.get('CMU_18_15', '')   # path of CMU mocap 18_15.bvh: the known clip is built from it
CHICKEN = ''
LIMB_MEAN, LIMB_MAX, TWIST_MEAN, HINGE_MEAN, REPROJ_PCT = 5.0, 20.0, 12.0, 12.0, 1.5
TWIST_VIDEO = 19.0
LIMB_MEAN_VIDEO, REPROJ_PCT_VIDEO = 13.0, 3.0   # measured 11.2 deg, 1.5% after pick_chain + shaded render
# the test's own joint table: MediaPipe index -> (ped bone, offset in that bone's rest-world frame, metres)
JOINTS = {11: ('SKEL_L_UpperArm', (0, 0, 0)), 12: ('SKEL_R_UpperArm', (0, 0, 0)), 13: ('SKEL_L_Forearm', (0, 0, 0)),
          14: ('SKEL_R_Forearm', (0, 0, 0)), 15: ('SKEL_L_Hand', (0, 0, 0)), 16: ('SKEL_R_Hand', (0, 0, 0)),
          17: ('SKEL_L_Finger40', (0, 0, 0)), 18: ('SKEL_R_Finger40', (0, 0, 0)), 19: ('SKEL_L_Finger10', (0, 0, 0)),
          20: ('SKEL_R_Finger10', (0, 0, 0)), 21: ('SKEL_L_Finger00', (0, 0, 0)), 22: ('SKEL_R_Finger00', (0, 0, 0)),
          23: ('SKEL_L_Thigh', (0, 0, 0)), 24: ('SKEL_R_Thigh', (0, 0, 0)), 25: ('SKEL_L_Calf', (0, 0, 0)),
          26: ('SKEL_R_Calf', (0, 0, 0)), 27: ('SKEL_L_Foot', (0, 0, 0)), 28: ('SKEL_R_Foot', (0, 0, 0)),
          29: ('SKEL_L_Foot', (0, -0.06, -0.08)), 30: ('SKEL_R_Foot', (0, -0.06, -0.08)), 31: ('SKEL_L_Toe0', (0, 0.05, 0)),
          32: ('SKEL_R_Toe0', (0, 0.05, 0)), 0: ('SKEL_Head', (0, 0.11, 0.02)), 7: ('SKEL_Head', (-0.075, 0.0, 0.03)),
          8: ('SKEL_Head', (0.075, 0.0, 0.03)), 1: ('SKEL_Head', (-0.03, 0.10, 0.05)), 4: ('SKEL_Head', (0.03, 0.10, 0.05)),
          2: ('SKEL_Head', (-0.035, 0.10, 0.05)), 5: ('SKEL_Head', (0.035, 0.10, 0.05)), 3: ('SKEL_Head', (-0.04, 0.10, 0.05)),
          6: ('SKEL_Head', (0.04, 0.10, 0.05)), 9: ('SKEL_Head', (-0.02, 0.10, -0.03)), 10: ('SKEL_Head', (0.02, 0.10, -0.03))}
LIMBS = [('SKEL_L_UpperArm', 'SKEL_L_Forearm'), ('SKEL_R_UpperArm', 'SKEL_R_Forearm'), ('SKEL_L_Forearm', 'SKEL_L_Hand'),
         ('SKEL_R_Forearm', 'SKEL_R_Hand'), ('SKEL_L_Thigh', 'SKEL_L_Calf'), ('SKEL_R_Thigh', 'SKEL_R_Calf'),
         ('SKEL_L_Calf', 'SKEL_L_Foot'), ('SKEL_R_Calf', 'SKEL_R_Foot')]
TWIST_BONES = ['SKEL_L_Thigh', 'SKEL_R_Thigh']
TORSO_MEAN = 6.0     # deg, pelvis->neck direction vs the truth
ELBOW_AXIS_LOCAL = np.array([0, 0, 1.0])   # game forearms bend about local Z (measured, see docstring)
CAM_TO_GAME = np.array([[-1.0, 0, 0], [0, 0, -1.0], [0, -1.0, 0]])   # kept apart from video_fit.G on purpose


def fk_full(bones, tracks, F):
    """Own FK: world rotations (F,nb,3,3) and positions (F,nb,3); clip tracks {(tag,type): (F,n)}."""
    nb = len(bones)
    R = np.zeros((F, nb, 3, 3))
    P = np.zeros((F, nb, 3))
    for f in range(F):
        for b in bones:
            n = b['i']
            t = np.asarray(tracks[(b['tag'], 0)][f] if (b['tag'], 0) in tracks else b['t'], float)
            q = np.asarray(tracks[(b['tag'], 1)][f] if (b['tag'], 1) in tracks else b['r'], float)
            lr = k.qmat(q / np.linalg.norm(q))
            if b['parent'] < 0:
                R[f, n], P[f, n] = lr, t
            else:
                R[f, n] = R[f, b['parent']] @ lr
                P[f, n] = P[f, b['parent']] + R[f, b['parent']] @ t
    return R, P


def rest_world(bones):
    R, P = fk_full(bones, {(0, 1): np.array([[0.0, 0, 0, 1]])}, 1)
    return R[0], P[0]


def look_cam(eye, target, size=(1080, 1920), f=1386.4):
    """Camera (x right, y down, z forward) looking from eye to target, world Z up. Returns cam dict like video_fit's."""
    z = target - eye
    z = z / np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0])
    x = x / np.linalg.norm(x)
    y = np.cross(z, x)
    Rc = np.stack([x, y, z], 1)                    # columns: camera axes in world
    return {'f': f, 'cx': size[0] / 2, 'cy': size[1] / 2, 'W': float(size[0]), 'H': float(size[1]), 'R': Rc, 'c': np.asarray(eye, float)}


def to_cam(cam, X):
    return (np.asarray(X) - cam['c']) @ cam['R']


def proj(cam, X):
    Xc = to_cam(cam, X)
    return np.stack([cam['f'] * Xc[..., 0] / Xc[..., 2] + cam['cx'], cam['f'] * Xc[..., 1] / Xc[..., 2] + cam['cy']], -1)


def synth_pose(bones, R, P, cam, seed=1, px_noise=2.0, depth_noise=0.03, upper_scale=1.0):
    """upper_scale < 1: a dancer whose upper body (MediaPipe points 0-22) is that much shorter than the ped's,
    scaled about the mid hip; the true torso direction is unchanged (proportion mismatch case)."""
    rng = np.random.default_rng(seed)
    by = {b['name']: b['i'] for b in bones}
    R0, _ = rest_world(bones)
    F = len(P)
    pts = np.zeros((F, 33, 3))
    for m, (bn, off) in JOINTS.items():
        n = by[bn]
        for f in range(F):
            pts[f, m] = P[f, n] + R[f, n] @ R0[n].T @ np.asarray(off, float)
    if upper_scale != 1.0:
        mid = (pts[:, 23] + pts[:, 24]) / 2
        pts[:, :23] = mid[:, None] + upper_scale * (pts[:, :23] - mid[:, None])
    kp = proj(cam, pts) + rng.normal(0, px_noise, (F, 33, 2))
    Xc = to_cam(cam, pts)
    hip = (Xc[:, 23] + Xc[:, 24]) / 2
    world = Xc - hip[:, None, :]
    world[..., 2] += rng.normal(0, depth_noise, (F, 33))
    return {'kp': kp, 'vis': np.ones((F, 33)), 'world': world, 'fps': 30.0, 'size': np.array([1080, 1920]), 'frames': F}, pts


def score(bones, gt_R, gt_P, gt_cam, anim, cam, kp):
    """Compare the fit with the truth in the camera frame (frame-independent of levelling/yaw)."""
    by = {b['name']: b['i'] for b in bones}
    tracks = {(t, ty): v for t, ty, v in anim['tracks']}
    F = min(len(gt_P), anim['frames'])
    fR, fP = fk_full(bones, tracks, F)
    limb, tw, rep, torso = [], [], [], []
    for f in range(F):
        tg = gt_cam['R'].T @ (gt_P[f, by['SKEL_Neck_1']] - gt_P[f, by['SKEL_Pelvis']])
        tf = cam['R'].T @ (fP[f, by['SKEL_Neck_1']] - fP[f, by['SKEL_Pelvis']])
        torso.append(math.degrees(math.acos(max(-1, min(1, tg @ tf / np.linalg.norm(tg) / np.linalg.norm(tf))))))
        for a, b in LIMBS:
            dg = gt_cam['R'].T @ (gt_P[f, by[b]] - gt_P[f, by[a]])
            df = cam['R'].T @ (fP[f, by[b]] - fP[f, by[a]])
            limb.append(math.degrees(math.acos(max(-1, min(1, dg @ df / np.linalg.norm(dg) / np.linalg.norm(df))))))
        for bn in TWIST_BONES:
            Rg = gt_cam['R'].T @ gt_R[f, by[bn]]
            Rf = cam['R'].T @ fR[f, by[bn]]
            c = (np.trace(Rg.T @ Rf) - 1) / 2
            tw.append(math.degrees(math.acos(max(-1, min(1, c)))))
        joints = [by[n] for n in ('SKEL_L_UpperArm', 'SKEL_R_UpperArm', 'SKEL_L_Forearm', 'SKEL_R_Forearm', 'SKEL_L_Hand',
                                  'SKEL_R_Hand', 'SKEL_L_Calf', 'SKEL_R_Calf', 'SKEL_L_Foot', 'SKEL_R_Foot')]
        mids = [11, 12, 13, 14, 15, 16, 25, 26, 27, 28]
        uv = proj(cam, fP[f, joints])
        hip = (gt_P[f, by['SKEL_L_Thigh']] + gt_P[f, by['SKEL_R_Thigh']]) / 2
        h_px = gt_cam['f'] * 1.8 / to_cam(gt_cam, hip)[2]
        rep.append(np.linalg.norm(uv - kp[f, mids], axis=1).mean() / h_px * 100)
    limb = np.array(limb).reshape(F, -1)
    hinge = []
    for bn in ('SKEL_L_Forearm', 'SKEL_R_Forearm'):
        b = bones[by[bn]]
        rest = np.asarray(b['r'], float) / np.linalg.norm(b['r'])
        for q in tracks.get((b['tag'], 1), [])[:F]:
            rv = k._rotvec(k.qmul(k._qconj(rest), q / np.linalg.norm(q)))
            if np.linalg.norm(rv) > math.radians(20):
                c = abs(rv @ ELBOW_AXIS_LOCAL) / np.linalg.norm(rv)
                hinge.append(math.degrees(math.acos(min(1.0, c))))
    return {'limb_mean': float(limb.mean()), 'limb_max_frame': float(limb.mean(1).max()), 'twist_mean': float(np.mean(tw)),
            'hinge_mean': float(np.mean(hinge)) if hinge else 90.0, 'reproj_pct': float(np.mean(rep)),
            'torso_mean': float(np.mean(torso))}


def chicken():
    """The known clip: 8 s of CMU 18_15 on the freemode skeleton, built once per run through anim_build."""
    global CHICKEN
    if CHICKEN and os.path.exists(CHICKEN):
        return CHICKEN
    if not (os.path.exists(FREEMODE) and os.path.exists(CMU_18_15)):
        return ''
    import json
    import subprocess
    import tempfile
    out = tempfile.mkdtemp(prefix='chicken_').replace(os.sep, '/')
    spec = {'name': 'chicken', 'dict': 'mocap@chicken', 'out': out, 'fps': 60, 'skeleton': {'xml': FREEMODE},
            'source': {'type': 'bvh', 'path': CMU_18_15, 'start_s': 0, 'seconds': 8},
            'clips': [{'name': 'chicken', 'anim': 'chicken', 'loop': False, 'ped': True}],
            'preview': {'views': 'side', 'frames': 2, 'size': 100, 'sticks': True}}
    json.dump(spec, open(os.path.join(out, 'spec.json'), 'w'))
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'anim_build.py'), os.path.join(out, 'spec.json')], capture_output=True, text=True, timeout=600)
    if p.returncode:
        raise RuntimeError('chicken build failed: ' + (p.stdout + p.stderr)[-500:])
    CHICKEN = os.path.join(out, 'readback', 'mocap@chicken.ycd.xml')
    return CHICKEN


def setup(seconds=4.0):
    if not (os.path.exists(FREEMODE) and chicken()):
        return None
    bones = k.read_skeleton_xml(FREEMODE)
    ycd = k.read_ycd_xml(CHICKEN)
    v = k.clip_view(ycd, ycd['clips'][0], {b['tag'] for b in bones})
    F = min(v['frames'], int(seconds * v['fps']))
    tracks = {kk: arr[:F] for kk, arr in v['tracks'].items()}
    gt_R, gt_P = fk_full(bones, tracks, F)
    centre = gt_P[0, 0]
    yaw = math.radians(25)
    eye = centre + np.array([3.2 * math.sin(yaw), 3.2 * math.cos(yaw), 0.35])
    cam = look_cam(eye, centre + np.array([0, 0, -0.1]))
    return bones, gt_R, gt_P, cam, F


def run_fit(bones, pose, opts=None):
    import video_fit as vf
    return vf.fit(bones, pose, fps=30, speed=1.0, start=0, end=pose['frames'], cutoff=8.0, opts=opts or {})


def passes(s, limb_mean=LIMB_MEAN, reproj=REPROJ_PCT, video=False):
    if video:       # thigh twist 23.2 -> 16.0 deg after the game-like rig: keep it there
        return s['limb_mean'] < limb_mean and s['reproj_pct'] < reproj and s['twist_mean'] < TWIST_VIDEO
    return (s['limb_mean'] < limb_mean and s['limb_max_frame'] < LIMB_MAX and s['twist_mean'] < TWIST_MEAN
            and s['hinge_mean'] < HINGE_MEAN and s['reproj_pct'] < reproj)


def gate_60(work):
    """The 60 fps rules of the gate, on one-bone clips the test writes and reads back itself:
    a smooth 1.5 Hz swing at 60 keys/s passes; the same with +-3 deg alternating shake fails the jitter check; a 30 fps
    clip fails 'keys per second' against fps 60; a 2250 deg/s swing fails the default step limit and passes with
    motion 'dance' (3000 deg/s). Returns fails."""
    fails = []
    os.makedirs(work, exist_ok=True)
    tag = 61163

    def clip(name, fps, deg_fn, n):
        t = np.arange(n) / fps
        q = np.array([k.qaxis([0, 0, 1.0], deg_fn(tt)) for tt in t])
        x = os.path.join(work, name + '.ycd.xml')
        k.write_ycd_xml(x, [{'name': name, 'frames': n, 'duration': (n - 1) / fps,
                             'tracks': [(0, 1, np.tile([0.0, 0, 0, 1], (n, 1))), (tag, 1, q)]}], [{'name': name, 'anim': name}])
        return k.read_ycd_xml(x)

    def failed(ycd, name, **kw):
        spec = dict({'fps': 60, 'clips': [{'name': name, 'anim': name}], 'check_jitter': True}, **kw)
        return [lab for ok, lab in k.gate_clip(ycd, spec) if not ok]

    smooth = clip('smooth', 60, lambda t: 40 * math.sin(2 * math.pi * 1.5 * t), 240)
    shaky = clip('shaky', 60, lambda t: 40 * math.sin(2 * math.pi * 1.5 * t) + (3 if int(round(t * 60)) % 2 else -3), 240)
    slow = clip('slow30', 30, lambda t: 40 * math.sin(2 * math.pi * 1.5 * t), 120)
    def whip(t):                                    # one 150 deg arm swing in 0.1 s: smoothstep peak 1.5*150/0.1 = 2250 deg/s
        x = min(1.0, max(0.0, (t - 0.5) / 0.1))
        return 150 * x * x * (3 - 2 * x)
    fast = clip('fast', 60, whip, 120)
    if failed(smooth, 'smooth'):
        fails.append('gate60: smooth 60 fps clip refused: %s' % failed(smooth, 'smooth'))
    if not any('jitter' in f for f in failed(shaky, 'shaky')):
        fails.append('gate60: shaking clip not caught by the jitter check')
    if not any('keys per second' in f for f in failed(slow, 'slow30')):
        fails.append('gate60: 30 fps clip not caught against fps 60')
    if not any('jumps' in f for f in failed(fast, 'fast', check_jitter=False)):
        fails.append('gate60: 2250 deg/s not caught by the default step limit')
    if any('jumps' in f for f in failed(fast, 'fast', check_jitter=False, motion='dance')):
        fails.append('gate60: 2250 deg/s refused with motion dance')
    return fails


def run(work=None):
    """Fast part. Returns (fails list, note)."""
    import tempfile
    fails = gate_60(os.path.join(work or tempfile.mkdtemp(), 'gate60'))
    st = setup()
    if st is None:
        return fails, 'gate60 checks; video route skipped (set PED_REF_M and CMU_18_15)'
    bones, gt_R, gt_P, cam, F = st
    pose, _ = synth_pose(bones, gt_R, gt_P, cam)
    anim, fcam, _ = run_fit(bones, pose)
    s = score(bones, gt_R, gt_P, cam, anim, fcam, pose['kp'])
    if not passes(s):
        fails.append('video fit on synthetic keypoints: %s' % {kk: round(v, 2) for kk, v in s.items()})
    caught = 0
    import video_fit as vf
    for mut in ('swap_lr', 'flip_depth', 'no_twist', 'axes'):
        if mut == 'axes':
            keep = vf.G.copy()
            vf.G = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, -1.0, 0]])    # camera x sign lost: a mirror (a proper
            # rotation would be harmless: levelling and facing re-normalise it, measured)
            try:
                a2, c2, _ = run_fit(bones, pose)
            finally:
                vf.G = keep
        else:
            a2, c2, _ = run_fit(bones, pose, {'mutant': mut})
        s2 = score(bones, gt_R, gt_P, cam, a2, c2, pose['kp'])
        if passes(s2):
            fails.append('mutant %s not caught: %s' % (mut, {kk: round(v, 2) for kk, v in s2.items()}))
        else:
            caught += 1
    # proportions: a dancer whose upper body is 15% shorter than the ped's (one test dancer's torso/leg ratio differed by
    # 8.8% and forced a 23 deg depth tilt). With torso_hint the torso direction stays within TORSO_MEAN; the
    # mutant without it must not (measured: 2.6 vs 13.7 deg).
    pp, _ = synth_pose(bones, gt_R, gt_P, cam, upper_scale=0.85)
    a3, c3, _ = run_fit(bones, pp)
    tor = score(bones, gt_R, gt_P, cam, a3, c3, pp['kp'])['torso_mean']
    if tor >= TORSO_MEAN:
        fails.append('torso off by %.1f deg with a 15%% shorter upper body (limit %.0f)' % (tor, TORSO_MEAN))
    a4, c4, _ = run_fit(bones, pp, {'torso_hint': False})
    if score(bones, gt_R, gt_P, cam, a4, c4, pp['kp'])['torso_mean'] < TORSO_MEAN:
        fails.append('mutant no_torso_hint not caught')
    else:
        caught += 1
    return fails, 'gate60 5 checks, video fit limb %.1f deg mean, thigh twist %.1f deg, elbow hinge %.1f deg, reproj %.2f%% height, torso %.1f deg at -15%% proportions, %d/5 mutants caught' % (
        s['limb_mean'], s['twist_mean'], s['hinge_mean'], s['reproj_pct'], tor, caught)


def run_video(work):
    """Slow part: render the known clip with the textured ped from the camera, MediaPipe in the pose venv, fit, score."""
    import subprocess
    import anim_preview as ap
    from PIL import Image
    st = setup(6.0)
    if st is None:
        return ['skipped: no reference files'], ''
    bones, gt_R, gt_P, cam, F = st
    os.makedirs(work, exist_ok=True)
    mesh = [os.path.join(REF_M, x + '.ydd.xml') for x in PARTS]
    parts = [p for m in mesh for p in ap.load_mesh(m)]
    R0, P0 = rest_world(bones)
    restM = np.array([np.r_[np.c_[k.qmat(np.asarray(b['r'], float) / np.linalg.norm(b['r'])), np.zeros(3)], [[0, 0, 0, 1]]] for b in bones])
    rest = ap.world_mats(bones, None, 0)
    inv_rest = np.linalg.inv(rest)
    del restM, R0, P0
    s = 0.5
    W, H = int(cam['W'] * s), int(cam['H'] * s)
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = 'ffmpeg'
    mp4 = os.path.join(work, 'synthetic.mp4')
    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', '30',
                          '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', mp4], stdin=subprocess.PIPE)
    tracks = {}
    for b in bones:
        pass
    for f in range(F):
        Wm = np.zeros((len(bones), 4, 4))
        Wm[:, :3, :3] = gt_R[f]
        Wm[:, :3, 3] = gt_P[f]
        Wm[:, 3, 3] = 1
        Sk = Wm @ inv_rest
        items = []
        for prt in parts:
            Ph = np.c_[prt['P'], np.ones(len(prt['P']))]
            V = np.zeros((len(prt['P']), 3))
            for q in range(4):
                V += prt['W'][:, q:q + 1] * np.einsum('nij,nj->ni', Sk[prt['I'][:, q]], Ph)[:, :3]
            Xc = to_cam(cam, V)
            z = np.maximum(Xc[:, 2], 1e-3)
            u = cam['f'] * s * Xc[:, 0] / z + cam['cx'] * s
            vv = cam['f'] * s * Xc[:, 1] / z + cam['cy'] * s
            # depth in pixels like u, v (in metres every normal pointed along depth: a flat silhouette MediaPipe
            # could not read front from back, upper-arm depth signs 50%)
            items.append((np.stack([W / 2 - u, -z * cam['f'] * s, 0.92 * H - vv], 1), prt['T'], prt['UV'], prt['tex']))
        cv = np.zeros((H, W, 3), np.float32) + np.array([0.55, 0.57, 0.6], np.float32)
        cv[int(H * 0.62):] = np.array([0.42, 0.38, 0.33], np.float32)
        zb = np.full((H, W), -1e9)
        ap.raster(cv, zb, (0, 0, W, H), items, np.eye(3), 1.0, np.zeros(3))
        p.stdin.write((cv.clip(0, 1) * 255).astype(np.uint8).tobytes())
    p.stdin.close()
    p.wait()
    del tracks, Image
    py = os.environ.get('INF_POSE_PY') or sys.executable
    npz = os.path.join(work, 'synthetic_pose.npz')
    r = subprocess.run([py, '-I', os.path.join(HERE, 'video_pose.py'), '--video', mp4, '--out', npz], capture_output=True, text=True)
    if r.returncode != 0:
        return ['video_pose failed: %s' % (r.stderr or r.stdout)[-400:]], ''
    pose = dict(np.load(npz))
    pose['kp'] = pose['kp'] / s                     # back to the full-size camera
    pose['size'] = np.array([cam['W'], cam['H']])
    anim, fcam, _ = run_fit(bones, pose)
    kp_true = proj(cam, np.array([[gt_P[f, b['i']] for b in bones] for f in range(F)]))
    del kp_true
    pts_kp, _ = synth_pose(bones, gt_R, gt_P, cam, px_noise=0.0, depth_noise=0.0)
    sc = score(bones, gt_R, gt_P, cam, anim, fcam, pts_kp['kp'])
    ok = passes(sc, LIMB_MEAN_VIDEO, REPROJ_PCT_VIDEO, video=True)
    fails = [] if ok else ['video round trip: %s' % sc]
    return fails, 'rendered chicken -> MediaPipe -> fit: limb %.1f deg mean (worst frame %.1f), twist %.1f deg, reproj %.2f%% height' % (
        sc['limb_mean'], sc['limb_max_frame'], sc['twist_mean'], sc['reproj_pct'])


if __name__ == '__main__':
    import time
    t0 = time.time()
    if '--video' in sys.argv:
        import tempfile
        work = tempfile.mkdtemp(prefix='video_selftest_')
        fails, note = run_video(work)
    else:
        fails, note = run()
    print('\n'.join('FAIL ' + x for x in fails))
    print(('selftest_video FAIL' if fails else 'selftest_video ok') + ': %s (%.1fs)' % (note, time.time() - t0))
    sys.exit(1 if fails else 0)
