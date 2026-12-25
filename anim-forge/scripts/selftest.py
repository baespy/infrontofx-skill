"""anim-forge self-test.

    python -I selftest.py [work dir]

Builds a small looping ped-style clip from keys.py through anim_build (source -> cw.ps1 frombin -> toxml -> gate ->
stick preview) on a 4-bone skeleton, then feeds the gate five broken copies of the read-back clip and expects each
one to fail on its own check: a one-frame pop, a bone the skeleton lacks, an open loop, a ped facing backwards, a
wrong frame count. Then the BVH, video and hand parts. Exit 0 and one "ok" line when everything passed.
Needs INF_CW_DIR and the prop pipeline's cw.ps1. PED_REF_M, CMU_18_15, INF_ANIM_DICTS, BLENDER and
finger_prior.json unlock more checks; what was skipped is named in the last line.
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time



HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
from paths import SKEL_M  # noqa: E402

SKEL = """<Skeleton><Bones>
<Item><Name>SKEL_ROOT</Name><Tag value="0"/><ParentIndex value="-1"/><Translation x="0" y="0" z="0"/><Rotation x="0" y="0" z="1" w="0"/><Scale x="1" y="1" z="1"/></Item>
<Item><Name>SKEL_Pelvis</Name><Tag value="11816"/><ParentIndex value="0"/><Translation x="0" y="0" z="1"/><Rotation x="0" y="0" z="0" w="1"/><Scale x="1" y="1" z="1"/></Item>
<Item><Name>SKEL_R_UpperArm</Name><Tag value="40269"/><ParentIndex value="1"/><Translation x="0.2" y="0" z="0.5"/><Rotation x="0" y="0" z="0" w="1"/><Scale x="1" y="1" z="1"/></Item>
<Item><Name>SKEL_R_Forearm</Name><Tag value="28252"/><ParentIndex value="2"/><Translation x="0.3" y="0" z="0"/><Rotation x="0" y="0" z="0" w="1"/><Scale x="1" y="1" z="1"/></Item>
</Bones></Skeleton>"""

KEYS = """import numpy as np
def build(ctx):
    k, fps, b = ctx.k, ctx.fps, ctx.bones
    F = 31
    up = k.pose_from_aims(list(b.values()), [('aim', 'SKEL_R_UpperArm', 'SKEL_R_Forearm', (0.3, 0.1, 1.0))])
    arm = b['SKEL_R_UpperArm']
    q = k.keyed_quats(arm['r'], [(0.0, arm['r']), (0.5, up[arm['tag']])], F, fps, loop=True)
    root = np.tile([0, 0, 0, 1.0], (F, 1))
    return {'anims': [{'name': 'wave', 'frames': F, 'duration': (F - 1) / fps,
                       'tracks': [(0, 1, root), (0, 0, np.tile(b['SKEL_ROOT']['t'], (F, 1))), (arm['tag'], 1, q)]}],
            'clips': [{'name': 'wave', 'anim': 'wave'}]}
"""


def main():
    if set(sys.argv[1:]) & {'-h', '--help'}:
        print(__doc__)
        return
    t0 = time.time()
    work = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='anim-selftest-')
    os.makedirs(work, exist_ok=True)
    fails = []
    blender_ran = False
    try:
        open(os.path.join(work, 'skel.xml'), 'w').write(SKEL)
        open(os.path.join(work, 'keys.py'), 'w').write(KEYS)
        spec = {'name': 'selftest', 'dict': 'selftest@wave', 'out': os.path.join(work, 'build').replace('\\', '/'), 'fps': 30,
                'source': {'type': 'py', 'path': os.path.join(work, 'keys.py')}, 'skeleton': {'xml': os.path.join(work, 'skel.xml')},
                'clips': [{'name': 'wave', 'anim': 'wave', 'frames': 31, 'loop': True, 'ped': True}],
                'preview': {'views': 'side', 'frames': 3, 'size': 120, 'sticks': True}}
        sp = os.path.join(work, 'spec.json')
        json.dump(spec, open(sp, 'w'))
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'anim_build.py'), sp], capture_output=True, text=True, timeout=600)
        last = (p.stdout.strip().splitlines() or [''])[-1]
        if p.returncode != 0 or 'BUILD PASS' not in last:
            fails.append('build: ' + (p.stdout + p.stderr)[-600:])
        else:
            rb = os.path.join(spec['out'], 'readback', 'selftest@wave.ycd.xml')
            if not os.path.exists(os.path.join(spec['out'], 'sheet.jpg')):
                fails.append('no sheet.jpg')
            good = k.read_ycd_xml(rb)
            tags = {0, 11816, 40269, 28252}
            gspec = {'fps': 30, 'clips': spec['clips']}

            def failed_checks(y):
                return [lab for ok, lab in k.gate_clip(y, gspec, tags) if not ok]
            if failed_checks(good):
                fails.append('good clip fails: %s' % failed_checks(good))
            anim = next(iter(good['anims'].values()))

            def mutant(fn):
                y = copy.deepcopy(good)
                fn(next(iter(y['anims'].values()))['tracks'])
                return failed_checks(y)

            def pop(t):
                q = t[(40269, 1)]
                q[10] = k.qmul(q[10], k.qaxis((0, 0, 1), 60))
            def wrong_bone(t):
                t[(99999, 1)] = t.pop((40269, 1))
            def open_loop(t):
                q = t[(40269, 1)]
                q[-1] = k.qmul(q[-1], k.qaxis((1, 0, 0), 5))
                q[-2] = k.qmul(q[-2], k.qaxis((1, 0, 0), 2.5))
            def backwards(t):
                t[(0, 1)][:] = [0, 0, 1, 0]
            for name, fn, expect in [('pop', pop, 'no bone jumps'), ('wrong bone', wrong_bone, 'every animated bone'),
                                     ('open loop', open_loop, 'loop closes'), ('ped backwards', backwards, 'ped faces forward')]:
                bad = mutant(fn)
                if not any(lab.startswith(expect) for lab in bad):
                    fails.append('mutant %s not caught (failed: %s)' % (name, bad))
            short = copy.deepcopy(good)
            a = next(iter(short['anims'].values()))
            a['frames'] = 25
            a['tracks'] = {kk: v[:25] for kk, v in a['tracks'].items()}
            if not any('frames' in lab for lab in failed_checks(short)):
                fails.append('mutant frame count not caught')
            del anim
        lint_ran = bool(os.environ.get('INF_ANIM_DICTS'))
        if lint_ran:
            lua = os.path.join(work, 'x.lua')
            open(lua, 'w').write("TaskPlayAnim(ped, 'mini@cpr@char_a@cpr_str', 'cpr_pumpchest', 8.0, -8.0, -1, 49, 0.0, false, false, false)\n"
                                 "TaskPlayAnim(ped, 'mini@cpr@char_a@cpr_str', 'no_such_clip', 8.0, -8.0, -1, 1, 0.0, false, false, false)\n")
            p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'anim_lint.py'), lua], capture_output=True, text=True, timeout=120)
            if p.returncode != 1 or 'LINT 2 references, 1 unknown' not in p.stdout or 'upper body' not in p.stdout:
                fails.append('anim_lint: ' + p.stdout[-400:] + p.stderr[-300:])
        import selftest_bvh   # BVH retarget, Blender round trip, camera helpers
        f_bvh, blender_ran = selftest_bvh.run(work)
        fails += f_bvh
        import selftest_video   # video route: synthetic keypoints -> fit, mutants; 60 fps jitter + dance gate
        f_vid, note = selftest_video.run(work)
        fails += f_vid
        import selftest_hands   # fingers, arm choice in a crowd, loop making, helper bones
        for fn in (selftest_hands.fingers, selftest_hands.arms, selftest_hands.loops, selftest_hands.helpers):
            f_h, n_h = fn()
            fails += f_h
            note += ', ' + n_h
        import video_fingers
        if os.path.isfile(video_fingers.PRIOR) and os.path.isfile(SKEL_M):
            import hand_keys   # hand poses held over a range: ease and the fist
            try:
                hand_keys._selftest()
                note += ', hand_keys ok'
            except AssertionError as e:
                fails.append('hand_keys: %s' % e)
        else:
            note += ', hand_keys skipped (no finger_prior.json)'
    finally:
        if len(sys.argv) < 2 and not fails:
            shutil.rmtree(work, ignore_errors=True)
    if fails:
        print('anim-forge selftest FAIL (%s): %s' % (work, ' | '.join(fails)))
        sys.exit(1)
    print('anim-forge selftest ok: build+readback+gate, 5 mutants caught, lint %s, bvh retarget, blender round trip %s, '
          'camera helpers, %s (%.1fs)' % ('ok' if lint_ran else 'skipped', 'ok' if blender_ran else 'skipped', note, time.time() - t0))


if __name__ == '__main__':
    main()
