"""kitlib: procedural modelling helpers for the `procedural` source of propkit.py (ref). Runs inside Blender.

A builder script (any .py) defines

    def build(piece, args, kit):          # piece = spec.source.piece, args = spec.source.args, kit = kitlib.Kit
        kit.box((-2, -0.2, 0), (2, 0.2, 4), 'plaster', bevel=0.02)
        kit.collide((-2, -0.2, 0), (2, 0.2, 4))
        return kit                        # or None: the kit passed in is used

and propkit turns the kit into the prop mesh (one object, materials in the order they were first used). Geometry tools:

  box(lo, hi, mat, bevel=0, segs=1)            bevelled box between two corners
  prism(outline_xz, y0, y1, mat, bevel=0)      outline in (x, z) extruded along y (arches, mouldings seen side-on)
  lathe(profile_rz, mat, segs=16, at=(0,0,0))  profile [(r, z)] spun around Z (columns, balusters, basins, domes);
                                               r = 0 at the ends closes the cap
  sweep(profile_ab, path_xyz, mat, closed=False)  profile [(a, b)] (a = outward, b = up) swept along a path
                                               (cornices, ring beams, rails, arcs)
  instance(other, matrix) / array(fn, n, step) / radial(fn, n, radius)   copies of a sub-kit
  cut(cutter_kit_or_fn)                        boolean difference (Blender EXACT solver): window and arch openings
  logo(png, width, depth, mat, at, axis='Y')   the real logo file's alpha traced and extruded (needs python + cv2)
  collide(lo, hi, rx_deg=0)                    a collision box (axis-aligned; rx tilts it about X for stair ramps)
  curve(points, per=4)                         module function: a profile with smooth runs, (r, z) = corner, (r, z, 1) =
                                               on a smooth curve (Catmull-Rom between neighbouring smooth points)

ref additions: lathe(..., uv='auto', seg_mats=[key per profile segment], flat='planar'|'same') maps a round piece
with cylindrical UVs (u = angle with an integer number of repeats round the piece so the seam closes, v = distance
along the profile) instead of box projection (stripes on domes); a closed sweep (ring beam) gets ring UVs (angle, height
or radius). Flat faces of a lathe keep planar UVs unless flat='same'. Small round parts (circumference < 0.75 tile) stay
box projected so their texel density stays right. Materials may carry a shader name, shader parameters and an
environment image (a *_reflect shader: gold, water); to_object(ao=True) bakes corner ambient occlusion (ground at z = 0
counts) into the 'kit_ao' colour attribute, which propkit writes to 'Color 1'.

Materials (`material(key, ...)` once per builder, before use): a Poly Haven set {diffuse, normal, rough} or a solid
colour; `tile_m` is the size of one texture repeat in metres. Every face gets box-projected UVs in WORLD metres / tile_m,
so pieces placed on a grid that is a multiple of tile_m continue the pattern across seams and every piece of a kit has
the same texel density (kit_gate.py checks both). Front = +Y, origin = centre of the base (propkit's lint).
"""
import math
import os
import json
import subprocess
import shutil

import bmesh
import bpy
from mathutils import Matrix, Vector

MATS = {}   # key -> dict(files, tile_m, colour, glow)


def material(key, diffuse=None, normal=None, rough=None, tile_m=1.0, colour=(0.8, 0.8, 0.8, 1.0), glow=False, emit=1.5,
             tint=None, contrast=1.0, shader=None, params=None, env=None):
    """tint (r, g, b, 0-1) recolours the diffuse map: its luminance variation around the mean is kept (scaled by
    contrast) on top of the tint, so a grey plaster or beige stone becomes white stone with the same detail (ref).
    shader: game shader name (default normal_spec.sps / default.sps by the pipeline); `normal_spec_reflect.sps` plus env =
    environment image path is how the game draws its gold bars (ref: reflectivePower 1.2, specularFalloffMult 180,
    specularFresnel 0.98, white spec map, a gold-tinted environment map). params: {"specularFalloffMult": 180, ...}
    shader parameter overrides (floats, or a 3-list for specMapIntMask)."""
    MATS[key] = dict(diffuse=diffuse, normal=normal, rough=rough, tile_m=float(tile_m), colour=tuple(colour), glow=glow, emit=emit,
                     tint=tuple(tint) if tint else None, contrast=float(contrast), shader=shader, params=dict(params or {}), env=env)


def _tinted(path, tint, contrast):
    import numpy as np
    name = 'tint_%s_%d_%d_%d_%d' % (os.path.splitext(os.path.basename(path))[0], *(int(c * 100) for c in tint[:3]), int(contrast * 100))
    if name in bpy.data.images:
        return bpy.data.images[name]
    src = bpy.data.images.load(path, check_existing=True)
    w, h = src.size
    px = np.empty(w * h * 4, dtype=np.float32)
    src.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    lum = px[:, :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    k = 1.0 + (lum / max(float(lum.mean()), 1e-4) - 1.0) * contrast
    out = np.clip(np.outer(k, np.array(tint[:3], dtype=np.float32)), 0, 1)
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.pixels.foreach_set(np.concatenate([out, np.ones((len(out), 1), np.float32)], axis=1).ravel())
    img.use_fake_user = True
    return img


def _bl_material(key):
    spec = MATS[key]
    m = bpy.data.materials.get('kit_' + key)
    if m:
        return m
    m = bpy.data.materials.new('kit_' + key)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = spec['colour']
    def tex(path, colour_space):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(path, check_existing=True)
        if colour_space:
            t.image.colorspace_settings.name = colour_space
        return t
    if spec['diffuse'] and spec['tint']:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = _tinted(spec['diffuse'], spec['tint'], spec['contrast'])
        nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    elif spec['diffuse']:
        nt.links.new(tex(spec['diffuse'], None).outputs['Color'], b.inputs['Base Color'])
    if spec['normal']:
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(tex(spec['normal'], 'Non-Color').outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    if spec['rough']:
        nt.links.new(tex(spec['rough'], 'Non-Color').outputs['Color'], b.inputs['Roughness'])
    if spec['glow']:
        b.inputs['Emission Color'].default_value = spec['colour']
        b.inputs['Emission Strength'].default_value = spec['emit']
        m['propkit_glow'] = 1
    m['propkit_tile_m'] = spec['tile_m']
    if spec.get('shader'):
        m['propkit_shader'] = spec['shader']
    if spec.get('params'):
        m['propkit_params'] = json.dumps(spec['params'])
    if spec.get('env'):
        m['propkit_env'] = spec['env']
    return m


def curve(points, per=4):
    """Profile with smooth runs: (r, z) is a sharp corner, (r, z, 1) belongs to a smooth curve. A segment whose two ends
    are both smooth is replaced by `per` pieces of a Catmull-Rom spline through the neighbouring points (a run's ends
    use themselves as the outer control point, so a smooth run never bulges into the corner next to it)."""
    P = [(p[0], p[1]) for p in points]
    F = [len(p) > 2 and bool(p[2]) for p in points]
    out = [P[0]]
    for i in range(len(P) - 1):
        if F[i] and F[i + 1]:
            p1, p2 = P[i], P[i + 1]
            p0 = P[i - 1] if i > 0 and F[i - 1] else p1
            p3 = P[i + 2] if i + 2 < len(P) and F[i + 2] else p2
            for k in range(1, per):
                t = k / per
                t2, t3 = t * t, t * t * t
                out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                        + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
        out.append(P[i + 1])
    return out


def _wrap_near(a, ref):
    return ref + (a - ref + math.pi) % (2 * math.pi) - math.pi


class Kit:
    def __init__(self, name='kit'):
        self.name = name
        self.bm = bmesh.new()
        self.mat_keys = []
        self.boxes = []
        self.lods = []        # optional builder-made LOD kits (High first is self); propkit uses them instead of decimating
        self.mlay = self.bm.faces.layers.int.new('kit_mat')
        self.ulay = self.bm.faces.layers.int.new('kit_uv')   # 0 = box projection, n = self.uvmodes[n - 1]
        self.uvmodes = []

    # ---------------------------------------------------------------- helpers
    def _mi(self, key):
        assert key in MATS, 'material %r not declared with kitlib.material()' % key
        if key not in self.mat_keys:
            self.mat_keys.append(key)
        return key

    def _tag(self, faces, key):
        lay = self.bm.faces.layers.int.get('kit_mat')   # fetch again: adding layers can leave old handles stale
        k = MATS_INDEX(key)
        for f in faces:
            f[lay] = k

    def _merge(self, bm2, key=None, matrix=None):
        """Copy bm2 into self.bm (optionally transformed); faces take key or keep bm2's own kit_mat."""
        me = bpy.data.meshes.new('tmp')
        bm2.to_mesh(me)
        if matrix is not None:
            me.transform(matrix)
        n0 = len(self.bm.faces)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        self.bm.faces.ensure_lookup_table()
        new = [self.bm.faces[i] for i in range(n0, len(self.bm.faces))]
        if key is not None:
            self._tag(new, self._mi(key))
        return new

    # ---------------------------------------------------------------- primitives
    def box(self, lo, hi, mat, bevel=0.0, segs=1):
        lo, hi = Vector(lo), Vector(hi)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        size = hi - lo
        for v in bm.verts:
            v.co = Vector(((v.co.x + 0.5) * size.x + lo.x, (v.co.y + 0.5) * size.y + lo.y, (v.co.z + 0.5) * size.z + lo.z))
        if bevel > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45), segments=segs, affect='EDGES', profile=0.5)
        self._merge(bm, mat)
        bm.free()
        return self

    def prism(self, outline_xz, y0, y1, mat, bevel=0.0):
        bm = bmesh.new()
        lo = [bm.verts.new((x, y0, z)) for x, z in outline_xz]
        hi = [bm.verts.new((x, y1, z)) for x, z in outline_xz]
        n = len(outline_xz)
        bm.faces.new(lo)
        bm.faces.new(list(reversed(hi)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel > 0:
            edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(30)]
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect='EDGES', profile=0.5)
        self._merge(bm, mat)
        bm.free()
        return self

    def lathe(self, profile_rz, mat, segs=16, at=(0, 0, 0), uv='auto', seg_mats=None, flat='planar'):
        """seg_mats: material key per profile segment (len(profile) - 1), None = mat. uv: 'auto' (cylindrical when the
        piece is big enough), 'cyl' or 'box'. flat: 'planar' (faces that point up keep top-down box UVs) or 'same'."""
        self._mi(mat)
        keys = [mat] * (len(profile_rz) - 1)
        if seg_mats:
            assert len(seg_mats) == len(keys), 'seg_mats needs one key per profile segment'
            keys = [k or mat for k in seg_mats]
            for k in keys:
                self._mi(k)
        bm = bmesh.new()
        ml = bm.faces.layers.int.new('kit_mat')
        ul = bm.faces.layers.int.new('kit_uv')
        rings = []
        for r, z in profile_rz:
            if r <= 1e-6:
                rings.append([bm.verts.new((at[0], at[1], at[2] + z))])
            else:
                rings.append([bm.verts.new((at[0] + r * math.cos(2 * math.pi * k / segs), at[1] + r * math.sin(2 * math.pi * k / segs), at[2] + z))
                              for k in range(segs)])
        mode = None
        if uv in ('auto', 'cyl'):
            wsum = rsum = 0.0
            prof, sacc = [], 0.0
            for i, (r, z) in enumerate(profile_rz):
                if i:
                    r0, z0 = profile_rz[i - 1]
                    sacc += math.hypot(r - r0, z - z0)
                    wsum += math.hypot(r - r0, z - z0) * (r + r0) / 2
                    rsum += math.hypot(r - r0, z - z0) * ((r + r0) / 2) ** 2
                prof.append((r, z, sacc))
            rref = rsum / wsum if wsum > 0 else 0.0
            tile = MATS[mat]['tile_m']
            circ = 2 * math.pi * rref
            if uv == 'cyl' or circ >= 0.75 * tile:
                mode = {'kind': 'lathe', 'c': (at[0], at[1]), 'z0': at[2], 'N': max(1, int(round(circ / tile))), 'prof': prof, 'flat': flat}
                self.uvmodes.append(mode)
        uidx = len(self.uvmodes) if mode else 0
        for si, (a, b) in enumerate(zip(rings, rings[1:])):
            if len(a) == 1 and len(b) == 1:
                continue
            ki = MATS_INDEX(keys[si])
            for k in range(segs):
                k2 = (k + 1) % segs
                if len(a) == 1:
                    f = bm.faces.new((a[0], b[k], b[k2]))
                elif len(b) == 1:
                    f = bm.faces.new((a[k], b[0], a[k2]))
                else:
                    f = bm.faces.new((a[k], a[k2], b[k2], b[k]))
                f[ml], f[ul] = ki, uidx
        if len(rings[0]) > 1:
            f = bm.faces.new(list(reversed(rings[0])))
            f[ml], f[ul] = MATS_INDEX(keys[0]), uidx
        if len(rings[-1]) > 1:
            f = bm.faces.new(rings[-1])
            f[ml], f[ul] = MATS_INDEX(keys[-1]), uidx
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        self._merge(bm, None)
        bm.free()
        return self

    def sweep(self, profile_ab, path_xyz, mat, closed=False, uv='auto'):
        """Profile (a outward from the path's left-hand normal, b up) along a path in any direction (mostly level).
        A closed round path (a ring beam) gets ring UVs (uv='auto'/'ring'): angle round the ring, height on vertical faces,
        distance from the axis on level ones; uv='box' keeps box projection."""
        pts = [Vector(p) for p in path_xyz]
        n = len(pts)
        self._mi(mat)
        bm = bmesh.new()
        ml = bm.faces.layers.int.new('kit_mat')
        ul = bm.faces.layers.int.new('kit_uv')
        rings = []
        for i, p in enumerate(pts):
            if closed:
                t = (pts[(i + 1) % n] - pts[(i - 1) % n])
            else:
                t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            t.z = 0
            t.normalize()
            side = Vector((t.y, -t.x, 0))   # right-hand side of travel = outward for a counter-clockwise path
            # mitre: scale the side vector so the profile keeps its width at corners
            if closed or 0 < i < n - 1:
                t0 = pts[i] - pts[(i - 1) % n]; t0.z = 0; t0.normalize()
                s0 = Vector((t0.y, -t0.x, 0))
                c = max(0.3, s0.dot(side))
                side = side / c
            rings.append([bm.verts.new(p + side * a + Vector((0, 0, b))) for a, b in profile_ab])
        m = len(profile_ab)
        segs = n if closed else n - 1
        for i in range(segs):
            r0, r1 = rings[i], rings[(i + 1) % n]
            for k in range(m):
                k2 = (k + 1) % m
                try:
                    bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
                except ValueError:
                    pass
        if not closed:
            bm.faces.new(rings[0])
            bm.faces.new(list(reversed(rings[-1])))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ki, ui = MATS_INDEX(mat), 0
        if closed and uv in ('auto', 'ring'):
            cx = sum(p.x for p in pts) / n
            cy = sum(p.y for p in pts) / n
            rm = sum(math.hypot(p.x - cx, p.y - cy) for p in pts) / n
            tile = MATS[mat]['tile_m']
            if uv == 'ring' or 2 * math.pi * rm >= 0.75 * tile:
                self.uvmodes.append({'kind': 'ring', 'c': (cx, cy), 'N': max(1, int(round(2 * math.pi * rm / tile)))})
                ui = len(self.uvmodes)
        for f in bm.faces:
            f[ml], f[ul] = ki, ui
        self._merge(bm, None)
        bm.free()
        return self

    def instance(self, other, matrix):
        off = len(self.uvmodes)
        new = self._merge(other.bm, None, matrix)
        ul = self.bm.faces.layers.int.get('kit_uv')
        for f in new:   # the other kit's UV modes move with the instance (centre transformed, index shifted)
            if f[ul] > 0:
                f[ul] += off
        for m in other.uvmodes:
            m2 = dict(m)
            c = matrix @ Vector((m['c'][0], m['c'][1], 0.0))
            m2['c'] = (c.x, c.y)
            m2['z0'] = m.get('z0', 0.0) + matrix.translation.z
            self.uvmodes.append(m2)
        for k in other.mat_keys:
            self._mi(k)
        flip = matrix[1][1] < 0   # turned 180 degrees about Z: a ramp's tilt about X changes sign
        for lo, hi, rx in other.boxes:
            assert not rx or abs(abs(matrix[1][1]) - 1) < 1e-6, 'a tilted box only survives moves and 180-degree turns about Z'
            rx = -rx if flip else rx
            c = [matrix @ Vector(p) for p in ((lo[0], lo[1], lo[2]), (hi[0], hi[1], hi[2]))]
            self.boxes.append(((min(c[0].x, c[1].x), min(c[0].y, c[1].y), min(c[0].z, c[1].z)),
                               (max(c[0].x, c[1].x), max(c[0].y, c[1].y), max(c[0].z, c[1].z)), rx))
        return self

    def array(self, fn, count, step):
        """fn(kit) builds one element at the origin; count copies moved by step (x, y, z)."""
        k = Kit('el')
        fn(k)
        for i in range(count):
            self.instance(k, Matrix.Translation(Vector(step) * i))
        k.free()
        return self

    def radial(self, fn, count, radius, z=0.0, face_out=True, phase_deg=0.0):
        k = Kit('el')
        fn(k)
        for i in range(count):
            a = math.radians(phase_deg) + 2 * math.pi * i / count
            rot = Matrix.Rotation(a - math.pi / 2 if face_out else 0.0, 4, 'Z')
            self.instance(k, Matrix.Translation((radius * math.cos(a), radius * math.sin(a), z)) @ rot)
        k.free()
        return self

    def cut(self, cutter):
        """Boolean difference. cutter: a Kit or fn(kit). Faces made by the cut take the cutter's material."""
        if callable(cutter):
            c = Kit('cut')
            cutter(c)
        else:
            c = cutter
        a_obj = self._as_object('kit_a')
        c_obj = c._as_object('kit_c')
        mod = a_obj.modifiers.new('cut', 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = c_obj
        solvers = [i.identifier for i in bpy.types.BooleanModifier.bl_rna.properties['solver'].enum_items]
        mod.solver = 'EXACT' if 'EXACT' in solvers else solvers[0]
        if hasattr(mod, 'material_mode'):
            mod.material_mode = 'INDEX'
        bpy.context.view_layer.objects.active = a_obj
        dg = bpy.context.evaluated_depsgraph_get()
        ev = a_obj.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        self.bm.free()
        self.bm = bmesh.new()
        self.bm.from_mesh(me)
        lay = self.bm.faces.layers.int.get('kit_mat') or self.bm.faces.layers.int.new('kit_mat')
        for f in self.bm.faces:   # material slots carried the kit_mat index through the boolean
            f[lay] = f.material_index
        ulay = self.bm.faces.layers.int.get('kit_uv') or self.bm.faces.layers.int.new('kit_uv')
        for f in self.bm.faces:   # cut solids are boxes in this kit: box UVs (a lathe-based cut would need its mode kept)
            f[ulay] = 0
        bpy.data.meshes.remove(me)
        for o in (a_obj, c_obj):
            me2 = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(me2)
        for k in c.mat_keys:
            self._mi(k)
        if callable(cutter):
            c.free()
        return self

    def _as_object(self, name):
        me = bpy.data.meshes.new(name)
        lay = self.bm.faces.layers.int.get('kit_mat')
        for f in self.bm.faces:
            f.material_index = f[lay] if lay else 0
        self.bm.to_mesh(me)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o

    def logo(self, png, width, depth, mat, at=(0, 0, 0), axis='Y', eps_px=1.5, min_area_px=30):
        """Extrude the real logo's alpha outline as solids facing +Y at `at` (centre). Every separate shape is kept with
        its own holes, so a wordmark keeps all its letters (ref: one largest outline dropped all but one letter)."""
        py = shutil.which('python') or shutil.which('python3')
        code = ("import json,cv2,numpy as np;from PIL import Image;"
                "a=np.asarray(Image.open(%r).convert('RGBA'))[...,3];m=(a>128).astype(np.uint8)*255;"
                "cs,hi=cv2.findContours(m,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE);hi=hi[0] if hi is not None else [];"
                "ap=lambda c:cv2.approxPolyDP(c,%r,True)[:,0,:].tolist();"
                "sh=[{'o':ap(cs[i]),'h':[ap(cs[j]) for j in range(len(cs)) if hi[j][3]==i and cv2.contourArea(cs[j])>%r]}"
                " for i in range(len(cs)) if hi[i][3]<0 and cv2.contourArea(cs[i])>%r];"
                "print(json.dumps({'w':int(a.shape[1]),'h':int(a.shape[0]),'shapes':sh}))") % (png, eps_px, min_area_px, min_area_px)
        r = subprocess.run([py, '-I', '-c', code], capture_output=True, text=True)
        assert r.returncode == 0, 'logo trace failed: ' + r.stderr[-400:]
        d = json.loads(r.stdout.strip().splitlines()[-1])
        s = width / d['w']

        def w(p):
            # facing +Y: a viewer in front looks along -Y, so image right = world -X (ref: +X drew the logo mirrored)
            return ((d['w'] / 2 - p[0]) * s, (d['h'] / 2 - p[1]) * s)
        from mathutils.geometry import tessellate_polygon
        bm = bmesh.new()

        def P(x, z, y):
            return Vector((at[0] + x, at[1] + y, at[2] + z))
        for shp in d['shapes']:
            rings = [[w(p) for p in shp['o']]] + [[w(p) for p in h] for h in shp['h']]
            rings = [r_ for r_ in rings if len(r_) >= 3]
            if not rings:
                continue
            lo = [[bm.verts.new(P(x, z, 0.0)) for x, z in r_] for r_ in rings]
            hi = [[bm.verts.new(P(x, z, depth)) for x, z in r_] for r_ in rings]
            flat_lo = [v for r_ in lo for v in r_]
            flat_hi = [v for r_ in hi for v in r_]
            for a, b, c in tessellate_polygon([[Vector((x, z, 0)) for x, z in r_] for r_ in rings]):
                for vs in ((flat_hi[a], flat_hi[b], flat_hi[c]), (flat_lo[c], flat_lo[b], flat_lo[a])):
                    try:
                        bm.faces.new(vs)
                    except ValueError:
                        pass
            for l_, h_ in zip(lo, hi):
                n = len(l_)
                for i in range(n):
                    j = (i + 1) % n
                    try:
                        bm.faces.new((l_[i], l_[j], h_[j], h_[i]))
                    except ValueError:
                        pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        self._merge(bm, mat)
        bm.free()
        return self

    def recentre(self):
        """Move everything (mesh and boxes) so the base centre of the bounds is the origin (propkit's lint rule)."""
        co = [v.co for v in self.bm.verts]
        c = Vector(((min(p.x for p in co) + max(p.x for p in co)) / 2, (min(p.y for p in co) + max(p.y for p in co)) / 2, min(p.z for p in co)))
        for v in self.bm.verts:
            v.co -= c
        self.boxes = [(tuple(Vector(lo) - c), tuple(Vector(hi) - c), rx) for lo, hi, rx in self.boxes]
        return c

    def collide(self, lo, hi, rx_deg=0.0):
        self.boxes.append((tuple(lo), tuple(hi), float(rx_deg)))
        return self

    def lod(self, fn):
        """A builder-made lower LOD: fn(kit) builds it (same materials). Call once per level, Medium first."""
        k = Kit('lod%d' % (len(self.lods) + 1))
        fn(k)
        self.lods.append(k)
        return self

    def free(self):
        self.bm.free()

    # ---------------------------------------------------------------- to Blender
    def _box_uv(self, c, n, tile):
        ax = max(range(3), key=lambda i: abs(n[i]))
        if ax == 2:
            u, v = c.x, c.y
        elif ax == 1:
            u, v = (c.x if n.y < 0 else -c.x), c.z
        else:
            u, v = (-c.y if n.x < 0 else c.y), c.z
        return (u / tile, v / tile)

    def to_object(self, name, smooth_deg=35.0, order=None, ao=False):
        """One mesh object: materials in kit order, UVs in world metres ('UVMap 0': box projection, cylindrical or ring
        for round parts, see lathe/sweep), sharp edges by angle; ao=True bakes corner ambient occlusion."""
        bm = self.bm
        # no global weld: each primitive stays its own closed island (kit_facts tests solids per island; welding
        # stacked boxes leaves shared faces inside the mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if ao:
            _split_long_edges(bm, 1.0)
        lay = bm.faces.layers.int.get('kit_mat')
        order = list(order) if order else [k for k in MATS_ORDER() if k in self.mat_keys]   # LODs reuse High's slots
        remap = {MATS_INDEX(k): i for i, k in enumerate(order)}
        uvl = bm.loops.layers.uv.get('UVMap 0') or bm.loops.layers.uv.new('UVMap 0')
        lay = bm.faces.layers.int.get('kit_mat')   # fetch again after adding the uv layer (stale handles, ref)
        ulay = bm.faces.layers.int.get('kit_uv')
        for f in bm.faces:
            key = order[remap.get(f[lay], 0)] if order else None
            tile = MATS[key]['tile_m'] if key else 1.0
            f.material_index = remap.get(f[lay], 0)
            n = f.normal
            ui = f[ulay] if ulay else 0
            mode = self.uvmodes[ui - 1] if 0 < ui <= len(self.uvmodes) else None
            if mode is not None and mode['kind'] == 'own':   # kitparts.ribbon/plaque wrote this face's UVs already
                continue
            if mode is None or (mode['kind'] == 'lathe' and mode['flat'] == 'planar' and n.z > 0.9) or (mode['kind'] == 'ring' and abs(n.z) >= 0.7):
                for loop in f.loops:
                    loop[uvl].uv = self._box_uv(loop.vert.co, n, tile)
                continue
            cx, cy = mode['c']
            cs = [(l.vert.co.x - cx, l.vert.co.y - cy) for l in f.loops]
            sx = sum(math.cos(math.atan2(y, x)) for x, y in cs if math.hypot(x, y) > 1e-4)
            sy = sum(math.sin(math.atan2(y, x)) for x, y in cs if math.hypot(x, y) > 1e-4)
            ref = math.atan2(sy, sx) if (sx or sy) else 0.0
            for loop, (x, y) in zip(f.loops, cs):
                rad = math.hypot(x, y)
                a = _wrap_near(math.atan2(y, x), ref) if rad > 1e-4 else ref
                u = a / (2 * math.pi) * mode['N']
                c = loop.vert.co
                if mode['kind'] == 'lathe':
                    pr = min(mode['prof'], key=lambda q: (q[0] - rad) ** 2 + (q[1] + mode['z0'] - c.z) ** 2)
                    v = pr[2] / tile
                else:   # ring, vertical faces (level ledges took the top-down box UVs above: a 4 cm ledge mapped by radius was a plain stripe)
                    v = c.z / tile
                loop[uvl].uv = (u, v)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        for k in order:
            me.materials.append(_bl_material(k))
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(smooth_deg))
        o['propkit_boxes'] = json.dumps([[list(lo), list(hi), rx] for lo, hi, rx in self.boxes])
        if ao:
            bake_ao(o)
        return o


def _split_long_edges(bm, max_edge, passes=2):
    """AO is a vertex colour, so a 4 m wall of 4 corner vertices cannot hold a contact shadow along its foot and fans a
    dark triangle from every corner (ref Gemini round 4). Edges over max_edge are halved (twice at most: 4 m -> 1 m);
    the grid fill keeps the face layers (material, UV mode) on the new faces."""
    for _ in range(passes):
        ulay = bm.faces.layers.int.get('kit_uv')
        # box-projected faces only: a lathe/sweep face has its own UV mode and a cut would give the new faces another one
        long_edges = [e for e in bm.edges if e.calc_length() > max_edge and all((not ulay) or f[ulay] == 0 for f in e.link_faces)]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)


def bake_ao(o, rays=16, dist=0.7, floor=0.42):
    """Corner ambient occlusion into the colour attribute 'kit_ao' (grey, FLOAT_COLOR, CORNER): cosine-weighted rays from
    each corner along its (smooth/sharp aware) normal, blocked by the mesh itself or by the ground plane z = 0 within
    `dist` metres. Pieces stand on the ground or on another piece, so the base of a wall darkens like a contact shadow.
    value = floor + (1 - floor) * open share (the lowest corner ends at `floor`)."""
    from mathutils.bvhtree import BVHTree
    me = o.data
    tree = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
    golden = math.pi * (3 - math.sqrt(5))
    local = []
    for i in range(rays):   # cosine-weighted hemisphere (z up) by a golden-angle spiral
        r = math.sqrt((i + 0.5) / rays)
        a = i * golden
        local.append((r * math.cos(a), r * math.sin(a), math.sqrt(max(0.0, 1 - r * r))))
    me.calc_loop_triangles()
    cn = me.corner_normals
    col = me.color_attributes.new('kit_ao', 'FLOAT_COLOR', 'CORNER')
    cache = {}
    for li, loop in enumerate(me.loops):
        p = me.vertices[loop.vertex_index].co
        n = Vector(cn[li].vector).normalized()
        key = (loop.vertex_index, round(n.x, 2), round(n.y, 2), round(n.z, 2))
        if key not in cache:
            t = Vector((0, 0, 1)).cross(n)
            if t.length < 1e-4:
                t = Vector((1, 0, 0))
            t.normalize()
            b = n.cross(t)
            origin = p + n * 0.004
            blocked = 0
            for lx, ly, lz in local:
                d = t * lx + b * ly + n * lz
                if d.z < -1e-6 and origin.z > 0.0:
                    tg = -origin.z / d.z
                    if tg < dist:
                        blocked += 1
                        continue
                if tree.ray_cast(origin, d, dist)[0] is not None:
                    blocked += 1
            cache[key] = floor + (1 - floor) * (1 - blocked / rays)
        v = cache[key]
        col.data[li].color = (v, v, v, 1.0)


def MATS_ORDER():
    return list(MATS.keys())


def MATS_INDEX(key):
    return MATS_ORDER().index(key)
