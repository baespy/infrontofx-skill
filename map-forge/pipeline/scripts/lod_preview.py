"""Renders of a LOD chain from the written binaries, with the model the game would draw at each distance (ref). Blender, no window:

    blender -b --factory-startup -P lod_preview.py -- <cfg.json>

cfg.json (written by map_lod.py): stream (folder of the final .ydr/.ytyp), levels {archetype: {"dist": [High, Med, Low, VLow], "has": [bool x4]}},
hd [{id, archetype, pos, q (x, y, z, w), level HD|ORPHANHD, parent (index into lod), lod (lodDist)}],
lod [{archetype, pos, level LOD|SLOD1, parent (index into lod), lod, child_lod}], ground (npy of triangles), shots [{name, mode, cam, target, fov, size}]
Every ydr is read back through the Sollumz importer (the exported binary, textures embedded), so the swap shown is the one in the files.
Modes: game (the rule the game uses), hd (every HD entity at the drawable level its distance asks, no LOD swap), lod (LOD models only).
The game's rule: a parent is drawn when the camera is at or beyond its childLodDist and inside its lodDist, otherwise its children are drawn;
an HD child is drawn inside its own lodDist at the drawable level (High, Med, Low) its distance asks for; an orphan inside its lodDist.
"""
import json
import math
import os
import sys

import bpy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
from sollumz_bridge import SollumzBridge  # noqa: E402
import numpy as np
from mathutils import Quaternion, Vector


def eevee(sc):
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            return
        except TypeError:
            pass


def level_for(lv, d):
    """drawable level (0 High, 1 Med, 2 Low, 3 VLow) the game draws at distance d"""
    dist, has = lv['dist'], lv['has']
    k = 0
    while k < 3 and d >= dist[k] and has[k + 1]:
        k += 1
    return k


def main():
    cfg = json.load(open(sys.argv[sys.argv.index('--') + 1], encoding='utf-8'))
    out = cfg['out']
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SollumzBridge.enable()
    from Sollumz.sollumz_properties import LODLevel
    stream = cfg['stream'].rstrip('/') + '/'
    LV = [LODLevel.HIGH, LODLevel.MEDIUM, LODLevel.LOW, LODLevel.VERYLOW]
    meshes = {}
    names = sorted({e['archetype'] for e in cfg['hd']} | {e['archetype'] for e in cfg['lod']})
    for n in names:
        before = set(bpy.data.objects)
        SollumzBridge.load(stream, n + '.ydr')
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            o.hide_render = True
            o.hide_viewport = True
            if o.type == 'MESH' and o.sollum_type == 'sollumz_drawable_model':
                meshes[n] = [o.sz_lods.get_lod(l).mesh for l in LV]
        assert n in meshes, 'no model imported for ' + n
    sc = bpy.context.scene
    eevee(sc)
    try:
        sc.view_settings.view_transform = 'Standard'
    except TypeError:
        pass
    try:
        sc.eevee.taa_render_samples = 24
    except Exception:
        pass
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.55, 0.70, 0.92, 1)
    bg.inputs['Strength'].default_value = 0.9
    sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 2.6
    sun.rotation_euler = (math.radians(52), math.radians(8), math.radians(-38))
    sc.collection.objects.link(sun)
    # ground: the real collision triangles of the site + a large plane under them
    g = np.load(cfg['ground']).reshape(-1, 3, 3)
    me = bpy.data.meshes.new('ground')
    verts = g.reshape(-1, 3)
    me.from_pydata([tuple(v) for v in verts], [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(g))])
    gm = bpy.data.materials.new('sand')
    gm.use_nodes = True
    next(n for n in gm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.32, 0.27, 0.18, 1)
    me.materials.append(gm)
    go = bpy.data.objects.new('ground', me)
    sc.collection.objects.link(go)
    zmin = float(verts[:, 2].min())
    pm = bpy.data.meshes.new('plane')
    S = 6000
    zc = float(np.median(verts[:, 2]))
    cx, cy = float(verts[:, 0].mean()), float(verts[:, 1].mean())
    pm.from_pydata([(cx - S, cy - S, zc - 0.3), (cx + S, cy - S, zc - 0.3), (cx + S, cy + S, zc - 0.3), (cx - S, cy + S, zc - 0.3)], [], [(0, 1, 2, 3)])
    pm.materials.append(gm)
    po = bpy.data.objects.new('plane', pm)
    sc.collection.objects.link(po)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.clip_end = 5000
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.image_settings.file_format = 'PNG'

    HD, LOD = cfg['hd'], cfg['lod']
    placed = []

    def put(arch, pos, q, level):
        o = bpy.data.objects.new(arch, meshes[arch][level] or meshes[arch][0])
        o.location = Vector(pos)
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = Quaternion((q[3], q[0], q[1], q[2]))
        sc.collection.objects.link(o)
        placed.append(o)

    report = []
    for shot in cfg['shots']:
        for o in placed:
            bpy.data.objects.remove(o, do_unlink=True)
        placed.clear()
        c = Vector(shot['cam'])
        dist = lambda p: (c - Vector(p)).length
        mode = shot['mode']
        drawn = []
        slod = [i for i, e in enumerate(LOD) if e['level'] == 'SLOD1']
        lods = [i for i, e in enumerate(LOD) if e['level'] == 'LOD']

        def show_children(li):
            for h in HD:
                if h['level'] == 'HD' and h['parent'] == li:
                    d = dist(h['pos'])
                    if mode == 'hd' or d < h['lod']:
                        k = level_for(cfg['levels'][h['archetype']], d)
                        put(h['archetype'], h['pos'], h['q'], k)
                        drawn.append('%s:%s' % (h['archetype'], ('High', 'Med', 'Low', 'VLow')[k]))
        for h in HD:
            if h['level'] == 'ORPHANHD' and (mode != 'lod') and dist(h['pos']) < h['lod']:
                k = level_for(cfg['levels'][h['archetype']], dist(h['pos']))
                put(h['archetype'], h['pos'], h['q'], k)
                drawn.append('%s:orphan' % h['archetype'])
        if mode == 'hd':
            for li in lods:
                show_children(li)
        elif mode == 'lod':
            for li in lods:
                put(LOD[li]['archetype'], LOD[li]['pos'], (0, 0, 0, 1), 0)
                drawn.append(LOD[li]['archetype'])
        else:
            for si in slod:
                s = LOD[si]
                d = dist(s['pos'])
                if s['child_lod'] <= d < s['lod']:
                    put(s['archetype'], s['pos'], (0, 0, 0, 1), 0)
                    drawn.append(s['archetype'])
                    continue
                if d >= s['lod']:
                    continue
                for li in lods:
                    if LOD[li]['parent'] == si:
                        e = LOD[li]
                        d2 = dist(e['pos'])
                        if e['child_lod'] <= d2 < e['lod']:
                            put(e['archetype'], e['pos'], (0, 0, 0, 1), 0)
                            drawn.append(e['archetype'])
                        elif d2 < e['child_lod']:
                            show_children(li)
            for li in lods:
                if LOD[li]['parent'] < 0:
                    e = LOD[li]
                    d2 = dist(e['pos'])
                    if e['child_lod'] <= d2 < e['lod']:
                        put(e['archetype'], e['pos'], (0, 0, 0, 1), 0)
                        drawn.append(e['archetype'])
                    elif d2 < e['child_lod']:
                        show_children(li)
        cam.location = c
        cam.rotation_euler = (Vector(shot['target']) - c).to_track_quat('-Z', 'Y').to_euler()
        cam.data.sensor_width = 36
        cam.data.lens = 18.0 / math.tan(math.radians(shot['fov']) / 2)
        sc.render.resolution_x, sc.render.resolution_y = shot['size']
        sc.render.filepath = os.path.join(out, shot['name'] + '.png').replace(chr(92), '/')
        bpy.ops.render.render(write_still=True)
        tris = sum(len(o.data.polygons) for o in placed)
        report.append({'name': shot['name'], 'mode': mode, 'cam': shot['cam'], 'drawn': drawn, 'tris_drawn': tris})
        print('SHOT', json.dumps(report[-1]))
    json.dump(report, open(os.path.join(out, 'preview.json'), 'w'), indent=1)


main()
