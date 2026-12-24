"""light_models (ref): the three test light fixtures as Blender sources for prop-pipeline (file route).

    blender -b --factory-startup -P light_models.py -- <out dir> [sign_face.png]

Writes <out>/<name>.blend for: ez_lt_lamp2 (double-head street lamp, 6.5 m), ez_lt_signband (freestanding shop sign
band, 3.2 m), ez_lt_canopy (3.3 m canopy with a recessed ceiling panel light). Every model is built centred in X/Y
with its base at z = 0, so prop-pipeline's normalize step does not move it and the light positions in the light spec
stay valid in model space. Glow materials carry propkit_glow = 1 (prop-pipeline exports them as emissive shaders);
map_lights.py later switches their shader variant and multiplier and adds the lights.
Front = +Y.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector


def mat(name, rgb, glow=False, image=None, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if image:
        t = m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(image)
        m.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if glow:
        m['propkit_glow'] = 1
    return m


def piece(bm_fn, material, bevel=0.0, segs=2):
    me = bpy.data.meshes.new('p')
    bm = bmesh.new()
    bm_fn(bm)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new('p', me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(material)
    if bevel > 0:
        md = o.modifiers.new('bv', 'BEVEL')
        md.width = bevel
        md.segments = segs
        md.limit_method = 'ANGLE'
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier='bv')
    return o


def box(size, loc):
    def f(bm):
        r = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector(size), verts=r['verts'])
        bmesh.ops.translate(bm, vec=Vector(loc), verts=r['verts'])
    return f


def cyl(r0, r1, h, loc, segs=16):
    def f(bm):
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=h)
        bmesh.ops.translate(bm, vec=Vector(loc) + Vector((0, 0, h / 2)), verts=r['verts'])
    return f


def tube(points, radius, material, segs=10):
    cu = bpy.data.curves.new('arm', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    cu.resolution_u = 8
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new('arm', cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target='MESH')
    o = bpy.context.view_layer.objects.active
    o.data.materials.clear()
    o.data.materials.append(material)
    return o


def finish(name, objs, out, planar_faces=()):
    """Join, UV (smart project; faces of the planar materials get a front X/Z projection so a sign texture reads
    left-to-right seen from +Y, the front), save <out>/<name>.blend."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = o.data
    for lay in list(me.uv_layers):
        me.uv_layers.remove(lay)
    me.uv_layers.new(name='UVMap 0')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(island_margin=0.01)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = me.uv_layers['UVMap 0'].data
    for mname in planar_faces:
        idx = [i for i, m in enumerate(me.materials) if m.name == mname]
        polys = [p for p in me.polygons if p.material_index in idx]
        if not polys:
            continue
        xs = [me.vertices[v].co.x for p in polys for v in p.vertices]
        zs = [me.vertices[v].co.z for p in polys for v in p.vertices]
        x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
        for p in polys:
            back = p.normal.y < -0.5  # a second face on the back of a two-sided sign (ref) reads from -Y
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                # the face looks along +Y: the viewer's left is +X, so u runs from x1 to x0 (ref: u from x0 mirrored the text);
                # seen from -Y the viewer's left is -X, so the back runs the other way
                u = (co.x - x0) / (x1 - x0) if back else (x1 - co.x) / (x1 - x0)
                uv[li].uv = (u, (co.z - z0) / (z1 - z0))
    me.shade_flat()
    lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + '.blend'))
    print('MODEL', name, 'tris', sum(len(p.vertices) - 2 for p in me.polygons), 'bbox', [round(x, 3) for x in lo], [round(x, 3) for x in hi])
    for e in list(bpy.data.objects):
        bpy.data.objects.remove(e, do_unlink=True)


def lamp2(out):
    steel = mat('lamp_steel', (0.16, 0.17, 0.18), rough=0.45, metal=0.8)
    conc = mat('lamp_base', (0.42, 0.41, 0.39), rough=0.9)
    head = mat('lamp_head', (0.10, 0.10, 0.11), rough=0.4, metal=0.6)
    lens = mat('lamp_lens', (1.0, 0.86, 0.66), glow=True)
    objs = [piece(cyl(0.22, 0.18, 0.45, (0, 0, 0), 20), conc, 0.02),
            piece(cyl(0.10, 0.065, 5.95, (0, 0, 0.45), 16), steel),
            piece(cyl(0.075, 0.075, 0.12, (0, 0, 6.38), 16), steel, 0.01)]
    for s in (1, -1):
        objs.append(tube([(0, 0, 6.2), (0, s * 0.55, 6.42), (0, s * 1.05, 6.44)], 0.045, steel))
        objs.append(piece(box((0.34, 0.66, 0.11), (0, s * 1.27, 6.42)), head, 0.03))
        objs.append(piece(box((0.26, 0.54, 0.02), (0, s * 1.27, 6.358)), lens))
    finish('ez_lt_lamp2', objs, out)


def signband(out, face_png):
    frame = mat('sign_frame', (0.07, 0.075, 0.09), rough=0.35, metal=0.7)
    back = mat('sign_back', (0.13, 0.14, 0.16), rough=0.6)
    conc = mat('sign_foot', (0.42, 0.41, 0.39), rough=0.9)
    face = mat('sign_face', (1, 1, 1), glow=True, image=face_png)
    objs = []
    for s in (1, -1):
        objs.append(piece(box((0.5, 0.5, 0.12), (s * 1.9, 0, 0.06)), conc, 0.015))
        objs.append(piece(box((0.12, 0.12, 2.4), (s * 1.9, 0, 1.32)), frame, 0.01))
    objs.append(piece(box((4.3, 0.24, 0.82), (0, 0, 2.93)), back, 0.025))
    objs.append(piece(box((4.36, 0.30, 0.06), (0, 0.0, 3.37)), frame, 0.015))   # top lip
    objs.append(piece(box((4.0, 0.012, 0.62), (0, 0.125, 2.93)), face))
    finish('ez_lt_signband', objs, out, planar_faces=('sign_face',))


def canopy(out):
    post = mat('can_post', (0.08, 0.085, 0.09), rough=0.4, metal=0.7)
    roof = mat('can_roof', (0.55, 0.55, 0.53), rough=0.8)
    trim = mat('can_trim', (0.12, 0.12, 0.13), rough=0.5, metal=0.4)
    house = mat('can_housing', (0.85, 0.85, 0.83), rough=0.5)
    panel = mat('can_panel', (1.0, 0.96, 0.9), glow=True)
    objs = []
    for sx in (1, -1):
        for sy in (1, -1):
            objs.append(piece(box((0.12, 0.12, 2.8), (sx * 1.45, sy * 1.45, 1.4)), post, 0.01))
    objs.append(piece(box((3.4, 3.4, 0.14), (0, 0, 2.87)), roof, 0.02))
    objs.append(piece(box((3.5, 3.5, 0.08), (0, 0, 2.98)), trim, 0.015))
    objs.append(piece(box((0.72, 0.72, 0.05), (0, 0, 2.775)), house, 0.008))
    objs.append(piece(box((0.6, 0.6, 0.01), (0, 0, 2.748)), panel))
    finish('ez_lt_canopy', objs, out)


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    out = a[0]
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lamp2(out)
    signband(out, a[1])
    canopy(out)


if __name__ == '__main__':
    main()
