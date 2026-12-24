"""World-space static collision as CodeWalker ybn XML, from a JSON mesh, with per-triangle materials and MLO room ids.
Generalised from a single-map collision script; with one material and no rooms
the output is byte-identical to it.

    python make_ybn.py <mesh.json> <out.ybn.xml>
    dotnet ../ezxml/bin/ezxml.dll xml2ybn <out.ybn.xml> <out.ybn>
    dotnet ../ezxml/bin/ezxml.dll ybnrooms <out.ybn> --expect 0,1,2,3

mesh.json
  verts      [[x, y, z], ...]  world space, or local to "frame"
  tris       [[a, b, c], ...]
  frame      {"origin": [x, y, z], "heading": deg}  optional; world = origin + (verts turned by heading about Z)
  materials  [{"type": 1, "room": 0, "flags": "NONE", "procedural": 0, "ped": 0, "colour": 0}, ...]  optional
             (default one concrete material, type 1)
  tri_mat    [i, ...]  optional material index per triangle (default 0)
  tri_room   [r, ...]  optional MLO room per triangle: 0 = limbo / exterior, 1.. = the ytyp's rooms in order; each
             (material, room) pair becomes its own material entry, because GTA keeps the room id in the material

Layout as a shipped map's collision: one composite, one GeometryBVH child, identity transform.

Fix for peds sinking through arena floors: header values now equal the vanilla ones measured on 33 vanilla BVH children
(v_stadium, xs_arena_vip, m23_2_dlc_int_casinobase): child Margin 0.005 (was 0.04), CompositeFlags2 = the vanilla 17 include flags (was 31 bits),
UnkFloat1 7.6296274E-08 and UnkFloat2 0.0025 (were 0). Vanilla walk faces are single-sided up sheets (casino z 0: 3815 m2 up, 5 m2 down), so a
closed render solid whose skin is thinner than "thin_band" metres (default 1.0) is turned into a sheet before the BVH is written: flat faces
under a higher flat up face within the band are clipped away (down faces and stacked up faces alike); the exposed remainder is re-triangulated.
"thin_band": 0 in the mesh json switches the pass off. Output is therefore no longer byte-identical to that script's copy.
"""
import json
import math
import os
import sys

F1 = "MAP_WEAPON, MAP_DYNAMIC, MAP_ANIMAL, MAP_COVER, MAP_VEHICLE"
F2 = ("VEHICLE_NOT_BVH, VEHICLE_BVH, PED, RAGDOLL, ANIMAL, ANIMAL_RAGDOLL, OBJECT, PLANT, PROJECTILE, EXPLOSION, FORKLIFT_FORKS, "
      "TEST_WEAPON, TEST_CAMERA, TEST_AI, TEST_SCRIPT, TEST_VEHICLE_WHEEL, GLASS")
CHILD_MARGIN = "0.005"
UNK1 = "7.6296274E-08"
UNK2 = "0.0025"
MAX_ROOM = 31


def fail(msg):
    print("[make_ybn] ERROR: " + msg)
    sys.exit(1)


def world_verts(d):
    fr = d.get("frame")
    if not fr:
        return [tuple(v) for v in d["verts"]]
    o = fr["origin"]
    h = math.radians(fr.get("heading", 0.0))
    c, s = math.cos(h), math.sin(h)
    return [(o[0] + x * c - y * s, o[1] + x * s + y * c, o[2] + z) for x, y, z in d["verts"]]


def materials(d, ntri):
    mats = d.get("materials") or [{"type": 1}]
    tri_mat = d.get("tri_mat") or [0] * ntri
    if len(tri_mat) != ntri:
        fail("tri_mat has %d entries for %d triangles" % (len(tri_mat), ntri))
    if any(not 0 <= m < len(mats) for m in tri_mat):
        fail("tri_mat index out of range 0..%d" % (len(mats) - 1))
    rooms = d.get("tri_room")
    if rooms is None:
        return [dict(m) for m in mats], list(tri_mat)
    if len(rooms) != ntri:
        fail("tri_room has %d entries for %d triangles" % (len(rooms), ntri))
    if any(not isinstance(r, int) or not 0 <= r <= MAX_ROOM for r in rooms):
        fail("room ids must be integers 0..%d (5 bits in the material)" % MAX_ROOM)
    out, key_idx, idx = [], {}, []
    for m, r in zip(tri_mat, rooms):
        k = (m, r)
        if k not in key_idx:
            key_idx[k] = len(out)
            e = dict(mats[m])
            e["room"] = r
            out.append(e)
        idx.append(key_idx[k])
    return out, idx


def thin_clean(verts, tris, tri_mat, tri_room, band):
    """Clip flat faces that lie under a higher flat up face within `band` metres (see the module docstring). Returns new lists and stats."""
    import numpy as np
    import shapely
    from shapely.geometry import Polygon
    from shapely.strtree import STRtree

    V = [tuple(v) for v in verts]
    A = np.array(V, float)
    T = np.array(tris, int)
    P0, P1, P2 = A[T[:, 0]], A[T[:, 1]], A[T[:, 2]]
    N = np.cross(P1 - P0, P2 - P0)
    nl = np.linalg.norm(N, axis=1)
    zs = np.stack([P0[:, 2], P1[:, 2], P2[:, 2]], 1)
    flat = (nl > 1e-9) & (np.abs(N[:, 2]) > 0.9999 * nl) & ((zs.max(1) - zs.min(1)) < 2e-3)
    zl = zs.mean(1)
    up = N[:, 2] > 0
    EPS = 5e-4
    idx = np.nonzero(flat)[0]
    order = sorted(idx.tolist(), key=lambda i: (-round(float(zl[i]), 3), 0 if up[i] else 1, i))

    def poly(i):
        return Polygon([tuple(P0[i][:2]), tuple(P1[i][:2]), tuple(P2[i][:2])])

    surv_up = []
    out = {}
    stats = dict(flat=len(idx), dropped=0, clipped=0, kept=0, added=0)
    seen_up = set()
    cache_tree, cache_polys, cur_key = None, None, None
    for i in order:
        z = float(zl[i])
        key = (round(z, 3), bool(up[i]))
        if key != cur_key:
            cur_key = key
            if up[i]:
                pool = [pg for zz, pg in surv_up if EPS < zz - z <= band]
            else:
                pool = [pg for zz, pg in surv_up if -EPS <= zz - z <= band]
            cache_polys = pool
            cache_tree = STRtree(pool) if pool else None
        pg = poly(i)
        if up[i]:
            dk = frozenset((round(float(P[0]), 4), round(float(P[1]), 4), round(z, 3)) for P in (P0[i], P1[i], P2[i]))
            if dk in seen_up:
                stats["dropped"] += 1
                out[i] = []
                continue
            seen_up.add(dk)
        rem = pg
        touched = False
        if cache_tree is not None:
            hit = cache_tree.query(pg, predicate="intersects")
            if len(hit):
                cover = shapely.union_all([cache_polys[j] for j in hit])
                rem = pg.difference(cover, grid_size=1e-4)
                touched = True
        parts = [g for g in getattr(rem, "geoms", [rem]) if g.geom_type == "Polygon" and g.area > 1e-4]
        rem_area = sum(g.area for g in parts)
        if (not touched) or abs(rem_area - pg.area) < 1e-6 * max(1.0, pg.area):
            out[i] = None
            stats["kept"] += 1
        elif not parts:
            out[i] = []
            stats["dropped"] += 1
        else:
            news = []
            for g in parts:
                for t in shapely.constrained_delaunay_triangles(g).geoms:
                    if t.area < 1e-9:
                        continue
                    c = list(t.exterior.coords)[:3]
                    sa = (c[1][0] - c[0][0]) * (c[2][1] - c[0][1]) - (c[2][0] - c[0][0]) * (c[1][1] - c[0][1])
                    if (sa > 0) != bool(up[i]):
                        c[1], c[2] = c[2], c[1]
                    news.append([(x, y, z) for x, y in c])
            out[i] = news
            stats["clipped"] += 1
        if up[i]:
            if out[i] is None:
                surv_up.append((z, pg))
            else:
                for t in out[i]:
                    surv_up.append((z, Polygon([p[:2] for p in t])))
    vi = {}
    for k, v in enumerate(V):
        vi.setdefault((round(v[0], 5), round(v[1], 5), round(v[2], 5)), k)

    def vid(p):
        k = (round(p[0], 5), round(p[1], 5), round(p[2], 5))
        if k not in vi:
            vi[k] = len(V)
            V.append((p[0], p[1], p[2]))
        return vi[k]

    nt, nm, nr = [], [], []
    for k, t in enumerate(tris):
        r = out.get(k, None)
        if r is None:
            nt.append(list(t))
            nm.append(tri_mat[k])
            nr.append(tri_room[k] if tri_room is not None else None)
            continue
        for tt in r:
            ids = [vid(p) for p in tt]
            if len(set(ids)) == 3:
                nt.append(ids)
                nm.append(tri_mat[k])
                nr.append(tri_room[k] if tri_room is not None else None)
                stats["added"] += 1
    used = sorted({i for t in nt for i in t})
    remap = {o: n for n, o in enumerate(used)}
    return [list(V[i]) for i in used], [[remap[i] for i in t] for t in nt], nm, (nr if tri_room is not None else None), stats


def main(src, out):
    d = json.load(open(src))
    tris = d["tris"]
    if any(not all(0 <= i < len(d["verts"]) for i in t) for t in tris):
        fail("triangle vertex index out of range")
    band = float(d.get("thin_band", 1.0))
    if band > 0:
        tm0 = d.get("tri_mat") or [0] * len(tris)
        v2, t2, m2, r2, st = thin_clean(d["verts"], tris, tm0, d.get("tri_room"), band)
        print("[make_ybn] thin_clean band %.2f: %d flat faces, kept %d, dropped %d, clipped %d (+%d tris); tris %d -> %d, verts %d -> %d" % (
            band, st["flat"], st["kept"], st["dropped"], st["clipped"], st["added"], len(tris), len(t2), len(d["verts"]), len(v2)))
        d = dict(d, verts=v2, tris=t2, tri_mat=m2)
        if r2 is not None:
            d["tri_room"] = r2
        tris = t2
    W = world_verts(d)
    mats, tri_m = materials(d, len(tris))
    xs, ys, zs = zip(*W)
    mn = (min(xs), min(ys), min(zs))
    mx = (max(xs), max(ys), max(zs))
    c = tuple((a + b) / 2 for a, b in zip(mn, mx))
    r = max(math.dist(c, p) for p in W)

    def v3(tag, p, ind):
        return '%s<%s x="%.5f" y="%.5f" z="%.5f" />' % (ind, tag, p[0], p[1], p[2])

    def common(ind, box_c, margin):
        return "\n".join([v3("BoxMin", mn, ind), v3("BoxMax", mx, ind), v3("BoxCenter", box_c, ind), v3("SphereCenter", c, ind),
                          '%s<SphereRadius value="%.5f" />' % (ind, r), '%s<Margin value="%s" />' % (ind, margin), '%s<Volume value="1" />' % ind,
                          '%s<Inertia x="1" y="1" z="1" />' % ind, '%s<MaterialIndex value="0" />' % ind, '%s<MaterialColourIndex value="0" />' % ind,
                          '%s<ProceduralID value="0" />' % ind, '%s<RoomID value="0" />' % ind, '%s<PedDensity value="0" />' % ind,
                          '%s<UnkFlags value="0" />' % ind, '%s<PolyFlags value="0" />' % ind, '%s<UnkType value="1" />' % ind])

    mat_xml = "\n".join('     <Item>\n      <Type value="%d" />\n      <ProceduralID value="%d" />\n      <RoomID value="%d" />\n'
                        '      <PedDensity value="%d" />\n      <Flags>%s</Flags>\n      <MaterialColourIndex value="%d" />\n      <Unk value="0" />\n     </Item>'
                        % (m.get("type", 1), m.get("procedural", 0), m.get("room", 0), m.get("ped", 0), m.get("flags", "NONE"), m.get("colour", 0))
                        for m in mats)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<BoundsFile>", ' <Bounds type="Composite">', common("  ", c, "0"), "  <Children>",
             '   <Item type="GeometryBVH">', common("    ", c, CHILD_MARGIN),
             "    <CompositeTransform>\n     1 0 0 0\n     0 1 0 0\n     0 0 1 0\n     0 0 0 1\n    </CompositeTransform>",
             "    <CompositeFlags1>%s</CompositeFlags1>" % F1, "    <CompositeFlags2>%s</CompositeFlags2>" % F2,
             v3("GeometryCenter", c, "    "), '    <UnkFloat1 value="%s" />' % UNK1, '    <UnkFloat2 value="%s" />' % UNK2,
             "    <Materials>\n%s\n    </Materials>" % mat_xml, "    <Vertices>"]
    lines += ["     %.5f, %.5f, %.5f" % (p[0] - c[0], p[1] - c[1], p[2] - c[2]) for p in W]
    lines += ["    </Vertices>", "    <Polygons>"]
    lines += ['     <Triangle m="%d" v1="%d" v2="%d" v3="%d" f1="0" f2="0" f3="0" />' % ((m,) + tuple(t)) for m, t in zip(tri_m, tris)]
    lines += ["    </Polygons>", "   </Item>", "  </Children>", " </Bounds>", "</BoundsFile>"]
    open(out, "w", newline="\n").write("\n".join(lines) + "\n")
    rooms = sorted({m.get("room", 0) for m in mats})
    print("[make_ybn] %s: %d verts %d tris box %s..%s%s" % (os.path.basename(out), len(W), len(tris),
                                                          tuple(round(x, 2) for x in mn), tuple(round(x, 2) for x in mx),
                                                          "" if d.get("tri_room") is None else " materials %d rooms %s" % (len(mats), rooms)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
