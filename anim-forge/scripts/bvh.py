"""BVH mocap -> GTA V ped clip.

    read_bvh(path) -> {'joints': [...], 'frames': F, 'dt': s, 'motion': (F, channels)}
    bvh_world(bvh, frames) -> world rotations (F, J, 3, 3) and positions (F, J, 3), BVH space (Y up)
    retarget(bones, bvh, fps=30, start_s=0, seconds=None, mapping=None, inplace=True) -> anim dict for write_ycd_xml

Same principle as animkit.pose_from_aims: everything happens in world space, never in guessed local bone axes.
Each mapped game bone takes the mocap joint's world rotation change from its rest pose (that carries twist too),
after a rest correction that swings the game bone's rest direction onto the mocap rest direction (the game bind is an
A-pose, CMU rests in a T-pose). The game bone's local value is then parent_world^T * world. Unmapped bones keep their
rest local rotation. SKEL_ROOT stays identity (faces +Y like every game clip); the hip movement goes into the SKEL_ROOT
position track, scaled by leg length; with inplace the horizontal start offset is removed and the subject is turned so
it faces +Y at the first frame.
Elbows: the forearm world rotation is built from the mocap forearm direction and the bend normal
cross(upper dir, forearm dir) (= forearm local Z, the game hinge); the upper arm twist follows from that. Nearly straight
arms (bend < 5-15 deg) take the bend plane from neighbouring frames. See _elbow_worlds.

BVH space: Y up, the CMU subject faces +Z with its left side on +X. Game space: Z up, ped faces +Y, right hand on +X.
So game = (-x, z, y) (a proper rotation, det +1).
Sources allowed: CMU (cgspeed BVH conversion, no restrictions, do not resell the files). Bandai Namco and the 4TU FBX
copies are CC BY-NC: never use them.
"""
import math

import numpy as np

import animkit as k

C = np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]])

# game bone -> (bvh joint, how to correct the rest pose)
#   'aim:<game child>:<bvh child>'  swing game rest direction onto the bvh rest direction (limbs: A-pose vs T-pose)
#   'same:<game bone>'              reuse that bone's correction (hand follows forearm)
#   None                            no correction (torso and head: both rests are upright)
CMU_MAP = {
    'SKEL_Pelvis': ('Hips', None),
    'SKEL_Spine_Root': ('Hips', None),
    'SKEL_Spine0': ('LowerBack', None),
    'SKEL_Spine2': ('Spine', None),
    'SKEL_Spine3': ('Spine1', None),
    'SKEL_Neck_1': ('Neck1', None),
    'SKEL_Head': ('Head', None),
    'SKEL_L_Thigh': ('LeftUpLeg', 'aim:SKEL_L_Calf:LeftLeg'),
    'SKEL_L_Calf': ('LeftLeg', 'aim:SKEL_L_Foot:LeftFoot'),
    'SKEL_L_Foot': ('LeftFoot', 'aim:SKEL_L_Toe0:LeftToeBase'),
    'SKEL_R_Thigh': ('RightUpLeg', 'aim:SKEL_R_Calf:RightLeg'),
    'SKEL_R_Calf': ('RightLeg', 'aim:SKEL_R_Foot:RightFoot'),
    'SKEL_R_Foot': ('RightFoot', 'aim:SKEL_R_Toe0:RightToeBase'),
    'SKEL_L_Clavicle': ('LeftShoulder', 'aim:SKEL_L_UpperArm:LeftArm'),
    'SKEL_L_UpperArm': ('LeftArm', 'aim:SKEL_L_Forearm:LeftForeArm'),
    'SKEL_L_Forearm': ('LeftForeArm', 'aim:SKEL_L_Hand:LeftHand'),
    'SKEL_L_Hand': ('LeftHand', 'same:SKEL_L_Forearm'),
    'SKEL_R_Clavicle': ('RightShoulder', 'aim:SKEL_R_UpperArm:RightArm'),
    'SKEL_R_UpperArm': ('RightArm', 'aim:SKEL_R_Forearm:RightForeArm'),
    'SKEL_R_Forearm': ('RightForeArm', 'aim:SKEL_R_Hand:RightHand'),
    'SKEL_R_Hand': ('RightHand', 'same:SKEL_R_Forearm'),
}
# elbows: game upper arm, forearm. The game's own clips bend the forearm only about its local Z (measured on
# 27k frames of the game's dance clips, spread 0.005); the aim correction alone leaves the twist about the arm free and
# the hinge came out 30 deg off. Knees already match (local -Z), so they are not in this table.
ELBOWS = (('SKEL_L_UpperArm', 'SKEL_L_Forearm'), ('SKEL_R_UpperArm', 'SKEL_R_Forearm'))
HINGE_LOCAL = np.array([0.0, 0.0, 1.0])      # forearm local axis the game bends about
HINGE_CONF = (math.radians(5), math.radians(15))   # bend angle below which the bend plane is unknown / fully known
LEG_GAME = ('SKEL_L_Thigh', 'SKEL_L_Calf', 'SKEL_L_Foot')
LEG_BVH = ('LeftUpLeg', 'LeftLeg', 'LeftFoot')


def read_bvh(path):
    toks = open(path, encoding='utf-8', errors='replace').read().split()
    i = 0
    joints, stack, ch_total = [], [], 0
    while i < len(toks):
        t = toks[i]
        if t in ('ROOT', 'JOINT'):
            joints.append({'name': toks[i + 1], 'parent': stack[-1] if stack else -1, 'offset': None, 'channels': [], 'ch0': 0})
            i += 2
        elif t == 'End':
            joints.append({'name': '_end_%s' % joints[stack[-1]]['name'], 'parent': stack[-1], 'offset': None,
                           'channels': [], 'ch0': 0, 'end': True})
            i += 2
        elif t == '{':
            stack.append(len(joints) - 1)
            i += 1
        elif t == '}':
            stack.pop()
            i += 1
        elif t == 'OFFSET':
            joints[stack[-1]]['offset'] = np.array([float(x) for x in toks[i + 1:i + 4]])
            i += 4
        elif t == 'CHANNELS':
            n = int(toks[i + 1])
            j = joints[stack[-1]]
            j['channels'] = toks[i + 2:i + 2 + n]
            j['ch0'] = ch_total
            ch_total += n
            i += 2 + n
        elif t == 'MOTION':
            F = int(toks[i + 2])
            dt = float(toks[i + 5])
            vals = np.array(toks[i + 6:i + 6 + F * ch_total], float).reshape(F, ch_total)
            return {'joints': joints, 'frames': F, 'dt': dt, 'motion': vals, 'index': {j['name']: n for n, j in enumerate(joints)}}
        else:
            i += 1
    raise ValueError('no MOTION section in %s' % path)


def _axis_rot(axis, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    if axis == 'X':
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == 'Y':
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def bvh_world(bvh, frames):
    """World rotation matrices (F, J, 3, 3) and positions (F, J, 3) for the given frame indices, BVH space."""
    J = bvh['joints']
    R = np.zeros((len(frames), len(J), 3, 3))
    P = np.zeros((len(frames), len(J), 3))
    for fi, f in enumerate(frames):
        row = bvh['motion'][f]
        for n, j in enumerate(J):
            lr = np.eye(3)
            t = j['offset'].copy()
            for c, name in enumerate(j['channels']):
                v = row[j['ch0'] + c]
                if name.endswith('position'):
                    t['XYZ'.index(name[0])] += v
                else:
                    lr = lr @ _axis_rot(name[0], v)
            if j['parent'] < 0:
                R[fi, n], P[fi, n] = lr, t
            else:
                pr = R[fi, j['parent']]
                R[fi, n] = pr @ lr
                P[fi, n] = P[fi, j['parent']] + pr @ t
    return R, P


def _rest_world(bvh):
    """BVH rest pose (all rotations zero): world positions, BVH space."""
    J = bvh['joints']
    P = np.zeros((len(J), 3))
    for n, j in enumerate(J):
        P[n] = j['offset'] if j['parent'] < 0 else P[j['parent']] + j['offset']
    return P


def _yaw(deg):
    return _axis_rot('Z', deg)


def _frame(x, z):
    """Rotation matrix whose first column is x and third column is z made perpendicular to it."""
    x = np.asarray(x, float) / np.linalg.norm(x)
    z = np.asarray(z, float)
    z = z - (z @ x) * x
    z = z / np.linalg.norm(z)
    return np.column_stack([x, np.cross(z, x), z])


def _fill_normals(n_raw, conf):
    """Bend-plane normals (F, 3) with weight conf (F,) in 0..1: where conf < 1 the normal is blended toward the one
    interpolated (in time) between the nearest fully known frames, so a nearly straight arm keeps the twist of its
    neighbours instead of jumping. None when no frame is known."""
    F = len(conf)
    known = np.flatnonzero(conf >= 0.999)
    if not len(known):
        return None
    out = np.zeros((F, 3))
    for f in range(F):
        a = known[known <= f]
        b = known[known >= f]
        if len(a) and len(b) and b[0] != a[-1]:
            t = (f - a[-1]) / (b[0] - a[-1])
            fill = (1 - t) * n_raw[a[-1]] + t * n_raw[b[0]]
        else:
            fill = n_raw[a[-1] if len(a) else b[0]]
        fill = fill / np.linalg.norm(fill)
        v = conf[f] * n_raw[f] + (1 - conf[f]) * fill
        out[f] = v / np.linalg.norm(v)
    return out


def _elbow_worlds(bones_by, mapping, bi, Pb, yaw, F, old):
    """World rotations (F, 3, 3) of the upper arm and forearm so the forearm bends about its local HINGE_LOCAL.
    Forearm: bone axis on the mocap forearm direction, hinge axis on the bend normal cross(upper dir, forearm dir).
    Upper arm: its twist is what makes forearm-local = rest * rotation about the hinge, then the smallest swing puts its
    bone axis exactly on the mocap upper arm direction. Returns {game bone: array}; empty when the bones are missing.
    old(game bone) -> (F, 3, 3): the world rotation the plain mocap + aim correction gives. The bend normal is filled in
    over nearly straight stretches in the frame of that rotation (it turns with the arm), not in world space: a whirling
    straight arm (pirouette) would otherwise get a stale world normal and the twist would jump (05_02)."""
    out = {}
    for up, fo in ELBOWS:
        if up not in mapping or fo not in mapping:
            continue
        how_f = mapping[fo][1] or ''
        if not how_f.startswith('aim:') or how_f.split(':')[1] not in bones_by:
            continue
        _, hand, jwrist = how_f.split(':')
        if jwrist not in bi or mapping[up][0] not in bi or mapping[fo][0] not in bi:
            continue
        U, Fo, H = bones_by[up], bones_by[fo], bones_by[hand]
        a_u = np.asarray(Fo['t'], float) / np.linalg.norm(Fo['t'])     # upper arm bone axis in its own frame
        a_f = np.asarray(H['t'], float) / np.linalg.norm(H['t'])
        qr = k.qmat(np.asarray(Fo['r'], float) / np.linalg.norm(Fo['r']))
        sh, el, wr = bi[mapping[up][0]], bi[mapping[fo][0]], bi[jwrist]
        dU = np.array([yaw @ C @ (Pb[f, el] - Pb[f, sh]) for f in range(F)])
        dF = np.array([yaw @ C @ (Pb[f, wr] - Pb[f, el]) for f in range(F)])
        dU /= np.linalg.norm(dU, axis=1, keepdims=True)
        dF /= np.linalg.norm(dF, axis=1, keepdims=True)
        cr = np.cross(dU, dF)
        sin = np.linalg.norm(cr, axis=1)
        phi = np.arctan2(sin, np.einsum('ij,ij->i', dU, dF))
        conf = np.clip((phi - HINGE_CONF[0]) / (HINGE_CONF[1] - HINGE_CONF[0]), 0, 1)
        n_raw = cr / np.maximum(sin, 1e-12)[:, None]
        Ro = old(up)
        loc = np.einsum('fji,fj->fi', Ro, n_raw)            # bend normal in the mocap upper arm's own frame
        loc = _fill_normals(loc, conf)
        n = None if loc is None else np.einsum('fij,fj->fi', Ro, loc)
        if n is None:                          # an arm that never bends: keep the rest hinge direction in world
            continue
        RU, RF = np.zeros((F, 3, 3)), np.zeros((F, 3, 3))
        own = _frame(a_f, HINGE_LOCAL)
        for f in range(F):
            nz = n[f] - (n[f] @ dF[f]) * dF[f]
            if np.linalg.norm(nz) < 1e-3:
                nz = n_raw[f]
            Rf = _frame(dF[f], nz) @ own.T
            v0 = qr.T @ a_u                                   # upper arm axis seen from the forearm at rest
            w = Rf.T @ dU[f]                                  # and now
            v0p = v0 - (v0 @ HINGE_LOCAL) * HINGE_LOCAL
            wp = w - (w @ HINGE_LOCAL) * HINGE_LOCAL
            ang = math.atan2(HINGE_LOCAL @ np.cross(v0p, wp), v0p @ wp)
            c, s_ = math.cos(ang), math.sin(ang)
            K = np.array([[0, -HINGE_LOCAL[2], HINGE_LOCAL[1]], [HINGE_LOCAL[2], 0, -HINGE_LOCAL[0]], [-HINGE_LOCAL[1], HINGE_LOCAL[0], 0]])
            rot = np.eye(3) * c + s_ * K + (1 - c) * np.outer(HINGE_LOCAL, HINGE_LOCAL)
            ru = Rf @ rot @ qr.T
            ru = k.qmat(k._rot_between(ru @ a_u, dU[f])) @ ru
            RU[f], RF[f] = ru, Rf
        out[up], out[fo] = RU, RF
    return out


def retarget(bones, bvh, fps=30, start_s=0.0, seconds=None, mapping=None, inplace=True, smooth=1, tpose_frame=0, scale=None):
    """bones: animkit.read_skeleton_xml list. Returns an anim dict {name, frames, duration, tracks} (name set by caller).
    smooth: odd window (in output frames) of a moving average on the hip path (1 = off).
    tpose_frame: the frame that holds the T-pose rest (cgspeed adds one as frame 0 of every file: "Every BVH file has a
    T-pose added as its new first frame"); motion time 0 starts after it. None = the all-zero pose is the rest (it is
    NOT a T-pose in the CMU data: neck and head are bent, and frame 0 -> 1 then reads as a 118 deg jump)."""
    mapping = dict(mapping or CMU_MAP)
    by = {b['name']: b for b in bones}
    bi = bvh['index']
    step = 1.0 / fps
    t_end = bvh['frames'] * bvh['dt'] if seconds is None else start_s + seconds
    first = 0 if tpose_frame is None else tpose_frame + 1
    t_end = min(t_end, (bvh['frames'] - first) * bvh['dt'])
    times = np.arange(start_s, t_end - 1e-9, step)
    src = [min(bvh['frames'] - 1, first + int(round(t / bvh['dt']))) for t in times]
    F = len(src)
    Rb, Pb = bvh_world(bvh, src)
    if tpose_frame is None:
        rest_b = _rest_world(bvh)
        rest_R = np.tile(np.eye(3), (len(bvh['joints']), 1, 1))
    else:
        rr, rp = bvh_world(bvh, [tpose_frame])
        rest_R, rest_b = rr[0], rp[0]

    # game rest, SKEL_ROOT identity (faces +Y)
    local_rest = {0: np.array([0.0, 0, 0, 1])}
    Rg, Pg = k.world_rots(bones, local_rest)

    # rest corrections (game world)
    corr = {}
    mapping = {g: v for g, v in mapping.items() if g in by}   # game bones the skeleton lacks are skipped
    for gname, (jname, how) in mapping.items():
        if jname not in bi:
            raise KeyError('mapping %s -> %s: BVH joint missing' % (gname, jname))
        if how and how.startswith('aim:') and how.split(':')[1] not in by:
            how = None
            mapping[gname] = (jname, None)
        if how and how.startswith('aim:'):
            _, gchild, jchild = how.split(':')
            dg = Pg[by[gchild]['i']] - Pg[by[gname]['i']]
            db = C @ (rest_b[bi[jchild]] - rest_b[bi[jname]])
            corr[gname] = k.qmat(k._rot_between(dg, db))
    for gname, (jname, how) in mapping.items():
        if how is None:
            corr[gname] = np.eye(3)
        elif how.startswith('same:'):
            corr[gname] = corr[how.split(':')[1]]

    # facing at the first frame -> +Y
    hips = bi[mapping['SKEL_Pelvis'][0]]
    fwd = C @ Rb[0, hips] @ rest_R[hips].T @ np.array([0, 0, 1.0])
    yaw = _yaw(-math.degrees(math.atan2(-fwd[0], fwd[1]))) if inplace else np.eye(3)

    # hip path -> SKEL_ROOT position
    if scale is None:
        if not all(n in by for n in LEG_GAME) or not all(n in bi for n in LEG_BVH):
            raise KeyError('no leg bones to size the hip path: pass scale (game metres per BVH unit)')
        leg_g = sum(np.linalg.norm(Pg[by[c]['i']] - Pg[by[p]['i']]) for p, c in zip(LEG_GAME, LEG_GAME[1:]))
        leg_b = sum(np.linalg.norm(rest_b[bi[c]] - rest_b[bi[p]]) for p, c in zip(LEG_BVH, LEG_BVH[1:]))
        scale = leg_g / leg_b
    hp = np.array([yaw @ C @ (Pb[f, hips] - rest_b[hips]) for f in range(F)]) * scale
    if inplace:
        hp[:, 0] -= hp[0, 0]
        hp[:, 1] -= hp[0, 1]
    if smooth > 1:
        w = smooth // 2
        pad = np.pad(hp, ((w, w), (0, 0)), mode='edge')
        hp = np.array([pad[f:f + smooth].mean(axis=0) for f in range(F)])
    root = by['SKEL_ROOT']
    def old_world(gname):
        jn = bi[mapping[gname][0]]
        return np.array([yaw @ C @ Rb[f, jn] @ rest_R[jn].T @ C.T @ corr[gname] @ Rg[by[gname]['i']] for f in range(F)])

    elbows = _elbow_worlds(by, mapping, bi, Pb, yaw, F, old_world)

    order = [b for b in bones if b['name'] in mapping]
    tracks = {b['tag']: np.zeros((F, 4)) for b in order}
    for f in range(F):
        world = {}
        for b in bones:   # parents come before children in the skeleton list
            if b['name'] in mapping:
                jn = bi[mapping[b['name']][0]]
                world[b['i']] = yaw @ C @ Rb[f, jn] @ rest_R[jn].T @ C.T @ corr[b['name']] @ Rg[b['i']]
                if b['name'] in elbows:
                    world[b['i']] = elbows[b['name']][f]
            else:
                pw = world[b['parent']] if b['parent'] >= 0 else np.eye(3)
                q = local_rest.get(b['tag'], b['r'])
                world[b['i']] = pw @ k.qmat(np.asarray(q, float) / np.linalg.norm(q))
        for b in order:
            pw = world[b['parent']] if b['parent'] >= 0 else np.eye(3)
            tracks[b['tag']][f] = k._mat_to_quat(pw.T @ world[b['i']])
    out = [(0, 1, np.tile([0.0, 0, 0, 1], (F, 1))), (0, 0, np.asarray(root['t'], float)[None, :] + hp)]
    for b in order:
        out.append((b['tag'], 1, k.continuous_quats(tracks[b['tag']])))
    return {'frames': F, 'duration': (F - 1) / fps, 'tracks': out, 'scale': scale, 'source_frames': src}
