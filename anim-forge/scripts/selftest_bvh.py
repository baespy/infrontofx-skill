"""BVH part of the anim-forge self-test (called by selftest.py).

- a synthetic CMU-style BVH (cgspeed T-pose as frame 0) through anim_build source "bvh": gate PASS, and the game
  forearm points where the mocap forearm points (< 1 deg) on every frame;
- the elbow hinge: CMU 18_15 on the freemode skeleton bends the forearm about its local Z within 5 deg (the game's
  own clips do, measured on 27k frames), and the same retarget with the twist correction dropped fails that check;
- that clip through headless Blender + Sollumz (import, export_ycd) and back unchanged (< 1 mm); skipped when Blender
  or the freemode reference XML is absent;
- cam_preview helpers (ground_z, segment_hits, project) on known triangles.
Returns (fails list, blender_ran bool).
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
from paths import SKEL_M  # noqa: E402

FREEMODE = SKEL_M
CMU_18_15 = os.environ.get('CMU_18_15', '')   # path of CMU mocap 18_15.bvh (the chicken dance), see SKILL.md
Z_LOCAL = np.array([0.0, 0.0, 1.0])   # the game forearm hinge axis, kept apart from bvh.HINGE_LOCAL on purpose
HINGE_MAX_DEG = 5.0
C_EXPECT = np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]])   # BVH Y-up -> game Z-up, kept apart from bvh.C on purpose
# A-pose arm (forearm 45 deg down) so the A-pose -> T-pose rest correction matters; bind root turned 180 like freemode
SKEL_A = """<Skeleton><Bones>
<Item><Name>SKEL_ROOT</Name><Tag value="0"/><ParentIndex value="-1"/><Translation x="0" y="0" z="0"/><Rotation x="0" y="0" z="1" w="0"/><Scale x="1" y="1" z="1"/></Item>
<Item><Name>SKEL_Pelvis</Name><Tag value="11816"/><ParentIndex value="0"/><Translation x="0" y="0" z="1"/><Rotation x="0" y="0" z="0" w="1"/><Scale x="1" y="1" z="1"/></Item>
<Item><Name>SKEL_R_UpperArm</Name><Tag value="40269"/><ParentIndex value="1"/><Translation x="-0.2" y="0" z="0.5"/><Rotation x="0" y="0" z="0" w="1"/><Scale x="1" y="1" z="1"/></Item>
<Item><Name>SKEL_R_Forearm</Name><Tag value="28252"/><ParentIndex value="2"/><Translation x="-0.21" y="0" z="-0.21"/><Rotation x="0" y="0" z="0" w="1"/><Scale x="1" y="1" z="1"/></Item>
</Bones></Skeleton>"""
BVH = """HIERARCHY
ROOT Hips
{
 OFFSET 0 0 0
 CHANNELS 6 Xposition Yposition Zposition Zrotation Yrotation Xrotation
 JOINT RightArm
 {
  OFFSET -3 5 0
  CHANNELS 3 Zrotation Yrotation Xrotation
  JOINT RightForeArm
  {
   OFFSET -5 0 0
   CHANNELS 3 Zrotation Yrotation Xrotation
   End Site
   {
    OFFSET -3 0 0
   }
  }
 }
}
MOTION
Frames: 32
Frame Time: 0.0333333
"""


def bvh_text():
    rows = ['0 17 0 0 0 0 0 0 0 0 0 0']                     # cgspeed: frame 0 is the T-pose
    for i in range(1, 32):
        a = 40 * (1 - math.cos(2 * math.pi * (i - 1) / 30))  # back to the start at frame 31: the loop closes
        rows.append('0 17 0 0 0 %.4f %.4f 0 %.4f 0 0 %.4f' % (a * 0.4, -a, a * 0.5, -a * 0.6))   # hips tilt too
    return BVH + '\n'.join(rows) + '\n'


def hinge_deg(bones, tracks, names=('SKEL_L_Forearm', 'SKEL_R_Forearm')):
    """Mean angle (deg) between forearm-local Z and the rotation vector of q_rest^-1 * q_local, over the frames where the
    elbow bends more than 20 deg; one value per forearm. tracks: {(tag, 1): (F, 4)}."""
    by = {b['name']: b for b in bones}
    out = []
    for bn in names:
        b = by[bn]
        rest = np.asarray(b['r'], float) / np.linalg.norm(b['r'])
        a = []
        for q in tracks[(b['tag'], 1)]:
            rv = k._rotvec(k.qmul(k._qconj(rest), np.asarray(q, float) / np.linalg.norm(q)))
            if np.linalg.norm(rv) > math.radians(20):
                a.append(math.degrees(math.acos(min(1.0, abs(rv @ Z_LOCAL) / np.linalg.norm(rv)))))
        out.append(float(np.mean(a)) if a else 90.0)
    return out


def elbow_hinge(work):
    """Build the chicken clip through anim_build, read it back, measure; then the mutant (twist correction dropped).
    Returns (fails, note); skipped without the CMU file or the freemode XML."""
    if not (os.path.exists(CMU_18_15) and os.path.exists(FREEMODE)):
        return [], 'elbow hinge skipped'
    import bvh as B
    out = os.path.join(work, 'chicken').replace(os.sep, '/')
    spec = {'name': 'selftest-hinge', 'dict': 'selftest@hinge', 'out': out, 'fps': 30,
            'source': {'type': 'bvh', 'path': CMU_18_15, 'start_s': 0, 'seconds': 6},
            'skeleton': {'xml': FREEMODE}, 'clips': [{'name': 'hinge', 'anim': 'hinge', 'loop': False, 'ped': True}]}
    sp = os.path.join(work, 'hinge.json')
    json.dump(spec, open(sp, 'w'))
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'anim_build.py'), sp], capture_output=True, text=True, timeout=600)
    if p.returncode != 0 or 'GATE PASS' not in p.stdout:
        return ['hinge build: ' + (p.stdout + p.stderr)[-400:]], ''
    bones = k.read_skeleton_xml(FREEMODE)
    y = k.read_ycd_xml(os.path.join(out, 'readback', 'selftest@hinge.ycd.xml'))
    v = k.clip_view(y, y['clips'][0], {b['tag'] for b in bones})
    good = hinge_deg(bones, v['tracks'])
    fails = []
    if max(good) > HINGE_MAX_DEG:
        fails.append('elbow hinge %.1f / %.1f deg off forearm-local Z (limit %.0f)' % (good[0], good[1], HINGE_MAX_DEG))
    # mutant: the same retarget with the twist correction switched off must fail the same check
    data = B.read_bvh(CMU_18_15)
    keep = B.ELBOWS
    B.ELBOWS = ()
    try:
        r = B.retarget(bones, data, fps=30, start_s=0, seconds=6)
    finally:
        B.ELBOWS = keep
    bad = hinge_deg(bones, {(t, tr): q for t, tr, q in r['tracks']})
    if max(bad) <= HINGE_MAX_DEG:
        fails.append('mutant (no elbow twist correction) not caught by the hinge check: %.1f / %.1f deg' % tuple(bad))
    return fails, 'elbow hinge %.2f/%.2f deg (mutant %.1f/%.1f)' % (good[0], good[1], bad[0], bad[1])


def run(work):
    import bvh as B
    fails, blender_ran = [], False
    skel = os.path.join(work, 'skel_a.xml')
    open(skel, 'w').write(SKEL_A)
    bvh_path = os.path.join(work, 'mini.bvh')
    open(bvh_path, 'w').write(bvh_text())
    out = os.path.join(work, 'bvhbuild').replace(os.sep, '/')
    spec = {'name': 'selftest-bvh', 'dict': 'selftest@bvh', 'out': out, 'fps': 30,
            'source': {'type': 'bvh', 'path': bvh_path, 'scale': 0.06,
                       'map': {'SKEL_Pelvis': ['Hips', None], 'SKEL_R_UpperArm': ['RightArm', 'aim:SKEL_R_Forearm:RightForeArm'],
                               'SKEL_R_Forearm': ['RightForeArm', None]}},
            'skeleton': {'xml': skel},
            'clips': [{'name': 'arm', 'anim': 'arm', 'frames': 31, 'loop': True, 'ped': True}],
            'preview': {'views': 'side', 'frames': 2, 'size': 100, 'sticks': True}}
    sp = os.path.join(work, 'bvh.json')
    json.dump(spec, open(sp, 'w'))
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'anim_build.py'), sp], capture_output=True, text=True, timeout=600)
    if p.returncode != 0 or 'GATE PASS' not in p.stdout:
        return ['bvh build: ' + (p.stdout + p.stderr)[-500:]], False
    rb = os.path.join(out, 'readback', 'selftest@bvh.ycd.xml')
    bones = k.read_skeleton_xml(skel)
    tags = {b['tag'] for b in bones}

    def joints(path):
        y = k.read_ycd_xml(path)
        v = k.clip_view(y, k.find_clip(y, 'arm'), tags)
        return k.fk(bones, {'frames': v['frames'], 'tracks': v['tracks']})
    P = joints(rb)
    data = B.read_bvh(bvh_path)
    _, Pb = B.bvh_world(data, list(range(1, 32)))
    worst = 0.0
    for f in range(31):
        dg = P[f, 3] - P[f, 2]
        db = C_EXPECT @ (Pb[f, 2] - Pb[f, 1])
        c = dg @ db / np.linalg.norm(dg) / np.linalg.norm(db)
        worst = max(worst, float(np.degrees(np.arccos(min(1.0, c)))))
    if worst > 1.0:
        fails.append('bvh retarget: game forearm off the mocap direction by %.2f deg' % worst)

    f_el, n_el = elbow_hinge(work)
    fails += f_el
    print('selftest_bvh:', n_el)

    import blender_ycd
    import shutil
    if shutil.which(blender_ycd.BLENDER) and os.path.exists(FREEMODE):
        rt = os.path.join(work, 'rt', 'selftest@bvh.ycd.xml')
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'blender_ycd.py'), '--skel', FREEMODE, '--ycd', rb, '--out', rt],
                           capture_output=True, text=True, timeout=600)
        if p.returncode != 0:
            fails.append('blender_ycd: ' + (p.stdout + p.stderr)[-400:])
        else:
            P2 = joints(rt)
            d = float(np.abs(P2 - P).max()) if P2.shape == P.shape else 9.9
            if d > 0.001:
                fails.append('blender round trip moved joints by %.4f m' % d)
            blender_ran = True

    import cam_preview as cp
    floor = np.array([[[0, 0, 5], [10, 0, 5], [0, 10, 5]], [[10, 0, 5], [10, 10, 5], [0, 10, 5]]], float)
    wall = np.array([[[5, -5, 0], [5, 15, 0], [5, -5, 20]], [[5, 15, 0], [5, 15, 20], [5, -5, 20]]], float)
    if abs(cp.ground_z(floor, 3, 3, 100, None) - 5) > 1e-6 or cp.ground_z(floor, 3, 3, 4, -1) != -1:
        fails.append('cam_preview ground_z')
    hit = cp.segment_hits(wall, (1, 5, 7), (9, 5, 7))
    if hit is None or abs(hit - 4) > 1e-6 or cp.segment_hits(wall, (1, 5, 7), (4, 5, 7)) is not None:
        fails.append('cam_preview segment_hits %s' % hit)
    px = cp.project((0, 10, 0), {'pos': [0, 0, 0], 'look': [0, 10, 0], 'fov_v': 42}, (1280, 720))
    if px is None or abs(px[0] - 640) > 1e-6 or abs(px[1] - 360) > 1e-6:
        fails.append('cam_preview project %s' % (px,))
    return fails, blender_ran


if __name__ == '__main__':
    import tempfile
    d = tempfile.mkdtemp(prefix='bvhtest_')
    f, _ = run(d)
    print('selftest_bvh %s' % ('FAIL: ' + ' | '.join(f) if f else 'ok'))
    sys.exit(1 if f else 0)
