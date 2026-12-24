"""Part builders on top of kitlib for hard-surface hero props (ref round 4). Runs inside Blender.

A prop made of real parts (bevelled shells, separate light strips, drawn screens) stays sharp at any distance; a concept
painting projected on a silhouette solid does not (three visual gates failed on smeared steps, ref round 3).

  rrect(x0, z0, x1, z1, r, n=6)                 rounded rectangle outline [(x, z)]
  mirror_x(left_half)                           closed outline from its left half, listed top centre -> bottom centre
  band(centre, w)                               open polyline -> closed strip outline of width w (light strips)
  prism(kit, outline, y0, y1, mat, bevel, segs) outline extruded along y, bevel with segments
  loft(kit, rings, mat, bevel)                  rings [(z, [(x, y)...])] with equal point counts, capped (tapered bodies)
  rect_ring(hx, y0, y1, c)                      chamfered rectangle ring for loft
  ring_prism(kit, outer, inner, y0, y1, mat, bevel)   frame: outline with a hole of the same point count
  ribbon(kit, path, across, width, mat, ...)    cloth strip along any 3D path, texture runs along it (wraps, bow loops, tails)
  plaque(kit, png, width, depth, mat, matrix)   picture with alpha -> raised plate with a rounded rim, picture stays on it
  dome(kit, png, width, depth, mat, matrix, round_m)   the same outline as a puffed relief (no side walls, no smeared rim)
  chaikin(points, n, closed)                    rounds a 2D/3D polyline (ribbon folds)
  shell(kit, front_xz, side_yz, mat, bevel)     solid that has one outline from the front and another from the side
"""
import math

import bmesh
import bpy
from mathutils import Vector


def rrect(x0, z0, x1, z1, r, n=6):
    pts = []
    for cx, cz, a0 in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def mirror_x(half):
    return [tuple(p) for p in half] + [(-x, z) for x, z in reversed(half) if abs(x) > 1e-6]


def band(centre, w):
    """Mitred strip of width w around an open polyline."""
    P = [Vector(p) for p in centre]
    up, dn = [], []
    for i, p in enumerate(P):
        d0 = (P[i] - P[i - 1]).normalized() if i else (P[1] - P[0]).normalized()
        d1 = (P[i + 1] - P[i]).normalized() if i < len(P) - 1 else d0
        n0, n1 = Vector((-d0.y, d0.x)), Vector((-d1.y, d1.x))
        m = (n0 + n1).normalized()
        k = (w / 2.0) / max(0.35, m.dot(n0))
        up.append(tuple(p + m * k))
        dn.append(tuple(p - m * k))
    return up + list(reversed(dn))


def _bevel(bm, bevel, segs=2, angle=25, clamp=True):
    if bevel <= 0:
        return
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle)]
    bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect='EDGES', profile=0.5, clamp_overlap=clamp)


def _done(kit, bm, mat, bevel, segs, angle=25, clamp=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _bevel(bm, bevel, segs, angle, clamp)
    kit._merge(bm, mat)
    bm.free()


def _extrude(pts, at):
    """bmesh solid: outline points placed by at(point, side) for side 0 and 1."""
    bm = bmesh.new()
    lo = [bm.verts.new(at(p, 0)) for p in pts]
    hi = [bm.verts.new(at(p, 1)) for p in pts]
    n = len(pts)
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def prism(kit, outline, y0, y1, mat, bevel=0.0, segs=2):
    _done(kit, _extrude(outline, lambda p, t: (p[0], (y0, y1)[t], p[1])), mat, bevel, segs)


def rect_ring(hx, y0, y1, c):
    return [(-hx + c, y0), (hx - c, y0), (hx, y0 + c), (hx, y1 - c), (hx - c, y1), (-hx + c, y1), (-hx, y1 - c), (-hx, y0 + c)]


def loft(kit, rings, mat, bevel=0.0, segs=2):
    bm = bmesh.new()
    vs = [[bm.verts.new((x, y, z)) for x, y in ring] for z, ring in rings]
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(vs[0])))
    bm.faces.new(vs[-1])
    _done(kit, bm, mat, bevel, segs)


def ring_prism(kit, outer, inner, y0, y1, mat, bevel=0.0, segs=2):
    assert len(outer) == len(inner)
    bm = bmesh.new()
    R = [[bm.verts.new((x, y, z)) for x, z in ol] for ol, y in ((outer, y0), (outer, y1), (inner, y1), (inner, y0))]
    n = len(outer)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((R[a][i], R[a][j], R[b][j], R[b][i]))
    _done(kit, bm, mat, bevel, segs, 50)


def _object(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def shell(kit, front_xz, side_yz, mat, bevel=0.0, segs=2, clamp=True):
    """One hair-thin edge clamps the whole bevel to nothing: break both outlines at the same heights, then clamp=False."""
    a = _object(_extrude(front_xz, lambda p, t: (p[0], (-2.0, 2.0)[t], p[1])), 'shell_a')
    b = _object(_extrude(side_yz, lambda p, t: ((-2.0, 2.0)[t], p[0], p[1])), 'shell_b')
    mod = a.modifiers.new('i', 'BOOLEAN')
    mod.operation, mod.object, mod.solver = 'INTERSECT', b, 'EXACT'
    me = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), verts=bm.verts, edges=bm.edges)
    assert len(bm.faces) > 5, 'shell: the two outlines do not overlap'
    _done(kit, bm, mat, bevel, segs, 12, clamp)
    for o in (a, b):
        bpy.data.objects.remove(o, do_unlink=True)


def _own_uv(kit, bm, mat, uv_of, matrix=None):
    """Merge bm with UVs from uv_of(face, loop) kept as they are (kitlib mode 'own')."""
    uvl = bm.loops.layers.uv.new('UVMap 0')
    for fc in bm.faces:
        for lp in fc.loops:
            lp[uvl].uv = uv_of(fc, lp)
    if kit.bm.loops.layers.uv.get('UVMap 0') is None:
        kit.bm.loops.layers.uv.new('UVMap 0')
    new = kit._merge(bm, mat, matrix)
    if not kit.uvmodes or kit.uvmodes[-1]['kind'] != 'own':
        kit.uvmodes.append({'kind': 'own', 'c': (0.0, 0.0)})
    lay = kit.bm.faces.layers.int.get('kit_uv')
    for fc in new:
        fc[lay] = len(kit.uvmodes)
    bm.free()


def ribbon(kit, path, across, width, mat, thick=0.006, length_m=1.0, camber=0.0, taper=None, notch=0.0, closed=False, v0=0.0, tile=None):
    """path: 3D points; across: width direction (vector, or a list per point); texture u = across, v = metres / length_m.
    tile: metres per texture both ways (tiling stone; default = the picture spans the width); camber (metres or f(t)) lifts the middle, taper(t in 0..1) scales the width, notch cuts a V into the end."""
    P = [Vector(p) for p in path]
    n = len(P)
    A = [Vector(a).normalized() for a in across] if isinstance(across[0], (list, tuple, Vector)) else [Vector(across).normalized()] * n
    dist = [0.0]
    for i in range(1, n + (1 if closed else 0)):
        dist.append(dist[-1] + (P[i % n] - P[i - 1]).length)
    bm = bmesh.new()
    info, rings = {}, []
    for i, p in enumerate(P):
        t = (P[(i + 1) % n] - P[i - 1]) if closed else (P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        t.normalize()
        nrm = t.cross(A[i]).normalized()
        if 0 < i < n - 1 or closed:      # mitre, so the cloth keeps its thickness and offset at a fold
            d0 = (P[i] - P[i - 1]).normalized()
            nrm = nrm / max(0.5, nrm.dot(d0.cross(A[i]).normalized()))
        w = width / 2 * (taper(i / (n - 1)) if taper else 1.0)
        cam = camber(i / (n - 1)) if callable(camber) else camber
        ring = []
        for side in (1, -1):
            for k in ((-1, 0, 1) if side > 0 else (1, 0, -1)):
                back = t * (-notch) if (notch and i == n - 1 and k == 0) else Vector((0, 0, 0))
                v = bm.verts.new(p + A[i] * (w * k) + nrm * (side * thick / 2 + (cam if k == 0 else 0.0)) + back)
                info[v] = ((k + 1) / 2, i)
                ring.append(v)
        rings.append(ring)
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(6):
            j = (k + 1) % 6
            bm.faces.new((a[k], a[j], b[j], b[k]))
    if not closed:
        for r, rev in ((rings[0], True), (rings[-1], False)):
            for q in ((r[0], r[1], r[4], r[5]), (r[1], r[2], r[3], r[4])):
                bm.faces.new(tuple(reversed(q)) if rev else q)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    def uv(fc, lp):
        u, i = info[lp.vert]
        wraps = closed and i == 0 and any(info[v][1] == n - 1 for v in fc.verts)
        if tile:
            return (0.5 + (u - 0.5) * width / tile, (dist[n] if wraps else dist[i]) / tile)
        return (0.02 + 0.96 * u, v0 + (dist[n] if wraps else dist[i]) / length_m)
    _own_uv(kit, bm, mat, uv)


def plaque(kit, png, width, depth, mat, matrix=None, bevel=0.004, eps_px=2.0, segs=2):
    """The picture's alpha outline as a solid in the XZ plane (centre at the origin, face towards +Y), rim rounded."""
    import kitlib
    k2 = kitlib.Kit('plaque')
    k2.logo(png, width, depth, mat, eps_px=eps_px)
    im = bpy.data.images.load(png, check_existing=True)
    h = width * im.size[1] / im.size[0]
    me = bpy.data.meshes.new('plaque')
    k2.bm.to_mesh(me)
    k2.free()
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1), verts=bm.verts, edges=bm.edges)
    if bevel > 0:
        rim = [e for e in bm.edges if all(v.co.y > depth - 1e-5 for v in e.verts) and len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=rim, offset=bevel, segments=segs, affect='EDGES', profile=0.5, clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=[fc for fc in bm.faces if len(fc.verts) > 4])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _own_uv(kit, bm, mat, lambda fc, lp: (0.5 - lp.vert.co.x / width, 0.5 + lp.vert.co.z / h), matrix)


def chaikin(pts, n=2, closed=False):
    P = [Vector(p) for p in pts]
    for _ in range(n):
        Q = [] if closed else [P[0]]
        for i in range(len(P) if closed else len(P) - 1):
            a, b = P[i], P[(i + 1) % len(P)]
            Q += [a * .75 + b * .25, a * .25 + b * .75]
        P = Q if closed else Q + [P[-1]]
    return [tuple(p) for p in P]


def dome(kit, png, width, depth, mat, matrix=None, round_m=0.05, step=0.012, eps_px=2.0, lift=0.004):
    """Puffed relief: height rises from the outline over round_m (sine: no vertical rim, so the picture's edge is not smeared), then stays at depth."""
    import kitlib
    from mathutils.geometry import delaunay_2d_cdt
    k2 = kitlib.Kit('dome')
    k2.logo(png, width, 0.01, mat, eps_px=eps_px)
    im = bpy.data.images.load(png, check_existing=True)
    h = width * im.size[1] / im.size[0]
    segs = []
    for e in k2.bm.edges:                      # outline = front edges shared with a side wall
        if all(v.co.y > 0.009 for v in e.verts) and any(abs(fc.calc_center_median().y - 0.01) > 1e-4 for fc in e.link_faces):
            segs.append(tuple(Vector((v.co.x, v.co.z)) for v in e.verts))
    k2.free()
    assert len(segs) > 8, 'dome: no outline'

    def dist(p):
        best = 9.0
        for a, b in segs:
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
            best = min(best, (p - a - ab * t).length)
        return best

    def inside(p):
        c = False
        for a, b in segs:
            if (a.y > p.y) != (b.y > p.y) and p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x:
                c = not c
        return c
    pts, edges, idx = [], [], {}
    for a, b in segs:
        e = []
        for q in (a, b):
            key = (round(q.x, 6), round(q.y, 6))
            if key not in idx:
                idx[key] = len(pts)
                pts.append(q)
            e.append(idx[key])
        edges.append(tuple(e))
    for j in range(int(h / step) + 2):
        for i in range(int(width / step) + 2):
            q = Vector((-width / 2 + (i + .5 * (j % 2)) * step, -h / 2 + j * step))
            if inside(q) and dist(q) > step * .45:
                pts.append(q)
    V, _, F = delaunay_2d_cdt(pts, edges, [], 0, 1e-6)[:3]
    bm = bmesh.new()
    vs = []
    for q in V:
        t = min(1.0, dist(q) / round_m)
        vs.append(bm.verts.new((q.x, lift + depth * math.sin(math.pi / 2 * t), q.y)))
    for fc in F:
        if inside(sum((V[i] for i in fc), Vector((0, 0))) / len(fc)):
            bm.faces.new([vs[i] for i in fc])
    rim = [e for e in bm.edges if len(e.link_faces) == 1]       # a short skirt and a back cap, hidden in the wall behind
    ext = bmesh.ops.extrude_edge_only(bm, edges=rim)
    for v in ext['geom']:
        if isinstance(v, bmesh.types.BMVert):
            v.co.y = -lift
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1], sides=0)
    bmesh.ops.triangulate(bm, faces=[fc for fc in bm.faces if len(fc.verts) > 4])
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _own_uv(kit, bm, mat, lambda fc, lp: (0.5 - lp.vert.co.x / width, 0.5 + lp.vert.co.z / h), matrix)
