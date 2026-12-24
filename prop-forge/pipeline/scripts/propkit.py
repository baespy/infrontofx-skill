"""propkit: any mesh source -> one FiveM prop (.ydr + .ytyp) through Sollumz, with the known traps checked first (ref).

    blender -b --factory-startup -P propkit.py -- prep   <spec.json>
    (python -I textures.py <out>/prep.json            PNG -> DDS with mips, between the two passes)
    blender -b --factory-startup -P propkit.py -- export <spec.json>

Normally run through build_prop.py, which runs every step and the checks. Spec keys (JSON):
  name        archetype/model name, lowercase ascii (also the .ydr/.ytyp file names)
  out         build folder (absolute path, forward slashes)
  source      {"type": "file", "path": "x.glb|.gltf|.fbx|.obj|.blend", "yaw_deg": 0}
              {"type": "turnaround", "dir": "<turnaround.py out dir>", "bevel_m": 0.0}
              {"type": "procedural", "script": "<builder.py>", "piece": "<name>", "args": {...}} (ref): the builder's
              build(piece, args, kit) models the prop with kitlib.py (bevel, lathe, sweep, array, boolean, logo, PBR
              materials, world-metre UVs) and declares its collision boxes and optional LODs; nothing is rescaled,
              recentred or decimated (the builder owns the grid), so height_m is ignored
  kit         (procedural, optional) {"size": [x, y], "connect": ["+x", "-x", "+y", "-y"], "profile": "<tag>"}: the
              piece's grid footprint; prep records the bounds, the vertices on each connect plane and the solid points
              at each seam, and kit_gate.py checks a whole kit (grid, matching profiles, collision without holes)
  height_m    final height in metres (the mesh is scaled to it); omit to keep the source size
  size_m      (ref, file source) [x, y, z]: scale each axis to this exact box instead (modular pieces in a row)
  collision_boxes (ref, file source + "collision": "kit") [[lo_xyz, hi_xyz, rx_deg(, rz_deg)], ...] in final model space
              (metres, origin = base centre, front +Y): openings stay open (a gate, an open container bay, stairs)
  max_tris    triangle budget (decimated down to it; default 10000)
  texture_max largest texture side in px (default 1024); normal_max caps normal/spec maps (default texture_max)
  pbr.mode     "seams": an auto normal map takes height only from thin dark lines (ref round 3, no paint blotches)
  collision   "box" (default, one box around everything), "boxes" (stacked boxes that follow the outline by height
              slabs; collision_slabs, default 10), "kit" (the procedural builder's own boxes, kit.collide) or "none"
  lods        Medium/Low LOD meshes as fractions of the High triangle count, e.g. [0.4, 0.15] (default none);
              lod_dists [high, med, low] switch distances in metres (default [30, 60, 120]; game props: 20-60 m)
  pbr         normal_spec.sps for body materials: {"normal": "auto"} builds a normal map from the texture's light and
              shade (turnaround route), {"normal": "file"} uses the source's own normal map (Poly Haven); "spec": "auto"
              (default) derives the spec map from roughness or brightness; "bumpiness" (default 1.0);
              "source_convention": "gl" (default: Blender, glTF, Poly Haven nor_gl) or "dx". The game reads DirectX maps
              (green = down; measured on 7 game textures, ref), so gl maps are green-flipped in textures.py
  ao          (ref, procedural) true: corner ambient occlusion baked into Color 1 (kitlib.bake_ao)
  txd         (ref) name of a shared texture dictionary (.ytd) for a whole kit: textures are named <txd>_<material>,
              the .ydr carries none (not embedded), the archetype's textureDictionary = txd, and the DDS files are copied
              to <out>/stream/<name>/ so the read-back (Sollumz) finds them; build_kit.py builds the .ytd from them
  lod_dist    archetype lodDist (default 100); flags (default 32, the house value)
  emissive    multiplier for glow materials (default 2.0)
The front of the prop faces +Y (entity heading = the way the front faces). Origin = centre of the base, on the ground.
"""
import json
import math
import os
import shutil
import struct
import sys

import addon_utils
import bmesh
import bpy
from mathutils import Matrix, Vector

TRAP_REF = 'headless Sollumz prop build traps (see the prop-pipeline SKILL.md)'


def enable_sollumz():
    addon_utils.enable("Sollumz", default_set=True, persistent=True)


def load_spec(path):
    spec = json.load(open(path, encoding='utf-8'))
    spec.setdefault('max_tris', 10000)
    spec.setdefault('texture_max', 1024)
    spec.setdefault('collision', 'box')
    spec.setdefault('lod_dist', 100)
    spec.setdefault('flags', 32)
    spec.setdefault('emissive', 2.0)
    name = spec['name']
    assert name == name.lower() and name.isascii() and ' ' not in name and len(name) <= 60, 'name must be lowercase ascii, no spaces: ' + name
    os.makedirs(spec['out'], exist_ok=True)
    return spec


def tris_of(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def mesh_bounds(me):
    lo = Vector((min(v.co[i] for v in me.vertices) for i in range(3)))
    hi = Vector((max(v.co[i] for v in me.vertices) for i in range(3)))
    return lo, hi

# ------------------------------------------------------------------------------------------------ sources


def import_file(path):
    ext = os.path.splitext(path)[1].lower()
    before = set(bpy.data.objects)
    if ext in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == '.fbx':
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == '.obj':
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == '.blend':
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = list(src.objects)
        for o in dst.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
    else:
        raise SystemExit('unknown source type ' + ext)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    assert meshes, 'no mesh in ' + path
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    for o in meshes:  # keep world placement, then drop parents (glTF/FBX bring empties)
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    if len(meshes) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for e in [e for e in bpy.context.scene.objects if e is not o]:
        bpy.data.objects.remove(e, do_unlink=True)
    return o


def _view_maps(ta, height):
    """px <-> world converters per view. front: seen from +Y (image right = -X); right: from +X (image right = +Y);
    back: from -Y (image right = +X)."""
    V = ta['views']
    maps = {}
    for name, v in V.items():
        s = height / v['h']
        maps[name] = dict(v=v, s=s, cx=v['w'] / 2.0)
    return maps


def _uv(maps, view, X, Y, Z, dz=0.0):
    m = maps[view]
    v, s, cx = m['v'], m['s'], m['cx']
    if view == 'front':
        px = cx - X / s
    elif view == 'back':
        px = cx + X / s
    else:  # right (also paints the left side, mirrored across the YZ plane)
        px = cx + Y / s
    py = v['h'] - (Z - dz) / s
    u0, v0, u1, v1 = v['atlas_box']
    u = u0 + max(0.0, min(1.0, px / v['w'])) * (u1 - u0)
    vv = v0 + max(0.0, min(1.0, py / v['h'])) * (v1 - v0)
    return (u, 1.0 - vv)


def _prism(name, pts2d, axis, half):
    """Closed prism from a 2D outline. axis 'Y': outline in (X, Z), extruded along Y; axis 'X': outline in (Y, Z)."""
    bm = bmesh.new()
    def P(a, b, t):
        return (a, t, b) if axis == 'Y' else (t, a, b)
    lo = [bm.verts.new(P(a, b, -half)) for a, b in pts2d]
    hi = [bm.verts.new(P(a, b, half)) for a, b in pts2d]
    n = len(pts2d)
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _in_poly(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


RELIEF_DIRS = {'front': Vector((0, -1, 0)), 'back': Vector((0, 1, 0)), 'right': Vector((-1, 0, 0)), 'left': Vector((1, 0, 0))}


def _side(view):
    """front/back: the outline's horizontal axis is X and depth runs along Y; right/left (ref): horizontal Y, depth X."""
    return view in ('right', 'left')


def _P(view, H, Z, depth):
    return Vector((depth, H, Z)) if _side(view) else Vector((H, depth, Z))


def _HZ(view, co):
    return (co.y, co.z) if _side(view) else (co.x, co.z)


def _relief_world(maps, L):
    """relief.json layer (view px) -> outline and holes in world (H, Z), the ray direction into the prop and the view.
    H is X for front/back and Y for right/left; left reuses the right view mirrored across the YZ plane (ref)."""
    view = L['view']
    m = maps['right' if view == 'left' else view]
    v, s, cx = m['v'], m['s'], m['cx']
    def w(p):
        x, y = p
        H = (cx - x) * s if view == 'front' else (x - cx) * s
        return (H, (v['h'] - y) * s)
    return [w(p) for p in L['outer']], [[w(p) for p in h] for h in L['holes']], RELIEF_DIRS[view]


def _surface_hits(tree, ring, d, view='front'):
    """Where rays along d meet the prop, for each (H, Z) point (depth coordinate of the hit); misses take the median
    hit so a piece never floats."""
    hits = []
    for H, Z in ring:
        h = tree.ray_cast(_P(view, H, Z, 0.0) - d * 5.0, d, 10.0)[0]
        hits.append(None if h is None else (h.x if _side(view) else h.y))
    good = sorted(y for y in hits if y is not None)
    if not good:
        return None
    med = good[len(good) // 2]
    return [med if y is None else y for y in hits]


def expand_mirrors(layers):
    """A right-view layer with mirror (default true) is built on both sides, like the right view paints both (ref)."""
    out = []
    for L in layers:
        out.append(L)
        if L['view'] == 'right' and L.get('mirror', True):
            M = dict(L)
            M['view'] = 'left'
            M['mirror_of'] = L['name']
            out.append(M)
    return out


def _relief_solid(bm, rings, hit_rings, d, near, far, view='front', flat=False):
    """Closed solid between two offsets (along -d, outward) of the surface under an outline with holes; returns faces.
    near/far are distances outward from the surface (negative = inside the prop). flat: the outer face is one plane at
    far beyond the most outward hit (ref round 3: a screen laid over a stepped surface had a warped face that the body
    steps poked through, read as glitchy bands in close-ups); the inner face still follows the surface."""
    from mathutils.geometry import tessellate_polygon
    def co(X, Z, y, off):
        return _P(view, X, Z, y) - d * off
    sgn = -(d.x + d.y + d.z)          # d is axis-aligned: +1 when outward is +depth
    allh = sorted((y for ys in hit_rings for y in ys), key=lambda y: sgn * y)
    # flat "median": the plane sits at the median hit, so a piece that spans a deep V does not stand out as a block;
    # "fit": a tilted plane fitted to the hits (least squares), so it follows a sloping surface without the crumples
    # of per-vertex hits that jump between surfaces, and without floating where the surface leans back (ref round 3)
    y_out = (allh[len(allh) // 2] if flat == 'median' else allh[-1]) if flat and flat != 'fit' else None
    plane = None
    if flat == 'fit':
        import numpy as np
        pts = np.array([(X, Z, y) for ring, ys in zip(rings, hit_rings) for (X, Z), y in zip(ring, ys)], float)
        A_ = np.c_[pts[:, 0], pts[:, 1], np.ones(len(pts))]
        plane = np.linalg.lstsq(A_, pts[:, 2], rcond=None)[0]
    def hi_y(X, Z, y):
        if plane is not None:
            return float(plane[0] * X + plane[1] * Z + plane[2])
        return y if y_out is None else y_out
    lo_rings, hi_rings = [], []
    for ring, ys in zip(rings, hit_rings):
        lo_rings.append([bm.verts.new(co(X, Z, y, near)) for (X, Z), y in zip(ring, ys)])
        hi_rings.append([bm.verts.new(co(X, Z, hi_y(X, Z, y), far)) for (X, Z), y in zip(ring, ys)])
    faces = []
    flat = [v for r in lo_rings for v in r]
    flat_hi = [v for r in hi_rings for v in r]
    tris = tessellate_polygon([[Vector((X, Z, 0)) for X, Z in ring] for ring in rings])
    for a, b, c in tris:
        for verts in ((flat_hi[a], flat_hi[b], flat_hi[c]), (flat[c], flat[b], flat[a])):
            try:
                faces.append(bm.faces.new(verts))
            except ValueError:
                pass
    for lo, hi in zip(lo_rings, hi_rings):
        n = len(lo)
        for i in range(n):
            j = (i + 1) % n
            try:
                faces.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def apply_recesses(A, maps, layers):
    """Pockets: boolean-subtract a solid that starts |depth| inside the surface and ends well outside it."""
    from mathutils.bvhtree import BVHTree
    done = []
    for L in layers:
        if L['depth_m'] >= 0:
            continue
        outer, holes, d = _relief_world(maps, L)
        tree = BVHTree.FromObject(A, bpy.context.evaluated_depsgraph_get())
        rings = [outer] + holes
        hit_rings = [_surface_hits(tree, r, d, L['view']) for r in rings]
        if any(h is None for h in hit_rings):
            print('RELIEF skip (no surface)', L['name'])
            continue
        bm = bmesh.new()
        _relief_solid(bm, rings, hit_rings, d, L['depth_m'], 0.5, L['view'])
        me = bpy.data.meshes.new('cut_' + L['name'])
        bm.to_mesh(me)
        bm.free()
        cut = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(cut)
        mod = A.modifiers.new('cut', 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = cut
        solvers = [i.identifier for i in bpy.types.BooleanModifier.bl_rna.properties['solver'].enum_items]
        mod.solver = 'EXACT' if 'EXACT' in solvers else solvers[0]
        bpy.context.view_layer.objects.active = A
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cut, do_unlink=True)
        done.append((L, outer))
        print('RELIEF recess', L['name'], 'depth %.3f' % L['depth_m'])
    return done


def add_raised(bm, tree, maps, layers, uvb):
    """Raised pieces as closed solids from 4 mm inside the surface to depth outside, UVs projected from their view."""
    pieces = []
    tag = bm.faces.layers.int.get('propkit_piece') or bm.faces.layers.int.new('propkit_piece')
    uvb = bm.loops.layers.uv['UVMap 0']   # fetch again: adding a layer can leave older layer handles stale
    for L in layers:
        if L['depth_m'] <= 0:
            continue
        outer, holes, d = _relief_world(maps, L)
        rings = [outer] + holes
        hit_rings = [_surface_hits(tree, r, d, L['view']) for r in rings]
        if any(h is None for h in hit_rings):
            print('RELIEF skip (no surface)', L['name'])
            continue
        faces = _relief_solid(bm, rings, hit_rings, d, -0.004, L['depth_m'], L['view'], flat=(L.get('flat') if L.get('flat') in ('median', 'fit') else bool(L.get('flat'))))
        # bevel and triangulate rebuild faces (old references die, results list only new faces): a face layer
        # carries the piece id through both, and the piece is collected by it afterwards (UV-less faces found ref)
        pid = len(pieces) + 1
        for f in faces:
            f[tag] = pid
        bev = float(L.get('bevel_m', 0.0))
        if bev > 0:
            edges = list({e for f in faces for e in f.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(40)})
            try:
                res = bmesh.ops.bevel(bm, geom=edges, offset=bev, segments=1, affect='EDGES', profile=0.5)
                for f in res.get('faces', []):
                    f[tag] = pid
            except Exception as e:  # bevel is cosmetic; a failure must not stop the build
                print('RELIEF bevel skipped', L['name'], e)
        live = [f for f in bm.faces if f[tag] == pid]
        res = bmesh.ops.triangulate(bm, faces=live, quad_method='BEAUTY', ngon_method='BEAUTY')
        allf = [f for f in bm.faces if f[tag] == pid]
        mi = 1 if L['material'] == 'glow' else 0
        cxz = (sum(X for X, _ in outer) / len(outer), sum(Z for _, Z in outer) / len(outer))
        for f in allf:
            f.material_index = mi
            wall = abs(f.normal.dot(d)) < 0.5   # side walls: sample a little inside the outline, not its edge pixels
            uview = 'right' if L['view'] == 'left' else L['view']
            for loop in f.loops:
                c = loop.vert.co
                x, z = _HZ(L['view'], c)
                if wall:
                    dx, dz = cxz[0] - x, cxz[1] - z
                    n = math.hypot(dx, dz) or 1.0
                    k = min(0.012, n * 0.5) / n
                    x, z = x + dx * k, z + dz * k
                loop[uvb].uv = _uv(maps, uview, c.x, x, z) if _side(L['view']) else _uv(maps, uview, x, c.y, z)
        pieces.append((L, outer))
        print('RELIEF raised', L['name'], 'depth %.3f' % L['depth_m'], 'tris', len(allf))
    return pieces


def build_turnaround(spec):
    src = spec['source']
    tdir = src['dir']
    ta = json.load(open(os.path.join(tdir, 'turnaround.json'), encoding='utf-8'))
    height = float(spec.get('height_m') or 2.0)
    maps = _view_maps(ta, height)
    f, r = maps['front'], maps['right']
    front_pts = [(f['cx'] * f['s'] - x * f['s'], (f['v']['h'] - y) * f['s']) for x, y in f['v']['poly']]   # (X, Z)
    side_pts = [((x - r['cx']) * r['s'], (r['v']['h'] - y) * r['s']) for x, y in r['v']['poly']]          # (Y, Z)
    A = _prism('front_prism', front_pts, 'Y', 3.0)
    B = _prism('side_prism', side_pts, 'X', 3.0)
    mod = A.modifiers.new('isect', 'BOOLEAN')
    mod.operation = 'INTERSECT'
    mod.object = B
    solvers = [i.identifier for i in bpy.types.BooleanModifier.bl_rna.properties['solver'].enum_items]
    mod.solver = 'EXACT' if 'EXACT' in solvers else solvers[0]
    bpy.context.view_layer.objects.active = A
    A.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(B, do_unlink=True)
    me = A.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), verts=bm.verts, edges=bm.edges)
    bm.to_mesh(me)
    bm.free()
    bevel = float(src.get('bevel_m', 0.0))
    if bevel > 0:
        bv = A.modifiers.new('bevel', 'BEVEL')
        bv.width = bevel
        bv.segments = 2
        bv.limit_method = 'ANGLE'
        bv.angle_limit = math.radians(40)
        bpy.ops.object.modifier_apply(modifier=bv.name)
    rpath = os.path.join(tdir, 'relief.json')
    layers = json.load(open(rpath, encoding='utf-8'))['layers'] if src.get('relief') and os.path.exists(rpath) else []
    layers = expand_mirrors(layers)
    recesses = apply_recesses(A, maps, layers)
    # triangulate the big n-gons so UVs and later raycasts are simple
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.to_mesh(me)
    bm.free()

    # base material (atlas) + glow material; projection UVs per face by its dominant axis
    img = bpy.data.images.load(os.path.join(tdir, 'atlas.png'), check_existing=True)
    def mat(name, emit):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = img
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        if emit:
            nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
            bsdf.inputs['Emission Strength'].default_value = 1.5
        m['propkit_glow'] = 1 if emit else 0
        return m
    me.materials.clear()
    me.materials.append(mat(spec['name'] + '_body', False))
    me.materials.append(mat(spec['name'] + '_glow', True))
    uvl = me.uv_layers.new(name='UVMap 0')

    def pick_view(n):
        ax, ay = abs(n.x), abs(n.y)
        if ay >= ax:
            return 'front' if n.y >= 0 else 'back'
        return 'right'
    for p in me.polygons:
        vw = pick_view(p.normal)
        if recesses:   # pocket walls take the colour of the view the pocket was cut from
            c = p.center
            for L, ring in recesses:
                if abs(p.normal.dot(RELIEF_DIRS[L['view']])) < 0.7 and _in_poly(*_HZ(L['view'], c), ring):
                    vw = 'right' if L['view'] == 'left' else L['view']
                    break
        # Up/down-facing faces (shelves, steps and their bevels) have no view of their own: every loop of the face
        # samples one row a little inside the face below/above it. Per-vertex rows gave the bevel strips different
        # rows across a colour edge -> glitchy horizontal bands in close-ups (ref round 3).
        if abs(p.normal.z) > 0.7:
            zs = [me.vertices[me.loops[li].vertex_index].co.z for li in p.loop_indices]
            zrow = (min(zs) - float(src.get('shelf_row_m', 0.006))) if p.normal.z > 0 else (max(zs) + float(src.get('shelf_row_m', 0.006)))
        else:
            zrow = None
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = _uv(maps, vw, co.x, co.y, co.z if zrow is None else zrow)
        p.material_index = 0

    # glow overlays: glow outlines of each view, laid 2 mm over the surface found by ray casts from that side
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(A, dg)
    bm = bmesh.new()
    bm.from_mesh(me)
    uvb = bm.loops.layers.uv['UVMap 0']
    raised = add_raised(bm, tree, maps, layers, uvb)
    tree_raised = BVHTree.FromBMesh(bm) if raised else tree
    added = skipped_glow = 0
    dirs = {'front': Vector((0, -1, 0)), 'back': Vector((0, 1, 0)), 'right': Vector((-1, 0, 0)), 'left': Vector((1, 0, 0))}
    for view in ('front', 'back', 'right', 'left'):
        m = maps['right' if view == 'left' else view]
        v, s, cx = m['v'], m['s'], m['cx']
        d = dirs[view]
        for poly in v['glow']:
            verts = []
            use = tree
            if view in ('front', 'back') and raised:   # a light that sits on a raised piece goes on top of it
                wpts = [((cx - x) * s if view == 'front' else (x - cx) * s, (v['h'] - y) * s) for x, y in poly]
                for L, ring in raised:
                    if L['view'] == view and all(_in_poly(X, Z, ring) for X, Z in wpts):
                        use = None if L['material'] == 'glow' else tree_raised   # already glowing: no overlay
                        break
            if use is None:
                continue
            for x, y in poly:
                Z = (v['h'] - y) * s
                if view == 'front':
                    X, Y = (cx - x) * s, 0.0
                elif view == 'back':
                    X, Y = (x - cx) * s, 0.0
                else:
                    X, Y = 0.0, (x - cx) * s
                origin = Vector((X, Y, Z)) - d * 5.0
                hit = use.ray_cast(origin, d, 10.0)
                if hit[0] is None:
                    verts = None
                    break
                verts.append(hit[0] - d * 0.002)
            if not verts or len(verts) < 3:
                continue
            spread = max(v.dot(d) for v in verts) - min(v.dot(d) for v in verts)
            if spread > float(src.get('glow_max_spread_m', 0.04)):
                # the outline's rays landed on surfaces at different depths (an edge strip seen from the side): laid
                # flat it becomes a shard sticking out of the body (ref round 3); the strip stays painted in the atlas
                skipped_glow += 1
                continue
            if view == 'left':
                verts = list(reversed(verts))
            bv = [bm.verts.new(co) for co in verts]
            try:
                face = bm.faces.new(bv)
            except ValueError:
                continue
            face.normal_update()
            if face.normal.dot(-d) < 0:
                face.normal_flip()
            res = bmesh.ops.triangulate(bm, faces=[face], quad_method='BEAUTY', ngon_method='EAR_CLIP')
            for tf in res['faces']:
                tf.material_index = 1
                for loop in tf.loops:
                    co = loop.vert.co
                    loop[uvb].uv = _uv(maps, 'right' if view == 'left' else view, co.x, co.y, co.z)
            added += 1
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(35))
    A.name = me.name = spec['name']
    A['propkit_relief'] = json.dumps({'layers': len(layers), 'raised': [L['name'] for L, _ in raised if not L.get('mirror_of')],
                                      'recessed': [L['name'] for L, _ in recesses if not L.get('mirror_of')],
                                      'mirrored': [L['mirror_of'] for L, _ in raised + recesses if L.get('mirror_of')]})
    print('TURNAROUND', A.name, 'tris', tris_of(me), 'glow pieces', added, 'skipped (not on one surface)', skipped_glow, 'raised', len(raised), 'recessed', len(recesses), 'size', tuple(round(x, 3) for x in A.dimensions))
    return A

def build_procedural(spec):
    """Run the builder script with kitlib (ref). Returns the High object and builder-made LOD objects."""
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import kitlib
    src = spec['source']
    sp = importlib.util.spec_from_file_location('kit_builder', src['script'])
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    kit = kitlib.Kit(spec['name'])
    res = mod.build(src.get('piece'), src.get('args', {}), kit) or kit
    ao = bool(spec.get('ao'))   # ref: bake corner ambient occlusion into Color 1
    o = res.to_object(spec['name'], ao=ao)
    order = [m.name[4:] for m in o.data.materials]
    lods = [k.to_object('%s_lod%d' % (spec['name'], i + 1), order=order, ao=ao) for i, k in enumerate(res.lods)]
    print('PROCEDURAL', spec['name'], 'tris', tris_of(o.data), 'materials', order, 'boxes', len(res.boxes),
          'lods', [tris_of(l.data) for l in lods], 'size', tuple(round(x, 3) for x in o.dimensions))
    return o, lods


def kit_facts(o, kit):
    """Grid facts for kit_gate.py: bounds, vertices on each connect plane (mm), and solid sample points just inside
    each seam (ray parity on the High mesh, 5 cm grid) that collision must cover."""
    from mathutils.bvhtree import BVHTree
    me = o.data
    lo, hi = mesh_bounds(me)
    sx, sy = kit['size'][0], kit['size'][1]
    # ray parity per closed island: stacked solids that share a face (a floor's base and its tile layer) would make a
    # whole-mesh parity count the shared face once or twice depending on the ray (ref: IoU 0.33 on a plain floor)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen, islands = set(), []
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        stack, isl = [f0], []
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        vids = sorted({v.index for f in isl for v in f.verts})
        remap = {vi: i for i, vi in enumerate(vids)}
        pts = [bm.verts[vi].co.copy() for vi in vids]
        tree = BVHTree.FromPolygons(pts, [[remap[v.index] for v in f.verts] for f in isl])
        blo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        bhi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        islands.append((tree, blo, bhi))
    bm.free()
    dirs = (Vector((0, 0, 1)), Vector((0.0123, 1, 0.031)).normalized(), Vector((1, 0.0171, 0.023)).normalized())
    def parity(tree, p, d):
        n, q = 0, p.copy()
        for _ in range(64):
            h = tree.ray_cast(q, d, 1000.0)
            if h[0] is None:
                break
            n += 1
            q = h[0] + d * 1e-4
        return n % 2
    def inside(p):
        for tree, blo, bhi in islands:
            if all(blo[i] - 1e-4 <= p[i] <= bhi[i] + 1e-4 for i in range(3)) and sum(parity(tree, p, d) for d in dirs) >= 2:
                return True
        return False
    faces, seams = {}, {}
    for c in kit.get('connect', []):
        ax = 0 if c[1] == 'x' else 1
        sign = 1 if c[0] == '+' else -1
        plane = sign * (sx if ax == 0 else sy) / 2.0
        other = 1 - ax
        faces[c] = sorted({(round(v.co[other], 3), round(v.co.z, 3)) for v in me.vertices if abs(v.co[ax] - plane) < 0.001})
        pts = []
        step = 0.05   # an absolute grid (cell centres at k*5 cm + 2.5 cm), so faces of different pieces compare cell by cell
        ia0, ia1 = math.floor(lo[other] / step), math.ceil(hi[other] / step)
        iz0, iz1 = math.floor(lo.z / step), math.ceil(hi.z / step)
        for i in range(ia0, ia1):
            for j in range(iz0, iz1):
                a = (i + 0.5) * step
                z = (j + 0.5) * step
                q = Vector((0, 0, z))
                q[ax] = plane - sign * 0.01
                q[other] = a
                if inside(q):
                    pts.append([round(q.x, 3), round(q.y, 3), round(q.z, 3)])
        seams[c] = pts
    return {'size': [sx, sy], 'connect': kit.get('connect', []), 'profile': kit.get('profile'),
            'bounds': [[round(x, 4) for x in lo], [round(x, 4) for x in hi]], 'faces': faces, 'seam_solid': seams,
            'boxes': json.loads(o.get('propkit_boxes', '[]'))}


def texel_density(me, tex_px):
    """Texture pixels per metre per material: sqrt(UV area / world area) * texture side (ref kit check)."""
    uvl = me.uv_layers.get('UVMap 0') or me.uv_layers.active
    out = {}
    for i in range(len(me.materials)):
        ua = wa = 0.0
        for p in me.polygons:
            if p.material_index != i or p.area < 1e-8:
                continue
            uv = [uvl.data[li].uv for li in p.loop_indices]
            # shoelace: exact for the non-convex n-gons a boolean leaves (a per-triangle fan with abs over-counts them)
            ua += abs(sum(uv[k].x * uv[(k + 1) % len(uv)].y - uv[(k + 1) % len(uv)].x * uv[k].y for k in range(len(uv)))) / 2
            wa += p.area
        if wa > 0 and tex_px.get(i):
            out[i] = round(math.sqrt(ua / wa) * tex_px[i], 1)
    return out

# ------------------------------------------------------------------------------------------------ prep


def normalize(o, spec):
    me = o.data
    yaw = float(spec['source'].get('yaw_deg', 0.0))
    if yaw:
        me.transform(Matrix.Rotation(math.radians(yaw), 4, 'Z'))
    lo, hi = mesh_bounds(me)
    s = float(spec['height_m']) / (hi.z - lo.z) if spec.get('height_m') else 1.0
    S = Matrix.Scale(s, 4)
    if spec.get('size_m'):   # ref: exact box (x, y, z) for modular pieces that must line up, e.g. a container row
        S = Matrix.Diagonal([float(t) / (h - l) for t, h, l in zip(spec['size_m'], hi, lo)] + [1.0])
    me.transform(S @ Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)))
    me.update()
    o.location = (0, 0, 0)
    o.rotation_euler = (0, 0, 0)
    o.scale = (1, 1, 1)
    o.name = me.name = spec['name']


def decimate(o, max_tris):
    t = tris_of(o.data)
    if t <= max_tris:
        return t
    ratio = max_tris / t * 0.98
    # build 13: the collapse merged vertices across material borders (a dark plinth band stretched up the wall as big
    # triangles in the far LODs): vertices on a material border are left out of the decimation vertex group, so borders stay put
    me = o.data; vmats = {}
    for poly in me.polygons:
        for vi in poly.vertices: vmats.setdefault(vi, set()).add(poly.material_index)
    inner = [vi for vi, ms in vmats.items() if len(ms) == 1]
    vg = o.vertex_groups.new(name='decimate_inner'); vg.add(inner, 1.0, 'REPLACE')
    mod = o.modifiers.new('budget', 'DECIMATE')
    mod.ratio = ratio; mod.vertex_group = vg.name
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=mod.name)
    g_ = o.vertex_groups.get('decimate_inner')
    if g_ is not None: o.vertex_groups.remove(g_)
    drop_degenerate(o.data)
    # the collapse loses the sharp-edge flags: flat walls came out pillow-shaded at Medium/Low (build 12: 45-67 deg normal error, saw-tooth from 70 m)
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(5.0))   # 5 not the kit 35: the collapse bends flat faces (15 left 3.1 % of the Low rampart over 20 deg); a far LOD may facet a curve, never pillow a wall
    return tris_of(o.data)


def drop_degenerate(me, min_area=1e-10):
    """Triangulate after decimation, then drop zero-area, repeated-vertex and coincident duplicate triangles. Decimation
    leaves n-gons whose boundary doubles back on itself (thin slats at the Low LOD, ~15 %); the exporter fans them into
    degenerate and duplicate triangles that CodeWalker counts and the Sollumz importer silently drops (ref bench:
    Low LOD 286 vs 268). Done here, every reader sees the same triangles."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    seen, bad = set(), []
    for f in bm.faces:
        key = tuple(sorted(tuple(round(c, 5) for c in v.co) for v in f.verts))
        if f.calc_area() < min_area or len({v.index for v in f.verts}) < len(f.verts) or key in seen:
            bad.append(f)
        seen.add(key)
    if bad:
        bmesh.ops.delete(bm, geom=bad, context='FACES')   # also removes edges and verts left unused
    bm.to_mesh(me)
    me.update()
    bm.free()
    return len(bad)


def find_image(m, socket_name):
    """Image texture feeding a Principled BSDF socket, through any chain of nodes."""
    if not m or not m.use_nodes:
        return None
    bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bsdf or socket_name not in bsdf.inputs or not bsdf.inputs[socket_name].is_linked:
        return None
    stack, seen = [bsdf.inputs[socket_name].links[0].from_node], set()
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        if n.type == 'TEX_IMAGE' and n.image:
            return n.image
        for i in n.inputs:
            for l in i.links:
                stack.append(l.from_node)
    return None


def save_png(img, path, max_side):
    w, h = img.size
    if max(w, h) > max_side:
        k = max_side / max(w, h)
        img.scale(max(4, int(w * k)), max(4, int(h * k)))
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()


def solid_png(rgba, path):
    img = bpy.data.images.new(os.path.basename(path), 8, 8, alpha=False)
    img.pixels = list(rgba) * 64
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()


def prep(spec_path):
    spec = load_spec(spec_path)
    out = spec['out']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    enable_sollumz()
    src = spec['source']
    relief_info = None
    built_lods = []
    if src['type'] == 'turnaround':
        o = build_turnaround(spec)
        relief_info = json.loads(o.get('propkit_relief', '{}'))
        normalize(o, dict(spec, height_m=None, source=dict(src, yaw_deg=0)))
    elif src['type'] == 'procedural':
        o, built_lods = build_procedural(spec)
    else:
        o = import_file(src['path'])
        normalize(o, spec)
    # a procedural piece is never decimated: collapsing edges would move its grid faces (lint reports the budget)
    if src['type'] == 'procedural':   # booleans leave n-gons that fan into degenerate triangles (ref arch: 1036 vs 1020)
        for ob in [o] + built_lods:   # slivers under 1 mm2 too: the Sollumz importer drops them, CodeWalker counts them
            print('DEGENERATE dropped', ob.name, drop_degenerate(ob.data, min_area=1e-6))
    tris = tris_of(o.data) if src['type'] == 'procedural' else decimate(o, int(spec['max_tris']))
    me = o.data
    if src['type'] != 'procedural':   # ref: collapsing edges moves the box (Tripo GLBs: min z -0.009..-0.031): origin back to base centre
        lo = [min(v.co[k] for v in me.vertices) for k in range(3)]; hi = [max(v.co[k] for v in me.vertices) for k in range(3)]
        d = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])
        for v in me.vertices:
            v.co = (v.co[0] - d[0], v.co[1] - d[1], v.co[2] - d[2])
    lod_info = [{'object': l.name, 'tris': tris_of(l.data), 'from': 'builder'} for l in built_lods]
    for i, r in enumerate([] if built_lods else (spec.get('lods') or [])):
        c = o.copy()
        c.data = o.data.copy()
        c.name = c.data.name = '%s_lod%d' % (spec['name'], i + 1)
        bpy.context.scene.collection.objects.link(c)
        lod_info.append({'object': c.name, 'tris': decimate(c, max(12, int(tris * float(r))))})
        # collapse moves boundary verts outward (ref: ground tile Med LOD 0.14 m past the tile, collision gate FAIL); a LOD never exceeds High's box
        lo = [min(v.co[k] for v in me.vertices) for k in range(3)]; hi = [max(v.co[k] for v in me.vertices) for k in range(3)]
        for v in c.data.vertices:
            v.co = [min(max(v.co[k], lo[k]), hi[k]) for k in range(3)]
    if not me.uv_layers:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(island_margin=0.01)
        bpy.ops.object.mode_set(mode='OBJECT')
    tex_dir = os.path.join(out, 'tex')
    os.makedirs(tex_dir, exist_ok=True)
    mats, by_image = [], {}
    for i, m in enumerate(me.materials):
        glow = bool(m.get('propkit_glow')) if m else False
        if m and m.use_nodes and not glow:
            b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if b and 'Emission Strength' in b.inputs and b.inputs['Emission Strength'].default_value > 0.5 and \
                    (b.inputs['Emission Color'].is_linked or max(b.inputs['Emission Color'].default_value[:3]) > 0.3):
                glow = True
        img = find_image(m, 'Base Color')
        tex_name = None
        if img is not None:
            key = img.name
            if key not in by_image:
                if spec.get('txd'):   # ref shared dictionary: one name per kit material, the same in every piece
                    tex_name = ('%s_%s' % (spec['txd'], m.name[4:] if m.name.startswith('kit_') else len(by_image))).lower()
                else:
                    tex_name = '%s_%d' % (spec['name'], len(by_image))
                save_png(img, os.path.join(tex_dir, tex_name + '.png'), int(spec['texture_max']))
                by_image[key] = tex_name
            tex_name = by_image[key]
        else:
            col = (0.6, 0.6, 0.6, 1.0)
            if m and m.use_nodes:
                b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
                if b:
                    col = tuple(b.inputs['Base Color'].default_value)
            elif m:
                col = tuple(m.diffuse_color)
            tex_name = '%s_c%d' % (spec['name'], i)
            solid_png(col, os.path.join(tex_dir, tex_name + '.png'))
        entry = {'index': i, 'source': m.name if m else None, 'shader': 'emissive.sps' if glow else 'default.sps',
                 'texture': tex_name, 'faces': sum(1 for p in me.polygons if p.material_index == i)}
        pbr = spec.get('pbr')
        if pbr and not glow:
            nimg = find_image(m, 'Normal') if pbr.get('normal') == 'file' else None
            if pbr.get('normal') == 'auto' or nimg is not None:
                entry['shader'] = 'normal_spec.sps'
                entry['bumpiness'] = float(pbr.get('bumpiness', 1.0))
                entry['normal'] = tex_name + '_n'
                if nimg is not None:
                    save_png(nimg, os.path.join(tex_dir, entry['normal'] + '.src.png'), int(spec['texture_max']))
                    entry['normal_from'] = 'file'
                    entry['normal_flip_g'] = pbr.get('source_convention', 'gl') == 'gl'
                else:
                    entry['normal_from'] = 'auto'
                    entry['normal_strength'] = float(pbr.get('strength', 2.0))
                    if pbr.get('mode'):
                        entry['normal_mode'] = pbr['mode']
                entry['spec'] = tex_name + '_s'
                rimg = find_image(m, 'Roughness') if pbr.get('spec', 'auto') == 'auto' else None
                if rimg is not None:
                    save_png(rimg, os.path.join(tex_dir, entry['spec'] + '.src.png'), int(spec['texture_max']))
                    entry['spec_from'] = 'roughness'
                else:
                    entry['spec_from'] = 'brightness'
        if m and not glow and 'normal' in entry:   # ref: kitlib material(shader=, params=, env=)
            if m.get('propkit_shader'):
                entry['shader'] = m['propkit_shader']
            if m.get('propkit_env') and entry['shader'].endswith('reflect.sps'):
                entry['env'] = tex_name + '_e'
                shutil.copyfile(m['propkit_env'], os.path.join(tex_dir, entry['env'] + '.png'))
            if m.get('propkit_params'):
                entry['params'] = json.loads(m['propkit_params'])
        mats.append(entry)
    if not mats:
        tex_name = spec['name'] + '_c0'
        solid_png((0.6, 0.6, 0.6, 1), os.path.join(tex_dir, tex_name + '.png'))
        mats.append({'index': 0, 'source': None, 'shader': 'default.sps', 'texture': tex_name})
    lo, hi = mesh_bounds(me)
    tex_px = {}
    for mt in mats:
        pth = os.path.join(tex_dir, mt['texture'] + '.png')
        if mt['texture'] and not mt['texture'].split('_')[-1].startswith('c') and os.path.exists(pth):
            im = bpy.data.images.load(pth, check_existing=False)
            tex_px[mt['index']] = im.size[0]
            bpy.data.images.remove(im)
    manifest = {'name': spec['name'], 'tris': tris, 'size_m': [round(hi[i] - lo[i], 4) for i in range(3)],
                'texel_px_per_m': texel_density(me, tex_px),
                'builder_boxes': len(json.loads(o.get('propkit_boxes', '[]'))) if src['type'] == 'procedural' else None,
                'kit': kit_facts(o, spec['kit']) if spec.get('kit') else None,
                'materials': mats, 'texture_max': spec['texture_max'], 'normal_max': spec.get('normal_max'), 'lods': lod_info, 'relief': relief_info,
                'textures': sorted({m['texture'] for m in mats} | {m[k] for m in mats for k in ('normal', 'spec', 'env') if m.get(k)})}
    json.dump(manifest, open(os.path.join(out, 'prep.json'), 'w'), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'prep.blend'))
    print('PREP', json.dumps(manifest))

# ------------------------------------------------------------------------------------------------ lint + export


def dds_info(path):
    b = open(path, 'rb').read(128)
    if b[:4] != b'DDS ':
        return None
    h, w = struct.unpack('<II', b[12:20])
    mips = struct.unpack('<I', b[28:32])[0]
    return {'w': w, 'h': h, 'mips': mips, 'fourcc': b[84:88].decode('ascii', 'replace')}


def lint(o, spec, dds, manifest=None):
    """Every known trap as a check that must pass before export (see the prop-pipeline SKILL.md)."""
    me = o.data
    checks = []
    def ck(name, ok, detail=''):
        checks.append({'check': name, 'ok': bool(ok), 'detail': detail})
    ck('one model mesh', o.type == 'MESH')
    ck('triangle budget', tris_of(me) <= int(spec['max_tris']), '%d <= %d' % (tris_of(me), int(spec['max_tris'])))
    ck('UV layer named "UVMap 0" and only one', [l.name for l in me.uv_layers] == ['UVMap 0'], str([l.name for l in me.uv_layers]))
    ck('colour attribute "Color 1"', 'Color 1' in me.color_attributes, str([c.name for c in me.color_attributes]))
    lo, hi = mesh_bounds(me)
    if spec.get('origin') == 'pivot':
        ck('origin on hinge/axis pivot',
           lo.x - 0.15 <= 0.0 <= hi.x + 0.15 and lo.y - 0.15 <= 0.0 <= hi.y + 0.15 and lo.z - 0.15 <= 0.0 <= hi.z + 0.15,
           'bounds (%.3f, %.3f, %.3f)..(%.3f, %.3f, %.3f)' % (lo.x, lo.y, lo.z, hi.x, hi.y, hi.z))
    else:
        ck('origin at base centre', abs(lo.z) < 0.01 and abs((lo.x + hi.x) / 2) < 0.01 and abs((lo.y + hi.y) / 2) < 0.01,
           'min z %.3f, centre %.3f %.3f' % (lo.z, (lo.x + hi.x) / 2, (lo.y + hi.y) / 2))
    ck('no unapplied transform', o.location.length < 1e-6 and max(abs(x - 1) for x in o.scale) < 1e-6 and o.rotation_euler.to_quaternion().angle < 1e-6)
    for name, info in dds.items():
        ok = info is not None and info['w'] == info['h'] or (info and info['w'] & (info['w'] - 1) == 0 and info['h'] & (info['h'] - 1) == 0)
        ck('texture %s is DDS, power of two, with mips' % name,
           info is not None and ok and info['mips'] > 1 and info['w'] <= int(spec['texture_max']),
           json.dumps(info))
    ck('texture names unique and lowercase', all(n == n.lower() for n in dds) and len(set(dds)) == len(dds))
    if manifest:
        want = {m['index']: m.get('faces') for m in manifest['materials']}
        have = {i: sum(1 for p in me.polygons if p.material_index == i) for i in want}
        ck('faces per material kept from prep', all(want[i] is None or want[i] == have[i] for i in want), 'prep %s, now %s' % (want, have))
    return checks


def slab_boxes(me, slabs=10, merge_m=0.04):
    """Boxes that follow the outline: cut the mesh into height slabs, take each slab's X/Y extent (vertices inside it
    plus edge crossings of its planes), merge neighbours that differ by less than merge_m. Returns [(lo, hi)]."""
    lo, hi = mesh_bounds(me)
    H = hi.z - lo.z
    cuts = [lo.z + H * i / slabs for i in range(slabs + 1)]
    co = [v.co for v in me.vertices]
    out = []
    for k in range(slabs):
        z0, z1 = cuts[k], cuts[k + 1]
        pts = [c for c in co if z0 - 1e-6 <= c.z <= z1 + 1e-6]
        for e in me.edges:
            a, b = co[e.vertices[0]], co[e.vertices[1]]
            for z in (z0, z1):
                if (a.z - z) * (b.z - z) < 0:
                    pts.append(a.lerp(b, (z - a.z) / (b.z - a.z)))
        if not pts:
            continue
        box = (Vector((min(p.x for p in pts), min(p.y for p in pts), z0)), Vector((max(p.x for p in pts), max(p.y for p in pts), z1)))
        if out and all(abs(out[-1][j][i] - box[j][i]) < merge_m for j in (0, 1) for i in (0, 1)):
            p0, p1 = out[-1]
            out[-1] = (Vector((min(p0.x, box[0].x), min(p0.y, box[0].y), p0.z)), Vector((max(p1.x, box[1].x), max(p1.y, box[1].y), z1)))
        else:
            out.append(box)
    return out


def make_collision(drawable, me, name, mode='box', slabs=10, kit_boxes=None):
    from Sollumz.sollumz_properties import SollumType
    from Sollumz.tools.blenderhelper import create_empty_object
    from Sollumz.tools.boundhelper import create_bound_box, apply_flag_preset
    from Sollumz.ybn.collision_materials import collisionmats, create_collision_material_from_index
    comp = create_empty_object(SollumType.BOUND_COMPOSITE)
    comp.name = name + '.col'
    comp.parent = drawable
    idx = next(i for i, c in enumerate(collisionmats) if c.name == 'METAL_SOLID_MEDIUM')
    if mode == 'kit':
        # ref: an optional 4th value rz (deg) turns the box about Z after the X tilt (a stair on a diagonal face)
        boxes = [(Vector(b[0]), Vector(b[1]), b[2], b[3] if len(b) > 3 else 0.0) for b in kit_boxes]
    else:
        boxes = [(lo, hi, 0.0, 0.0) for lo, hi in (slab_boxes(me, slabs) if mode == 'boxes' else [mesh_bounds(me)])]
    assert boxes, 'collision "%s" has no boxes' % mode
    for n, (lo, hi, rx, rz) in enumerate(boxes):
        box = create_bound_box()
        box.name = '%s.col_box%d' % (name, n)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        size = hi - lo
        for v in bm.verts:  # centred mesh, placed by the object (an off-centre mesh exports a wrong centroid and sphere)
            v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z))
        bm.to_mesh(box.data)
        bm.free()
        box.location = (lo + hi) / 2
        if rx or rz:
            box.rotation_euler = (math.radians(rx), 0.0, math.radians(rz))   # stair ramp: tilted about X around its centre
        box.data.materials.clear()
        box.data.materials.append(create_collision_material_from_index(idx))
        box.parent = comp
        apply_flag_preset(box, 0)
    print('COLLISION', mode, 'boxes', len(boxes))
    return comp


def export(spec_path):
    spec = load_spec(spec_path)
    out = spec['out']
    manifest = json.load(open(os.path.join(out, 'prep.json'), encoding='utf-8'))
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out, 'prep.blend'))
    enable_sollumz()  # before the Sollumz imports: the add-on puts its own packages (szio) on the path when enabled
    from Sollumz.sollumz_properties import ArchetypeType, AssetType
    from Sollumz.tools.drawablehelper import convert_obj_to_drawable
    from Sollumz.ydr.shader_materials import create_shader
    o = bpy.data.objects[spec['name']]
    me = o.data
    tex_dir = os.path.join(out, 'tex')
    dds_imgs, dds = {}, {}
    for t in manifest['textures']:
        p = os.path.join(tex_dir, t + '.dds')
        dds[t] = dds_info(p) if os.path.exists(p) else None
        if dds[t]:
            im = bpy.data.images.load(p, check_existing=True)
            im.name = t
            dds_imgs[t] = im
    new_mats = []
    for mm in manifest['materials']:
        m = create_shader(mm['shader'])
        m.name = '%s_m%d' % (spec['name'], mm['index'])
        for node, key in (('DiffuseSampler', 'texture'), ('BumpSampler', 'normal'), ('SpecSampler', 'spec'), ('EnvironmentSampler', 'env')):
            t = m.node_tree.nodes.get(node)
            if t is not None and mm.get(key) in dds_imgs:
                t.image = dds_imgs[mm[key]]
                t.texture_properties.embedded = not spec.get('txd')   # ref: a shared .ytd carries them
                if key in ('normal', 'spec'):
                    t.image.colorspace_settings.name = 'Non-Color'
        for pn, pv in (mm.get('params') or {}).items():   # ref shader parameters (floats, or 3 for specMapIntMask)
            pnode = m.node_tree.nodes.get(pn)
            if pnode is not None:
                for pi, pval in enumerate(pv if isinstance(pv, (list, tuple)) else [pv]):
                    pnode.set(pi, float(pval))
        bp = m.node_tree.nodes.get('bumpiness')
        if bp is not None and 'bumpiness' in mm:
            bp.set(0, float(mm['bumpiness']))
        em = m.node_tree.nodes.get('emissiveMultiplier')
        if em is not None and mm['shader'].startswith('emissive'):
            em.set(0, float(spec['emissive']))
        new_mats.append(m)
    def game_ready(mesh):
        keep_idx = [p.material_index for p in mesh.polygons]   # materials.clear() resets every face to slot 0 (found ref)
        mesh.materials.clear()
        for m in new_mats:
            mesh.materials.append(m)
        for p, i in zip(mesh.polygons, keep_idx):
            p.material_index = i
        uv_keep = mesh.uv_layers.get('UVMap 0') or mesh.uv_layers.active
        uv_keep.name = 'UVMap 0'
        for lay in [l for l in mesh.uv_layers if l.name != 'UVMap 0']:
            mesh.uv_layers.remove(lay)
        ao_att = mesh.color_attributes.get('kit_ao')   # ref: corner AO baked by kitlib.bake_ao
        ao = [tuple(d.color) for d in ao_att.data] if ao_att else None
        for ca in list(mesh.color_attributes):
            mesh.color_attributes.remove(ca)
        col = mesh.color_attributes.new('Color 1', 'BYTE_COLOR', 'CORNER')
        for k, d in enumerate(col.data):
            d.color = ao[k] if ao else (1, 1, 1, 1)
    game_ready(me)
    lod_objs = [bpy.data.objects[l['object']] for l in manifest.get('lods', [])]
    for lo_o in lod_objs:
        game_ready(lo_o.data)
    checks = lint(o, spec, dds, manifest)
    json.dump(checks, open(os.path.join(out, 'lint.json'), 'w'), indent=1)
    bad = [c for c in checks if not c['ok']]
    for c in checks:
        print('LINT', 'ok  ' if c['ok'] else 'FAIL', c['check'], c['detail'])
    if bad:
        raise SystemExit('lint failed (%d): fix the source, see %s' % (len(bad), TRAP_REF))
    drawable = convert_obj_to_drawable(o)
    drawable.name = spec['name']
    if lod_objs:
        from Sollumz.sollumz_properties import LODLevel
        levels = [LODLevel.MEDIUM, LODLevel.LOW, LODLevel.VERYLOW]
        for lvl, lo_o in zip(levels, lod_objs):
            mesh = lo_o.data
            bpy.data.objects.remove(lo_o, do_unlink=True)
            o.sz_lods.get_lod(lvl).mesh = mesh
        dists = list(spec.get('lod_dists') or [30, 60, 120]) + [9998, 9998, 9998]
        dp = drawable.drawable_properties
        dp.lod_dist_high, dp.lod_dist_med, dp.lod_dist_low = float(dists[0]), float(dists[1]), float(dists[2])
        print('LODS', [(str(l), x['tris']) for l, x in zip(levels, manifest['lods'])], 'dists', dists[:3])
    if spec['collision'] in ('box', 'boxes', 'kit'):
        make_collision(drawable, me, spec['name'], spec['collision'], int(spec.get('collision_slabs', 10)),
                       json.loads(o.get('propkit_boxes', '[]')) or spec.get('collision_boxes') or [])
    stream, cw = os.path.join(out, 'stream'), os.path.join(out, 'cwxml')
    for d in (stream, cw):
        os.makedirs(d, exist_ok=True)
    bpy.ops.object.select_all(action='DESELECT')
    drawable.select_set(True)
    bpy.context.view_layer.objects.active = drawable
    for fmt, d in (('NATIVE', stream), ('CWXML', cw)):
        r = bpy.ops.sollumz.export_assets(directory=d + os.sep, direct_export=True, use_custom_settings=True,
                                          target_formats={fmt}, target_versions={'GEN8'}, limit_to_selected=True)
        print('EXPORT_YDR', fmt, r)
    sc = bpy.context.scene
    bpy.ops.sollumz.createytyp()
    yt = sc.ytyps[sc.ytyp_index]
    yt.name = spec['name']
    ar = yt.new_archetype(ArchetypeType.BASE)
    ar.name = spec['name']
    ar.asset = drawable
    ar.asset_type = AssetType.DRAWABLE
    ar.texture_dictionary = spec.get('txd') or ''   # ref: shared kit dictionary, else textures are embedded
    ar.physics_dictionary = ''
    ar.drawable_dictionary = ''
    ar.lod_dist = float(spec['lod_dist'])
    ar.hd_texture_dist = float(spec['lod_dist'])
    ar.flags.total = str(int(spec['flags']))
    for fmt, d in (('NATIVE', stream), ('CWXML', cw)):
        r = bpy.ops.sollumz.export_ytyp_io(directory=d + os.sep, use_custom_settings=True, target_formats={fmt}, target_versions={'GEN8'})
        print('EXPORT_YTYP', fmt, r)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'export.blend'))
    if spec.get('txd'):   # ref: read-back copies (Sollumz looks for <stream>/<name>/<texture>.dds); not shipped
        rb_dir = os.path.join(stream, spec['name'])
        os.makedirs(rb_dir, exist_ok=True)
        for t in manifest['textures']:
            shutil.copyfile(os.path.join(tex_dir, t + '.dds'), os.path.join(rb_dir, t + '.dds'))
    for f in (spec['name'] + '.ydr', spec['name'] + '.ytyp'):
        p = os.path.join(stream, f)
        assert os.path.exists(p), 'export did not write ' + p
        print('WROTE', p, os.path.getsize(p))


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    if not a or a[0] not in ('prep', 'export'):
        raise SystemExit(__doc__)
    (prep if a[0] == 'prep' else export)(os.path.abspath(a[1]))


if __name__ == '__main__':
    main()
