"""detail set 2 for car_build.py (spec "detail_set": 2). Geometry that follows the real body surface:
recessed lamps, grille and intakes, diffuser, wheel wells with steering room, arch lips, dished spoke wheel.

Everything is placed by casting rays on the uncut subdivided body of the same LOD, so it keeps fitting when the
profile changes. Coordinates: car space, +Y forward, +X right, +Z up.
"""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# lamp strips: a horizontal band seen from a vertical axis at (side*cx, cy); u 0..1 runs from angle a0 (near the car's
# centre line) to a1 (round the corner), z rises from z0 to z1, height h0 -> h1; lens = [kind, u from, u to]
DEFAULTS = {
    "lamps": {
        "front": {"cx": 0.22, "cy": 1.45, "a0": 7.0, "a1": 60.0, "z0": -0.085, "z1": -0.015, "h0": 0.052, "h1": 0.078,
                  "depth": 0.030, "lens": [["headlight", 0.03, 0.74], ["indicator", 0.765, 0.97]]},
        "rear": {"cx": 0.30, "cy": -1.45, "a0": -14.0, "a1": 50.0, "z0": 0.160, "z1": 0.180, "h0": 0.072, "h1": 0.072,
                 "depth": 0.030, "lens": [["reversinglight", 0.025, 0.16], ["brakelight", 0.18, 0.47],
                                          ["taillight", 0.49, 0.81], ["indicator", 0.83, 0.975]]},
    },
    "grille": {"x": 0.40, "z0": -0.235, "z1": -0.135, "depth": 0.09, "slats": 3},
    "intake": {"cx": 0.22, "cy": 1.45, "a0": 24.0, "a1": 47.0, "z0": -0.190, "z1": -0.180, "h0": 0.085, "h1": 0.070,
               "depth": 0.05},
    "diffuser": {"x": 0.50, "ztop": -0.135, "length": 0.34, "fins": [-0.30, -0.15, 0.0, 0.15, 0.30]},
    "well": {"f": {"xin": 0.38, "xout": 0.865, "top": 0.440}, "r": {"xin": 0.60, "xout": 0.918, "top": 0.450}},
    "lip": {"out": 0.020, "width": 0.058},
}


def settings(spec):
    def over(a, b):
        out = dict(a)
        for k, v in b.items():
            out[k] = over(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
        return out
    return over(DEFAULTS, spec.get("detail") or {})


class Surface:
    """The uncut body of one LOD, for ray casts."""

    def __init__(self, me):
        self.t = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])

    def hit(self, origin, direction):
        return self.t.ray_cast(origin, direction)[0]

    def strip(self, s, front, c, u, v, off):
        """Point of a lamp strip: s = -1 left / +1 right, v -0.5..0.5 across the height, off = out of the surface."""
        a = math.radians(c["a0"] + (c["a1"] - c["a0"]) * u)
        z = c["z0"] + (c["z1"] - c["z0"]) * u + v * (c["h0"] + (c["h1"] - c["h0"]) * u)
        d = Vector((s * math.sin(a), (1 if front else -1) * math.cos(a), 0.0))
        loc = self.hit(Vector((s * c["cx"], c["cy"], z)) + d * 3.0, -d)
        if loc is None:
            raise SystemExit("DETAIL REFUSED: strip misses the body at u %.2f z %.3f" % (u, z))
        return loc + d * off

    def face(self, front, x, z, off):
        sy = 1 if front else -1
        loc = self.hit(Vector((x, sy * 4.0, z)), Vector((0, -sy, 0)))
        if loc is None:
            raise SystemExit("DETAIL REFUSED: front/rear panel misses the body at x %.2f z %.3f" % (x, z))
        return loc + Vector((0, sy * off, 0))


def lin(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def solid_grid(bm, fn, us, vs, o0, o1):
    """Closed slab over a (u, v) grid between offsets o0 (inside) and o1 (outside). fn(u, v, off) -> point."""
    g = [[[bm.verts.new(fn(u, v, o)) for v in vs] for u in us] for o in (o0, o1)]
    nu, nv, fs = len(us), len(vs), []
    for k in (0, 1):
        for i in range(nu - 1):
            for j in range(nv - 1):
                fs.append(bm.faces.new([g[k][i][j], g[k][i + 1][j], g[k][i + 1][j + 1], g[k][i][j + 1]]))
    for i in range(nu - 1):
        for j in (0, nv - 1):
            fs.append(bm.faces.new([g[0][i][j], g[0][i + 1][j], g[1][i + 1][j], g[1][i][j]]))
    for j in range(nv - 1):
        for i in (0, nu - 1):
            fs.append(bm.faces.new([g[0][i][j], g[0][i][j + 1], g[1][i][j + 1], g[1][i][j]]))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def prism(bm, x0, x1, yz):
    """Closed prism: the polygon yz extruded from x0 to x1."""
    r = [[bm.verts.new((x, y, z)) for y, z in yz] for x in (x0, x1)]
    n = len(yz)
    fs = [bm.faces.new(r[0]), bm.faces.new(r[1])]
    fs += [bm.faces.new([r[0][i], r[0][(i + 1) % n], r[1][(i + 1) % n], r[1][i]]) for i in range(n)]
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    return fs


def mesh_of(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def cutter_from(bm, name, part_ids):
    """Object for a boolean cut; part_ids = part id per face, or one id for all. Cut walls are dark trim."""
    me = mesh_of(bm, name)
    for an in ("part", "trim"):
        a = me.attributes.new(an, "INT", "FACE")
        for i in range(len(me.polygons)):
            a.data[i].value = 1 if an == "trim" else (part_ids if isinstance(part_ids, int) else part_ids[i])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.hide_render = True
    return o


# ---------------------------------------------------------------- wheel wells
def well_sections(cfg, front):
    """Wheel-well ceiling as (|x|, half length y, height of the ceiling above the wheel centre). In front the ceiling
    falls towards the centre line: only the turned tyre's front/rear edge reaches there, not its top."""
    w = cfg["well"]["f" if front else "r"]
    if front:
        return [(w["xin"], 0.335, 0.20), (0.50, 0.395, 0.375), (0.615, 0.398, w["top"]), (w["xout"], 0.398, w["top"])]
    return [(w["xin"], 0.395, w["top"]), (w["xout"], 0.395, w["top"])]


def well_height(cfg, c, front, x, dy):
    """World z of the well ceiling at |x|, dy from the wheel; None outside the well."""
    s = well_sections(cfg, front)
    for (x0, a0, h0), (x1, a1, h1) in zip(s, s[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            a, h = a0 + (a1 - a0) * t, h0 + (h1 - h0) * t
            return None if abs(dy) >= a else c.z + 0.06 + (h - 0.06) * math.sqrt(1 - (dy / a) ** 2)
    return None


def well_cutter(cfg, wheels, radii, pid, seg=20):
    """Per wheel one closed solid: the wide well inside, stepping to the round opening in the outer skin. One solid on
    purpose: an opening cut plus a well cut left a wall standing in the rear wheels. All rings share one point count:
    the upper half follows the well's arc, the lower half its straight sides and bottom."""
    bm = bmesh.new()
    up = [math.pi * i / seg for i in range(seg + 1)]
    dn = [math.pi + math.pi * i / 16 for i in range(1, 16)]
    for n, c in wheels.items():
        s, front, r = (1 if c.x > 0 else -1), n.endswith("f"), radii[n[-1]]
        secs = well_sections(cfg, front)
        xo = secs[-1][0]

        def ring(x, upper, lower):
            return [bm.verts.new((s * x, c.y + y, c.z + z)) for y, z in [upper(t) for t in up] + [lower(t) for t in dn]]

        def arc(a, h):
            return lambda t: (a * math.cos(t), 0.06 + (h - 0.06) * math.sin(t))

        def box(a):
            def f(t):
                k = min(a / max(abs(math.cos(t)), 1e-6), 0.56 / max(abs(math.sin(t)), 1e-6))
                return k * math.cos(t), 0.06 + k * math.sin(t)
            return f

        def circle(t):
            return r * math.cos(t), 0.02 + r * math.sin(t)

        rings = [ring(x, arc(a, h), box(a)) for x, a, h in secs[:-1]]
        _, a, h = secs[-1]
        rings.append(ring(xo - 0.08, arc(a, h), box(a)))
        rings.append(ring(xo, arc(a, h), circle))         # lower half narrows first: its step would show under the curled-in sill
        rings += [ring(xo, circle, circle), ring(1.6, circle, circle)]
        m = len(rings[0])
        fs = [bm.faces.new(rings[0]), bm.faces.new(rings[-1])]
        for r0, r1 in zip(rings, rings[1:]):
            fs += [bm.faces.new([r0[i], r0[(i + 1) % m], r1[(i + 1) % m], r1[i]]) for i in range(m)]
        bmesh.ops.remove_doubles(bm, verts=[v for rg in rings for v in rg], dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=[f for f in fs if f.is_valid])
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
    return cutter_from(bm, "well_cutter", pid)


# ---------------------------------------------------------------- recesses cut into the body
def diffuser_y(cfg, surf):
    return surf.face(False, 0.0, cfg["diffuser"]["ztop"] + 0.01, 0.0).y


def recess_cutter(cfg, surf, pid, nu):
    """Lamp troughs, grille mouth, corner intakes and the diffuser ramp, each tagged with the part it is cut from."""
    bm, ids = bmesh.new(), []

    def tag(part):
        ids.extend([pid[part]] * (len(bm.faces) - len(ids)))

    for s in (-1, 1):
        for end, part in (("front", "bumper_f"), ("rear", "bodyshell")):
            c = cfg["lamps"][end]
            solid_grid(bm, lambda u, v, o: surf.strip(s, end == "front", c, u, v, o), lin(0, 1, nu), [-0.5, 0.5], -c["depth"], 0.05)
            tag(part)
        c = cfg["intake"]
        solid_grid(bm, lambda u, v, o: surf.strip(s, True, c, u, v, o), lin(0, 1, max(3, nu // 2)), [-0.5, 0.5], -c["depth"], 0.05)
        tag("bumper_f")
    g = cfg["grille"]
    zm = (g["z0"] + g["z1"]) / 2
    solid_grid(bm, lambda x, z, o: surf.face(True, x * (1.0 if z > zm else 0.88), z, o),
               lin(-g["x"], g["x"], nu), [g["z0"], g["z1"]], -g["depth"], 0.06)
    tag("bumper_f")
    d, y0 = cfg["diffuser"], diffuser_y(cfg, surf)
    prism(bm, -d["x"], d["x"], [(y0 - 0.15, d["ztop"] + 0.04), (y0 + d["length"], -0.36), (y0 + d["length"], -0.60), (y0 - 0.15, -0.60)])
    tag("bumper_r")
    return cutter_from(bm, "recess_cutter", ids)


# ---------------------------------------------------------------- lamps
def lens_list(cfg):
    """(part name, side, end, u0, u1) for the 12 game lights."""
    for s, sn in ((-1, "l"), (1, "r")):
        for end in ("front", "rear"):
            for kind, u0, u1 in cfg["lamps"][end]["lens"]:
                yield ("indicator_%s%s" % (sn, end[0]) if kind == "indicator" else "%s_%s" % (kind, sn)), s, end, u0, u1


def lens_mesh(cfg, surf, s, end, u0, u1, level):
    """One lens: sits 10 mm behind the body surface in its trough; on the far LODs a sliver on the surface."""
    c, bm = cfg["lamps"][end], bmesh.new()
    nu = {"very_high": 10, "high": 6, "medium": 3}.get(level, 1)
    o0, o1 = (-0.004, 0.012) if level in ("low", "very_low") else (-c["depth"] - 0.002, -0.010)
    solid_grid(bm, lambda u, v, o: surf.strip(s, end == "front", c, u, v, o), lin(u0, u1, nu), [-0.30, 0.30], o0, o1)
    return mesh_of(bm, "lens")


# ---------------------------------------------------------------- trim pieces (grille slats, diffuser fins, exhaust tips)
def front_trim(cfg, surf, level):
    g, bm = cfg["grille"], bmesh.new()
    n = {"very_high": 12, "high": 8, "medium": 4}[level]
    for i in range(g["slats"]):
        z, w = g["z0"] + (g["z1"] - g["z0"]) * (i + 1) / (g["slats"] + 1), g["x"] * 0.93
        solid_grid(bm, lambda x, dz, o: surf.face(True, x, z, o) + Vector((0, 0, dz)), lin(-w, w, n), [-0.005, 0.005], -0.055, -0.016)
    return mesh_of(bm, "front_trim")


def rear_trim(cfg, surf):
    d, bm, y0 = cfg["diffuser"], bmesh.new(), diffuser_y(cfg, surf)
    y1 = y0 + d["length"] * 0.92
    for x in d["fins"]:
        prism(bm, x - 0.006, x + 0.006, [(y0 - 0.015, d["ztop"] - 0.01), (y1, -0.35), (y1, -0.385), (y0 - 0.015, -0.30)])
    return mesh_of(bm, "rear_trim")


TIP_X, TIP_Z = 0.40, -0.215


def exhaust_tips(cfg, surf, segs):
    """Two open tips in the outer bays of the diffuser."""
    bm, y0 = bmesh.new(), diffuser_y(cfg, surf)
    for x in (-TIP_X, TIP_X):
        prof = [(0.044, y0 + 0.18), (0.044, y0 - 0.025), (0.036, y0 - 0.025), (0.034, y0 + 0.08), (0.001, y0 + 0.08)]
        rings = [[bm.verts.new((x + r * math.cos(2 * math.pi * i / segs), y, TIP_Z + r * math.sin(2 * math.pi * i / segs)))
                  for i in range(segs)] for r, y in prof]
        fs = [bm.faces.new([a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]]) for a, b in zip(rings, rings[1:]) for i in range(segs)]
        bmesh.ops.recalc_face_normals(bm, faces=fs)
    return mesh_of(bm, "tips")


# ---------------------------------------------------------------- arch lips
def lip_mesh(cfg, surf, wheels, radii, segs):
    """A rolled lip round each opening, following the body surface, flared `out` metres past it."""
    bm, o, w = bmesh.new(), cfg["lip"]["out"], cfg["lip"]["width"]
    for n, c in wheels.items():
        s, r = (1 if c.x > 0 else -1), radii[n[-1]]
        prof = [(-0.004, -0.045), (-0.004, o * 0.7), (0.010, o), (w * 0.55, o * 0.62), (w * 0.9, 0.001), (w, -0.016)]
        rings, last = [], [None] * len(prof)
        for i in range(segs + 1):
            a, ring = math.radians(-20 + 220 * i / segs), []
            for j, (dr, dx) in enumerate(prof):
                y, z = c.y + (r + dr) * math.cos(a), c.z + 0.02 + (r + dr) * math.sin(a)
                loc = surf.hit(Vector((s * 3.0, y, z)), Vector((-s, 0, 0)))
                if loc is not None and abs(loc.x) > 0.75:
                    last[j] = abs(loc.x)
                ring.append(bm.verts.new((s * ((last[j] or abs(c.x) + 0.15) + dx), y, z)))
            rings.append(ring)
        fs = [bm.faces.new([a[j], a[j + 1], b[j + 1], b[j]]) for a, b in zip(rings, rings[1:]) for j in range(len(prof) - 1)]
        bmesh.ops.recalc_face_normals(bm, faces=fs)
        top = fs[(segs // 2) * (len(prof) - 1) + 2]      # an open sheet: the roll must look away from the car
        if top.normal.x * s < 0:
            bmesh.ops.reverse_faces(bm, faces=fs)
    return mesh_of(bm, "lips")


def jamb_mesh(surf, ys):
    """Dark strips behind the door shut lines, 3.2 cm inside the skin: without them the gap shows daylight."""
    bm = bmesh.new()
    zs = [-0.34 + 0.52 * i / 8 for i in range(9)]
    for s in (-1, 1):
        for y in ys:
            rows = []
            for z in zs:
                row = []
                for dy in (-0.035, 0.035):
                    loc = surf.hit(Vector((s * 3.0, y + dy, z)), Vector((-s, 0, 0)))
                    row.append(bm.verts.new((loc.x - s * 0.032, y + dy, z)))
                rows.append(row)
            fs = [bm.faces.new([a[0], a[1], b[1], b[0]]) for a, b in zip(rows, rows[1:])]
            fs[0].normal_update()
            if fs[0].normal.x * s < 0:
                bmesh.ops.reverse_faces(bm, faces=fs)
    return mesh_of(bm, "jamb")


# ---------------------------------------------------------------- wheel
def wheel(r_tire, x_out, x_in, segs, spokes):
    """Low-profile tyre, stepped rim lip, dished barrel, brake disc and twin spokes. Outer face at -X.
    Material slots: 0 tyre, 1 rim (wheel paint), 2 dark (barrel and disc)."""
    bm = bmesh.new()
    rb = r_tire - 0.078      # bead radius

    def lathe(prof, m, want):
        """Revolve (x, r) points round X. want(centre, normal) > 0 summed over the faces = oriented right."""
        rings = [[bm.verts.new((x, r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs))) for x, r in prof]
                 for i in range(segs)]
        fs, tot = [], 0.0
        for i in range(segs):
            for j in range(len(prof) - 1):
                f = bm.faces.new([rings[i][j], rings[i][j + 1], rings[(i + 1) % segs][j + 1], rings[(i + 1) % segs][j]])
                f.material_index = m
                f.normal_update()
                tot += f.calc_area() * want(f.calc_center_median(), f.normal)
                fs.append(f)
        if tot < 0:
            bmesh.ops.reverse_faces(bm, faces=fs)

    def away(c, n):
        return c.y * n.y + c.z * n.z

    def to_axis(c, n):
        return -away(c, n)

    def outer(c, n):
        return -n.x

    lathe([(x_out + 0.012, rb), (x_out, rb + 0.030), (x_out + 0.006, r_tire - 0.022), (x_out + 0.030, r_tire - 0.002),
           (x_out + 0.060, r_tire), (x_in - 0.060, r_tire), (x_in - 0.030, r_tire - 0.002), (x_in - 0.006, r_tire - 0.022),
           (x_in, rb + 0.030), (x_in - 0.012, rb)], 0, away)
    lathe([(x_in - 0.012, rb), (x_in - 0.012, 0.001)], 2, lambda c, n: n.x)                   # inner side closed
    if not spokes:                                                                           # far LODs: a plain wheel face
        lathe([(x_out + 0.012, rb), (x_out + 0.030, rb - 0.03), (x_out + 0.030, 0.001)], 1, outer)
        return bm
    lathe([(x_out + 0.012, rb), (x_out + 0.004, rb - 0.006), (x_out + 0.006, rb - 0.018), (x_out + 0.026, rb - 0.024)], 1, outer)
    lathe([(x_out + 0.026, rb - 0.024), (x_in - 0.014, rb - 0.018)], 2, to_axis)              # barrel seen from inside the dish
    lathe([(x_out + 0.105, 0.175), (x_out + 0.105, 0.001)], 2, outer)                        # brake disc
    lathe([(x_out + 0.105, 0.052), (x_out + 0.066, 0.050), (x_out + 0.056, 0.038), (x_out + 0.056, 0.001)], 1, outer)   # hub
    for k in range(5):
        for off in (-0.16, 0.16):
            a = 2 * math.pi * k / 5 + math.pi / 2
            p0 = Vector((0, math.cos(a + off * 1.5), math.sin(a + off * 1.5))) * 0.036
            p1 = Vector((0, math.cos(a + off), math.sin(a + off))) * (rb - 0.014)
            d = (p1 - p0).normalized()
            t = Vector((0, -d.z, d.y))
            ends = []
            for p, hw, xf, th in ((p0, 0.017, x_out + 0.066, 0.030), (p1, 0.011, x_out + 0.012, 0.024)):
                ends.append([bm.verts.new(Vector((x, 0, 0)) + p + t * h) for x, h in
                             ((xf, hw * 0.7), (xf, -hw * 0.7), (xf + th, -hw), (xf + th, hw))])
            fs = [bm.faces.new(ends[0]), bm.faces.new(ends[1])]
            fs += [bm.faces.new([ends[0][i], ends[0][(i + 1) % 4], ends[1][(i + 1) % 4], ends[1][i]]) for i in range(4)]
            bmesh.ops.recalc_face_normals(bm, faces=fs)
            for f in fs:
                f.material_index = 1
    return bm
