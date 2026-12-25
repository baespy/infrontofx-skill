"""Video keypoints (video_pose.py) -> GTA V freemode ped clip that matches the video frame by frame.

    fit(bones, pose, ...) -> (anim, cam)    anim for animkit.write_ycd_xml, cam = the video camera in clip space
    project(points, cam) -> pixels          evaluate(bones, anim, cam, pose) -> PCK@5/10 %, foot sliding cm

How (same principle as bvh.py and animkit.pose_from_aims: world space only, never guessed local bone axes):
1. Camera: pinhole at the origin, focal from the field of view (phone main camera ~26 mm equivalent), principal point
   in the image centre. Camera axes (x right, y down, z forward) map to game axes with G (a dancer facing the camera
   faces game +Y, the ped's right hand on +X).
2. Depth of the hips per frame from weak perspective: MediaPipe world spread (metres, rescaled to ped leg length)
   over image spread, smoothed.
3. Each limb is solved down the chain with forward kinematics in the loop: the child joint is the point on the camera
   ray through its 2D keypoint whose distance from the parent's actual position equals the ped's bone length (ray x
   sphere). Of the two solutions, the one whose depth step agrees with MediaPipe's depth guess wins. So the ped's
   joints reproject onto the video keypoints wherever the ped's bone is long enough to reach; when it is not, the bone
   points at the ray's nearest point. Upper arm and thigh twist follow the elbow and knee bend plane; the hand twist
   comes from the index and pinky knuckles; pelvis and chest from hips and shoulders, the spine spreads the turn
   between them; the head from nose and ears.
4. The world is levelled (mean body up -> +Z), turned so the ped faces +Y at the start, the soles put on the ground
   (z -1.0 in ped space), the start position moved to the origin. SKEL_ROOT carries the hips like game clips do (pelvis and spine root stay at rest,
   as in every game dance clip). Rotations are low-pass filtered (zero phase) and resampled with a cubic spline to the clip rate
   (60 fps by default).
What one camera cannot see: true depth (front/back of a limb comes from the model's guess), fingers, the face, and
the ped's proportions differ from the dancer's (hips are narrower on the ped than MediaPipe's hip points).
"""
import json
import math
import os

import numpy as np

import animkit as k

G = np.array([[-1.0, 0, 0], [0, 0, -1.0], [0, -1.0, 0]])   # camera -> game, proper rotation, G == G.T == inv(G)
MP = {'nose': 0, 'l_ear': 7, 'r_ear': 8, 'l_sh': 11, 'r_sh': 12, 'l_el': 13, 'r_el': 14, 'l_wr': 15, 'r_wr': 16,
      'l_pinky': 17, 'r_pinky': 18, 'l_index': 19, 'r_index': 20, 'l_hip': 23, 'r_hip': 24, 'l_kn': 25, 'r_kn': 26,
      'l_an': 27, 'r_an': 28, 'l_heel': 29, 'r_heel': 30, 'l_ft': 31, 'r_ft': 32}
# keypoint -> ped bone whose origin is that joint (used for PCK; same pairs drive the fit)
EVAL = [('l_sh', 'SKEL_L_UpperArm'), ('r_sh', 'SKEL_R_UpperArm'), ('l_el', 'SKEL_L_Forearm'), ('r_el', 'SKEL_R_Forearm'),
        ('l_wr', 'SKEL_L_Hand'), ('r_wr', 'SKEL_R_Hand'), ('l_hip', 'SKEL_L_Thigh'), ('r_hip', 'SKEL_R_Thigh'),
        ('l_kn', 'SKEL_L_Calf'), ('r_kn', 'SKEL_R_Calf'), ('l_an', 'SKEL_L_Foot'), ('r_an', 'SKEL_R_Foot')]
SWAP_GROUPS = [[('l_sh', 'r_sh'), ('l_el', 'r_el'), ('l_wr', 'r_wr'), ('l_pinky', 'r_pinky'), ('l_index', 'r_index'), (17 + 4, 22)],
               [('l_hip', 'r_hip'), ('l_kn', 'r_kn'), ('l_an', 'r_an'), ('l_heel', 'r_heel'), ('l_ft', 'r_ft')],
               [(1, 4), (2, 5), (3, 6), ('l_ear', 'r_ear'), (9, 10)]]
H_PED = 1.82          # freemode male, head mesh top 0.816 to sole -1.002 (measured on head_000_r / feet_000_u)
SOLE_Z = -1.0         # IK_*_Foot in ped space at rest = the ground under a game ped clip
HANDLED = ['SKEL_Pelvis', 'SKEL_Spine_Root', 'SKEL_Spine0', 'SKEL_Spine1', 'SKEL_Spine2', 'SKEL_Spine3', 'SKEL_Neck_1',
           'SKEL_Head', 'SKEL_L_Thigh', 'SKEL_L_Calf', 'SKEL_L_Foot', 'SKEL_R_Thigh',
           'SKEL_R_Calf', 'SKEL_R_Foot', 'SKEL_L_Clavicle', 'SKEL_L_UpperArm', 'SKEL_L_Forearm', 'SKEL_L_Hand',
           'SKEL_R_Clavicle', 'SKEL_R_UpperArm', 'SKEL_R_Forearm', 'SKEL_R_Hand', 'SKEL_L_Toe0', 'SKEL_R_Toe0']
SPINE_W = {'SKEL_Spine_Root': 0.0, 'SKEL_Spine0': 0.15, 'SKEL_Spine1': 0.4, 'SKEL_Spine2': 0.7, 'SKEL_Spine3': 1.0}


def _i(name):
    return MP[name] if isinstance(name, str) else name


# ---------------------------------------------------------------- signal helpers

def fill_gaps(x):
    """Linear interpolation over NaN frames along axis 0 (edges hold)."""
    x = np.array(x, float)
    flat = x.reshape(len(x), -1)
    t = np.arange(len(x))
    for c in range(flat.shape[1]):
        ok = ~np.isnan(flat[:, c])
        if ok.sum() == 0:
            flat[:, c] = 0
        elif (~ok).any():
            flat[:, c] = np.interp(t, t[ok], flat[ok, c])
    return flat.reshape(x.shape)


def lowpass(x, rate, cutoff):
    """Zero-phase 2nd-order Butterworth along axis 0 (animkit.lowpass2, numpy only)."""
    x = np.asarray(x, float)
    if len(x) < 16:
        return x.copy()
    return k.lowpass2(x, rate, cutoff)


def fix_swaps(kp):
    """MediaPipe sometimes swaps left and right labels for a few frames (turns, crossed limbs). Per group (arms, legs,
    face), keep the labelling that moves least from the previous frame. Returns (kp fixed, number of swapped frames)."""
    kp = kp.copy()
    n = 0
    for grp in SWAP_GROUPS:
        pairs = [(_i(a), _i(b)) for a, b in grp]
        for f in range(1, len(kp)):
            keep = sum(np.linalg.norm(kp[f, a] - kp[f - 1, a]) + np.linalg.norm(kp[f, b] - kp[f - 1, b]) for a, b in pairs)
            swap = sum(np.linalg.norm(kp[f, b] - kp[f - 1, a]) + np.linalg.norm(kp[f, a] - kp[f - 1, b]) for a, b in pairs)
            if np.isfinite(swap) and swap < 0.5 * keep:
                for a, b in pairs:
                    kp[f, [a, b]] = kp[f, [b, a]]
                n += 1
    return kp, n


# ---------------------------------------------------------------- rotation helpers

def cross(a, b):
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def rot_between(a, b):
    return k.qmat(k._rot_between(a, b))


def unit_q(q):
    q = np.asarray(q, float)
    return q / np.linalg.norm(q)


def axis_angle(axis, rad):
    return k.qmat(k.qaxis(axis, math.degrees(rad)))


def clamp_twist(Rpar, R, Lrest, axis, max_deg):
    """World rotation R of a bone whose twist about its own length axis (bone-local, relative to the rest local
    Lrest under parent Rpar) is limited to +-max_deg; the swing is kept. Game dance clips twist upper arms
    p5..p95 -52..55 deg and thighs -29..28; ours reached +-165 / +-72."""
    d = Lrest.T @ Rpar.T @ R
    q = k._mat_to_quat(d)
    a = unit(axis)
    pr = float(np.asarray(q[:3]) @ a)
    ang = 2 * math.atan2(pr, q[3])
    ang = (ang + math.pi) % (2 * math.pi) - math.pi
    lim = math.radians(max_deg)
    if abs(ang) <= lim:
        return R
    swing = d @ axis_angle(a, -ang)
    return Rpar @ Lrest @ swing @ axis_angle(a, max(-lim, min(lim, ang)))


def hinge_only(Rpar, Lrest, child_local, target_dir):
    """World rotation of a pure hinge about the bone's local Z (the game's elbow and knee axis: forearm and calf
    rotate only about local Z in 27k game frames, twist 0) pointing its child as close as possible to target_dir."""
    z = np.array([0, 0, 1.0])
    a = np.asarray(child_local, float)
    v = (Rpar @ Lrest).T @ unit(target_dir)
    ap, vp = a - z * (a @ z), v - z * (v @ z)
    th = math.atan2(z @ cross(ap, vp), ap @ vp) if np.linalg.norm(ap) > 1e-9 and np.linalg.norm(vp) > 1e-9 else 0.0
    return Rpar @ Lrest @ axis_angle(z, th)


def basis(a, b):
    """Orthonormal frame with first axis a, second axis b made perpendicular to a."""
    a = unit(a)
    b = unit(b - a * (a @ b))
    return np.stack([a, b, cross(a, b)], 1)


def frame_delta(a, b, a0, b0):
    """Rotation taking the rest pair (a0, b0) onto (a, b) (first vector exact, second in its plane)."""
    return basis(a, b) @ basis(a0, b0).T


def twist_angle(axis, x, y):
    """Signed angle about axis taking x to y, both projected on the plane normal to axis."""
    axis = unit(axis)
    xp = x - axis * (axis @ x)
    yp = y - axis * (axis @ y)
    return math.atan2(axis @ cross(xp, yp), xp @ yp)


def limit(Rm, max_deg):
    q = k._mat_to_quat(Rm)
    ang = 2 * math.acos(min(1.0, abs(q[3])))
    if ang <= math.radians(max_deg) or ang < 1e-9:
        return Rm
    ax = q[:3] * (1 if q[3] >= 0 else -1)
    return axis_angle(ax, math.radians(max_deg))


def slerp_m(A, B, w):
    qa, qb = k._mat_to_quat(A), k._mat_to_quat(B)
    if qa @ qb < 0:
        qb = -qb
    d = k.qmul(k._qconj(qa), qb)
    rv = k._rotvec(d) * w
    return k.qmat(k.qmul(qa, k._from_rotvec(rv)))


# ---------------------------------------------------------------- rig



class Rig:
    def __init__(self, bones):
        self.bones = bones
        self.by = {b['name']: b for b in bones}
        for n, b in enumerate(bones):
            assert b['i'] == n and (b['parent'] < n), 'skeleton list must have parents first'
        self.t = [np.asarray(b['t'], float) for b in bones]
        self.qr = [np.asarray(b['r'], float) / np.linalg.norm(b['r']) for b in bones]
        self.Rl = [k.qmat(q) for q in self.qr]
        Rg, Pg = k.world_rots(bones, {0: np.array([0.0, 0, 0, 1])})
        self.R0 = np.array(Rg)
        self.P0 = np.array(Pg)
        self.Rl[0] = np.eye(3)

    def i(self, name):
        return self.by[name]['i']

    def length(self, a, b):
        return float(np.linalg.norm(self.P0[self.i(b)] - self.P0[self.i(a)]))

    def mid(self, a, b):
        return (self.P0[self.i(a)] + self.P0[self.i(b)]) / 2


# ---------------------------------------------------------------- camera

def make_cam(size, fov_long_deg=None, f_px=None):
    W, H = [float(x) for x in size]
    if f_px is None:
        fov = fov_long_deg or 69.4                       # 26 mm equivalent across the 36 mm side
        f_px = (max(W, H) / 2) / math.tan(math.radians(fov) / 2)
    return {'f': float(f_px), 'cx': W / 2, 'cy': H / 2, 'W': W, 'H': H, 'R': G.copy(), 'c': np.zeros(3)}


def ray(cam, uv):
    """Game-space direction (camera space z = 1, so the parameter along it is the depth)."""
    d = np.array([(uv[0] - cam['cx']) / cam['f'], (uv[1] - cam['cy']) / cam['f'], 1.0])
    return cam['R'] @ d


def depth(cam, X):
    return float((cam['R'].T @ (np.asarray(X) - cam['c']))[2])


def project(points, cam):
    X = (np.asarray(points, float) - cam['c']) @ cam['R']        # rows: R^T (X - c)
    z = np.maximum(X[..., 2], 1e-6)
    return np.stack([cam['f'] * X[..., 0] / z + cam['cx'], cam['f'] * X[..., 1] / z + cam['cy']], -1)


def ray_sphere(cam, uv, centre, radius, want_depth, prev_depth=None, keep=1.5, choice=None):
    """Point on the ray through uv at distance radius from centre. Two solutions (near, far): choice 0/1 picks one
    (the clip-wide choice of pick_sides); otherwise the lower cost |depth - want_depth| + keep * |depth - prev_depth|
    (prev_depth: last frame's depth relative to the same parent). Returns (point, hit, (near depth, far depth))."""
    d = ray(cam, uv)
    p = centre - cam['c']
    dd, dp = d @ d, d @ p
    disc = dp * dp - dd * (p @ p - radius * radius)
    if disc >= 0:
        r = math.sqrt(disc)
        s1, s2 = (dp - r) / dd, (dp + r) / dd
        if choice is not None:
            s = (s1, s2)[choice]
        else:
            def cost(sv):
                return abs(sv - want_depth) + (keep * abs(sv - prev_depth) if prev_depth is not None else 0.0)
            s = s1 if cost(s1) <= cost(s2) else s2
        return cam['c'] + s * d, True, (s1, s2)
    s = dp / dd
    pt = centre + radius * unit(cam['c'] + s * d - centre)
    sd = depth(cam, pt)
    return pt, False, (sd, sd)


def chain_point(cam, fd, key, uv, centre, radius, want_depth):
    """ray_sphere with continuity: fd.choice (clip-wide sides from pick_sides) wins; else last frame's depth step
    (fd.prev). Records both candidates and the wanted step in fd.cands for pick_sides."""
    base = depth(cam, centre)
    prev = fd.prev.get(key) if fd.prev else None
    ch = fd.choice.get(key) if fd.choice else None
    pt, hit, (s1, s2) = ray_sphere(cam, uv, centre, radius, want_depth, None if prev is None else base + prev, choice=ch)
    fd.cur[key] = depth(cam, pt) - base
    fd.cands[key] = (s1 - base, s2 - base, want_depth - base)
    return pt, hit


def chain_twist(root, M, E, u0w, h0w):
    """Twist (deg) the upper bone needs about its own axis so that its hinge plane holds the middle and end joint:
    the rest hinge carried by the shortest swing onto the new bone direction, against the bend axis. None when the
    limb is nearly straight (no hinge plane)."""
    u = unit(M - root)
    b = cross(u, unit(E - M))
    if np.linalg.norm(b) < math.sin(math.radians(15)):
        return None
    b = unit(b)
    hs = rot_between(u0w, u) @ h0w
    return math.degrees(math.atan2(u @ cross(hs, b), hs @ b))


def pick_chain(cam, chains, keep=3.0, w_mid=0.3, w_twist=0.3):
    """Front/back of the middle and end joint of a limb together over the clip (Viterbi, 4 states: elbow/knee
    near/far x wrist/ankle near/far). Unary = distance of the end joint's depth from the root (shoulder/hip) to the
    model's guess + w_mid x the same for the middle joint's own step; transition = keep x the jumps of both depth
    steps + w_twist x the upper bone's twist beyond the game's range (upper arm 60, thigh 35 deg). On the rendered
    known clip MediaPipe's shoulder->wrist depth sign was right 99-100% of frames but its
    shoulder->elbow sign only 63-75%, and elbow front/back flips made most of the large arm errors.
    chains: per frame (root, uv mid, len 1, want mid step, uv end, len 2, want end-mid step, want end-root step).
    Returns [(mid choice, end choice)] per frame."""
    F = len(chains)
    dm = np.zeros((F, 4))
    de = np.zeros((F, 4))
    un = np.zeros((F, 4))
    for f, (root, uvm, L1, wm, uve, L2, we, wr, u0w, h0w, lim) in enumerate(chains):
        base = depth(cam, root)
        for i_ in (0, 1):
            M, _, _ = ray_sphere(cam, uvm, root, L1, 0.0, choice=i_)
            for j_ in (0, 1):
                E, _, _ = ray_sphere(cam, uve, M, L2, 0.0, choice=j_)
                st = 2 * i_ + j_
                dm[f, st] = depth(cam, M) - base
                de[f, st] = depth(cam, E) - depth(cam, M)
                un[f, st] = abs(depth(cam, E) - base - wr) + w_mid * abs(dm[f, st] - wm)
                tw = chain_twist(root, M, E, u0w, h0w)
                if tw is not None:                       # anatomy: twist beyond the game's range costs
                    un[f, st] += w_twist * math.radians(max(0.0, abs(tw) - lim))
    acc = un[0].copy()
    back = np.zeros((F, 4), int)
    for f in range(1, F):
        tr = keep * (np.abs(dm[f][:, None] - dm[f - 1][None, :]) + np.abs(de[f][:, None] - de[f - 1][None, :]))
        tot = acc[None, :] + tr
        back[f] = tot.argmin(1)
        acc = tot.min(1) + un[f]
    st = int(acc.argmin())
    path = [st]
    for f in range(F - 1, 0, -1):
        st = int(back[f, st])
        path.append(st)
    return [(p_ // 2, p_ % 2) for p_ in path[::-1]]


def pick_sides(cands, keep=3.0):
    """Viterbi over the clip for one joint: states near/far, unary cost = distance from the wanted depth step (the
    model's guess), transition cost = keep x the jump of the depth step between frames. A side may change only
    where the two solutions are close (limb crossing the picture plane) or the guess insists for long enough.
    cands: [(near step, far step, wanted step)] per frame. Returns [0|1] per frame."""
    F = len(cands)
    c = np.array(cands, float)
    cost = np.abs(c[:, :2] - c[:, 2:3])
    acc = cost[0].copy()
    back = np.zeros((F, 2), int)
    for f in range(1, F):
        trans = keep * np.abs(c[f, :2][:, None] - c[f - 1, :2][None, :])    # [new, old]
        tot = acc[None, :] + trans
        back[f] = tot.argmin(1)
        acc = tot.min(1) + cost[f]
    out = [int(acc.argmin())]
    for f in range(F - 1, 0, -1):
        out.append(int(back[f, out[-1]]))
    return out[::-1]


# ---------------------------------------------------------------- per-frame solve

class FrameData:
    """2D keypoints (33,2) px, MediaPipe world (33,3) camera axes metres, hip depth, hint scale."""

    def __init__(self, kp, world, zp, ratio):
        self.kp, self.world, self.zp, self.ratio = kp, world, zp, ratio
        self.prev, self.cur, self.choice, self.cands = None, {}, None, {}

    def uv(self, name):
        return self.kp[_i(name)]

    def uvm(self, a, b):
        return (self.kp[_i(a)] + self.kp[_i(b)]) / 2

    def dz(self, child, parent):
        """MediaPipe depth step parent -> child, rescaled to the ped."""
        w = self.world
        zc = w[_i(child)][2] if not isinstance(child, tuple) else (w[_i(child[0])][2] + w[_i(child[1])][2]) / 2
        zpar = w[_i(parent)][2] if not isinstance(parent, tuple) else (w[_i(parent[0])][2] + w[_i(parent[1])][2]) / 2
        return (zc - zpar) * self.ratio

    def lateral(self, cam, a, b, zref):
        """Direction from keypoint b to keypoint a in game space: image step at depth zref + MediaPipe depth step."""
        du = (self.kp[_i(a)] - self.kp[_i(b)]) * zref / cam['f']
        dz = (self.world[_i(a)][2] - self.world[_i(b)][2]) * self.ratio
        return unit(cam['R'] @ np.array([du[0], du[1], dz]))

    def wvec(self, cam, a, b):
        """MediaPipe world vector b -> a in game space (orientation of small parts: head, hand)."""
        return cam['R'] @ (self.world[_i(a)] - self.world[_i(b)])


def solve_frame(rig, cam, fd, hinges=None, opts=None):
    """World rotations (nb,3,3) and positions (nb,3) of every bone for one frame, camera space of the clip
    (root rotation identity). hinges: {key: unit vector}, smoothed over time, to use instead of this frame's own
    (second pass). Returns (R, P, measured {key: (vector, weight, fallback vector)}, hits {bone: bool})."""
    opts = opts or {}
    mut = opts.get('mutant')          # selftest only: a deliberately wrong variant
    nb = len(rig.bones)
    R = np.zeros((nb, 3, 3))
    P = np.zeros((nb, 3))
    meas, hits = {}, {}
    i = rig.i

    # pelvis and chest frames
    mh = ray(cam, fd.uvm('l_hip', 'r_hip')) * fd.zp + cam['c']
    lat_h = fd.lateral(cam, 'l_hip', 'r_hip', fd.zp)
    L_t = float(np.linalg.norm(rig.mid('SKEL_L_UpperArm', 'SKEL_R_UpperArm') - rig.mid('SKEL_L_Thigh', 'SKEL_R_Thigh')))
    want_t = depth(cam, mh) + fd.dz(('l_sh', 'r_sh'), ('l_hip', 'r_hip'))
    ms, _ = chain_point(cam, fd, 'torso', fd.uvm('l_sh', 'r_sh'), mh, L_t, want_t)
    if opts.get('torso_hint', True):
        # an upright torso faces the camera nearly side-on: its two ray x sphere solutions lie close together and a
        # 1.5% torso-length difference between dancer and ped tilts it 10 deg in depth (a test clip leaned back 10 deg
        # against MediaPipe's 5). When the model's depth guess lies between the two solutions (consistent
        # with the picture), take the point on the ray at that depth; the bone direction is all that is used.
        s1, s2 = fd.cands['torso'][:2]
        base = depth(cam, mh)
        w = getattr(fd, 'torso_want', None)
        w = (want_t - base) if w is None else w
        w = min(max(w, min(s1, s2)), max(s1, s2))         # never outside the two picture-consistent solutions
        ms = cam['c'] + ray(cam, fd.uvm('l_sh', 'r_sh')) * (base + w)
        fd.cur['torso'] = w
    up = unit(ms - mh)
    lat_s = fd.lateral(cam, 'l_sh', 'r_sh', depth(cam, ms))
    if mut == 'swap_lr':
        lat_h, lat_s = -lat_h, -lat_s
    lat0 = unit(rig.P0[i('SKEL_L_Thigh')] - rig.P0[i('SKEL_R_Thigh')])
    up0 = unit(rig.mid('SKEL_L_UpperArm', 'SKEL_R_UpperArm') - rig.mid('SKEL_L_Thigh', 'SKEL_R_Thigh'))
    lats0 = unit(rig.P0[i('SKEL_L_UpperArm')] - rig.P0[i('SKEL_R_UpperArm')])
    D_p = frame_delta(up, lat_h, up0, lat0)
    D_c = frame_delta(up, lat_s, up0, lats0)

    # head frame from MediaPipe world: forward nose - mid ear, lateral left ear - right ear
    fwd_h = cam['R'] @ (fd.world[MP['nose']] - (fd.world[MP['l_ear']] + fd.world[MP['r_ear']]) / 2)
    lat_e = fd.wvec(cam, 'l_ear', 'r_ear')
    el = math.radians(float(opts.get('head_ref_el', -14.0)))
    D_h = frame_delta(lat_e, fwd_h, np.array([-1.0, 0, 0]), np.array([0, math.cos(el), math.sin(el)]))
    D_h = D_c @ limit(D_c.T @ D_h, 70)

    root_pos = mh - rig.t[i('SKEL_Pelvis')] - D_p @ rig.R0[i('SKEL_Pelvis')] @ (
        (rig.t[i('SKEL_L_Thigh')] + rig.t[i('SKEL_R_Thigh')]) / 2)

    hinge_use = {}
    for b in rig.bones:
        n, name, par = b['i'], b['name'], b['parent']
        if par < 0:
            R[n], P[n] = np.eye(3), root_pos
            continue
        P[n] = P[par] + R[par] @ rig.t[n]
        base = R[par] @ rig.Rl[n]
        if name not in HANDLED:
            R[n] = base
            continue
        if name == 'SKEL_Pelvis' or name in SPINE_W:
            R[n] = slerp_m(D_p, D_c, SPINE_W.get(name, 0.0)) @ rig.R0[n]
        elif name == 'SKEL_Neck_1':
            R[n] = slerp_m(D_c, D_h, 0.5) @ rig.R0[n]
        elif name == 'SKEL_Head':
            R[n] = D_h @ rig.R0[n]
        elif name.startswith('RB_') and name.endswith('ThighRoll'):
            R[n] = base                                      # set again after the thigh below
        elif name.endswith('Clavicle'):
            s = name[5]
            ua = i('SKEL_%s_UpperArm' % s)
            cur = P[n] + base @ rig.t[ua]
            tgt, _, _ = ray_sphere(cam, fd.uv(s.lower() + '_sh'), P[n], float(np.linalg.norm(rig.t[ua])), depth(cam, cur))
            R[n] = limit(rot_between(cur - P[n], tgt - P[n]), 25) @ base
        else:
            s = name[5]
            sl = s.lower()
            chain = {'UpperArm': ('Forearm', sl + '_sh', sl + '_el', sl + '_wr', 'Hand', np.array([0, 1.0, 0])),
                     'Thigh': ('Calf', sl + '_hip', sl + '_kn', sl + '_an', 'Foot', np.array([0, -1.0, 0]))}
            part = name[7:]
            if part in chain:
                # Absolute frame from (bone direction, bend axis). The game bends elbows about the forearm's local Z
                # and knees about the calf's local -Z (27k frames of game dance clips); the rest bend axis
                # cross(rest direction, flex direction) is that same axis. No swing path, so no flips overhead.
                cn, kp_p, kp_c, kp_g, gn, flex = chain[part]
                c = i('SKEL_%s_%s' % (s, cn))
                g = i('SKEL_%s_%s' % (s, gn))
                sgn = -1 if mut == 'flip_depth' else 1           # mutant: every limb depth guess flipped
                dz = fd.dz(kp_c, kp_p) * sgn
                tgt, hit = chain_point(cam, fd, name, fd.uv(kp_c), P[n], float(np.linalg.norm(rig.t[c])), depth(cam, P[n]) + dz)
                hits[name] = hit
                tg2, _ = chain_point(cam, fd, name + '_g', fd.uv(kp_g), tgt, float(np.linalg.norm(rig.t[g])), depth(cam, tgt) + sgn * fd.dz(kp_g, kp_c))
                fd.chains = getattr(fd, 'chains', {})
                Rp_ = R[par] @ rig.R0[par].T                       # rest world -> this frame, through the parent
                fd.chains[name] = (P[n].copy(), fd.uv(kp_c), float(np.linalg.norm(rig.t[c])), dz, fd.uv(kp_g),
                                   float(np.linalg.norm(rig.t[g])), sgn * fd.dz(kp_g, kp_c), sgn * fd.dz(kp_g, kp_p),
                                   Rp_ @ unit(rig.P0[c] - rig.P0[n]), Rp_ @ unit(cross(unit(rig.P0[c] - rig.P0[n]), flex)),
                                   60.0 if part == 'UpperArm' else 35.0)
                u = unit(tgt - P[n])
                u0 = unit(rig.P0[c] - rig.P0[n])
                hinge0 = unit(cross(u0, flex))
                Rs = rot_between(base @ rig.t[c], tgt - P[n]) @ base
                fallback = Rs @ rig.R0[n].T @ hinge0           # swing-only bend axis, for a straight limb
                raw = cross(u, unit(tg2 - tgt))
                bend = float(np.linalg.norm(raw))
                key = 'h_' + name
                meas[key] = (unit(raw) if bend > 1e-6 else fallback, min(1.0, max(0.0, (bend - 0.12) / 0.3)), fallback, u)
                h = hinges.get(key) if hinges else None
                if h is None:
                    h = meas[key][0] if meas[key][1] > 0.5 else fallback
                if hinges and opts.get('raw_hinge', True) and bend > 1e-6:
                    # pass 2: where the limb is clearly bent, this frame's own bend plane (from the sides already
                    # chosen) sets the twist, so the forearm/calf can stay a pure hinge like the game's and still
                    # reach the wrist/ankle; the smoothed axis carries the nearly straight frames
                    wr_ = min(1.0, max(0.0, (bend - 0.12) / 0.3))
                    hr = unit(raw)
                    h = unit(wr_ * hr + (1 - wr_) * (h if h @ hr >= 0 else -h)) if wr_ < 1 else hr
                if mut == 'no_twist':
                    h = fallback
                R[n] = frame_delta(u, h, u0, hinge0) @ rig.R0[n]
                if opts.get('twist_clamp', True):
                    R[n] = clamp_twist(R[par], R[n], rig.Rl[n], rig.t[c], 90.0 if part == 'UpperArm' else 45.0)
                    h = R[n] @ rig.R0[n].T @ hinge0
                hinge_use[s + part] = (h, hinge0)
                if part == 'Thigh':
                    roll = i('RB_%s_ThighRoll' % s)
                    R[roll] = R[n] @ rig.R0[n].T @ rig.R0[roll]
            elif part in ('Forearm', 'Calf'):
                cn, kp_p, kp_c, up_part = {'Forearm': ('Hand', sl + '_el', sl + '_wr', 'UpperArm'),
                                           'Calf': ('Foot', sl + '_kn', sl + '_an', 'Thigh')}[part]
                c = i('SKEL_%s_%s' % (s, cn))
                tgt, hit = chain_point(cam, fd, name, fd.uv(kp_c), P[n], float(np.linalg.norm(rig.t[c])), depth(cam, P[n]) + fd.dz(kp_c, kp_p))
                hits[name] = hit
                hh = hinge_use.get(s + up_part)
                if opts.get('hinge_only', True):
                    R[n] = hinge_only(R[par], rig.Rl[n], rig.t[c], tgt - P[n])
                elif hh is not None:                             # same bend axis as the upper bone: a pure hinge
                    R[n] = frame_delta(tgt - P[n], hh[0], rig.P0[c] - rig.P0[n], hh[1]) @ rig.R0[n]
                else:
                    R[n] = rot_between(base @ rig.t[c], tgt - P[n]) @ base
            elif part == 'Foot':
                c = i('SKEL_%s_Toe0' % s)
                tgt, _ = chain_point(cam, fd, name, fd.uv(sl + '_ft'), P[n], float(np.linalg.norm(rig.t[c])), depth(cam, P[n]) + fd.dz(sl + '_ft', sl + '_an'))
                D = base.T @ rot_between(base @ rig.t[c], tgt - P[n]) @ base
                fd.foot_raw = getattr(fd, 'foot_raw', {})
                fd.foot_raw[s] = D
                ref = (opts or {}).get('foot_ref', {}).get(s)
                if ref is not None:
                    # the body model's toe point is the tip on the floor, the ped's Toe0 the ball of the foot: planted
                    # feet pointed 41 deg toe-down (rest 18) on a test clip, a tiptoe look. Follow the change from the
                    # clip median only.
                    D = D @ ref.T
                R[n] = base @ limit(D, 60)
            elif part == 'Hand':
                f1, f4 = i('SKEL_%s_Finger10' % s), i('SKEL_%s_Finger40' % s)
                knuckle_rest = (rig.P0[f1] + rig.P0[f4]) / 2 - rig.P0[n]
                cur = base @ rig.R0[n].T @ knuckle_rest
                uvk = fd.uvm(sl + '_index', sl + '_pinky')
                dzk = (fd.world[MP[sl + '_index']][2] + fd.world[MP[sl + '_pinky']][2]) / 2 - fd.world[MP[sl + '_wr']][2]
                tgt, _, _ = ray_sphere(cam, uvk, P[n], float(np.linalg.norm(knuckle_rest)), depth(cam, P[n]) + dzk * fd.ratio)
                # Aim only, at most 45 deg from the forearm (70 let wrists fold back visibly on a test clip f750; the
                # hand points are noisy and move no joint PCK measures). The body model's index/pinky points cannot carry the
                # wrist's turn: using them put the hand 130-170 deg off the forearm on a test clip, so the
                # hand keeps the forearm's roll (no pronation from video; a hand model would be the way to get it).
                R[n] = limit(rot_between(cur, tgt - P[n]), float((opts or {}).get('hand_max_deg', 45.0))) @ base
            elif part == 'Toe0':
                R[n] = base
            else:
                R[n] = base
    return R, P, meas, hits


# ---------------------------------------------------------------- whole clip

def hip_depth(cam, kp, world, ratio, rate, opts):
    """Weak perspective: f * (world spread * ratio) / image spread, over the body keypoints, then smoothed."""
    body = [MP[a] for a, _ in EVAL]
    ws = np.sqrt(((world[:, body, :2] - world[:, body, :2].mean(1, keepdims=True)) ** 2).sum(2).mean(1))
    im = np.sqrt(((kp[:, body] - kp[:, body].mean(1, keepdims=True)) ** 2).sum(2).mean(1))
    z = cam['f'] * ws * ratio / np.maximum(im, 1e-6)
    from scipy.ndimage import median_filter
    z = median_filter(z, size=max(3, int(rate) | 1), mode='nearest')
    return lowpass(z, rate, opts.get('depth_cutoff', 1.0))


def hint_ratio(rig, world):
    leg_ped = rig.length('SKEL_L_Thigh', 'SKEL_L_Calf') + rig.length('SKEL_L_Calf', 'SKEL_L_Foot')
    legs = []
    for h, kn, an in (('l_hip', 'l_kn', 'l_an'), ('r_hip', 'r_kn', 'r_an')):
        legs.append(np.linalg.norm(world[:, MP[kn]] - world[:, MP[h]], axis=1) + np.linalg.norm(world[:, MP[an]] - world[:, MP[kn]], axis=1))
    return float(leg_ped / np.nanmedian(np.concatenate(legs)))


def _median(x, size):
    """Running median along axis 0 (odd window, edges hold): removes one- or two-frame spikes before low-passing."""
    from scipy.ndimage import median_filter
    size = max(3, int(size) | 1)
    return median_filter(np.asarray(x, float), size=(size,) + (1,) * (np.ndim(x) - 1), mode='nearest')


def _rot_about(v, axis, ang):
    return axis_angle(axis, ang) @ v


def _transport(h, u):
    """Carry a bend axis onto a new bone direction: drop its component along u (parallel transport)."""
    h2 = h - u * (u @ h)
    n = np.linalg.norm(h2)
    return h2 / n if n > 1e-9 else h


def _cap_turn(V, U, rate, max_deg_s):
    """Bend axes V turn about their bones U at most max_deg_s (real time): each frame follows the measured axis but
    moves at most that far from the previous one (carried onto the new bone by parallel transport)."""
    out = V.copy()
    step = math.radians(max_deg_s) / rate
    for f in range(1, len(V)):
        a = _transport(out[f - 1], U[f])
        ang = math.atan2(U[f] @ cross(a, V[f]), a @ V[f])
        out[f] = _rot_about(a, U[f], max(-step, min(step, ang)))
    return out


def _smooth_dirs(meas_list, key, rate, cutoff, max_turn=None):
    """Bend-axis series over the clip. Frames whose bend defines the axis (weight > 0.5) keep it. Across a run of
    nearly straight frames the axis is carried forward from the last good frame and backward from the next one by
    parallel transport along the bone direction, and the remaining turn about the bone is spread evenly over the
    run, so it never flips in one frame (component interpolation flipped it by up to 48 deg per key).
    Then spikes out (running median, 0.2 s), low-pass, renormalise."""
    V = np.array([m[key][0] for m in meas_list])
    w = np.array([m[key][1] for m in meas_list])
    U = np.array([m[key][3] for m in meas_list])
    F = len(V)
    good = np.where(w > 0.5)[0]
    if len(good) == 0:
        V = np.array([m[key][2] for m in meas_list])
    else:
        out = V.copy()
        for f in range(good[0] - 1, -1, -1):                 # before the first good frame: carry backward
            out[f] = _transport(out[f + 1], U[f])
        for f in range(good[-1] + 1, F):                      # after the last: carry forward
            out[f] = _transport(out[f - 1], U[f])
        for ga, gb in zip(good[:-1], good[1:]):
            if gb - ga < 2:
                continue
            fwd = [out[ga]]
            for f in range(ga + 1, gb):
                fwd.append(_transport(fwd[-1], U[f]))
            bwd = [out[gb]]
            for f in range(gb - 1, ga, -1):
                bwd.append(_transport(bwd[-1], U[f]))
            bwd = bwd[::-1]
            n = gb - ga
            angs = []
            for j, f in enumerate(range(ga + 1, gb)):
                a_ = fwd[j + 1]
                b_ = bwd[j]
                angs.append(math.atan2(U[f] @ cross(a_, b_), a_ @ b_))
            angs = np.unwrap(np.array(angs))
            for j, f in enumerate(range(ga + 1, gb)):
                out[f] = _rot_about(fwd[j + 1], U[f], angs[j] * (j + 1) / n)
        V = out
    V = lowpass(_median(V, 0.2 * rate), rate, cutoff)
    V = V / np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-9)
    if max_turn:
        V = _cap_turn(V, U, rate, max_turn)
    return V


def fit(bones, pose, fps=60, speed=1.0, start=0, end=None, fov=None, cutoff=7.0, opts=None):
    """bones: animkit.read_skeleton_xml list (freemode). pose: dict from video_pose.py npz.
    start/end: video frame range. speed: playback speed of the video (0.6 for a "0.6x" tutorial) -> the clip plays the
    dance at its real tempo. Returns (anim dict, cam dict for the clip space, info dict)."""
    opts = dict(opts or {})
    rig = Rig(bones)
    fps_v = float(pose['fps'])
    end = int(pose['frames']) if end is None else end
    kp = fill_gaps(np.asarray(pose['kp'], float)[start:end])
    world = fill_gaps(np.asarray(pose['world'], float)[start:end])
    kp, nswap = fix_swaps(kp)
    rate = fps_v / speed                                   # video frames per second of real dance time
    kp_s = lowpass(kp, rate, cutoff)
    world_s = lowpass(world, rate, min(cutoff, 4.0))
    cam = make_cam(pose['size'], fov)
    cam_size = [float(v) for v in pose['size']]
    ratio = hint_ratio(rig, world_s)
    zp = hip_depth(cam, kp_s, world_s, ratio, rate, opts)
    F = len(kp_s)
    kp_video = kp_s.copy()
    fds = [FrameData(kp_s[f], world_s[f], zp[f], ratio) for f in range(F)]
    if 'head_ref_el' not in opts:
        # neutral head pitch = the clip's median nose-vs-ear-midpoint elevation against the torso. A fixed 14 deg
        # (nose below the ears) left the test clip's ped looking up 16 deg on average: the detector's ear depth runs
        # high. A dance rarely holds one head tilt for the whole clip.
        upv_t = world_s[:, MP['l_sh']] + world_s[:, MP['r_sh']] - world_s[:, MP['l_hip']] - world_s[:, MP['r_hip']]
        fv = world_s[:, MP['nose']] - (world_s[:, MP['l_ear']] + world_s[:, MP['r_ear']]) / 2
        sn = np.sum(fv * upv_t, 1) / np.maximum(np.linalg.norm(fv, axis=1) * np.linalg.norm(upv_t, axis=1), 1e-9)
        opts = dict(opts, head_ref_el=float(np.degrees(np.arcsin(np.clip(np.nanmedian(sn), -1, 1)))))
    meas = []
    for f, fd in enumerate(fds):
        fd.prev = fds[f - 1].cur if f else None
        meas.append(solve_frame(rig, cam, fd, None, opts)[2])
    for attr, key, flag in (('foot_raw', 'foot_ref', 'foot_median'),):
        if not opts.get(flag, True):
            continue
        ref = {}
        for sd in 'LR':
            ds = [getattr(fd, attr)[sd] for fd in fds if sd in getattr(fd, attr, {})]
            if ds:
                qs = k.continuous_quats(np.array([k._mat_to_quat(d) for d in ds]))
                ref[sd] = k.qmat(unit_q(np.median(qs, axis=0)))
        opts = dict(opts, **{key: ref})
    keys = sorted({kk for m in meas for kk in m})
    # knee bend axes turn about the thigh at most 600 deg/s: the game's own dance thighs peak at p99 ~500, max 869
    # deg/s (636 tracks); a knee-side flip at frame g499 of a test clip made 3120 deg/s
    hv = {kk: _smooth_dirs(meas, kk, rate, min(cutoff, 4.0),
                           float(opts.get('knee_turn', 600.0)) if 'Thigh' in kk else None) for kk in keys}
    if opts.get('sides', True):
        for jk in sorted(fds[0].cands):
            ch = pick_sides([fd.cands.get(jk, (0.0, 0.0, 0.0)) for fd in fds], float(opts.get('keep', 3.0)))
            for fd, cc in zip(fds, ch):
                fd.choice = fd.choice or {}
                fd.choice[jk] = cc
        for limb in [x for x in opts.get('chain_limbs', ('SKEL_L_UpperArm', 'SKEL_R_UpperArm', 'SKEL_L_Thigh', 'SKEL_R_Thigh'))]:
            if all(limb in getattr(fd, 'chains', {}) for fd in fds):
                ch = pick_chain(cam, [fd.chains[limb] for fd in fds], float(opts.get('keep', 3.0)))
                lower = limb.replace('UpperArm', 'Forearm').replace('Thigh', 'Calf')
                for fd, (ci, cj) in zip(fds, ch):
                    fd.choice[limb], fd.choice[limb + '_g'], fd.choice[lower] = ci, cj, cj
    if opts.get('torso_hint', True) and all('torso' in fd.cands for fd in fds):
        # the torso depth step over the clip: running median 0.3 s + 1.5 Hz low-pass of the model's guess, so the
        # pelvis does not wobble with it (a raw per-frame guess flipped a knee side at frame g499 of a test clip)
        tw = lowpass(_median(np.array([fd.cands['torso'][2] for fd in fds]), 0.3 * rate), rate,
                     float(opts.get('torso_cutoff', 1.5)))
        for fd, w in zip(fds, tw):
            fd.torso_want = float(w)
    def solve_all():
        Rs, Ps, hits = [], [], []
        for f, fd in enumerate(fds):
            fd.prev, fd.cur = (fds[f - 1].cur if f else None), {}
            R, P, _, h = solve_frame(rig, cam, fd, {kk: hv[kk][f] for kk in keys}, opts)
            Rs.append(R)
            Ps.append(P)
            hits.append(h)
        return np.array(Rs), np.array(Ps), hits

    Rs, Ps, hits = solve_all()
    wa = float(opts.get('root_align', 0.0))
    if wa > 0:
        # slide the whole body in the picture plane so its joints sit on the video's on average (the hips alone pinned it,
        # so every difference in proportions piled up at the shoulders and hands). No bone turns; 3 Hz.
        src = kp_video if opts.get('align_src', 'mp') == 'mp' else kp_s
        js = [(MP[a], rig.i(b)) for a, b in EVAL]
        off = np.zeros((F, 2))
        z = np.zeros(F)
        for f in range(F):
            e = np.array([src[f, a] - project(Ps[f, b][None], cam)[0] for a, b in js])
            z[f] = np.mean([depth(cam, Ps[f, b]) for _, b in js])
            off[f] = np.median(e, axis=0)
        off = lowpass(off, rate, 3.0) * wa
        move = (off * z[:, None] / cam['f']) @ np.asarray(cam['R'])[:, :2].T
        Ps = Ps + move[:, None]

    # level: mean body up (mid ankle -> mid shoulder) to +Z, then face +Y at the start
    i = rig.i
    ms = (Ps[:, i('SKEL_L_UpperArm')] + Ps[:, i('SKEL_R_UpperArm')]) / 2
    ma = (Ps[:, i('SKEL_L_Foot')] + Ps[:, i('SKEL_R_Foot')]) / 2
    upv = unit(np.median(np.array([unit(v) for v in ms - ma]), axis=0))
    Q = rot_between(upv, [0, 0, 1.0]) if opts.get('level', True) else np.eye(3)
    if opts.get('cam_pitch') is not None:
        # feet outside the picture: level from the camera's own tilt (deg, looking down +) instead of from the feet
        a_ = math.radians(float(opts['cam_pitch']))
        upv = np.asarray(cam['R']) @ np.array([0, -math.cos(a_), -math.sin(a_)])
        Q = rot_between(upv, [0, 0, 1.0])
        opts['floor_level'] = False
    if opts.get('level', True) and opts.get('floor_level', True):
        # then the floor: a plane through the soles' lowest positions (within 4 cm of the 5th percentile) is turned
        # level. The ankle->shoulder line is only roughly vertical (bent knees, upright torso): it left the test clip's
        # floor tilted 5.4 deg.
        Pq0 = Ps @ Q.T
        pts = []
        for sb in ('IK_L_Foot', 'IK_R_Foot'):
            p_ = Pq0[:, i(sb)]
            pts.append(p_[p_[:, 2] < np.percentile(p_[:, 2], 5) + 0.04])
        pts = np.concatenate(pts)
        if len(pts) > 30 and np.ptp(pts[:, 0]) > 0.3 and np.ptp(pts[:, 1]) > 0.2:
            cf, *_ = np.linalg.lstsq(np.c_[pts[:, :2], np.ones(len(pts))], pts[:, 2], rcond=None)
            nrm = unit(np.array([-cf[0], -cf[1], 1.0]))
            if math.degrees(math.acos(nrm[2])) < 15:
                Q = rot_between(nrm, [0, 0, 1.0]) @ Q
    n0 = max(1, min(F, int(rate * 0.5)))
    fwd = np.mean([Q @ Rs[f, i('SKEL_Pelvis')] @ rig.R0[i('SKEL_Pelvis')].T @ np.array([0, 1.0, 0]) for f in range(n0)], axis=0)
    if opts.get('face_ref', 'camera') == 'camera':
        # front = toward the camera, where a dancer performs to. The first half second can be a twist: one test dance starts
        # about 20 deg turned one way, then turns 70-79 deg the other way; measured from its start pose that read as
        # more than 90 deg and the 'faces forward' gate refused 25 frames.
        fwd = Q @ (np.asarray(cam['c'], float) - Ps[:, 0].mean(0))
    yaw = math.atan2(-fwd[0], fwd[1])
    Q = axis_angle([0, 0, 1.0], -yaw) @ Q if opts.get('face_forward', True) else Q
    Pq = Ps @ Q.T
    soles = np.minimum(Pq[:, i('IK_L_Foot'), 2], Pq[:, i('IK_R_Foot'), 2])
    shift = np.array([-Pq[0, 0, 0], -Pq[0, 0, 1], SOLE_Z - float(np.percentile(soles, 5))])
    shift[:2] += rig.t[0][:2]
    cam_clip = dict(cam)
    cam_clip['R'] = Q @ G
    cam_clip['c'] = shift.copy()

    # locals per video frame, then low-pass and resample to the clip rate
    tags = [rig.bones[i(n)]['tag'] for n in HANDLED]
    loc = {t: np.zeros((F, 4)) for t in tags}
    loc_root = np.zeros((F, 4))
    for f in range(F):
        Rw = Q @ Rs[f]
        # the game keeps SKEL_Pelvis and SKEL_Spine_Root at rest and turns the body with SKEL_ROOT (game dance
        # clips: pelvis and spine root rotate 0 deg, root up to ~100 deg from identity)
        Rw[0] = Rw[i('SKEL_Pelvis')] @ rig.R0[i('SKEL_Pelvis')].T if opts.get('root_hips', True) else np.eye(3)
        loc_root[f] = k._mat_to_quat(Rw[0])
        for n in HANDLED:
            b = rig.bones[i(n)]
            loc[b['tag']][f] = k._mat_to_quat(Rw[b['parent']].T @ Rw[b['i']])
    root = Pq[:, 0] + shift
    foot = {}
    if opts.get('foot_lock', True):
        fwd = (Q @ G)[:, 2]
        root, foot = foot_lock(Pq + shift, root, rig, kp_s, rate, zp, cam, fwd)
    T_real = (F - 1) / rate
    nf = int(math.floor(T_real * fps + 1e-6)) + 1
    tv = np.arange(F) / rate
    tg = np.arange(nf) / fps
    from scipy.interpolate import CubicSpline
    root = _median(root, 0.1 * rate)
    qr = CubicSpline(tv, lowpass(_median(k.continuous_quats(loc_root), 0.1 * rate), rate, cutoff), axis=0)(tg)
    qr /= np.linalg.norm(qr, axis=1, keepdims=True)
    tracks = [(0, 1, k.continuous_quats(qr)),
              (0, 0, CubicSpline(tv, lowpass(root, rate, cutoff), axis=0)(tg))]
    hand_tags = {rig.bones[i(n)]['tag'] for n in HANDLED if n.endswith('_Hand')}
    # elbows at most 1600 deg/s: the game's own dance forearms peak at p99 1226, max 1557 deg/s (636 tracks); where
    # the wrist ray only grazes the forearm's reach the elbow angle is ill-conditioned and swung 2750 deg/s
    fore_tags = {rig.bones[i(n)]['tag'] for n in HANDLED if n.endswith('_Forearm')}
    for t in tags:
        # hands are aimed from the detector's noisy hand points: 5 Hz (7 Hz left them at 2.99 deg jitter, gate 3.0;
        # a hand's turn does not move any joint PCK measures)
        c_t = min(cutoff, float(opts.get('hand_cutoff', 5.0))) if t in hand_tags else cutoff
        q = lowpass(_median(k.continuous_quats(loc[t]), 0.1 * rate), rate, c_t)
        q = CubicSpline(tv, q, axis=0)(tg)
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        if t in fore_tags:
            q = cap_speed(k.continuous_quats(q), float(opts.get('elbow_max_deg_s', 1600.0)) / fps)
        tracks.append((t, 1, k.continuous_quats(q)))
    anim = {'frames': nf, 'duration': (nf - 1) / fps, 'tracks': tracks}
    hit_rate = {n: float(np.mean([h.get(n, True) for h in hits])) for n in hits[0]} if hits else {}
    info = {'video_frames': [int(start), int(end)], 'fps_video': fps_v, 'speed': speed, 'rate_real': rate, 'fps': fps,
            'swapped_frames': nswap, 'hint_ratio': ratio, 'hip_depth_m': [float(zp.min()), float(np.median(zp)), float(zp.max())],
            'focal_px': cam['f'], 'level_tilt_deg': math.degrees(math.acos(max(-1, min(1, upv[2])))), 'yaw_deg': math.degrees(yaw),
            'bone_reach_rate': hit_rate, 'foot_lock': foot, 'head_ref_el_deg': float(opts.get('head_ref_el', -14.0))}
    return anim, cam_clip, info


def cap_speed(q, max_step_deg):
    """Quaternion track (F,4, continuous) whose step between keys is at most max_step_deg: a forward pass then a
    backward pass, each moving a key toward its neighbour just enough (the lag is shared by both sides)."""
    q = q.copy()
    lim = math.radians(max_step_deg)

    def walk(order):
        for a, b in zip(order[:-1], order[1:]):
            d = float(np.clip(abs(q[a] @ q[b]), -1.0, 1.0))
            ang = 2 * math.acos(d)
            if ang > lim:
                qb = q[b] if q[a] @ q[b] >= 0 else -q[b]
                t = lim / ang
                th = ang / 2
                q[b] = (math.sin((1 - t) * th) * q[a] + math.sin(t * th) * qb) / math.sin(th)
    idx = list(range(len(q)))
    walk(idx)
    walk(idx[::-1])
    return q / np.linalg.norm(q, axis=1, keepdims=True)


def foot_lock(Pw, root, rig, kp, rate, zp, cam, fwd=None, h_tol=0.04, v_img=0.12, back=0.5):
    """Planted feet stay put. A sole counts as planted when it is within h_tol of the ground and its ankle keypoint
    moves under v_img body heights per second in the video. While a foot stays planted, its horizontal drift is
    taken off the root along the camera's horizontal viewing direction fwd (the depth the video cannot see; the
    sideways drift is pinned by the picture already, and moving it cost 0.7 points of PCK@5); while no foot is
    planted the offset eases back toward the video's own path (back per second). Offsets are low-passed at 3 Hz.
    Returns (root, info)."""
    soles = [rig.i('IK_L_Foot'), rig.i('IK_R_Foot')]
    ank = [MP['l_an'], MP['r_an']]
    F = len(root)
    gz = float(np.percentile(np.minimum(Pw[:, soles[0], 2], Pw[:, soles[1], 2]), 5))
    hpx = cam['f'] * H_PED / np.maximum(zp, 1e-3)
    contact = np.zeros((F, 2), bool)
    for j, (sb, a) in enumerate(zip(soles, ank)):
        sp = np.r_[0, np.linalg.norm(np.diff(kp[:, a], axis=0), axis=1)] * rate / hpx
        contact[:, j] = (Pw[:, sb, 2] < gz + h_tol) & (sp < v_img)
    ax = None
    if fwd is not None and np.linalg.norm(fwd[:2]) > 1e-6:
        ax = np.asarray(fwd[:2], float) / np.linalg.norm(fwd[:2])
    off = np.zeros((F, 2))
    cur = np.zeros(2)
    for f in range(1, F):
        both = contact[f] & contact[f - 1]
        if both.any():
            d = np.mean([Pw[f, soles[j], :2] - Pw[f - 1, soles[j], :2] for j in range(2) if both[j]], axis=0)
            cur = cur - (ax * (ax @ d) if ax is not None else d)
        else:
            cur = cur * max(0.0, 1 - back / rate)
        off[f] = cur
    off = lowpass(off, rate, 3.0)
    out = root.copy()
    out[:, :2] += off
    return out, {'planted_share': float(contact.any(1).mean()), 'max_offset_m': float(np.abs(off).max())}


# ---------------------------------------------------------------- evaluation

def clip_positions(bones, anim_tracks, frames):
    """World joint positions of a read-back clip: animkit.fk with {(tag, type): values}."""
    return k.fk(bones, {'frames': frames, 'tracks': anim_tracks})


def evaluate(bones, tracks, nframes, fps, cam, pose, start, end, speed, vis_min=0.5):
    """PCK of the clip's reprojected joints against the raw video keypoints (every frame of the segment), threshold
    = 5% / 10% of the ped's standing height projected at the hip depth; plus foot sliding while a sole is on the
    ground. tracks: {(tag, type): (F, n)} from animkit.clip_view (the read-back .ycd)."""
    rig = Rig(bones)
    Pw = k.fk(bones, {'frames': nframes, 'tracks': tracks})
    fps_v = float(pose['fps'])
    kp = np.asarray(pose['kp'], float)
    vis = np.asarray(pose['vis'], float)
    idx = [(MP[a], rig.i(b)) for a, b in EVAL]
    err, thr, vmask, per_joint = [], [], [], {a: [] for a, _ in EVAL}
    for j in range(start, end):
        g = int(round((j - start) / fps_v * speed * fps))
        if g >= nframes or np.isnan(kp[j, 0, 0]):
            continue
        uv = project(Pw[g][[b for _, b in idx]], cam)
        e = np.linalg.norm(uv - kp[j, [m for m, _ in idx]], axis=1)
        hip = (Pw[g][rig.i('SKEL_L_Thigh')] + Pw[g][rig.i('SKEL_R_Thigh')]) / 2
        h_px = cam['f'] * H_PED / max(depth(cam, hip), 1e-3)
        err.append(e)
        thr.append(np.full(len(e), h_px))
        vmask.append(vis[j, [m for m, _ in idx]] >= vis_min)
        for (a, _), ee, hh in zip(EVAL, e, np.full(len(e), h_px)):
            per_joint[a].append(ee / hh)
    err, thr, vmask = np.array(err), np.array(thr), np.array(vmask)
    rel = err / thr

    def pck(r, m=None):
        r = r if m is None else r[m]
        return {'pck5': float((r <= 0.05).mean() * 100), 'pck10': float((r <= 0.10).mean() * 100), 'n': int(r.size)}

    # foot sliding: the sole (IK_*_Foot) is within 3 cm of the ground AND the video shows that foot planted (its ankle
    # keypoint moves under 0.12 body heights per second, light 6 Hz smoothing); horizontal drift of the clip's sole
    # between consecutive such frames. Swivels and slides the dancer really does are not counted as errors.
    slide = {}
    gz = float(np.percentile(np.minimum(Pw[:, rig.i('IK_L_Foot'), 2], Pw[:, rig.i('IK_R_Foot'), 2]), 5))
    allv, segs, contact = [], [], 0
    rate_v = fps_v / speed
    kps = lowpass(fill_gaps(kp[start:end]), rate_v, 6.0)
    for s in ('L', 'R'):
        p = Pw[:, rig.i('IK_%s_Foot' % s)]
        a = MP[s.lower() + '_an']
        vsp = np.r_[0, np.linalg.norm(np.diff(kps[:, a], axis=0), axis=1)] * rate_v
        planted = np.zeros(nframes, bool)
        for g in range(nframes):
            jj = min(len(kps) - 1, int(round(g / fps * rate_v)))
            hip = (Pw[g][rig.i('SKEL_L_Thigh')] + Pw[g][rig.i('SKEL_R_Thigh')]) / 2
            planted[g] = vsp[jj] < 0.12 * cam['f'] * H_PED / max(depth(cam, hip), 1e-3)
        on = (p[:, 2] < gz + 0.03) & planted
        contact += int(on.sum())
        seg = 0.0
        for f in range(1, nframes):
            if on[f] and on[f - 1]:
                d = float(np.linalg.norm(p[f, :2] - p[f - 1, :2]))
                allv.append(d * fps)
                seg += d
            elif seg > 0:
                segs.append(seg)
                seg = 0.0
        if seg > 0:
            segs.append(seg)
    slide = {'contact_share': contact / (2.0 * nframes), 'speed_cm_s_mean': float(np.mean(allv) * 100) if allv else 0.0,
             'per_contact_cm_median': float(np.median(segs) * 100) if segs else 0.0,
             'per_contact_cm_p90': float(np.percentile(segs, 90) * 100) if segs else 0.0, 'contacts': len(segs),
             'below_ground_cm_max': float(max(0.0, gz - Pw[:, [rig.i('IK_L_Foot'), rig.i('IK_R_Foot')], 2].min()) * 100)}
    return {'all': pck(rel), 'visible': pck(rel, vmask), 'mean_err_px': float(err.mean()),
            'mean_err_pct_height': float(rel.mean() * 100), 'height_px_median': float(np.median(thr)),
            'per_joint_pck5': {a: float((np.array(v) <= 0.05).mean() * 100) for a, v in per_joint.items()},
            'foot_slide': slide}
