"""Read an exported prop back in a fresh Blender (Sollumz) and render the grade views from what is in the files (ref).

    blender -b --factory-startup -P prop_verify.py -- <spec.json>

Writes <out>/verify/readback.json (archetype fields, models, shaders, embedded textures, bounds) and renders from the
read-back, not from the source scene:
  ortho_front.png / ortho_right.png / ortho_back.png  orthographic, transparent background, flat white light
      (colours close to the texture), framed like a concept turnaround: front seen from +Y, right from +X, back from -Y
  day.png, night.png, scale.png                       3/4 views: daylight, night (glow), next to a 1.78 m figure
A Sollumz read of a Sollumz write proves the files are complete and consistent; prop_gate.py adds CodeWalker's read.
"""
import json
import math
import os
import struct
import sys

import bmesh
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
from sollumz_bridge import SollumzBridge  # noqa: E402


def enable():
    SollumzBridge.enable()


def engine(sc):
    if os.environ.get('INFRONTOFX_CPU'):
        sc.render.engine = 'CYCLES'
        sc.cycles.samples = 12
        sc.cycles.use_denoising = True
        return
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            return
        except TypeError:
            pass


def world(sc, color, strength):
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (*color, 1)
    bg.inputs['Strength'].default_value = strength
    sc.world = w


def camera(sc, loc, target, ortho=None, lens=50):
    cam = sc.camera
    if cam is None:
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam.data.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.lens = lens
    cam.data.clip_end = 200
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()


def render(sc, path):
    sc.render.filepath = path
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    bpy.ops.render.render(write_still=True)


def add_obj(name, me, color, emit=0.0):
    o = bpy.data.objects.new(name, me)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = 0.9
    if emit:
        b.inputs['Emission Color'].default_value = (*color, 1)
        b.inputs['Emission Strength'].default_value = emit
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(o)
    return o


def human(x, y):
    me = bpy.data.meshes.new('human')
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.17, radius2=0.2, depth=1.5)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.75))
    head = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.13)
    bmesh.ops.translate(bm, verts=head['verts'], vec=(0, 0, 1.65))
    bm.to_mesh(me)
    bm.free()
    o = add_obj('human', me, (0.35, 0.36, 0.38))
    o.location = (x, y, 0)
    return o


def ground(size, color):
    me = bpy.data.meshes.new('ground')
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size)
    bm.to_mesh(me)
    bm.free()
    return add_obj('ground', me, color)


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    spec = json.load(open(a[0], encoding='utf-8'))
    name, out = spec['name'], spec['out']
    stream, vdir = os.path.join(out, 'stream'), os.path.join(out, 'verify')
    os.makedirs(vdir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    enable()
    facts = {'headers': {}, 'archetypes': [], 'models': [], 'bounds': [], 'textures': []}
    for f in (name + '.ydr', name + '.ytyp'):
        magic, ver, vf, pf = struct.unpack('<4sIII', open(os.path.join(stream, f), 'rb').read(16))
        facts['headers'][f] = {'magic': magic.decode('ascii', 'replace'), 'version': ver, 'bytes': os.path.getsize(os.path.join(stream, f))}
    # ytyp first: with the drawable already in the scene, Sollumz links it and fills physicsDictionary in what it shows
    SollumzBridge.load(stream, name + '.ytyp')
    sc = bpy.context.scene
    for yt in sc.ytyps:
        for ar in yt.archetypes:
            facts['archetypes'].append({'name': ar.name, 'flags': int(ar.flags.total), 'lodDist': round(ar.lod_dist, 2),
                                        'hdTextureDist': round(ar.hd_texture_dist, 2), 'txd': ar.texture_dictionary,
                                        'phys': ar.physics_dictionary, 'bbMin': [round(v, 3) for v in ar.bb_min],
                                        'bbMax': [round(v, 3) for v in ar.bb_max], 'bsRadius': round(ar.bs_radius, 3)})
    SollumzBridge.load(stream, name + '.ydr')
    bpy.context.view_layer.update()
    model_objs = []
    for o in sc.objects:
        st = o.sollum_type
        if o.type == 'MESH' and st == 'sollumz_drawable_model':
            me = o.data
            mats = []
            for mat in me.materials:
                sp = mat.shader_properties
                tex = mat.node_tree.nodes.get('DiffuseSampler')
                img = tex.image if tex else None
                em = mat.node_tree.nodes.get('emissiveMultiplier')
                bump, specs = mat.node_tree.nodes.get('BumpSampler'), mat.node_tree.nodes.get('SpecSampler')
                bp = mat.node_tree.nodes.get('bumpiness')
                mats.append({'name': mat.name, 'shader': sp.filename, 'texture': img.name if img else None,
                             'size': list(img.size[:]) if img else None,
                             'embedded': bool(tex.texture_properties.embedded) if tex else None,
                             'emissive': round(em.get(0), 2) if em else None,
                             'normal': bump.image.name if bump and bump.image else None,
                             'spec': specs.image.name if specs and specs.image else None,
                             'bumpiness': round(bp.get(0), 2) if bp else None})
            lods = {}
            for lvl in ('very_high', 'high', 'medium', 'low', 'very_low'):   # Sollumz keeps each LOD's mesh on the model
                lm = getattr(o.sz_lods, lvl).mesh if hasattr(o, 'sz_lods') else None
                if lm is not None:
                    lods[lvl] = sum(len(p.vertices) - 2 for p in lm.polygons)
            facts['models'].append({'name': o.name, 'tris': sum(len(p.vertices) - 2 for p in me.polygons), 'verts': len(me.vertices),
                                    'uv': [u.name for u in me.uv_layers], 'colors': [c.name for c in me.color_attributes], 'materials': mats,
                                    'lods': lods})
            model_objs.append(o)
        elif st and st.startswith('sollumz_bound') and st != 'sollumz_bound_composite' and o.type == 'MESH':
            mw = o.matrix_world
            pts = [mw @ v.co for v in o.data.vertices]
            facts['bounds'].append({'name': o.name, 'type': st, 'min': [round(min(p[i] for p in pts), 3) for i in range(3)],
                                    'max': [round(max(p[i] for p in pts), 3) for i in range(3)],
                                    'material': [m.name for m in o.data.materials]})
    for img in bpy.data.images:
        p = bpy.path.abspath(img.filepath) if img.filepath else ''
        data = img.packed_file.data if img.packed_file else (open(p, 'rb').read(128) if p and os.path.exists(p) else None)
        if data and data[:4] == b'DDS ':
            facts['textures'].append({'name': img.name, 'size': list(img.size[:]), 'fourcc': data[84:88].decode('ascii', 'replace'),
                                      'mips': struct.unpack('<I', data[28:32])[0]})
    json.dump(facts, open(os.path.join(vdir, 'readback.json'), 'w'), indent=1)
    print('READBACK', json.dumps(facts))

    for o in sc.objects:
        if o.sollum_type and o.sollum_type.startswith('sollumz_bound'):
            o.hide_render = True
    assert model_objs, 'no drawable model read back'
    pts = [o.matrix_world @ Vector(c) for o in model_objs for c in o.bound_box]
    lo = Vector((min(p[i] for p in pts) for i in range(3)))
    hi = Vector((max(p[i] for p in pts) for i in range(3)))
    size = hi - lo
    mid = (lo + hi) / 2
    engine(sc)
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'Standard'
    res = int(spec.get('ortho_px', 900))
    # orthographic grade views: uniform white light so colours stay close to the texture
    world(sc, (1, 1, 1), 1.0)
    for view, d in (('front', (0, 1, 0)), ('right', (1, 0, 0)), ('back', (0, -1, 0))):
        across = size.x if view != 'right' else size.y
        sc.render.resolution_x = int(res * min(1.0, across / size.z)) + 8
        sc.render.resolution_y = res
        span = max(size.z, across) * 1.04
        camera(sc, mid + Vector(d) * 20, mid, ortho=span)
        render(sc, os.path.join(vdir, 'ortho_%s.png' % view))
    # lit 3/4 views
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
    rs = float(spec.get('render_scale', 1.0))   # ref round 3: 2.0 for hero props, the grade looks at these pixels
    sc.render.resolution_x, sc.render.resolution_y = int(720 * rs), int(900 * rs)
    try:
        sc.eevee.taa_render_samples = max(sc.eevee.taa_render_samples, 64)
    except AttributeError:
        pass
    gz = float(spec.get('ground_z', 0.0))   # skate: origin at the deck's centre, the floor is under the wheels
    g = ground(14, (0.05, 0.05, 0.055))
    g.location.z = gz
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    dist = max(size.z, size.x, size.y) * 1.75
    d34 = Vector((0.75, 1.0, 0.32)).normalized()
    world(sc, (0.55, 0.65, 0.8), 0.8)
    sun.data.energy = 3.5
    camera(sc, mid + d34 * dist, mid, lens=50)
    render(sc, os.path.join(vdir, 'day.png'))
    world(sc, (0.02, 0.03, 0.06), 0.6)
    sun.data.energy = 0.08
    sc.view_settings.exposure = 1.0
    render(sc, os.path.join(vdir, 'night.png'))
    sc.view_settings.exposure = 0.0
    world(sc, (0.55, 0.65, 0.8), 0.8)
    sun.data.energy = 3.5
    # detail: raking side view of the upper body, so raised and recessed parts (relief layers) read as depth
    top = mid + Vector((0, 0, size.z * 0.18))
    camera(sc, top + Vector((0.95, 0.6, 0.12)).normalized() * dist * 0.62, top, lens=50)
    render(sc, os.path.join(vdir, 'detail.png'))
    # closeup: what a player standing 1.2 m in front sees (texel sharpness at use distance, ref round 3)
    if spec.get('closeup', rs > 1.0):
        eye = mid + Vector((0.25, 1.0, 0.0)).normalized() * max(1.2, size.y * 1.5) + Vector((0, 0, size.z * 0.2))
        eye.z = min(eye.z, lo.z + 1.65)
        camera(sc, eye, mid + Vector((0, 0, size.z * 0.15)), lens=35)
        render(sc, os.path.join(vdir, 'closeup.png'))
    human(lo.x - 0.45, mid.y + 0.2).location.z = gz
    sc.render.resolution_x = int(900 * rs)
    camera(sc, mid + Vector((0.15, 1.0, 0.12)).normalized() * dist * 1.5 + Vector((-0.3, 0, 0)), mid + Vector((-0.3, 0, 0)), lens=50)
    render(sc, os.path.join(vdir, 'scale.png'))
    print('RENDERED', vdir)


if __name__ == '__main__':
    main()
