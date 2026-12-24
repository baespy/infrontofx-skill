"""LOD and SLOD meshes for a group of placed HD pieces (ref). Runs inside Blender, never with a window:

    blender -b --factory-startup -P lod_mesh.py -- <cfg.json>

cfg.json (written by map_lod.py):
  out        folder for the results (<name>.blend per LOD model, <name>_bake.png, lod_mesh.json)
  pieces     {archetype: {"source": "<.blend>", "yaw_deg": 0, "height_m": null}}   the same sources prop-pipeline builds from
  entities   [{"id", "archetype", "pos": [x, y, z], "heading": deg, "sxy": 1, "sz": 1}]   world placement of every HD entity
  models     [{"name", "members": [entity ids], "ratio": 0.12, "tex": 256, "min_dim_m": 1.5, "min_tris": 24,
               "method": "decimate" | "prism" (convex-hull prism per piece) | "box" (smallest rectangle prism per piece)}]
What each model gets:
  1  members whose largest dimension is under min_dim_m are left out (small details never read at LOD distance)
  2  all remaining pieces are put in world space and merged into one object (one model per area, not one per piece)
  3  planar dissolve (flat walls lose their coplanar triangles), faces looking down are dropped, then edge-collapse
     decimation to ratio x the merged triangle count (never under min_tris)
  4  a smart UV unwrap and a Cycles bake of the merged HD diffuse colour (no lighting) into one tex x tex image
  5  the mesh is moved so its origin is the centre of its base: the LOD entity position is that point in the world
Writes lod_mesh.json with triangles, bounds, origin, bake statistics and seconds per model.
"""
import json
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def tris_of(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def load_piece(path, yaw_deg=0.0, height_m=None):
    """the source mesh, normalised like prop-pipeline does (propkit.normalize): yaw, scale to height_m, origin = centre of the base"""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.blend':
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        objs = [o for o in dst.objects if o is not None and o.type == 'MESH']
        for o in objs:
            bpy.context.scene.collection.objects.link(o)
    else:
        # map_lod documents .obj/.glb/.fbx piece sources; only .blend loaded here before (ref)
        before = set(bpy.data.objects)
        if ext == '.obj':
            bpy.ops.wm.obj_import(filepath=path)
        elif ext in ('.glb', '.gltf'):
            bpy.ops.import_scene.gltf(filepath=path)
        elif ext == '.fbx':
            bpy.ops.import_scene.fbx(filepath=path)
        else:
            raise RuntimeError('piece source %s: use .blend, .obj, .glb or .fbx' % path)
        new = [o for o in bpy.data.objects if o not in before]
        objs = [o for o in new if o.type == 'MESH']
        # glTF/FBX importers hang meshes under Empty/Armature parents that carry the Y-up -> Z-up turn or a 0.01 scale;
        # transform_apply only applies matrix_local, so bake the full world matrix into each mesh first (review)
        for o in objs:
            mw = o.matrix_world.copy()
            o.data = o.data.copy()
            o.data.transform(mw)
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
        for o in new:
            if o.type != 'MESH':
                bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = o.data
    # join matches UV layers by name and keeps only the active object's: one piece with 'UVMap 0' among 'UVMap' pieces
    # zeroed every other piece's UVs, so the bake read one texel per texture (ref: containers baked flat orange)
    old = next((l.name for l in me.uv_layers if l.active_render), None)
    if old is not None:
        for name in [l.name for l in me.uv_layers if l.name != old]:
            me.uv_layers.remove(me.uv_layers[name])
        me.uv_layers[old].name = 'UVMap'
        for m in me.materials:
            for n in (m.node_tree.nodes if m and m.node_tree else []):
                if getattr(n, 'uv_map', None) == old:
                    n.uv_map = 'UVMap'
    if yaw_deg:
        me.transform(Matrix.Rotation(math.radians(yaw_deg), 4, 'Z'))
    zs = [v.co.z for v in me.vertices]
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    sc = float(height_m) / (max(zs) - min(zs)) if height_m else 1.0
    me.transform(Matrix.Scale(sc, 4) @ Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))))
    me.update()
    o.hide_set(True)
    return o


def dims(o):
    c = [Vector(v) for v in o.bound_box]
    return Vector((max(p[i] for p in c) - min(p[i] for p in c) for i in range(3)))


def instance(piece, e):
    """a copy of the piece in world space; heading h = +h degrees about Z (front +Y), as mapkit.quat_heading"""
    o = piece.copy()
    o.data = piece.data.copy()
    bpy.context.scene.collection.objects.link(o)
    o.hide_set(False)
    m = Matrix.Translation(Vector(e['pos'])) @ Matrix.Rotation(math.radians(e.get('heading', 0.0)), 4, 'Z') @ \
        Matrix.Diagonal((e.get('sxy', 1.0), e.get('sxy', 1.0), e.get('sz', 1.0), 1.0))
    o.data.transform(m)
    o.matrix_world = Matrix.Identity(4)
    return o


def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    return o


def reduce_mesh(o, ratio, min_tris):
    me = o.data
    before = tris_of(me)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(4.0), verts=bm.verts[:], edges=bm.edges[:], delimit={'MATERIAL', 'UV'})
    down = [f for f in bm.faces if f.normal.z < -0.7]
    if down:
        bmesh.ops.delete(bm, geom=down, context='FACES')
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    after_dissolve = tris_of(me)
    target = max(min_tris, int(before * ratio))
    if after_dissolve > target:
        mod = o.modifiers.new('lod', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.ratio = max(0.001, target / after_dissolve)
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=mod.name)
    # drop zero-area triangles the collapse can leave
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bad = [f for f in bm.faces if f.calc_area() < 1e-9]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context='FACES')
    bm.to_mesh(o.data)
    bm.free()
    for me_ in (o.data,):
        me_.update()
    return before, after_dissolve, tris_of(o.data)



RAY = [1.5]


def world_tris(o):
    me = o.data
    me.calc_loop_triangles()
    v = np.array([tuple(x.co) for x in me.vertices], float).reshape(-1, 3)
    idx = np.array([tuple(t.vertices) for t in me.loop_triangles], int).reshape(-1, 3)
    return v[idx]


def raster(tris, lo, px, shape):
    g = np.zeros(shape, bool)
    for t in tris:
        x = (t[:, 0] - lo[0]) / px
        y = (t[:, 1] - lo[1]) / px
        x0, x1 = max(0, int(np.floor(x.min()))), min(shape[1] - 1, int(np.ceil(x.max())))
        y0, y1 = max(0, int(np.floor(y.min()))), min(shape[0] - 1, int(np.ceil(y.max())))
        if x1 < x0 or y1 < y0:
            continue
        ii, jj = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-12:
            continue
        a = ((y[1] - y[2]) * (ii - x[2]) + (x[2] - x[1]) * (jj - y[2])) / d
        b = ((y[2] - y[0]) * (ii - x[2]) + (x[0] - x[2]) * (jj - y[2])) / d
        m = (a >= 0) & (b >= 0) & (a + b <= 1)
        g[y0:y1 + 1, x0:x1 + 1] |= m
    return g


def top_iou(a, b, px=0.1):
    """top-view intersection over union of two world-space meshes (the quantity lod_gate.py checks, here used to steer the build)"""
    ta, tb = world_tris(a), world_tris(b)
    allv = np.concatenate([ta.reshape(-1, 3), tb.reshape(-1, 3)])
    lo, hi = allv.min(0), allv.max(0)
    shape = (int(np.ceil((hi[1] - lo[1]) / px)) + 1, int(np.ceil((hi[0] - lo[0]) / px)) + 1)
    ra, rb = raster(ta, lo, px, shape), raster(tb, lo, px, shape)
    u = (ra | rb).sum()
    return float((ra & rb).sum() / u) if u else 1.0


def hull2d(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for q in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]


def min_rect(h):
    """smallest-area rectangle around a convex polygon (one side lies on a hull edge): 4 corners, counter-clockwise"""
    best = None
    for k in range(len(h)):
        (x0, y0), (x1, y1) = h[k], h[(k + 1) % len(h)]
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-9:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        us = [x * ux + y * uy for x, y in h]
        vs = [-x * uy + y * ux for x, y in h]
        a = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or a < best[0]:
            best = (a, ux, uy, min(us), max(us), min(vs), max(vs))
    if best is None:
        return h
    _, ux, uy, u0, u1, v0, v1 = best
    return [(u * ux - v * uy, u * uy + v * ux) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]


def prism_of(objs, name, rect=False):
    """one flat-roofed prism per piece: its top-view convex hull from the lowest to the highest point (the SLOD shape:
    a few triangles that keep the footprint). rect: the hull's smallest rectangle instead (method 'box', 10 tris a
    piece: a LOD for a compound of box-shaped pieces whose merged decimation tears; ref)"""
    bm = bmesh.new()
    for o in objs:
        vs = [tuple(v.co) for v in o.data.vertices]
        z0, z1 = min(v[2] for v in vs), max(v[2] for v in vs)
        if rect and z1 - z0 > 3 * max(max(v[i] for v in vs) - min(v[i] for v in vs) for i in (0, 1)):
            # a pole (e.g. a flood mast): box its shaft (20-80 % of the height) at full height, not a solid tower round its head
            band = [v for v in vs if z0 + 0.2 * (z1 - z0) <= v[2] <= z0 + 0.8 * (z1 - z0)]
            vs = band if len(band) >= 3 else vs
        h = hull2d([(round(v[0], 3), round(v[1], 3)) for v in vs])
        if rect and len(h) >= 3:
            h = min_rect(h)
        top = [bm.verts.new((x, y, z1)) for x, y in h]
        bot = [bm.verts.new((x, y, z0)) for x, y in h]
        bm.faces.new(top[::-1])
        for k in range(len(h)):
            k2 = (k + 1) % len(h)
            bm.faces.new([bot[k], bot[k2], top[k2], top[k]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def unwrap(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    while o.data.uv_layers:
        o.data.uv_layers.remove(o.data.uv_layers[0])
    o.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.015)
    bpy.ops.object.mode_set(mode='OBJECT')


def bake(hd, lod, tex, png):
    """Diffuse colour of hd (merged, with its own materials) into one image on lod; returns bake statistics"""
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 1
    sc.cycles.use_denoising = False
    b = sc.render.bake
    b.use_pass_direct = b.use_pass_indirect = False
    b.use_pass_color = True
    b.use_selected_to_active = True
    b.cage_extrusion = 0.5
    b.max_ray_distance = RAY[0]
    b.margin = 6
    b.margin_type = 'EXTEND'
    b.target = 'IMAGE_TEXTURES'
    img = bpy.data.images.new(os.path.basename(png), tex, tex, alpha=False)
    px = np.zeros((tex, tex, 4), np.float32)
    px[..., :3] = (0.5, 0.0, 0.5)   # magenta fill: pixels the bake never touched stay visible in the statistics
    px[..., 3] = 1
    img.pixels = px.ravel()
    m = bpy.data.materials.new(lod.name + '_mat')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = img
    nt.links.new(t.outputs['Color'], bsdf.inputs['Base Color'])
    nt.nodes.active = t
    lod.data.materials.clear()
    lod.data.materials.append(m)
    bpy.ops.object.select_all(action='DESELECT')
    hd.hide_set(False)
    hd.select_set(True)
    lod.select_set(True)
    bpy.context.view_layer.objects.active = lod
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, use_selected_to_active=True, use_clear=False, margin=6, margin_type='EXTEND')
    arr = np.array(img.pixels[:], np.float32).reshape(tex, tex, 4)
    # texels no ray reached keep the magenta fill (R = B, G = 0); a real surface colour is never that
    mask = (np.abs(arr[..., 0] - arr[..., 2]) < 0.02) & (arr[..., 1] < 0.02) & (arr[..., 0] > 0.05)
    untouched = float(mask.mean())
    if untouched > 0:
        mean = arr[..., :3][~mask].mean(0) if untouched < 1 else np.array([0.5, 0.5, 0.5])
        arr[mask, :3] = mean
        img.pixels = arr.ravel()
    img.filepath_raw = png
    img.file_format = 'PNG'
    img.save()
    img.pack()
    lin = arr[..., :3]
    return {'untouched_share_before_fill': round(untouched, 4), 'mean_rgb_linear': [round(float(v), 3) for v in lin.reshape(-1, 3).mean(0)]}


def main():
    cfg = json.load(open(sys.argv[sys.argv.index('--') + 1], encoding='utf-8'))
    out = cfg['out']
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pieces = {a: load_piece(p['source'], p.get('yaw_deg', 0.0), p.get('height_m')) for a, p in cfg['pieces'].items()}
    ents = {e['id']: e for e in cfg['entities']}
    result = {'models': []}
    for md in cfg['models']:
        t0 = time.time()
        use = [ents[i] for i in md['members'] if max(dims(pieces[ents[i]['archetype']])) * max(ents[i].get('sxy', 1), ents[i].get('sz', 1)) >= md.get('min_dim_m', 0)]
        if not use:   # a model with nothing big enough keeps its biggest member
            use = [max((ents[i] for i in md['members']), key=lambda e: max(dims(pieces[e['archetype']])))]
        method = md.get('method', 'decimate')
        insts = [instance(pieces[e['archetype']], e) for e in use]
        prism = prism_of(insts, md['name'], rect=method == 'box') if method in ('prism', 'box') else None
        hd = join(insts, md['name'] + '_hd')
        hd_tris = tris_of(hd.data)
        t1 = time.time()
        iou_build, ratio_used = None, None
        if method in ('prism', 'box'):
            lod = prism
            before = dissolved = after = tris_of(lod.data)
            iou_build = round(top_iou(lod, hd), 3)
        else:
            lod = hd.copy()
            lod.data = hd.data.copy()
            lod.name = lod.data.name = md['name']
            bpy.context.scene.collection.objects.link(lod)
            base = lod.data.copy()
            r = float(md['ratio'])
            for _ in range(12):   # raise the ratio until the top-view silhouette is close to the HD one (0.93 here, the gate asks 0.90)
                lod.data = base.copy()
                before, dissolved, after = reduce_mesh(lod, r, int(md.get('min_tris', 24)))
                iou_build = round(top_iou(lod, hd), 3)
                ratio_used = round(r, 3)
                cap = float(md.get('max_ratio', 0.7))
                if iou_build >= float(md.get('iou_target', 0.93)) or r >= cap:
                    break
                r = min(cap, r * 1.2)
        hd.hide_set(False)
        RAY[0] = float(md.get('ray_m', 1.5))
        unwrap(lod)
        stats = bake(hd, lod, int(md['tex']), os.path.join(out, md['name'] + '_bake.png').replace('\\', '/'))
        # origin = centre of the base: the LOD entity sits at this world point with no rotation
        c = [Vector(v) for v in lod.bound_box]
        lo = Vector((min(p[i] for p in c) for i in range(3)))
        hi = Vector((max(p[i] for p in c) for i in range(3)))
        org = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        lod.data.transform(Matrix.Translation(-org))
        lod.data.update()
        # export the model alone into its own .blend (the baked image is packed)
        for o in list(bpy.data.objects):
            if o is not lod:
                bpy.data.objects.remove(o, do_unlink=True)
        lod.location = (0, 0, 0)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, md['name'] + '.blend').replace('\\', '/'), copy=True)
        result['models'].append({'name': md['name'], 'members_used': [e['id'] for e in use], 'members_left_out': [i for i in md['members'] if i not in [e['id'] for e in use]],
                                 'hd_tris': hd_tris, 'method': method, 'ratio_used': ratio_used, 'iou_build': iou_build, 'tris_after_dissolve': dissolved, 'tris': after, 'origin': [round(v, 5) for v in org],
                                 'size_m': [round(hi[i] - lo[i], 3) for i in range(3)], 'tex': int(md['tex']), 'bake': stats,
                                 'seconds': round(time.time() - t0, 1), 'seconds_reduce_bake': round(time.time() - t1, 1)})
        print('LODMODEL', json.dumps(result['models'][-1]))
        # reload the pieces: the clean-up above removed them with the other objects
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pieces = {a: load_piece(p['source'], p.get('yaw_deg', 0.0), p.get('height_m')) for a, p in cfg['pieces'].items()}
    json.dump(result, open(os.path.join(out, 'lod_mesh.json'), 'w'), indent=1)


main()
