"""Blender route for clips: Sollumz export_ycd in a windowless Blender, then anim_build source "xml".

    python -I blender_ycd.py --skel <x.yft.xml> --out <dict>.ycd.xml [--ycd <in.ycd.xml>] [--author keys_blender.py]
                             [--fps 30] [--blend save.blend]

What it does inside `blender -b --factory-startup` (no window, no focus taken):
  1. enables Sollumz, imports the skeleton (.yft/.ydd/.ydr CodeWalker XML) as an armature;
  2. --ycd: imports a clip dictionary (Sollumz import_ycd) and points every animation at the armature;
  3. --author: runs author(ctx) from that file, which may edit the imported actions or make new clips:
       ctx.bpy, ctx.arm (armature object), ctx.fps, ctx.dict_obj (created on demand),
       ctx.new_action(name) -> bpy Action assigned to the armature (key pose bones in Blender's pose space),
       ctx.add_clip(name, action, frames) -> registers animation + clip objects the way Sollumz import makes them,
       ctx.animations -> {hash: animation object} of what --ycd imported;
  4. Sollumz ycdexport.export_ycd(dict_obj, out) writes CodeWalker ClipDictionary XML.
Then: anim_build.py with {"source": {"type": "xml", "path": out}} does binary, read-back, gate and sheet.
The scene fps decides clip seconds in Sollumz (frames / fps): keep it equal to the spec fps.
Nothing here installs anything on a server.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from paths import BLENDER  # noqa: E402


def outer():
    ap = argparse.ArgumentParser()
    ap.add_argument('--skel', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--ycd')
    ap.add_argument('--author')
    ap.add_argument('--fps', type=float, default=30)
    ap.add_argument('--blend')
    a = ap.parse_args()
    args = ['--skel', a.skel, '--out', a.out, '--fps', str(a.fps)]
    for kk in ('ycd', 'author', 'blend'):
        if getattr(a, kk):
            args += ['--' + kk, getattr(a, kk)]
    p = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--'] + args,
                       capture_output=True, text=True, timeout=900)
    lines = [ln for ln in (p.stdout + p.stderr).splitlines() if ln.startswith(('BYCD', 'Traceback', 'Error', '  File', '    '))
             or 'Error' in ln]
    print('\n'.join(lines[-40:]))
    ok = p.returncode == 0 and os.path.exists(a.out) and any(ln.startswith('BYCD OK') for ln in lines)
    raise SystemExit(0 if ok else 1)


def inner(argv):
    import importlib.util
    import types

    from sollumz_bridge import SollumzBridge
    import bpy

    ap = argparse.ArgumentParser()
    ap.add_argument('--skel', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--ycd')
    ap.add_argument('--author')
    ap.add_argument('--fps', type=float, default=30)
    ap.add_argument('--blend')
    a = ap.parse_args(argv)

    SollumzBridge.enable()
    from Sollumz.sollumz_properties import SollumType  # noqa: E402
    from Sollumz.ycd import ycdexport, ycdimport  # noqa: E402

    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    scene = bpy.context.scene
    scene.render.fps = int(round(a.fps))
    scene.render.fps_base = 1.0

    d, f = os.path.split(os.path.abspath(a.skel))
    r = bpy.ops.sollumz.import_assets(directory=d + os.sep, files=[{'name': f}])
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if not arms:
        raise SystemExit('BYCD FAIL no armature after importing %s (%s)' % (a.skel, r))
    arm = arms[0]
    print('BYCD skeleton %s -> armature %s, %d bones' % (f, arm.name, len(arm.data.bones)))

    state = {'dict': None, 'clips': None, 'anims': None}
    animations = {}

    def ensure_dict(name='clip_dictionary'):
        if state['dict'] is None:
            state['dict'], state['clips'], state['anims'] = ycdimport.create_clip_dictionary_template(name)
        return state['dict']

    if a.ycd:
        dobj = ycdimport.import_ycd(os.path.abspath(a.ycd))
        state['dict'] = dobj
        for ch in dobj.children:
            if ch.sollum_type == SollumType.CLIPS:
                state['clips'] = ch
            elif ch.sollum_type == SollumType.ANIMATIONS:
                state['anims'] = ch
        for an in state['anims'].children:
            an.animation_properties.target_id_type = 'ARMATURE'
            an.animation_properties.target_id = arm.data
            animations[an.animation_properties.hash] = an
        print('BYCD imported %s: %d animations, %d clips' % (os.path.basename(a.ycd), len(state['anims'].children),
                                                             len(state['clips'].children)))

    def new_action(name):
        act = bpy.data.actions.new(name)
        arm.animation_data_create()
        arm.animation_data.action = act
        for pb in arm.pose.bones:
            pb.rotation_mode = 'QUATERNION'
        return act

    def add_clip(name, action, frames):
        ensure_dict()
        an = ycdimport.create_anim_obj(SollumType.ANIMATION)
        an.name = name
        an.animation_properties.hash = name
        an.animation_properties.target_id_type = 'ARMATURE'
        an.animation_properties.target_id = arm.data   # target before action: setting it later makes Sollumz
        an.animation_properties.action = action        # "retarget" pose-bone paths and assert
        an.parent = state['anims']
        c = ycdimport.create_anim_obj(SollumType.CLIP)
        c.name = name
        c.clip_properties.hash = name
        c.clip_properties.name = name
        c.clip_properties.duration = (frames - 1) / a.fps
        ca = c.clip_properties.animations.add()
        ca.animation = an
        ca.start_frame = 0
        ca.end_frame = frames - 1
        c.parent = state['clips']
        animations[name] = an
        return c

    if a.author:
        sp = importlib.util.spec_from_file_location('bycd_author', a.author)
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        ctx = types.SimpleNamespace(bpy=bpy, arm=arm, fps=a.fps, new_action=new_action, add_clip=add_clip,
                                    animations=animations, ensure_dict=ensure_dict)
        mod.author(ctx)
        print('BYCD author %s ran' % os.path.basename(a.author))

    if state['dict'] is None:
        raise SystemExit('BYCD FAIL nothing to export: give --ycd or make clips in --author')
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or '.', exist_ok=True)
    ok = ycdexport.export_ycd(state['dict'], os.path.abspath(a.out))
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    if not ok:
        raise SystemExit('BYCD FAIL export_ycd returned False (an action without keyframes?)')
    print('BYCD OK export_ycd -> %s (%d bytes)' % (a.out, os.path.getsize(a.out)))


if __name__ == '__main__':
    try:
        import bpy  # noqa: F401  (only inside Blender)
    except ImportError:
        outer()
    else:
        inner(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
