"""weapon-forge: Universal Bespoke FiveM Weapon Sculpting, Shading, 2D SDF, Screen & Export SDK.

Composable library imported by any per-set bespoke script (`weapon_<id>/source/build_<id>.py`)
so agents can sculpt ANY weapon silhouette, ANY aesthetic (clean designer, racing, monochrome,
kawaii plush/organic SDF, gothic chrome filigree, mecha, crystal, demon/dragon, lightning, or
completely new original hybrids), ANY 2D vector texture, ANY custom 1920x1080 screen overlay,
and ANY standalone 3D Kill.Prop finisher across all 7 FiveM slots without being bound to presets.

Zero external dependencies beyond Blender 4.2.3 built-in Python (bpy, bmesh, mathutils, numpy, stdlib).
"""
import math
import os
import random
import struct
import sys
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

TAU = math.tau

# Exact FiveM slot skeletons (matches weapon-anatomy.md, validate_model.py & export_ydr.py)
SKELETONS = {
    "melee": [
        ("Gun_Root", None, (0.0, 0.0, 0.0)),
        ("Gun_GripR", "Gun_Root", (-0.045597, 0.002018, 0.012259)),
        ("Gun_Main_Bone", "Gun_GripR", (0.0, 0.0, 0.0)),
    ],
    "revolver": [
        ("Gun_Root", None, (0.0, 0.0, 0.0)),
        ("Gun_GripR", "Gun_Root", (-0.0948, -0.0167, -0.0614)),
        ("Gun_Main_Bone", "Gun_GripR", (0.0, 0.0, 0.0)),
        ("gun_crane", "Gun_Main_Bone", (0.072, 0.005, 0.0)),
        ("gun_cylinder", "gun_crane", (0.066, -0.005, -0.026)),
        ("Gun_VFX_Eject", "gun_cylinder", (0.0, 0.0, 0.0)),
        ("WAPClip", "gun_cylinder", (0.0, 0.0, 0.0)),
        ("Gun_Muzzle", "Gun_Main_Bone", (0.2468, 0.0, 0.0389)),
        ("Gun_Trigger_Pr", "Gun_Main_Bone", (0.007, 0.0, -0.007)),
        ("Gun_Hammer", "Gun_Main_Bone", (-0.027, 0.0, 0.037)),
    ],
}

SLOT_PREFIX = {
    "poolcue": "p",
    "bottle": "b",
    "machete": "m",
    "knuckle": "k",
    "revolver": "r",
    "knife": "knife",
    "bat": "bat",
}


# ---------------------------------------------------------------------------
# Color, Transform & PNG Helpers
# ---------------------------------------------------------------------------

def hex_srgb(h):
    s = h.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)


def hex_linear(h):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = hex_srgb(h)
    return (lin(r), lin(g), lin(b), 1.0)


def xform(loc=(0.0, 0.0, 0.0), rot_deg=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
    sx, sy, sz = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return (
        Matrix.Translation(Vector(loc))
        @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((sx, sy, sz, 1.0))
    )


def save_rgba_png(path, rgba_u8):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    h, w, _ = rgba_u8.shape
    raw = b"".join(b"\x00" + rgba_u8[y].tobytes() for y in range(h))
    comp = zlib.compress(raw, level=6)

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    return path


# ---------------------------------------------------------------------------
# 1. Universal Multi-Material WeaponForge + Organic SDF Voxel Fuser
# ---------------------------------------------------------------------------

class WeaponForge:
    """Composable multi-material BMesh collector supporting CAD, organic SDF fusion & sculpt-forge imports."""

    def __init__(self):
        self.parts = {}

    def put(self, bm, mat_key, mat=None, flat_shade=False):
        if mat is not None:
            bmesh.ops.transform(bm, matrix=mat, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("_tmp_wc")
        bm.to_mesh(me)
        bm.free()
        dst, _ = self.parts.setdefault(mat_key, (bmesh.new(), flat_shade))
        dst.from_mesh(me)
        bpy.data.meshes.remove(me)
        return self

    def put_object(self, ob, mat_key, mat=None, flat_shade=False):
        """Merge an existing Blender mesh object (e.g. from sculpt-forge OpenVDB SDF) into this weapon."""
        deps = bpy.context.evaluated_depsgraph_get()
        eval_ob = ob.evaluated_get(deps)
        me = bpy.data.meshes.new_from_object(eval_ob)
        bm = bmesh.new()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        m_all = (mat @ ob.matrix_world) if mat is not None else ob.matrix_world.copy()
        return self.put(bm, mat_key, mat=m_all, flat_shade=flat_shade)

    def put_sdf_smooth(self, bms, mat_key, voxel_size=0.0014, smooth_iters=4, target_tris=2200, mat=None):
        """Fuse arbitrary BMesh primitives seamlessly via Blender OpenVDB VOXEL remesh + smooth + decimate.
        Ideal for organic puffy silhouettes: chibi mascots, bows, hearts, animal heads, clouds, flames, drips!
        """
        if not isinstance(bms, (list, tuple)):
            bms = [bms]
        comb = bmesh.new()
        for src in bms:
            tmp_m = bpy.data.meshes.new("_sdf_in")
            src.to_mesh(tmp_m)
            src.free()
            comb.from_mesh(tmp_m)
            bpy.data.meshes.remove(tmp_m)

        me = bpy.data.meshes.new("_sdf_vdb")
        comb.to_mesh(me)
        comb.free()
        ob = bpy.data.objects.new("_sdf_vdb", me)
        sc = bpy.context.scene
        sc.collection.objects.link(ob)

        rem = ob.modifiers.new("Remesh", "REMESH")
        rem.mode = "VOXEL"
        rem.voxel_size = float(voxel_size)
        rem.use_smooth_shade = True

        if smooth_iters > 0:
            sm = ob.modifiers.new("Smooth", "SMOOTH")
            sm.factor = 0.55
            sm.iterations = int(smooth_iters)

        deps = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(deps)
        cur_tris = sum(max(1, len(p.vertices) - 2) for p in ev.data.polygons)
        if target_tris > 0 and cur_tris > target_tris:
            dec = ob.modifiers.new("Decimate", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = max(0.03, min(1.0, float(target_tris) / float(cur_tris)))
            dec.use_collapse_triangulate = True

        deps = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(deps)
        out_me = bpy.data.meshes.new_from_object(ev)
        out_bm = bmesh.new()
        out_bm.from_mesh(out_me)
        bpy.data.meshes.remove(out_me)
        sc.collection.objects.unlink(ob)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        return self.put(out_bm, mat_key, mat=mat, flat_shade=False)


# ---------------------------------------------------------------------------
# 2. Universal Parametric 3D Geometry Primitives (Style-Agnostic!)
# ---------------------------------------------------------------------------

def lathe(profile, seg=32, phase=0.0, oval_y=1.0, cap_start=True, cap_end=True):
    """Revolved profile [(radius, z), ...] along Z with optional elliptical Y flattening."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        rr = max(1e-5, float(r))
        rings.append([
            bm.verts.new((rr * math.cos(phase + i / seg * TAU), rr * math.sin(phase + i / seg * TAU) * oval_y, z))
            for i in range(seg)
        ])
    for lo, hi in zip(rings, rings[1:]):
        for j in range(seg):
            k = (j + 1) % seg
            bm.faces.new((lo[j], lo[k], hi[k], hi[j]))
    if cap_start:
        bm.faces.new(list(reversed(rings[0])))
    if cap_end:
        bm.faces.new(rings[-1])
    return bm


def loft(rings, cap_start=True, cap_end=True):
    """Loft any sequence of equal-length 3D vertex rings into a watertight solid."""
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(vr[0])
    for r0, r1 in zip(vr, vr[1:]):
        for j in range(n):
            jn = (j + 1) % n
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    if cap_start:
        bm.faces.new(list(reversed(vr[0])))
    if cap_end:
        bm.faces.new(vr[-1])
    return bm


def blade_loft(z0, z1, shape_fn, steps=40, double_edge=False, fuller_depth=0.0, hollow_grind=0.0):
    """Universal 3D blade builder!
    shape_fn(t) for t in [0..1] returns (x_spine, x_mid, x_edge, hy_spine, hy_mid).
    Cutting edge faces +X; spine faces -X. Supports drop-point, tanto, katana, karambit,
    cleaver, scalloped cloud edge, kris wave, crystal shard, beam saber, scythe, or spear!
    Set hollow_grind in [0.15..0.55] for concave hollow-ground bevels with razor shinogi highlights.
    """
    hg = max(0.0, min(0.65, float(hollow_grind)))
    rings = []
    for i in range(steps + 1):
        t = i / float(steps)
        z = z0 + (z1 - z0) * t
        x_sp, x_mid, x_ed, hy_sp, hy_mid = shape_fn(t)
        f_dip = max(0.0, fuller_depth * math.sin(t * math.pi)) if 0.08 < t < 0.82 else 0.0
        hy_f = max(0.0003, hy_mid - f_dip)
        if hg > 0.0:
            x_r = x_mid + (x_ed - x_mid) * 0.14
            x_h = x_mid + (x_ed - x_mid) * 0.56
            x_mb = x_ed - (x_ed - x_mid) * 0.12
            hy_r = max(0.0003, hy_mid * 0.94)
            hy_h = max(0.00025, hy_mid * 0.44 * (1.0 - hg * 0.65))
            hy_mb = max(0.00018, hy_mid * 0.16)
            if double_edge:
                x_rs = x_mid - (x_mid - x_sp) * 0.14
                x_hs = x_mid - (x_mid - x_sp) * 0.56
                x_mbs = x_sp + (x_mid - x_sp) * 0.12
                rings.append([
                    (x_ed, 0.0, z),
                    (x_mb, +hy_mb, z),
                    (x_h, +hy_h, z),
                    (x_r, +hy_r, z),
                    (x_mid, +hy_f, z),
                    (x_rs, +hy_r, z),
                    (x_hs, +hy_h, z),
                    (x_mbs, +hy_mb, z),
                    (x_sp, 0.0, z),
                    (x_mbs, -hy_mb, z),
                    (x_hs, -hy_h, z),
                    (x_rs, -hy_r, z),
                    (x_mid, -hy_f, z),
                    (x_r, -hy_r, z),
                    (x_h, -hy_h, z),
                    (x_mb, -hy_mb, z),
                ])
            else:
                x_sh = x_sp + min(0.0020, abs(x_mid - x_sp) * 0.35)
                rings.append([
                    (x_ed, 0.0, z),
                    (x_mb, +hy_mb, z),
                    (x_h, +hy_h, z),
                    (x_r, +hy_r, z),
                    (x_mid, +hy_f, z),
                    (x_sh, +hy_sp, z),
                    (x_sp, 0.0, z),
                    (x_sh, -hy_sp, z),
                    (x_mid, -hy_f, z),
                    (x_r, -hy_r, z),
                    (x_h, -hy_h, z),
                    (x_mb, -hy_mb, z),
                ])
        else:
            x_bev = x_ed - (x_ed - x_mid) * 0.36
            if double_edge:
                x_bev_sp = x_sp + (x_mid - x_sp) * 0.36
                rings.append([
                    (x_ed, 0.0, z),
                    (x_bev, +hy_mid * 0.48, z),
                    (x_mid, +hy_f, z),
                    (x_bev_sp, +hy_mid * 0.48, z),
                    (x_sp, 0.0, z),
                    (x_bev_sp, -hy_mid * 0.48, z),
                    (x_mid, -hy_f, z),
                    (x_bev, -hy_mid * 0.48, z),
                ])
            else:
                x_sh = x_sp + min(0.0020, abs(x_mid - x_sp) * 0.35)
                rings.append([
                    (x_ed, 0.0, z),
                    (x_bev, +hy_mid * 0.46, z),
                    (x_mid, +hy_f, z),
                    (x_sh, +hy_sp, z),
                    (x_sp, 0.0, z),
                    (x_sh, -hy_sp, z),
                    (x_mid, -hy_f, z),
                    (x_bev, -hy_mid * 0.46, z),
                ])
    return loft(rings, cap_start=True, cap_end=True)


def glow_spine_strip(z0, z1, shape_fn, steps=40, placement="spine", width=0.0032, proud=0.0007, t_range=(0.06, 0.94)):
    """Conformal 3D glowing energy strip hugging a blade_loft profile along 'spine', 'edge', 'fuller', or 'center'."""
    t_lo, t_hi = max(0.0, float(t_range[0])), min(1.0, float(t_range[1]))
    assert t_hi > t_lo
    if placement == "fuller":
        out = bmesh.new()
        for sy in (-1.0, 1.0):
            rings = []
            for i in range(steps + 1):
                u = i / float(steps)
                t = t_lo + (t_hi - t_lo) * u
                z = z0 + (z1 - z0) * t
                _, x_mid, _, _, hy_mid = shape_fn(t)
                env = max(0.12, math.sin(u * math.pi) ** 0.35)
                hw = max(0.0003, width * 0.5 * env)
                y_in = sy * max(0.0002, hy_mid - proud * 0.4)
                y_out = sy * (hy_mid + proud * env)
                pts = [
                    (x_mid - hw, y_in, z),
                    (x_mid - hw * 0.55, y_out, z),
                    (x_mid + hw * 0.55, y_out, z),
                    (x_mid + hw, y_in, z),
                ]
                rings.append(pts if sy > 0 else list(reversed(pts)))
            _append_bm(out, loft(rings, cap_start=True, cap_end=True))
        return out

    rings = []
    for i in range(steps + 1):
        u = i / float(steps)
        t = t_lo + (t_hi - t_lo) * u
        z = z0 + (z1 - z0) * t
        x_sp, x_mid, x_ed, hy_sp, hy_mid = shape_fn(t)
        env = max(0.12, math.sin(u * math.pi) ** 0.32)
        w_cur = max(0.0004, width * env)
        if placement == "edge":
            x_a = x_ed - min(w_cur, max(0.0004, abs(x_ed - x_mid) * 0.55))
            x_b = x_ed + proud * 0.45 * env
            hy = max(0.00035, hy_mid * 0.32 + proud * env)
        elif placement == "center":
            x_a = x_mid - w_cur * 0.5
            x_b = x_mid + w_cur * 0.5
            hy = hy_mid + proud * env
        else:
            x_a = x_sp - proud * 0.55 * env
            x_b = x_sp + min(w_cur, max(0.0005, abs(x_mid - x_sp) * 0.72))
            hy = max(0.0005, hy_sp + proud * env)
        xm = 0.5 * (x_a + x_b)
        rings.append([
            (x_b, 0.0, z),
            (xm, +hy, z),
            (x_a, +hy * 0.65, z),
            (x_a, -hy * 0.65, z),
            (xm, -hy, z),
        ])
    return loft(rings, cap_start=True, cap_end=True)


def molded_box(sx, sy, sz, fillet=0.0018, segs=3):
    """Smooth CNC / injection-molded rounded block."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if fillet > 0.0:
        sf = min(fillet, sx * 0.42, sy * 0.42, sz * 0.42)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=sf, segments=segs, profile=0.55, affect="EDGES")
    return bm


def sphere_prim(radius=0.01, seg_u=20, seg_v=12, scale=(1.0, 1.0, 1.0), loc=(0.0, 0.0, 0.0)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg_u, v_segments=seg_v, radius=radius)
    bmesh.ops.transform(bm, matrix=xform(loc=loc, scale=scale), verts=bm.verts)
    return bm


def extrude_poly_2d(pts_2d, thickness, bevel=0.0010, segs=2, plane="XZ"):
    """Extrude ANY arbitrary 2D closed polygon loop [(a, b), ...] into a crisp beveled 3D solid.
    Supports gothic crosses, wings, bows, crowns, kanji crests, scythe heads, knuckle guards, pistol slides!
    """
    bm = bmesh.new()
    ht = thickness * 0.5

    def to3(a, b, d):
        if plane == "XZ":
            return (a, d, b)
        if plane == "YZ":
            return (d, a, b)
        return (a, b, d)

    front = [bm.verts.new(to3(a, b, -ht)) for a, b in pts_2d]
    back = [bm.verts.new(to3(a, b, +ht)) for a, b in pts_2d]
    n = len(pts_2d)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    bm.faces.new(list(reversed(front)))
    bm.faces.new(back)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        sb = min(bevel, ht * 0.45)
        try:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=sb, segments=segs, profile=0.55, affect="EDGES", clamp_overlap=True)
        except Exception:
            pass
    return bm


def beveled_ring(outer_r, inner_r, half_t, seg=28, plane="XZ"):
    """Smooth chamfered ring in XZ, YZ, or XY plane (pommel rings, knuckle finger holes, halo rings)."""
    bm = bmesh.new()
    ch = min(0.0016, half_t * 0.44, max(0.0002, (outer_r - inner_r) * 0.34))
    profile = [
        (outer_r, half_t - ch), (outer_r - ch, half_t),
        (inner_r + ch, half_t), (inner_r, half_t - ch),
        (inner_r, -half_t + ch), (inner_r + ch, -half_t),
        (outer_r - ch, -half_t), (outer_r, -half_t + ch),
    ]

    def pt(r, a, d):
        c, s = r * math.cos(a), r * math.sin(a)
        if plane == "XZ":
            return (c, d, s)
        if plane == "YZ":
            return (d, c, s)
        return (c, s, d)

    loops = [[bm.verts.new(pt(r, i / seg * TAU, d)) for i in range(seg)] for r, d in profile]
    np_ = len(loops)
    for s in range(seg):
        sn = (s + 1) % seg
        for p in range(np_):
            pn = (p + 1) % np_
            bm.faces.new((loops[p][s], loops[p][sn], loops[pn][sn], loops[pn][s]))
    return bm


def tube_along_path(points, radius_fn, seg=14, closed=False, aspect=1.0):
    """Sweep a circular or elliptical cross-section along ANY 3D curve (helix wraps, chains, horns, ribbons, cables)."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    assert n >= 2
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        t = i / float(max(1, n - 1))
        if closed:
            tang = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        elif i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        if tang.length < 1e-6:
            tang = Vector((0.0, 0.0, 1.0))
        if prev_n is None:
            ref = Vector((1.0, 0.0, 0.0)) if abs(tang.x) < 0.8 else Vector((0.0, 1.0, 0.0))
            nrm = tang.cross(ref).normalized()
        else:
            nrm = (prev_n - tang * prev_n.dot(tang))
            nrm = nrm.normalized() if nrm.length > 1e-5 else tang.cross(Vector((0.0, 1.0, 0.0))).normalized()
        prev_n = nrm
        binrm = tang.cross(nrm).normalized()
        rad = float(radius_fn(t)) if callable(radius_fn) else float(radius_fn)
        rings.append([
            p + nrm * (math.cos(k / seg * TAU) * rad) + binrm * (math.sin(k / seg * TAU) * rad * aspect)
            for k in range(seg)
        ])
    bm = bmesh.new()
    vr = [[bm.verts.new(v) for v in r] for r in rings]
    pairs = list(zip(vr, vr[1:])) + ([(vr[-1], vr[0])] if closed else [])
    for r0, r1 in pairs:
        for j in range(seg):
            jn = (j + 1) % seg
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    if not closed:
        bm.faces.new(list(reversed(vr[0])))
        bm.faces.new(vr[-1])
    return bm


def helix_points(z0, z1, r_fn, turns=3.0, steps=72, phase=0.0):
    """Generate 3D helix path around Z for cords, thorns, ribbons, chains, or glowing veins."""
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        z = z0 + (z1 - z0) * t
        r = float(r_fn(t)) if callable(r_fn) else float(r_fn)
        a = phase + t * turns * TAU
        pts.append((r * math.cos(a), r * math.sin(a), z))
    return pts


def puffy_medallion(forge, center, normal_axis, radius=0.0145, depth=0.0050, emblem_bm=None,
                    bezel_mat="charcoal", rim_mat="chrome", dome_mat="accent", emblem_mat="primary"):
    """Mount ANY custom 3D emblem inside a recessed chrome-bezel puffy candy dome."""
    rot = Vector(normal_axis).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    base_m = Matrix.Translation(Vector(center)) @ rot
    forge.put(lathe([
        (radius * 1.12, -depth * 0.35), (radius * 1.15, depth * 0.10),
        (radius * 1.06, depth * 0.36), (radius * 0.90, depth * 0.36), (radius * 0.86, depth * 0.14),
    ], seg=32), bezel_mat, base_m)
    forge.put(lathe([
        (radius * 0.92, depth * 0.16), (radius * 1.02, depth * 0.34),
        (radius * 0.94, depth * 0.44), (radius * 0.82, depth * 0.30),
    ], seg=32), rim_mat, base_m)
    dome = [(max(0.0008, radius * 0.86 * math.cos(i / 7.0 * math.pi * 0.5)),
             depth * 0.24 + depth * 0.62 * math.sin(i / 7.0 * math.pi * 0.5)) for i in range(8)]
    forge.put(lathe(dome, seg=28), dome_mat, base_m)
    if emblem_bm is not None:
        forge.put(emblem_bm, emblem_mat, base_m @ Matrix.Translation((0.0, 0.0, depth * 0.82)))


def dangling_charm(forge, anchor, charm_bm, chain_beads=4, tilt_deg=-26.0, chain_mat="chrome", charm_mat="accent"):
    """Hang ANY custom 3D charm (hangtag, fruit, heart, cross, crystal, bell) off a chrome ball-chain."""
    base_m = Matrix.Translation(Vector(anchor)) @ Matrix.Rotation(math.radians(tilt_deg), 4, "Y")
    forge.put(beveled_ring(0.0026, 0.0012, 0.0010, seg=14, plane="XZ"), chain_mat, base_m)
    for k in range(chain_beads):
        forge.put(sphere_prim(0.00115, seg_u=10, seg_v=6), chain_mat, base_m @ Matrix.Translation((0.0, 0.0, -(0.0028 + k * 0.0022))))
    drop = 0.0040 + chain_beads * 0.0022 + 0.0045
    forge.put(charm_bm, charm_mat, base_m @ Matrix.Translation((0.0, 0.0, -drop)))


def sawback_row(forge, z_list, x_fn, hy_fn, mat_key, depth=0.0045):
    for tz in z_list:
        xs = float(x_fn(tz))
        hy = max(0.0028, float(hy_fn(tz)) * 1.45)
        forge.put(molded_box(depth, hy, 0.0056, fillet=0.0006, segs=2), mat_key, xform((xs - depth * 0.72, 0.0, tz), (0.0, -28.0, 0.0)))


def rivet_row(forge, pts_normals, radius=0.0018, height=0.0010, seg=6, mat_key="chrome"):
    for pt, nrm in pts_normals:
        rot = Vector(nrm).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        forge.put(lathe([(radius, 0.0), (radius * 0.9, height)], seg=seg), mat_key, Matrix.Translation(Vector(pt)) @ rot)


# ---------------------------------------------------------------------------
# 2B. Composable Organic, Decorative & Multi-Slot Anatomical 3D Builders
# ---------------------------------------------------------------------------

def _append_bm(dst, src, mat=None):
    if len(src.verts) > 0:
        if mat is not None:
            bmesh.ops.transform(src, matrix=mat, verts=src.verts)
        bmesh.ops.recalc_face_normals(src, faces=src.faces)
        vmap = {v: dst.verts.new(v.co) for v in src.verts}
        for f in src.faces:
            try:
                dst.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                pass
    src.free()
    return dst


def _chaikin_2d(pts, iters=2, closed=True):
    cur = list(pts)
    for _ in range(int(iters)):
        n = len(cur)
        if n < 3:
            break
        out = []
        end = n if closed else n - 1
        if not closed:
            out.append(cur[0])
        for i in range(end):
            a = cur[i]
            b = cur[(i + 1) % n]
            if abs(a[0] - b[0]) < 1e-8 and abs(a[1] - b[1]) < 1e-8:
                out.append(a)
            else:
                out.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
                out.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))
        if not closed:
            out.append(cur[-1])
        cur = out
    return cur


def _circle_2d(r, n=22, cx=0.0, cy=0.0, phase=0.0):
    return [(cx + r * math.cos(phase + i / float(n) * TAU), cy + r * math.sin(phase + i / float(n) * TAU)) for i in range(n)]


def _resample_path(points, step):
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return []
    first_t = (pts[1] - pts[0])
    first_t = first_t.normalized() if first_t.length > 1e-7 else Vector((0.0, 0.0, 1.0))
    out = [(pts[0].copy(), first_t)]
    travelled = 0.0
    for a, b in zip(pts, pts[1:]):
        d = b - a
        seg_l = d.length
        if seg_l < 1e-7:
            continue
        u = d / seg_l
        travelled += seg_l
        while travelled >= step:
            travelled -= step
            out.append((b - u * travelled, u.copy()))
    return out


def _torus_oval(rx, ry, minor_r, seg=16, tube_seg=8, plane="XY"):
    """True constant-wire-radius oval torus (no squashed minor cross-section)."""
    rx = max(1e-4, float(rx))
    ry = max(1e-4, float(ry))
    mr = max(1e-4, float(minor_r))
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = i / float(seg) * TAU
        ca, sa = math.cos(a), math.sin(a)
        cx, cy = rx * ca, ry * sa
        tx, ty = -rx * sa, ry * ca
        tl = max(1e-7, math.hypot(tx, ty))
        nx, ny = ty / tl, -tx / tl
        ring = []
        for j in range(tube_seg):
            b = j / float(tube_seg) * TAU
            cb, sb = math.cos(b), math.sin(b)
            px = cx + mr * cb * nx
            py = cy + mr * cb * ny
            pz = mr * sb
            if plane == "XZ":
                ring.append(bm.verts.new((px, pz, py)))
            elif plane == "YZ":
                ring.append(bm.verts.new((pz, px, py)))
            else:
                ring.append(bm.verts.new((px, py, pz)))
        rings.append(ring)
    for i in range(seg):
        r0, r1 = rings[i], rings[(i + 1) % seg]
        for j in range(tube_seg):
            jn = (j + 1) % tube_seg
            bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def extrude_loops_2d(loops, thickness, bevel=0.0014, bevel_res=2, plane="XZ", compensate_offset=True):
    """Extrude multi-loop 2D shapes WITH inner cutouts (finger holes, trigger guards, gothic windows) into a beveled solid.
    Total thickness equals `thickness` exactly (compensates symmetric Blender Curve extrude + bevel_depth).
    """
    cu = bpy.data.curves.new("_wc_c2d", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    b = max(0.0, min(float(bevel), float(thickness) * 0.36))
    cu.extrude = max(0.00015, float(thickness) * 0.5 - b)
    cu.bevel_depth = b
    cu.bevel_resolution = int(bevel_res)
    cu.offset = -b if compensate_offset else 0.0
    for loop in loops:
        if len(loop) < 3:
            continue
        sp = cu.splines.new("POLY")
        sp.points.add(len(loop) - 1)
        for p, (ax, ay) in zip(sp.points, loop):
            p.co = (float(ax), float(ay), 0.0, 1.0)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new("_wc_c2d", cu)
    sc = bpy.context.scene
    sc.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    sc.collection.objects.unlink(ob)
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    degen = [f for f in bm.faces if f.calc_area() < 1e-11]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")
    if plane == "XZ":
        bmesh.ops.transform(bm, matrix=Matrix.Rotation(math.radians(90.0), 4, "X"), verts=bm.verts)
    elif plane == "YZ":
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Rotation(math.radians(90.0), 4, "Y") @ Matrix.Rotation(math.radians(90.0), 4, "Z"),
            verts=bm.verts,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def sculpt_bow_3d(width=0.044, height=0.026, depth=0.011, tail_len=0.030, puffy=0.68, seg=20, return_parts=False):
    """Sculpted 3D hollow-loop puffed ribbon bow facing -Y with pinched pillow knot & flowing swallowtail tails."""
    hw = float(width) * 0.5
    ht = max(0.0010, float(depth) * 0.16)
    pf = max(0.25, min(1.35, float(puffy)))

    def build_half_loop():
        c_pts = []
        hz_list = []
        for i in range(seg + 1):
            t = i / float(seg)
            s = math.sin(t * math.pi)
            cx = hw * (0.10 + 0.90 * (max(0.0, s) ** 0.82))
            cy = -depth * 0.44 * pf * math.sin(t * TAU)
            cz = height * 0.08 * s
            c_pts.append(Vector((cx, cy, cz)))
            hz_list.append(height * (0.18 + 0.34 * (max(0.0, s) ** 0.68)))
        rings = []
        for i, p in enumerate(c_pts):
            p_prev = c_pts[max(0, i - 1)]
            p_next = c_pts[min(len(c_pts) - 1, i + 1)]
            tx, ty = p_next.x - p_prev.x, p_next.y - p_prev.y
            tl = max(1e-7, math.hypot(tx, ty))
            nx, ny = ty / tl, -tx / tl
            hz = hz_list[i]
            n_vec = Vector((nx, ny, 0.0))
            z_vec = Vector((0.0, 0.0, 1.0))
            rings.append([
                p + n_vec * (ht * math.cos(k / 8.0 * TAU)) + z_vec * (hz * math.sin(k / 8.0 * TAU))
                for k in range(8)
            ])
        return loft(rings, cap_start=True, cap_end=True)

    ribbon_bm = bmesh.new()
    _append_bm(ribbon_bm, build_half_loop())
    _append_bm(ribbon_bm, build_half_loop(), Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0)))

    if tail_len > 0.002:
        for sx in (-1.0, 1.0):
            t_steps = 10
            t_rings = []
            for i in range(t_steps + 1):
                u = i / float(t_steps)
                px = sx * (hw * 0.14 + hw * 0.56 * (u ** 0.92))
                py = -depth * (0.12 - 0.14 * math.sin(u * math.pi) - 0.08 * u)
                pz = -height * 0.14 - float(tail_len) * u
                rw = hw * (0.16 + 0.12 * u) * (1.0 - 0.32 * max(0.0, (u - 0.80) / 0.20))
                rt = ht * (0.85 - 0.30 * u)
                t_rings.append([
                    (px - rw, py, pz),
                    (px - rw * 0.6, py - rt, pz),
                    (px + rw * 0.6, py - rt, pz),
                    (px + rw, py, pz),
                    (px + rw * 0.6, py + rt, pz),
                    (px - rw * 0.6, py + rt, pz),
                ])
            _append_bm(ribbon_bm, loft(t_rings, cap_start=True, cap_end=True))

    kr = max(0.0028, hw * 0.22)
    kh = height * 0.24
    knot_prof = [
        (kr * 0.62, -kh), (kr * 0.98, -kh * 0.58), (kr * 0.90, 0.0),
        (kr * 0.98, +kh * 0.58), (kr * 0.62, +kh),
    ]
    knot_bm = lathe(knot_prof, seg=18, oval_y=max(0.75, (depth * 0.48) / kr))
    bmesh.ops.recalc_face_normals(knot_bm, faces=knot_bm.faces)
    if return_parts:
        bmesh.ops.recalc_face_normals(ribbon_bm, faces=ribbon_bm.faces)
        return ribbon_bm, knot_bm
    _append_bm(ribbon_bm, knot_bm)
    return ribbon_bm


def sculpt_wing_pair(span=0.068, chord=0.034, thickness=0.0055, style="angel", layers=2,
                     feathers=6, sweep_deg=18.0, dihedral_deg=10.0, gap=0.008):
    """Symmetric 3D pair of sculpted wings (-X / +X) in styles: 'angel', 'bat', 'butterfly', 'mecha'."""
    out = bmesh.new()
    sweep_r = math.radians(sweep_deg)
    dihed_r = math.radians(dihedral_deg)
    wing_m = (
        Matrix.Translation((gap, 0.0, 0.0))
        @ Matrix.Rotation(+dihed_r, 4, "Z")
        @ Matrix.Rotation(-sweep_r, 4, "Y")
    )

    def build_right():
        rbm = bmesh.new()
        if style == "bat":
            arm_pts = [
                (0.0, 0.0, 0.0),
                (span * 0.34, 0.001, chord * 0.42),
                (span * 0.72, 0.002, chord * 0.56),
                (span * 1.00, 0.003, chord * 0.34),
            ]
            _append_bm(rbm, tube_along_path(arm_pts, lambda t: thickness * (0.48 - 0.24 * t), seg=8))
            claw_pts = [(span * 0.34, 0.001, chord * 0.42), (span * 0.36, -0.001, chord * 0.68), (span * 0.30, -0.002, chord * 0.78)]
            _append_bm(rbm, tube_along_path(claw_pts, lambda t: thickness * 0.32 * (1.0 - 0.82 * t), seg=6))
            joint = Vector((span * 0.34, 0.001, chord * 0.42))
            tips = [
                (span * 0.98, chord * 0.30),
                (span * 0.86, -chord * 0.16),
                (span * 0.58, -chord * 0.38),
                (span * 0.26, -chord * 0.44),
            ]
            for tx, tz in tips:
                mid = (joint + Vector((tx, 0.002, tz))) * 0.5 + Vector((0.0, 0.0015, chord * 0.05))
                _append_bm(rbm, tube_along_path([joint, mid, Vector((tx, 0.002, tz))], lambda t: thickness * 0.28 * (1.0 - 0.65 * t), seg=6))
            web = [(0.0, 0.0), (span * 0.34, chord * 0.42), (span * 0.72, chord * 0.56), (span * 1.00, chord * 0.34)]
            for (ax, az), (bx, bz) in zip(tips, tips[1:] + [(0.0, -chord * 0.14)]):
                web.append((ax, az))
                web.append((0.5 * (ax + bx) * 0.94, 0.5 * (az + bz) + chord * 0.13))
            web.append((0.0, -chord * 0.14))
            _append_bm(rbm, extrude_poly_2d(_chaikin_2d(web, 1), thickness * 0.42, bevel=thickness * 0.14, segs=1, plane="XZ"))
        elif style == "butterfly":
            upper = _chaikin_2d([
                (0.001, 0.002), (span * 0.28, chord * 0.72), (span * 0.78, chord * 0.92),
                (span * 1.02, chord * 0.52), (span * 0.86, chord * 0.04), (span * 0.26, -chord * 0.06),
            ], 2)
            lower = _chaikin_2d([
                (0.001, -0.002), (span * 0.28, -chord * 0.08), (span * 0.74, -chord * 0.24),
                (span * 0.58, -chord * 0.86), (span * 0.18, -chord * 0.74),
            ], 2)
            _append_bm(rbm, extrude_poly_2d(upper, thickness * 0.58, bevel=thickness * 0.22, segs=2, plane="XZ"))
            _append_bm(rbm, extrude_poly_2d(lower, thickness * 0.52, bevel=thickness * 0.20, segs=2, plane="XZ"))
            for vein in (
                [(0.002, 0.0, 0.002), (span * 0.45, -thickness * 0.26, chord * 0.46), (span * 0.88, -thickness * 0.18, chord * 0.56)],
                [(0.002, 0.0, -0.002), (span * 0.36, -thickness * 0.24, -chord * 0.32), (span * 0.56, -thickness * 0.16, -chord * 0.68)],
            ):
                _append_bm(rbm, tube_along_path(vein, lambda t: thickness * 0.26 * (1.0 - 0.55 * t), seg=6))
        elif style == "mecha":
            nf = max(3, int(feathers))
            for k in range(nf):
                u = k / float(max(1, nf - 1))
                fl = span * (1.0 - 0.38 * u)
                fc = chord * (0.28 - 0.06 * u)
                z_off = chord * (0.36 - 0.58 * u)
                ang = -14.0 - 18.0 * u
                poly = [(0.0, -fc * 0.4), (fl * 0.82, -fc * 0.46), (fl, 0.0), (fl * 0.76, fc * 0.52), (0.0, fc * 0.45)]
                _append_bm(
                    rbm,
                    extrude_poly_2d(poly, thickness * (0.78 - 0.16 * u), bevel=thickness * 0.18, segs=1, plane="XZ"),
                    xform((span * 0.05 * u, -thickness * 0.18 * (k % 2), z_off), (0.0, ang, 0.0)),
                )
        else:
            pinion = [
                (0.0, 0.0, 0.0),
                (span * 0.32, 0.001, chord * 0.34),
                (span * 0.68, 0.0025, chord * 0.44),
                (span * 0.96, 0.004, chord * 0.30),
            ]
            _append_bm(rbm, tube_along_path(pinion, lambda t: thickness * (0.50 - 0.24 * t), seg=8))
            nf = max(3, int(feathers))
            for lay in range(max(1, int(layers))):
                scale_l = 1.0 - 0.30 * lay
                y_shift = -thickness * 0.42 * lay
                for k in range(nf):
                    u = k / float(max(1, nf - 1))
                    px = span * (0.14 + 0.78 * u) * (0.94 if lay else 1.0)
                    pz = chord * (0.20 + 0.22 * math.sin(u * math.pi) - 0.08 * u)
                    f_len = chord * (0.68 + 0.46 * math.sin((0.18 + 0.82 * u) * math.pi)) * scale_l
                    f_w = (span / float(nf)) * (0.74 - 0.12 * lay)
                    ang = -58.0 + 46.0 * u
                    rings = []
                    for s_i in range(6):
                        st = s_i / 5.0
                        w_cur = max(0.0004, f_w * 0.5 * math.sin(max(0.08, st) * math.pi) ** 0.55)
                        t_cur = max(0.0003, thickness * 0.34 * (1.0 - 0.65 * st))
                        lx = f_len * st
                        ly = 0.0025 * (st ** 1.8)
                        rings.append([
                            (lx, ly + t_cur, 0.0),
                            (lx, ly, +w_cur),
                            (lx, ly - t_cur, 0.0),
                            (lx, ly, -w_cur),
                        ])
                    _append_bm(rbm, loft(rings, cap_start=True, cap_end=True), xform((px, y_shift, pz), (0.0, -ang, 0.0)))
        return rbm

    _append_bm(out, build_right(), wing_m)
    _append_bm(out, build_right(), Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0)) @ wing_m)
    return out


def sculpt_horn_pair(length=0.056, base_r=0.0082, spread=0.016, curl_deg=55.0, twist_deg=20.0,
                     style="oni", ridges=9, seg=12):
    """Symmetric 3D pair of curved, ridged demon / dragon / ram horns sweeping from (+-spread, 0, 0) toward +Z."""
    out = bmesh.new()
    steps = 26
    curl = math.radians(curl_deg if style != "ram" else max(185.0, curl_deg))
    twist = math.radians(twist_deg)

    def build_right():
        rbm = bmesh.new()
        pts = []
        for i in range(steps + 1):
            t = i / float(steps)
            if style == "ram":
                ang = t * curl
                rad = length * 0.34 * (1.0 - 0.32 * t)
                x = spread + length * 0.26 * t + rad * 0.45 * math.sin(ang * 0.5)
                y = rad * (1.0 - math.cos(ang)) * 0.72
                z = rad * math.sin(ang) + length * 0.14 * t
            elif style == "dragon":
                x = spread + length * (0.46 * t + 0.12 * math.sin(t * math.pi))
                y = length * (0.28 * (t ** 1.5))
                z = length * (0.86 * t - 0.10 * (t ** 2.4))
            else:
                x = spread + length * (0.56 * math.sin(t * math.pi * 0.78) * (0.65 + 0.35 * math.cos(curl * t)))
                y = length * (0.18 * math.sin(t * math.pi) * math.sin(twist) + 0.14 * (t ** 2))
                z = length * (0.94 * t + 0.16 * math.sin(t * curl))
            pts.append(Vector((x, y, z)))

        def r_fn(t):
            taper = max(0.06, (1.0 - t) ** 0.78)
            ridge = 1.0 + (0.13 * math.sin(t * ridges * TAU) * (1.0 - t)) if ridges > 0 else 1.0
            return max(0.00045, base_r * taper * ridge)

        _append_bm(rbm, tube_along_path(pts, r_fn, seg=seg))
        if style == "dragon":
            b0 = pts[int(steps * 0.44)]
            tine = [
                b0,
                b0 + Vector((length * 0.16, -length * 0.06, length * 0.14)),
                b0 + Vector((length * 0.24, -length * 0.12, length * 0.30)),
            ]
            _append_bm(rbm, tube_along_path(tine, lambda u: max(0.0004, base_r * 0.52 * (1.0 - 0.88 * u)), seg=max(6, seg - 2)))
        return rbm

    _append_bm(out, build_right())
    _append_bm(out, build_right(), Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0)))
    return out


def sculpt_crystal_cluster(count=5, main_height=0.046, base_r=0.010, sides=6, spread_deg=32.0, seed=7):
    """Faceted asymmetric hexagonal/polygonal crystal cluster erupting upward along +Z."""
    rng = random.Random(int(seed))
    out = bmesh.new()
    n_c = max(1, int(count))
    ns = max(4, int(sides))

    def single_shard(h, r, tip_skew=0.14):
        bm = bmesh.new()
        r0 = max(0.0006, r * 0.88)
        r1 = max(0.0006, r * 1.04)
        z_sh = h * 0.70
        bot = [bm.verts.new((r0 * math.cos(k / ns * TAU), r0 * math.sin(k / ns * TAU), 0.0)) for k in range(ns)]
        mid = [bm.verts.new((r1 * math.cos(k / ns * TAU), r1 * math.sin(k / ns * TAU), z_sh)) for k in range(ns)]
        apex = bm.verts.new((r * tip_skew, r * tip_skew * 0.5, h))
        for k in range(ns):
            kn = (k + 1) % ns
            bm.faces.new((bot[k], bot[kn], mid[kn], mid[k]))
            bm.faces.new((mid[k], mid[kn], apex))
        bm.faces.new(list(reversed(bot)))
        return bm

    _append_bm(out, single_shard(main_height, base_r, tip_skew=0.05))
    for i in range(1, n_c):
        ang = i * 2.39996 + rng.uniform(-0.25, 0.25)
        tilt = math.radians(spread_deg * rng.uniform(0.58, 1.15))
        h = main_height * rng.uniform(0.46, 0.78)
        r = base_r * rng.uniform(0.52, 0.76)
        off_r = base_r * rng.uniform(0.45, 0.85)
        loc = (off_r * math.cos(ang), off_r * math.sin(ang), -base_r * 0.15)
        rot = Matrix.Rotation(ang, 4, "Z") @ Matrix.Rotation(tilt, 4, "Y")
        _append_bm(out, single_shard(h, r, tip_skew=rng.uniform(-0.18, 0.18)), Matrix.Translation(loc) @ rot)
    return out


def sculpt_crown_3d(radius=0.019, height=0.024, points=5, band_h=0.007, thickness=0.0032, style="royal", seg=32):
    """True 3D cylindrical/flared ring crown centered on Z (styles: 'royal', 'gothic', 'graffiti')."""
    out = bmesh.new()
    r_in = max(0.002, radius - thickness * 0.5)
    r_out = radius + thickness * 0.5
    prof = [
        (r_in, 0.0), (r_out + 0.0008, 0.0), (r_out + 0.0008, band_h * 0.25),
        (r_out, band_h * 0.30), (r_out, band_h * 0.78), (r_out + 0.0007, band_h * 0.82),
        (r_out + 0.0007, band_h), (r_in, band_h),
    ]
    bm_band = bmesh.new()
    loops = [[bm_band.verts.new((r * math.cos(i / seg * TAU), r * math.sin(i / seg * TAU), z)) for i in range(seg)] for r, z in prof]
    np_ = len(loops)
    for s in range(seg):
        sn = (s + 1) % seg
        for p in range(np_):
            pn = (p + 1) % np_
            bm_band.faces.new((loops[p][s], loops[p][sn], loops[pn][sn], loops[pn][s]))
    _append_bm(out, bm_band)

    n_pts = max(3, int(points))
    flare = 0.18 if style == "graffiti" else 0.12
    for i in range(n_pts):
        ang = i / float(n_pts) * TAU
        h_p = height - band_h * 0.75
        if style == "gothic" and i % 2 == 1:
            h_p *= 0.68
        w_base = (TAU * radius / float(n_pts)) * (0.44 if style == "graffiti" else 0.34)
        w_tip = w_base * (0.36 if style == "graffiti" else 0.10)
        rings = []
        for s_i in range(6):
            u = s_i / 5.0
            rc = radius * (1.0 + flare * u)
            z = band_h * 0.78 + h_p * u
            wc = w_base * (1.0 - u) + w_tip * u
            ht_c = thickness * (0.50 - 0.16 * u)
            rings.append([
                (rc - ht_c, -wc * 0.5, z),
                (rc + ht_c, -wc * 0.35, z),
                (rc + ht_c, +wc * 0.35, z),
                (rc - ht_c, +wc * 0.5, z),
            ])
        _append_bm(out, loft(rings, cap_start=True, cap_end=True), Matrix.Rotation(ang, 4, "Z"))
        if style in ("royal", "graffiti"):
            r_fin = max(0.0014, thickness * (0.72 if style == "graffiti" else 0.58))
            rc_top = radius * (1.0 + flare)
            _append_bm(
                out,
                sphere_prim(r_fin, seg_u=12, seg_v=8),
                Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((rc_top, 0.0, band_h * 0.78 + h_p + r_fin * 0.55)),
            )
    return out


def sculpt_drip_collar(radius=0.017, collar_h=0.010, drip_count=10, max_drop=0.055, min_drop=0.016,
                       thickness=0.0036, seed=13, r_fn=None):
    """Glossy melted paint/slime/icing collar at z=0 with bulbous teardrop tendrils running down -Z."""
    rng = random.Random(int(seed))
    out = bmesh.new()
    rf = r_fn if callable(r_fn) else (lambda z: float(radius))
    seg = 28
    rings = []
    for k, (dr, dz) in enumerate([
        (-thickness * 0.15, -collar_h * 0.45),
        (thickness * 0.85, -collar_h * 0.35),
        (thickness * 1.05, 0.0),
        (thickness * 0.92, collar_h * 0.55),
        (thickness * 0.35, collar_h),
        (-thickness * 0.15, collar_h * 0.95),
    ]):
        r0 = rf(dz)
        rings.append([
            ((r0 + dr) * math.cos(i / seg * TAU),
             (r0 + dr) * math.sin(i / seg * TAU),
             dz + (collar_h * 0.14 * math.sin(i / seg * TAU * max(3, drip_count // 2)) if k in (0, 1) else 0.0))
            for i in range(seg)
        ])
    bm_c = bmesh.new()
    vr = [[bm_c.verts.new(p) for p in r] for r in rings]
    nr = len(vr)
    for i in range(seg):
        in_ = (i + 1) % seg
        for p in range(nr):
            pn = (p + 1) % nr
            bm_c.faces.new((vr[p][i], vr[p][in_], vr[pn][in_], vr[pn][i]))
    _append_bm(out, bm_c)

    nd = max(3, int(drip_count))
    for i in range(nd):
        a = (i + rng.uniform(-0.22, 0.22)) / float(nd) * TAU
        drop = rng.uniform(float(min_drop), float(max_drop))
        steps = 11
        pts = []
        for s in range(steps + 1):
            u = s / float(steps)
            z = -drop * u
            r_surf = rf(z) + thickness * 0.42
            pts.append((r_surf * math.cos(a), r_surf * math.sin(a), z))

        def d_rad(u, th=thickness):
            top_fillet = 0.55 * math.exp(-((u / 0.16) ** 2))
            bulb = 0.48 * math.exp(-(((u - 0.84) / 0.14) ** 2))
            tip_cap = max(0.18, math.sqrt(max(0.0, 1.0 - max(0.0, (u - 0.88) / 0.12) ** 2)))
            return max(0.0005, th * (0.62 + top_fillet + bulb) * tip_cap)

        _append_bm(out, tube_along_path(pts, d_rad, seg=8))
    return out


def sculpt_tsuka_wrap(z0, z1, rx=0.0135, ry=0.0105, diamonds=6, cord_w=0.0052, cord_t=0.0018, seg=8):
    """Authentic katana diamond silk-cord wrap (tsuka-maki) with alternating over/under weave along Z."""
    out = bmesh.new()
    nd = max(2, int(diamonds))
    steps = max(24, nd * 14)

    def make_strand(phase, direction, weave_sign):
        rings = []
        for i in range(steps + 1):
            t = i / float(steps)
            z = z0 + (z1 - z0) * t
            a = phase + direction * t * nd * math.pi
            ca, sa = math.cos(a), math.sin(a)
            weave = 0.26 * cord_t * weave_sign * math.cos((t * nd - 0.25) * math.pi)
            cx = (rx + cord_t * 0.48 + weave) * ca
            cy = (ry + cord_t * 0.48 + weave) * sa
            n_out = Vector((ca / max(1e-4, rx), sa / max(1e-4, ry), 0.0)).normalized()
            tang = Vector((
                -rx * sa * direction * nd * math.pi,
                ry * ca * direction * nd * math.pi,
                z1 - z0,
            )).normalized()
            binrm = tang.cross(n_out).normalized()
            p = Vector((cx, cy, z))
            rings.append([
                p + n_out * (cord_t * 0.50 * math.cos(k / float(seg) * TAU))
                  + binrm * (cord_w * 0.50 * math.sin(k / float(seg) * TAU))
                for k in range(seg)
            ])
        return loft(rings, cap_start=True, cap_end=True)

    for phase in (0.0, math.pi):
        _append_bm(out, make_strand(phase, +1.0, +1.0))
        _append_bm(out, make_strand(phase, -1.0, -1.0))
    for zc in (z0 + cord_w * 0.25, z1 - cord_w * 0.25):
        _append_bm(out, _torus_oval(rx + cord_t * 0.4, ry + cord_t * 0.4, cord_t * 0.65, seg=22, tube_seg=6, plane="XY"),
                   Matrix.Translation((0.0, 0.0, zc)))
    return out


def sculpt_animal_ears(style="cat", height=0.028, width=0.020, spacing=0.022, tilt_deg=16.0,
                       thickness=0.0085, return_parts=False):
    """Symmetric sculpted 3D animal ears ('cat', 'bunny', 'fox', 'bear') facing -Y; optional (outer, inner) tuple."""
    outer_bm = bmesh.new()
    inner_bm = bmesh.new()

    def build_pair_side(sx):
        m = Matrix.Translation((sx * spacing, 0.0, 0.0)) @ Matrix.Rotation(math.radians(sx * tilt_deg), 4, "Y")
        if style == "bear":
            o = sphere_prim(width * 0.55, seg_u=16, seg_v=10, scale=(1.0, thickness / max(1e-4, width), 1.0))
            inn = sphere_prim(width * 0.34, seg_u=14, seg_v=8, scale=(1.0, 0.42 * thickness / max(1e-4, width), 1.0),
                              loc=(0.0, -thickness * 0.42, 0.0))
        elif style == "bunny":
            h_b = height * 1.65
            rings_o, rings_i = [], []
            for s in range(11):
                u = s / 10.0
                env = max(0.14, math.sin((0.12 + 0.88 * u) * math.pi) ** 0.52)
                w_c = width * 0.44 * env
                t_c = thickness * 0.48 * env
                y_bend = h_b * 0.08 * (u ** 2)
                z = h_b * u
                rings_o.append([
                    (w_c * math.cos(k / 10.0 * TAU), y_bend + t_c * math.sin(k / 10.0 * TAU), z)
                    for k in range(10)
                ])
                if 0.14 <= u <= 0.86:
                    w_i = w_c * 0.56
                    t_i = max(0.0005, t_c * 0.36)
                    rings_i.append([
                        (w_i * math.cos(k / 8.0 * TAU), y_bend - t_c * 0.88 + t_i * math.sin(k / 8.0 * TAU), z)
                        for k in range(8)
                    ])
            o = loft(rings_o, cap_start=True, cap_end=True)
            inn = loft(rings_i, cap_start=True, cap_end=True)
        else:
            h_e = height * (1.32 if style == "fox" else 1.0)
            tip_sharp = 0.08 if style == "fox" else 0.18
            rings_o, rings_i = [], []
            for s in range(10):
                u = s / 9.0
                w_c = width * 0.52 * max(tip_sharp, (1.0 - u) ** (0.82 if style == "fox" else 0.72))
                t_c = thickness * 0.50 * max(0.14, (1.0 - u) ** 0.68)
                y_back = thickness * 0.35 * (u ** 1.6)
                z = h_e * u
                rings_o.append([
                    (w_c, y_back, z),
                    (w_c * 0.58, y_back + t_c, z),
                    (0.0, y_back + t_c * 1.15, z),
                    (-w_c * 0.58, y_back + t_c, z),
                    (-w_c, y_back, z),
                    (-w_c * 0.52, y_back - t_c * 0.62, z),
                    (0.0, y_back - t_c * 0.30, z),
                    (w_c * 0.52, y_back - t_c * 0.62, z),
                ])
                if 0.12 <= u <= 0.78:
                    w_i = w_c * 0.54
                    t_i = max(0.0005, t_c * 0.35)
                    rings_i.append([
                        (w_i * math.cos(k / 8.0 * TAU), y_back - t_c * 0.44 + t_i * math.sin(k / 8.0 * TAU), z)
                        for k in range(8)
                    ])
            o = loft(rings_o, cap_start=True, cap_end=True)
            inn = loft(rings_i, cap_start=True, cap_end=True)
        _append_bm(outer_bm, o, m)
        _append_bm(inner_bm, inn, m)

    build_pair_side(-1.0)
    build_pair_side(+1.0)
    if return_parts:
        return outer_bm, inner_bm
    _append_bm(outer_bm, inner_bm)
    return outer_bm


def sculpt_flame_fin(length=0.075, height=0.028, thickness=0.0055, licks=3, curl=0.28, plane="XZ"):
    """Swept 3D layered sculpted flame fin / energy crest along +Z (protruding toward +X in XZ, or -Y in YZ)."""
    out = bmesh.new()
    nl = max(1, int(licks))
    for idx in range(nl):
        u0 = idx / float(nl) * 0.48
        l_sub = length * (1.0 - 0.24 * idx)
        h_sub = height * (1.0 - 0.18 * idx)
        t_sub = thickness * (1.0 - 0.18 * idx)
        steps = 12
        rings = []
        for s in range(steps + 1):
            u = s / float(steps)
            z = length * u0 + l_sub * u
            arch = math.sin(u * math.pi) ** 0.65
            x_root = 0.0
            x_tip = h_sub * (arch + curl * (u ** 1.7) * math.sin(u * math.pi * 1.4 + idx * 0.9))
            x_tip = max(0.0012, x_tip)
            x_mid = x_tip * 0.45
            ht = max(0.00035, t_sub * 0.5 * (1.0 - 0.72 * u))
            rings.append([
                (x_tip, 0.0, z),
                (x_mid, +ht, z),
                (x_root, +ht * 0.82, z),
                (x_root, -ht * 0.82, z),
                (x_mid, -ht, z),
            ])
        bm_l = loft(rings, cap_start=True, cap_end=True)
        if plane == "YZ":
            rot = Matrix.Rotation(math.radians(-90.0), 4, "Z")
            _append_bm(out, bm_l, rot)
        else:
            _append_bm(out, bm_l)
    return out


def sculpt_chain_links(points, link_len=0.015, link_w=0.0095, wire_r=0.0020, seg=14, tube_seg=6, twist_step_deg=90.0):
    """True interlocking 3D oval chain links swept along ANY 3D curve using a twist-free Bishop frame."""
    step = max(float(wire_r) * 2.4, float(link_len) - 2.2 * float(wire_r))
    samples = _resample_path(points, step)
    out = bmesh.new()
    if not samples:
        return out
    prev_n = None
    for idx, (pos, tang) in enumerate(samples):
        t = tang.normalized() if tang.length > 1e-7 else Vector((0.0, 0.0, 1.0))
        if prev_n is None:
            ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.8 else Vector((0.0, 1.0, 0.0))
            nrm = t.cross(ref).normalized()
        else:
            nrm = prev_n - t * prev_n.dot(t)
            nrm = nrm.normalized() if nrm.length > 1e-5 else t.cross(Vector((0.0, 1.0, 0.0))).normalized()
        prev_n = nrm
        binrm = t.cross(nrm).normalized()
        rot3 = Matrix((
            (t.x, nrm.x, binrm.x),
            (t.y, nrm.y, binrm.y),
            (t.z, nrm.z, binrm.z),
        )).to_4x4()
        twist = Matrix.Rotation(math.radians(twist_step_deg * (idx % 2)), 4, "X")
        link_bm = _torus_oval(link_len * 0.5, link_w * 0.5, wire_r, seg=seg, tube_seg=tube_seg, plane="XY")
        _append_bm(out, link_bm, Matrix.Translation(pos) @ rot3 @ twist)
    return out


def sculpt_knuckle_chassis(forge, style="tactical", finger_r=0.0132, thickness=0.018, x_center=0.022,
                           strike_studs="pyramid", body_mat="primary", trim_mat="metal",
                           grip_mat="grip", accent_mat="accent", glow_mat=None):
    """Parametric FiveM Knuckle chassis (YZ plate, smooth +Y palm bar, 4 finger holes & -Y strike face per weapon-anatomy.md)."""
    fr = max(0.0110, min(0.0155, float(finger_r)))
    pitch = max(0.030, fr * 2.0 + 0.0052)
    z_mid = 0.006
    cz = [z_mid + (i - 1.5) * pitch for i in range(4)]
    y_finger = -0.024
    y_strike = y_finger - fr - 0.0115
    y_palm = 0.0235
    z_lo = cz[0] - fr - 0.0115
    z_hi = cz[-1] + fr + 0.0115
    to_x = Matrix.Translation((float(x_center), 0.0, 0.0))

    outer = []
    for z in cz:
        bump = 0.0034 if style == "kawaii" else (0.0024 if style == "luxury" else 0.0018)
        outer.append((y_strike + 0.0025, z - fr * 0.65))
        outer.append((y_strike - bump, z))
        outer.append((y_strike + 0.0025, z + fr * 0.65))
    outer += [
        (y_finger + 0.004, z_hi),
        (0.006, z_hi - 0.004),
        (y_palm, cz[-1] - 0.006),
        (y_palm + 0.0015, z_mid),
        (y_palm, cz[0] + 0.006),
        (0.006, z_lo + 0.004),
        (y_finger + 0.004, z_lo),
    ]
    plate_loops = [_chaikin_2d(outer, 2)]
    for z in cz:
        plate_loops.append(_circle_2d(fr, 22, y_finger, z))
    palm_slot = _chaikin_2d([
        (-0.0035, cz[0] + 0.006), (0.0065, cz[0] + 0.008),
        (0.0065, cz[-1] - 0.008), (-0.0035, cz[-1] - 0.006),
    ], 1)
    plate_loops.append(palm_slot)

    bev = 0.0022 if style == "kawaii" else 0.0018
    forge.put(extrude_loops_2d(plate_loops, thickness, bevel=bev, bevel_res=2, plane="YZ"), body_mat, to_x)

    # Raised chamfered finger bezels (zero Z-fighting, proud by +1.2 mm)
    for z in cz:
        forge.put(
            beveled_ring(fr + 0.0036, fr - 0.0002, thickness * 0.55, seg=24, plane="YZ"),
            trim_mat,
            Matrix.Translation((x_center, y_finger, z)),
        )
        if glow_mat:
            for sx in (-1.0, 1.0):
                forge.put(
                    _torus_oval(fr + 0.0020, fr + 0.0020, 0.0009, seg=20, tube_seg=6, plane="YZ"),
                    glow_mat,
                    Matrix.Translation((x_center + sx * (thickness * 0.54), y_finger, z)),
                )

    # Ergonomic hand-safe +Y palm grip bar
    palm_len = (cz[-1] - cz[0]) + 0.008
    palm_prof = [
        (0.0062, -palm_len * 0.5),
        (0.0094, -palm_len * 0.42),
        (0.0102, 0.0),
        (0.0094, +palm_len * 0.42),
        (0.0062, +palm_len * 0.5),
    ]
    forge.put(
        lathe(palm_prof, seg=18, oval_y=0.78),
        grip_mat,
        Matrix.Translation((x_center, y_palm - 0.0075, z_mid)),
    )

    # Optional swept punch blade (-Y)
    if style == "blade" or strike_studs == "blade":
        b_out = _chaikin_2d([
            (y_strike + 0.002, z_lo + 0.008),
            (y_strike - 0.015, cz[0] - 0.002),
            (y_strike - 0.018, z_mid),
            (y_strike - 0.015, cz[-1] + 0.002),
            (y_strike + 0.002, z_hi - 0.008),
        ], 1)
        forge.put(extrude_poly_2d(b_out, thickness * 0.42, bevel=thickness * 0.16, segs=2, plane="YZ"), trim_mat, to_x)
    elif strike_studs != "none":
        for z in cz:
            loc = (x_center, y_strike - 0.001, z)
            if strike_studs == "dome":
                forge.put(sphere_prim(0.0064, seg_u=14, seg_v=8, scale=(0.92, 1.15, 0.92)), accent_mat, Matrix.Translation(loc))
            elif strike_studs == "cone":
                forge.put(
                    lathe([(0.0056, 0.0), (0.0005, 0.0125)], seg=8),
                    trim_mat,
                    Matrix.Translation(loc) @ Matrix.Rotation(math.radians(90.0), 4, "X"),
                )
            else:
                forge.put(
                    lathe([(0.0064, 0.0), (0.0052, 0.003), (0.0006, 0.0115)], seg=4, phase=math.pi * 0.25),
                    accent_mat,
                    Matrix.Translation(loc) @ Matrix.Rotation(math.radians(90.0), 4, "X"),
                )

    return {
        "x_center": x_center,
        "half_t": thickness * 0.5,
        "finger_z": cz,
        "finger_y": y_finger,
        "strike_y": y_strike,
        "palm_y": y_palm,
        "crest_anchor": (x_center, y_strike - 0.002, z_mid),
        "charm_anchor": (x_center, 0.004, z_lo - 0.002),
    }


def sculpt_pistol_chassis(forge, style="tactical", barrel_len=0.225, has_optic=True, has_rail=True,
                          has_comp=True, has_cylinder=False, body_mat="primary", frame_mat="secondary",
                          metal_mat="metal", grip_mat="grip", accent_mat="accent", glow_mat="glow"):
    """Parametric FiveM Revolver/Pistol chassis covering Gun_GripR (-0.0948,-0.0167,-0.0614) & Gun_Muzzle (0.2468,0,0.0389)."""
    bl = max(0.195, min(0.245, float(barrel_len)))
    is_rev = bool(has_cylinder or style == "revolver")
    slide_end = bl - (0.042 if has_comp else 0.012)
    z_muzzle = 0.0389

    if is_rev:
        # True open-window revolver upper frame: rear breech + slim top-strap + forward barrel shroud (zero cylinder clip!)
        breech_pts = [
            (-0.098, 0.016), (-0.102, 0.052), (-0.090, 0.063),
            (0.014, 0.063), (0.014, 0.016),
        ]
        forge.put(extrude_loops_2d([breech_pts], 0.0225, bevel=0.0020, bevel_res=2, plane="XZ"), body_mat)

        top_strap = [(-0.090, 0.054), (slide_end - 0.010, 0.054), (slide_end - 0.016, 0.065), (-0.086, 0.065)]
        forge.put(extrude_loops_2d([top_strap], 0.0175, bevel=0.0014, bevel_res=1, plane="XZ"), body_mat)

        shroud_pts = [
            (0.070, 0.015), (0.070, 0.062), (slide_end - 0.010, 0.062),
            (slide_end, 0.054), (slide_end + 0.004, 0.015),
        ]
        forge.put(extrude_loops_2d([shroud_pts], 0.0220, bevel=0.0020, bevel_res=2, plane="XZ"), body_mat)

        # Ventilated top barrel rib ahead of cylinder window
        rib_pts = [(0.072, 0.059), (slide_end - 0.010, 0.059), (slide_end - 0.016, 0.066), (0.074, 0.066)]
        forge.put(extrude_loops_2d([rib_pts], 0.0130, bevel=0.0010, bevel_res=1, plane="XZ"), metal_mat)
        for k in range(3):
            vx = 0.086 + k * 0.024
            if vx < slide_end - 0.020:
                forge.put(molded_box(0.013, 0.0155, 0.0042, fillet=0.0005, segs=1), frame_mat, xform((vx, 0.0, 0.061)))
    else:
        # Upper semi-auto slide / shroud
        slide_pts = [
            (-0.098, 0.016), (-0.102, 0.052), (-0.090, 0.063),
            (slide_end - 0.012, 0.063), (slide_end, 0.054), (slide_end + 0.004, 0.016),
        ]
        forge.put(extrude_loops_2d([slide_pts], 0.0225, bevel=0.0022, bevel_res=2, plane="XZ"), body_mat)

        # Top chamfered slide rib
        rib_pts = [(-0.088, 0.058), (slide_end - 0.010, 0.058), (slide_end - 0.016, 0.066), (-0.084, 0.066)]
        forge.put(extrude_loops_2d([rib_pts], 0.0135, bevel=0.0012, bevel_res=1, plane="XZ"), metal_mat)

        # Ejection port recess (tucked slightly on +Y side)
        forge.put(molded_box(0.042, 0.0185, 0.0125, fillet=0.0010, segs=2), frame_mat, xform((0.022, 0.0032, 0.052)))

        # Cocking serrations (rear + front)
        for k in range(6):
            forge.put(molded_box(0.0032, 0.0234, 0.028, fillet=0.0005, segs=1), frame_mat,
                      xform((-0.086 + k * 0.0068, 0.0, 0.039), (0.0, 11.0, 0.0)))
        for k in range(4):
            forge.put(molded_box(0.0032, 0.0234, 0.024, fillet=0.0005, segs=1), frame_mat,
                      xform((slide_end - 0.048 + k * 0.0072, 0.0, 0.039), (0.0, 11.0, 0.0)))

    # Lower receiver frame + hollow trigger guard + ergonomic grip covering Gun_GripR
    if is_rev:
        frame_raw = [
            (-0.094, 0.018), (0.013, 0.018), (0.016, 0.004), (0.068, 0.004), (0.071, 0.018),
            (slide_end - 0.010, 0.018), (slide_end - 0.014, -0.009),
            (0.072, -0.014), (0.068, -0.050), (0.054, -0.062), (-0.002, -0.063),
            (-0.018, -0.048), (-0.028, -0.028), (-0.054, -0.118), (-0.106, -0.120),
            (-0.102, -0.048), (-0.088, -0.018), (-0.114, 0.004),
        ]
    else:
        frame_raw = [
            (-0.094, 0.018), (slide_end - 0.010, 0.018), (slide_end - 0.014, -0.009),
            (0.072, -0.014), (0.068, -0.050), (0.054, -0.062), (-0.002, -0.063),
            (-0.018, -0.048), (-0.028, -0.028), (-0.054, -0.118), (-0.106, -0.120),
            (-0.102, -0.048), (-0.088, -0.018), (-0.114, 0.004),
        ]
    frame_outer = _chaikin_2d(frame_raw, 1)
    guard_hole = _chaikin_2d([
        (-0.006, -0.018), (0.056, -0.017), (0.056, -0.046), (0.046, -0.053),
        (0.002, -0.054), (-0.008, -0.043),
    ], 1)
    forge.put(extrude_loops_2d([frame_outer, guard_hole], 0.0196, bevel=0.0018, bevel_res=2, plane="XZ"), frame_mat)

    # Curved trigger & hammer
    trig_pts = _chaikin_2d([(0.022, -0.018), (0.014, -0.042), (0.020, -0.047), (0.030, -0.020)], 1)
    forge.put(extrude_poly_2d(trig_pts, 0.0052, bevel=0.0008, segs=1, plane="XZ"), accent_mat)
    ham_pts = _chaikin_2d([(-0.096, 0.044), (-0.118, 0.056), (-0.113, 0.036), (-0.094, 0.024)], 1)
    forge.put(extrude_poly_2d(ham_pts, 0.0072, bevel=0.0010, segs=1, plane="XZ"), metal_mat)

    # Molded ergonomic grip panels + flared magwell baseplate
    gpanel = _chaikin_2d([(-0.086, -0.028), (-0.100, -0.108), (-0.062, -0.110), (-0.038, -0.028)], 1)
    forge.put(extrude_loops_2d([gpanel], 0.0256, bevel=0.0018, bevel_res=2, plane="XZ"), grip_mat)
    forge.put(molded_box(0.062, 0.0270, 0.011, fillet=0.0020, segs=2), metal_mat, xform((-0.082, 0.0, -0.122), (0.0, -7.0, 0.0)))

    # Hollow-crowned barrel aligned to Gun_Muzzle (Z=0.0389, +X)
    muzzle_x = bl + (0.016 if has_comp else 0.008)
    bar_x0 = 0.068 if is_rev else 0.120
    bar_prof = [
        (0.0084, bar_x0), (0.0092, muzzle_x - 0.012), (0.0108, muzzle_x - 0.010),
        (0.0108, muzzle_x), (0.0050, muzzle_x), (0.0046, muzzle_x - 0.018),
    ]
    forge.put(
        lathe(bar_prof, seg=20),
        metal_mat,
        Matrix.Translation((0.0, 0.0, z_muzzle)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
    )

    if has_comp:
        comp_pts = [
            (slide_end + 0.002, 0.014), (muzzle_x - 0.006, 0.016),
            (muzzle_x, 0.052), (muzzle_x - 0.010, 0.062), (slide_end, 0.062),
        ]
        forge.put(extrude_loops_2d([comp_pts], 0.0232, bevel=0.0020, bevel_res=2, plane="XZ"), metal_mat)
        for px in (slide_end + 0.016, slide_end + 0.030):
            forge.put(molded_box(0.0065, 0.0120, 0.0045, fillet=0.0006, segs=1), frame_mat, xform((px, 0.0, 0.062)))

    if is_rev:
        cyl_m = Matrix.Translation((0.042, 0.0, 0.029)) @ Matrix.Rotation(math.radians(90.0), 4, "Y")
        # Central crane arbor axle pin connecting breech to forward shroud
        forge.put(lathe([(0.0042, -0.030), (0.0042, 0.030)], seg=12), frame_mat, cyl_m)
        # Fluted 6-chamber cylinder (fits cleanly inside open window X in [0.018..0.066], Z in [0.009..0.049])
        forge.put(lathe([(0.0155, -0.023), (0.0184, -0.019), (0.0184, 0.019), (0.0155, 0.023)], seg=24), metal_mat, cyl_m)
        for k in range(6):
            a = k / 6.0 * TAU
            forge.put(
                molded_box(0.032, 0.0038, 0.0038, fillet=0.0008, segs=1),
                accent_mat,
                xform((0.042, 0.0182 * math.cos(a), 0.029 + 0.0182 * math.sin(a))),
            )

    if has_rail:
        forge.put(molded_box(0.088, 0.0185, 0.0065, fillet=0.0010, segs=1), metal_mat, xform((0.120, 0.0, -0.0105)))
        for k in range(5):
            forge.put(molded_box(0.0065, 0.0198, 0.0042, fillet=0.0006, segs=1), frame_mat, xform((0.088 + k * 0.0155, 0.0, -0.0135)))

    if style == "scifi" and glow_mat:
        for sy in (-1.0, 1.0):
            if is_rev:
                fwd_len = max(0.025, slide_end - 0.082)
                fwd_cx = 0.076 + fwd_len * 0.5
                forge.put(molded_box(fwd_len, 0.0018, 0.0032, fillet=0.0004, segs=1), glow_mat, xform((fwd_cx, sy * 0.0114, 0.024)))
                forge.put(molded_box(0.086, 0.0018, 0.0030, fillet=0.0004, segs=1), glow_mat, xform((-0.042, sy * 0.0116, 0.046)))
            else:
                forge.put(molded_box(0.145, 0.0018, 0.0034, fillet=0.0004, segs=1), glow_mat, xform((0.042, sy * 0.0115, 0.022)))
                forge.put(molded_box(0.110, 0.0018, 0.0028, fillet=0.0004, segs=1), glow_mat, xform((0.032, sy * 0.0116, 0.054)))

    # Iron sights
    forge.put(molded_box(0.010, 0.0135, 0.0085, fillet=0.0010, segs=1), metal_mat, xform((-0.084, 0.0, 0.068)))
    forge.put(molded_box(0.008, 0.0042, 0.0085, fillet=0.0008, segs=1), metal_mat, xform((slide_end - 0.018, 0.0, 0.068)))
    if glow_mat:
        forge.put(molded_box(0.0024, 0.0095, 0.0038, fillet=0.0004, segs=1), glow_mat, xform((-0.088, 0.0, 0.070)))
        forge.put(sphere_prim(0.0018, seg_u=8, seg_v=6), glow_mat, xform((slide_end - 0.019, 0.0, 0.071)))

    # Optional compact reflex optic (top Z <= 0.092, within validate_model.py revolver cap 0.10!)
    if has_optic:
        forge.put(molded_box(0.044, 0.022, 0.0055, fillet=0.0010, segs=1), metal_mat, xform((-0.032, 0.0, 0.067)))
        hood = [
            (-0.012, 0.0), (-0.012, 0.017), (-0.008, 0.022), (0.008, 0.022), (0.012, 0.017), (0.012, 0.0),
            (0.009, 0.0), (0.009, 0.015), (0.006, 0.019), (-0.006, 0.019), (-0.009, 0.015), (-0.009, 0.0),
        ]
        forge.put(
            extrude_loops_2d([hood], 0.028, bevel=0.0008, bevel_res=1, plane="YZ", compensate_offset=False),
            metal_mat,
            Matrix.Translation((-0.032, 0.0, 0.069)),
        )
        if glow_mat:
            forge.put(molded_box(0.0020, 0.015, 0.015, fillet=0.0004, segs=1), glow_mat, xform((-0.026, 0.0, 0.079)))

    return {
        "muzzle": (muzzle_x, 0.0, z_muzzle),
        "slide_top_z": 0.064,
        "slide_side_y": 0.0115,
        "grip_side_y": 0.0132,
        "rail_z": -0.014,
        "charm_anchor": (-0.096, 0.0, -0.125),
    }


def sculpt_bottle_vessel(forge, style="classic", z0=-0.052, z1=0.272, grip_r=0.0142, body_r=0.035,
                         body_mat="primary", glass_mat=None, grip_mat="grip", trim_mat="metal",
                         accent_mat="accent", glow_mat="glow"):
    """Parametric curved glass/flask/potion/broken bottle chassis along +Z with exact (0,0) Gun_GripR neck."""
    g_mat = glass_mat or body_mat
    oval_y = 0.58 if style == "flask" else 1.0
    z_grip_lo = z0 + 0.014
    z_grip_hi = 0.036
    z_body_top = z1 - (0.052 if style == "jagged" else 0.028)

    def r_fn(z):
        if z <= z_grip_hi:
            return float(grip_r)
        u = max(0.0, min(1.0, (z - z_grip_hi) / max(1e-4, z_body_top - z_grip_hi)))
        if style == "potion":
            return grip_r + (body_r * 1.12 - grip_r) * (math.sin(min(1.0, u * 1.12) * math.pi * 0.78) ** 0.85)
        if style == "flask":
            return grip_r + (body_r * 1.05 - grip_r) * min(1.0, u * 3.0) ** 0.72 * (1.0 - 0.10 * max(0.0, u - 0.75) / 0.25)
        flare = min(1.0, u * 2.6) ** 1.15
        waist = 1.0 - 0.06 * math.sin(u * math.pi)
        return grip_r + (body_r - grip_r) * flare * waist

    # Base cap / pommel crimp at z0
    forge.put(lathe([
        (grip_r * 0.76, z0), (grip_r * 1.24, z0 + 0.002),
        (grip_r * 1.26, z0 + 0.011), (grip_r * 1.04, z_grip_lo),
    ], seg=24), trim_mat)

    # Smooth ergonomic neck grip centered at (0, 0) covering Gun_GripR (Z=+0.0123)
    forge.put(lathe([
        (grip_r, z_grip_lo),
        (grip_r * 1.03, 0.5 * (z_grip_lo + z_grip_hi)),
        (grip_r, z_grip_hi),
    ], seg=24), grip_mat)

    # Shoulder collar rings
    forge.put(lathe([
        (grip_r * 1.02, z_grip_hi - 0.002),
        (grip_r * 1.24, z_grip_hi + 0.001),
        (grip_r * 1.24, z_grip_hi + 0.008),
        (r_fn(z_grip_hi + 0.011), z_grip_hi + 0.011),
    ], seg=26, oval_y=0.5 * (1.0 + oval_y)), trim_mat)

    # Main sculpted vessel body
    steps = 16
    prof = [(r_fn(z_grip_hi + 0.008 + (z_body_top - z_grip_hi - 0.008) * i / steps),
             z_grip_hi + 0.008 + (z_body_top - z_grip_hi - 0.008) * i / steps) for i in range(steps + 1)]
    if style != "jagged":
        prof += [(r_fn(z_body_top) * 0.86, z_body_top + 0.007), (r_fn(z_body_top) * 0.55, z_body_top + 0.012)]
    forge.put(lathe(prof, seg=28, oval_y=oval_y, cap_end=(style != "jagged")), g_mat)

    # Recessed ornamental collar band + inner glow core / stopper or jagged shards
    if style == "jagged":
        r_top = r_fn(z_body_top)
        # Inner cavity wall so broken bottle looks genuinely hollow
        inner_p = [(max(0.004, r * 0.80), z) for r, z in prof[3:]]
        forge.put(lathe(inner_p, seg=22, oval_y=oval_y, cap_end=False), glow_mat or accent_mat)
        rng = random.Random(17)
        teeth = 8
        for i in range(teeth):
            a = i / float(teeth) * TAU
            h = rng.uniform(0.024, max(0.028, z1 - z_body_top))
            w_t = (TAU * r_top / float(teeth)) * 0.56
            tri = [(-w_t, 0.0), (w_t, 0.0), (rng.uniform(-w_t * 0.35, w_t * 0.35), h)]
            m = (
                Matrix.Translation((r_top * math.cos(a), r_top * oval_y * math.sin(a), z_body_top - 0.003))
                @ Matrix.Rotation(a + math.pi * 0.5, 4, "Z")
            )
            forge.put(extrude_poly_2d(tri, 0.0034, bevel=0.0009, segs=1, plane="XZ"), trim_mat, m)
    else:
        r_mid = r_fn(z_body_top)
        if style == "potion" and glow_mat:
            forge.put(
                sphere_prim(body_r * 0.72, seg_u=18, seg_v=12, scale=(1.0, oval_y, 1.18)),
                glow_mat,
                Matrix.Translation((0.0, 0.0, 0.5 * (z_grip_hi + z_body_top))),
            )
            for k in range(4):
                a = k / 4.0 * TAU + math.pi * 0.25
                rib_pts = [
                    (r_fn(z) * 1.02 * math.cos(a), r_fn(z) * 1.02 * oval_y * math.sin(a), z)
                    for z in [z_grip_hi + 0.015 + (z_body_top - z_grip_hi - 0.020) * j / 10.0 for j in range(11)]
                ]
                forge.put(tube_along_path(rib_pts, 0.0024, seg=6), trim_mat)
        if style == "flask":
            for sx in (-1.0, 1.0):
                side_pts = [
                    (sx * (r_fn(z) + 0.0015), 0.0, z)
                    for z in [z_grip_hi + 0.016 + (z_body_top - z_grip_hi - 0.024) * j / 10.0 for j in range(11)]
                ]
                forge.put(tube_along_path(side_pts, 0.0034, seg=8), trim_mat)
        # Crown stopper finial at z1
        z_cap0 = z_body_top + 0.010
        forge.put(lathe([
            (r_mid * 0.42, z_cap0),
            (r_mid * 0.56, z_cap0 + 0.005),
            (r_mid * 0.52, z1 - 0.005),
            (r_mid * 0.30, z1),
        ], seg=20, oval_y=0.5 * (1.0 + oval_y)), accent_mat)
        forge.put(
            _torus_oval(r_mid * 0.54, r_mid * 0.54 * 0.5 * (1.0 + oval_y), 0.0022, seg=22, tube_seg=6, plane="XY"),
            trim_mat,
            Matrix.Translation((0.0, 0.0, z_cap0 + 0.004)),
        )

    return {
        "z0": z0,
        "z1": z1,
        "collar_z": z_grip_hi + 0.004,
        "belly_z": 0.5 * (z_grip_hi + z_body_top),
        "body_r": body_r,
        "oval_y": oval_y,
        "charm_anchor": (grip_r + 0.005, 0.0, z_grip_hi + 0.002),
        "r_fn": r_fn,
    }


def sculpt_ball_chain_tag(forge, anchor, tag_w=0.0145, tag_h=0.0225, tag_t=0.0026,
                          chain_len=0.038, beads=11, angle_deg=-26.0,
                          chain_mat="chrome", tag_mat="tag", rim_mat="chrome", collar_r=0.0):
    """Authentic streetwear beaded silver ball-chain + chamfered metal hangtag (hand-safe)."""
    ax, ay, az = anchor
    if collar_r > 0.0:
        # Miniature beaded collar necklace hugging the shaft cleanly
        n_c = max(16, int(round(collar_r * 1300.0)))
        for k in range(n_c):
            a = k / float(n_c) * TAU
            bx = (collar_r + 0.0014) * math.cos(a)
            by = (collar_r + 0.0014) * math.sin(a)
            forge.put(sphere_prim(0.00145, seg_u=8, seg_v=6), chain_mat, Matrix.Translation((bx, by, az)))
    rad = math.radians(angle_deg)
    sx = 1.0 if ax >= 0.0 else -1.0
    dx = sx * math.sin(abs(rad))
    dz = -math.cos(abs(rad))
    for i in range(beads):
        t = (i + 0.5) / float(beads)
        px = ax + dx * chain_len * t
        pz = az + dz * chain_len * t - 0.0022 * math.sin(t * math.pi)
        forge.put(sphere_prim(0.00145, seg_u=8, seg_v=6), chain_mat, Matrix.Translation((px, ay, pz)))
    tx = ax + dx * (chain_len + tag_h * 0.52)
    tz = az + dz * (chain_len + tag_h * 0.52)
    tilt_y = -sx * abs(angle_deg) * 0.45
    tag_xform = xform((tx, ay, tz), (0.0, tilt_y, 0.0))
    # Chamfered outer metallic frame + inner recessed dogtag plate
    hw, hh = tag_w * 0.5, tag_h * 0.5
    cham = 0.0024
    plate_2d = [
        (-hw + cham, -hh), (hw - cham, -hh), (hw, -hh + cham),
        (hw, hh - cham), (hw - cham, hh), (-hw + cham, hh),
        (-hw, hh - cham), (-hw, -hh + cham),
    ]
    forge.put(extrude_poly_2d(plate_2d, tag_t, bevel=0.0005, segs=2, plane="XZ"), rim_mat, tag_xform)
    ihw, ihh = hw - 0.0013, hh - 0.0015
    in_2d = [
        (-ihw + cham * 0.6, -ihh), (ihw - cham * 0.6, -ihh), (ihw, -ihh + cham * 0.6),
        (ihw, ihh - cham * 0.6), (ihw - cham * 0.6, ihh), (-ihw + cham * 0.6, ihh),
        (-ihw, ihh - cham * 0.6), (-ihw, -ihh + cham * 0.6),
    ]
    forge.put(extrude_poly_2d(in_2d, tag_t + 0.0007, bevel=0.0003, segs=1, plane="XZ"), tag_mat, tag_xform)
    # Top jump ring
    forge.put(beveled_ring(0.0026, 0.0014, 0.0008, seg=14, plane="XZ"), chain_mat,
              xform((ax + dx * (chain_len + 0.0015), ay, az + dz * (chain_len + 0.0015)), (0.0, tilt_y, 0.0)))
    return (tx, ay, tz)


def sculpt_sleek_cue(forge, style="clean_tech", z0=-0.140, z1=0.695,
                     r_butt=0.0152, r_tip=0.0114,
                     body_mat="body", grip_mat="grip", trim_mat="chrome",
                     panel_mat="panel", glow_mat="glow", accent_mat="accent",
                     decal_mat=None, has_hangtag=False, tag_mat="tag"):
    """Pro-studio sleek straight commercial Poolcue chassis (ANTI-LOTUS: max_r <= 0.021 m!).

    Styles:
      - 'clean_tech': Aerospace CNC panels, real 3D recessed shadow-gap seams, pill vents, flush glow pinstripe.
      - 'street_clean': Monochrome/racing sleek straight cue with tactile knurled grip & continuous graphic sleeve.
      - 'crystal_sleek': Sleek ceramic/obsidian rod with flush bevel metallic ribbons + streamlined inline crystal ferrule tip.
      - 'chrome_wrap': Sleek dark core hugged tightly by sculpted organic bevel wrap ribs (max_r <= 0.021 m).
    """
    def r_fn(z):
        t = max(0.0, min(1.0, (z - z0) / max(1e-4, z1 - z0)))
        return r_butt * (1.0 - t) + r_tip * t

    sleeve_mat = decal_mat if decal_mat else body_mat
    z_butt_end = z0 + 0.020
    z_grip_lo = z0 + 0.022
    z_grip_hi = 0.056
    z_collar_hi = 0.082
    z_tip_collar = z1 - 0.052

    # 1. Precision machined butt cap with dark shadow groove
    forge.put(lathe([
        (0.0025, z0),
        (r_butt * 0.88, z0 + 0.002),
        (r_butt * 1.08, z0 + 0.006),
        (r_butt * 1.08, z_butt_end - 0.003),
        (r_butt * 0.94, z_butt_end),
    ], seg=32), trim_mat)
    # Recessed glow ring near butt cap
    forge.put(lathe([
        (r_butt * 0.98, z0 + 0.0055),
        (r_butt * 1.10, z0 + 0.0070),
        (r_butt * 1.10, z0 + 0.0095),
        (r_butt * 0.98, z0 + 0.0110),
    ], seg=32), glow_mat)

    # 2. Tactile dark grip section (strictly centered at (0,0) covering Gun_GripR [-0.038..+0.032])
    grip_prof = [
        (r_fn(z_grip_lo) * 0.94, z_grip_lo),
        (r_fn(z_grip_lo + 0.004) * 1.00, z_grip_lo + 0.004),
        (r_fn(0.0) * 1.01, 0.0),
        (r_fn(z_grip_hi - 0.004) * 1.00, z_grip_hi - 0.004),
        (r_fn(z_grip_hi) * 0.93, z_grip_hi),
    ]
    forge.put(lathe(grip_prof, seg=36), grip_mat)
    # Subtle recessed tactile rings at grip ends (hand-safe: outside [-0.036..+0.032])
    for zr in (z_grip_lo + 0.007, z_grip_lo + 0.013, 0.044, 0.050):
        rr = r_fn(zr)
        forge.put(lathe([
            (rr * 0.98, zr - 0.0012),
            (rr * 1.045, zr - 0.0005),
            (rr * 1.045, zr + 0.0005),
            (rr * 0.98, zr + 0.0012),
        ], seg=32), trim_mat)

    # 3. Precision CNC main collar with crisp dual shadow seams
    rc = r_fn(0.068)
    forge.put(lathe([
        (rc * 0.93, z_grip_hi),
        (rc * 1.10, z_grip_hi + 0.003),
        (rc * 1.10, z_grip_hi + 0.010),
        (rc * 0.98, z_grip_hi + 0.0115),
        (rc * 1.12, z_grip_hi + 0.0135),
        (rc * 1.12, z_collar_hi - 0.003),
        (rc * 0.95, z_collar_hi),
    ], seg=36), trim_mat)
    forge.put(lathe([
        (rc * 1.02, z_grip_hi + 0.0102),
        (rc * 1.11, z_grip_hi + 0.0112),
        (rc * 1.11, z_grip_hi + 0.0128),
        (rc * 1.02, z_grip_hi + 0.0136),
    ], seg=32), glow_mat)

    # 4. Main sleek tapered shaft (segmented with real 0.9 mm recessed panel seams!)
    if style == "street_clean":
        # Continuous clean graphic barrel with crisp double-ring collar accents
        segs_z = [
            (z_collar_hi, 0.345),
            (0.352, 0.468),  # Gun_GripL zone (ultra smooth!)
            (0.475, z_tip_collar),
        ]
        # Dark recessed inner core visible through 1.0 mm shadow gaps
        forge.put(lathe([(r_fn(z_collar_hi) * 0.88, z_collar_hi), (r_fn(z_tip_collar) * 0.88, z_tip_collar)], seg=24), panel_mat)
        for za, zb in segs_z:
            ra, rb = r_fn(za), r_fn(zb)
            mat_use = sleeve_mat
            forge.put(lathe([
                (ra * 0.90, za),
                (ra * 1.02, za + 0.0025),
                (rb * 1.02, zb - 0.0025),
                (rb * 0.90, zb),
            ], seg=36), mat_use)
        for zr in (0.3485, 0.4715):
            rr = r_fn(zr)
            forge.put(lathe([
                (rr * 0.92, zr - 0.003),
                (rr * 1.06, zr - 0.0015),
                (rr * 1.06, zr + 0.0015),
                (rr * 0.92, zr + 0.003),
            ], seg=32), trim_mat)

    elif style == "crystal_sleek":
        # Ultra-clean aerospace-frost cue: pure sleek cylinder + crisp graphic sleeves + recessed CNC vents + flush glow pinstripe (ZERO lotus!)
        forge.put(lathe([(r_fn(z_collar_hi) * 0.88, z_collar_hi), (r_fn(z_tip_collar) * 0.88, z_tip_collar)], seg=24), panel_mat)
        # Segmented smooth CNC sleeves (continuous decal_mat on lower & upper showcase zones; Gun_GripL [0.355..0.465] smooth grip_mat!)
        for za, zb, mk in [
            (z_collar_hi + 0.001, 0.348, sleeve_mat),
            (0.354, 0.468, grip_mat),
            (0.474, z_tip_collar - 0.002, sleeve_mat),
        ]:
            ra, rb = r_fn(za), r_fn(zb)
            forge.put(lathe([
                (ra * 0.90, za),
                (ra * 1.03, za + 0.0028),
                (rb * 1.03, zb - 0.0028),
                (rb * 0.90, zb),
            ], seg=36), mk)
        # Razor-thin flush inlaid ice-cyan light pinstripe on +/-X (inlaid inside dark shadow channel!)
        for za, zb in ((0.105, 0.332), (0.492, z_tip_collar - 0.014)):
            for sx in (-1.0, 1.0):
                ch_pts = [(sx * (r_fn(za + (zb - za) * i / 14.0) * 1.028), 0.0, za + (zb - za) * i / 14.0) for i in range(15)]
                forge.put(tube_along_path(ch_pts, 0.0016, seg=6, aspect=0.55), panel_mat)
                gl_pts = [(sx * (r_fn(za + (zb - za) * i / 14.0) * 1.042), 0.0, za + (zb - za) * i / 14.0) for i in range(15)]
                forge.put(tube_along_path(gl_pts, 0.00095, seg=6, aspect=0.65), glow_mat)
        # Machined dark CNC vent slits (VIREX-inspired industrial precision!)
        for zv_base in (0.312, 0.486):
            for k in range(5):
                zv = zv_base + k * 0.0058
                rv = r_fn(zv)
                forge.put(lathe([
                    (rv * 0.99, zv - 0.0012),
                    (rv * 1.045, zv - 0.0008),
                    (rv * 1.045, zv + 0.0008),
                    (rv * 0.99, zv + 0.0012),
                ], seg=32), panel_mat)
        # Clean machined transition rings around Gun_GripL
        for zr in (0.351, 0.471):
            rr = r_fn(zr)
            forge.put(lathe([
                (rr * 0.92, zr - 0.0032),
                (rr * 1.08, zr - 0.0016),
                (rr * 1.08, zr + 0.0016),
                (rr * 0.92, zr + 0.0032),
            ], seg=32), trim_mat)

    elif style == "chrome_wrap":
        # Sleek matte dark shaft wrapped tightly in sculpted organic chrome ribs (max_r <= 0.020 m)
        forge.put(lathe([(r_fn(z_collar_hi) * 0.98, z_collar_hi), (r_fn(z_tip_collar) * 0.98, z_tip_collar)], seg=36), body_mat)
        for za, zb in ((0.092, 0.342), (0.478, z_tip_collar - 0.008)):
            for ph in (0.0, math.pi):
                h_pts = helix_points(za, zb, lambda z: r_fn(z) * 1.04, turns=1.35, steps=36, phase=ph)
                forge.put(tube_along_path(h_pts, lambda t: 0.0028 * (0.45 + 0.55 * math.sin(t * math.pi)), seg=8, aspect=0.55), trim_mat)
        for zr in (0.350, 0.470):
            rr = r_fn(zr)
            forge.put(lathe([(rr * 0.96, zr - 0.003), (rr * 1.08, zr - 0.0012), (rr * 1.08, zr + 0.0012), (rr * 0.96, zr + 0.003)], seg=32), trim_mat)

    else:
        # 'clean_tech': Aerospace VIREX-grade CNC panels + dark pill vents + recessed pinstripe glow!
        forge.put(lathe([(r_fn(z_collar_hi) * 0.87, z_collar_hi), (r_fn(z_tip_collar) * 0.87, z_tip_collar)], seg=24), panel_mat)
        for za, zb, mk in [
            (z_collar_hi + 0.001, 0.245, sleeve_mat),
            (0.250, 0.348, body_mat),
            (0.354, 0.468, body_mat),
            (0.474, z_tip_collar - 0.002, sleeve_mat),
        ]:
            ra, rb = r_fn(za), r_fn(zb)
            forge.put(lathe([
                (ra * 0.90, za),
                (ra * 1.03, za + 0.0025),
                (rb * 1.03, zb - 0.0025),
                (rb * 0.90, zb),
            ], seg=36), mk)
        # Signature precision vent ring clusters (7 crisp machined dark grooves like VIREX)
        for zv_start in (0.258, 0.484):
            for k in range(6):
                zv = zv_start + k * 0.0058
                rv = r_fn(zv)
                forge.put(lathe([
                    (rv * 0.98, zv - 0.0012),
                    (rv * 1.045, zv - 0.0008),
                    (rv * 1.045, zv + 0.0008),
                    (rv * 0.98, zv + 0.0012),
                ], seg=32), panel_mat)
        # Dual razor-thin flush recessed glowing pinstripes on +/-X
        for za, zb in ((0.100, 0.240), (0.525, z_tip_collar - 0.010)):
            for sx in (-1.0, 1.0):
                gl_pts = [(sx * (r_fn(za + (zb - za) * i / 12.0) * 1.038), 0.0, za + (zb - za) * i / 12.0) for i in range(13)]
                forge.put(tube_along_path(gl_pts, 0.0010, seg=6, aspect=0.65), glow_mat)
        for zr in (0.2475, 0.351, 0.471):
            rr = r_fn(zr)
            forge.put(lathe([(rr * 0.94, zr - 0.002), (rr * 1.06, zr), (rr * 0.94, zr + 0.002)], seg=32), trim_mat)

    # 5. Sleek streamlined tip ferrule (ANTI-LOTUS: max_r <= r_tip * 1.35, clean in-line geometry!)
    rt = r_fn(z_tip_collar)
    forge.put(lathe([
        (rt * 0.92, z_tip_collar),
        (rt * 1.14, z_tip_collar + 0.003),
        (rt * 1.14, z_tip_collar + 0.011),
        (rt * 0.98, z_tip_collar + 0.013),
    ], seg=32), trim_mat)
    forge.put(lathe([
        (rt * 1.00, z_tip_collar + 0.0115),
        (rt * 1.12, z_tip_collar + 0.0130),
        (rt * 1.12, z_tip_collar + 0.0155),
        (rt * 1.00, z_tip_collar + 0.0170),
    ], seg=32), glow_mat)

    if style == "crystal_sleek":
        # Ultra-clean sleek cylindrical aerospace cue cap with flush frost-glass ferrule (ZERO claws, ZERO lotus bud!)
        z_cr0 = z_tip_collar + 0.016
        forge.put(lathe([
            (rt * 0.98, z_cr0),
            (rt * 1.04, z_cr0 + 0.003),
            (r_tip * 1.01, z1 - 0.016),
            (r_tip * 0.96, z1 - 0.014),
        ], seg=32), accent_mat)
        # Crisp machined brushed-titanium flat-chamfered cue tip end-cap (VIREX / SWAG silhouette!)
        forge.put(lathe([
            (r_tip * 0.94, z1 - 0.015),
            (r_tip * 1.05, z1 - 0.012),
            (r_tip * 1.05, z1 - 0.004),
            (r_tip * 0.84, z1 - 0.001),
            (0.0020, z1),
        ], seg=32), trim_mat)
        # Subtle recessed dark shadow ring on tip cap
        forge.put(lathe([
            (r_tip * 0.98, z1 - 0.0095),
            (r_tip * 1.06, z1 - 0.0085),
            (r_tip * 1.06, z1 - 0.0068),
            (r_tip * 0.98, z1 - 0.0058),
        ], seg=32), panel_mat)
    else:
        # Clean machined cue ferrule + subtle rounded tip cap
        forge.put(lathe([
            (rt * 0.98, z_tip_collar + 0.016),
            (rt * 1.04, z_tip_collar + 0.020),
            (r_tip * 0.98, z1 - 0.008),
            (r_tip * 0.86, z1 - 0.002),
            (0.0020, z1),
        ], seg=32), trim_mat if style == "chrome_wrap" else body_mat)

    tag_anchor = (r_fn(z_grip_hi + 0.006) + 0.002, 0.0, z_grip_hi + 0.006)
    if has_hangtag:
        sculpt_ball_chain_tag(forge, tag_anchor, tag_w=0.014, tag_h=0.021, chain_len=0.036,
                              beads=10, angle_deg=-24.0, chain_mat=trim_mat, tag_mat=tag_mat,
                              rim_mat=trim_mat, collar_r=r_fn(z_grip_hi + 0.006))

    return {
        "z0": z0, "z1": z1,
        "collar_z": 0.069, "mid_z": 0.28, "tip_z": z_tip_collar + 0.014,
        "hangtag_anchor": tag_anchor, "r_fn": r_fn,
    }


def sculpt_tactical_knife(forge, style="cyber_tanto", z0=-0.056, z1=0.295,
                          body_mat="body", grip_mat="grip", blade_mat="blade",
                          trim_mat="chrome", panel_mat="panel", glow_mat="glow",
                          accent_mat="accent", decal_mat=None,
                          has_jimping=True, has_ring=True, has_hangtag=False, tag_mat="tag"):
    """Pro-studio ergonomic modern combat/designer knife for Bottle or Knife slots (ZERO cartoon fantasy crossguards!).

    Styles:
      - 'cyber_tanto': Aerospace VIREX-grade chamfered tanto/spear blade + contoured CNC scales + recessed glow pinstripe + finger ring.
      - 'm9_bowie': SWAG/APEX tactical drop-point Bowie with contoured pistol-grip, subtle machined spine jimping & clean decal blade.
      - 'karambit': Sleek curved modern karambit talon blade + contoured finger-groove grip + pommel finger ring.
      - 'stiletto_clean': Sleek symmetrical modern flat-ground designer dagger (OUTCAST/ARCADE/PANNORA) with twin beveled scales.
    """
    z_g0 = -0.040
    z_g1 = 0.042
    z_b0 = 0.044
    z_b1 = z1

    # 1. TRUE ERGONOMIC CONTOURED KNIFE HANDLE (balanced around X=0 in Gun_GripR [-0.036..+0.034]!)
    # Sculpted with arched backstrap (-X) and 3 ergonomic finger grooves (+X), chamfered dark core + raised CNC scales
    def grip_profile_x(z):
        t = max(0.0, min(1.0, (z - z_g0) / max(1e-4, z_g1 - z_g0)))
        # Subtle ergonomic palm swell on -X spine
        x_back = -0.0138 - 0.0022 * math.sin(t * math.pi)
        # 3 subtle ergonomic finger-groove scallops on +X front grip (stays balanced near X=0!)
        grooves = 0.0016 * math.sin(t * 3.0 * math.pi) ** 2
        x_front = 0.0142 + 0.0014 * math.sin(t * math.pi) - grooves
        # Integrated compact forefinger guard/flipper tab right at z_g1 (bolster <= 3.4 cm, NEVER a 11 cm medieval sword guard!)
        if t > 0.84:
            u = (t - 0.84) / 0.16
            x_front += (0.0105 if style != "stiletto_clean" else 0.0075) * (u ** 1.35)
            x_back -= (0.0035 if style != "stiletto_clean" else 0.0075) * (u ** 1.35)
        hy = 0.0082 + 0.0014 * math.sin(t * math.pi)
        return x_back, x_front, hy

    # Inner tactile dark rubberized grip tang (rounded ergonomic cross-section)
    rings_core = []
    n_g = 26
    for i in range(n_g + 1):
        z = z_g0 + (z_g1 - z_g0) * i / float(n_g)
        xb, xf, hy = grip_profile_x(z)
        xc = 0.5 * (xb + xf)
        rx = 0.5 * (xf - xb)
        ring = []
        for k in range(18):
            a = k / 18.0 * TAU
            ca, sa = math.cos(a), math.sin(a)
            # Superellipse (n=2.6) for crisp chamfered tactical feel
            sx = math.copysign(abs(ca) ** 0.78, ca)
            sy = math.copysign(abs(sa) ** 0.78, sa)
            ring.append((xc + rx * sx, hy * sy, z))
        rings_core.append(ring)
    forge.put(loft(rings_core, cap_start=True, cap_end=True), grip_mat)

    # Chamfered CNC side armor grip scales (+/-Y) recessed inset from grip outline (shows dark rubber edge trim!)
    scale_pts = []
    for i in range(14):
        z = (z_g0 + 0.005) + (z_g1 - z_g0 - 0.011) * i / 13.0
        xb, xf, _ = grip_profile_x(z)
        scale_pts.append((xb + 0.0028, z))
    for i in range(13, -1, -1):
        z = (z_g0 + 0.005) + (z_g1 - z_g0 - 0.011) * i / 13.0
        xb, xf, _ = grip_profile_x(z)
        scale_pts.append((xf - 0.0032, z))
    forge.put(extrude_poly_2d(scale_pts, 0.0205, bevel=0.0014, segs=2, plane="XZ"), body_mat)

    # Flush machined titanium bolster collar at z_g1 (clean transition into blade, compact & modern!)
    xb_t, xf_t, hy_t = grip_profile_x(z_g1)
    bolster_2d = [
        (xb_t - 0.0018, z_g1 - 0.006),
        (xf_t + 0.0022, z_g1 - 0.006),
        (xf_t + 0.0032, z_g1 + 0.002),
        (xf_t - 0.0010, z_g1 + 0.009),
        (xb_t + 0.0010, z_g1 + 0.009),
        (xb_t - 0.0018, z_g1 + 0.002),
    ]
    forge.put(extrude_poly_2d(bolster_2d, 0.0215, bevel=0.0015, segs=2, plane="XZ"), trim_mat)

    # Flush recessed CNC pivot & grip Torx screws (both -Y and +Y)
    screw_pts = []
    for sx_s, sz_s in ((0.001, z_g1 - 0.001), (-0.002, 0.012), (-0.002, -0.022)):
        screw_pts.append(((sx_s, -0.0108, sz_s), (0.0, -1.0, 0.0)))
        screw_pts.append(((sx_s,  0.0108, sz_s), (0.0,  1.0, 0.0)))
    rivet_row(forge, screw_pts, radius=0.0023, height=0.0010, seg=8, mat_key=trim_mat)

    # Recessed glow micro-accent strip inlaid on handle scale spine (-X)
    gl_h = [(grip_profile_x(z_g0 + 0.010 + (z_g1 - z_g0 - 0.022) * i / 8.0)[0] + 0.0018, 0.0,
             z_g0 + 0.010 + (z_g1 - z_g0 - 0.022) * i / 8.0) for i in range(9)]
    for sy_g in (-0.0102, 0.0102):
        forge.put(tube_along_path([(p[0], sy_g, p[2]) for p in gl_h], 0.0009, seg=6, aspect=0.6), glow_mat)

    # Pommel cap or tactical Karambit/Combat finger ring (Z = -0.056..-0.039)
    if has_ring or style == "karambit":
        r_out = 0.0160 if style == "karambit" else 0.0142
        r_in = r_out - 0.0046
        zc_ring = z0 + r_out
        forge.put(beveled_ring(r_out, r_in, 0.0048, seg=28, plane="XZ"), body_mat, Matrix.Translation((0.0, 0.0, zc_ring)))
        forge.put(beveled_ring(r_out - 0.0008, r_in + 0.0008, 0.0054, seg=24, plane="XZ"), trim_mat, Matrix.Translation((0.0, 0.0, zc_ring)))
    else:
        forge.put(molded_box(0.024, 0.017, 0.012, fillet=0.0022, segs=2), trim_mat, Matrix.Translation((0.0, 0.0, z_g0 - 0.005)))

    # 2. RAZOR-CLEAN MODERN PRECISION-GROUND BLADE (ZERO glued-on cartoon spikes!)
    b_mat = decal_mat if decal_mat else blade_mat

    if style == "karambit":
        def shape_fn(t):
            # Curved talon sweep forward (+X) cleanly
            curve = 0.034 * (t ** 1.75)
            w = 0.029 * ((1.0 - t) ** 0.58)
            x_sp = -0.0125 + curve
            x_ed = x_sp + max(0.0025, w)
            x_mid = x_sp + 0.44 * (x_ed - x_sp)
            hy = max(0.0007, 0.0042 * (1.0 - 0.72 * (t ** 1.15)))
            return x_sp, x_mid, x_ed, hy * 0.72, hy
        forge.put(blade_loft(z_b0, z_b1 - 0.030, shape_fn, steps=44, double_edge=False, fuller_depth=0.0010, hollow_grind=0.28), b_mat)
        forge.put(glow_spine_strip(z_b0, z_b1 - 0.030, shape_fn, steps=36, placement="fuller", width=0.0018, proud=0.0006, t_range=(0.06, 0.88)), glow_mat)

    elif style == "m9_bowie":
        def shape_fn(t):
            # Classic M9 Bayonet / Tactical Drop-Point Bowie (SWAG / APEX)
            x_sp = -0.0135
            if t > 0.72:
                u = (t - 0.72) / 0.28
                x_sp = -0.0135 + 0.0165 * (u ** 1.45)  # Clean clip-point drop
            belly = 0.0235 + 0.0035 * math.sin(min(1.0, t / 0.78) * math.pi)
            if t > 0.76:
                u = (t - 0.76) / 0.24
                belly = 0.0235 * (1.0 - u ** 1.55) + 0.0030 * u
            x_ed = max(x_sp + 0.0018, belly)
            x_mid = x_sp + 0.42 * (x_ed - x_sp)
            hy = max(0.0007, 0.0044 * (1.0 - 0.74 * (t ** 1.35)))
            return x_sp, x_mid, x_ed, hy * 0.75, hy
        forge.put(blade_loft(z_b0, z_b1, shape_fn, steps=48, double_edge=False, fuller_depth=0.0012, hollow_grind=0.26), b_mat)
        # Subtle recessed fuller glow or satin trim line
        forge.put(glow_spine_strip(z_b0, z_b1, shape_fn, steps=36, placement="fuller", width=0.0018, proud=0.0005, t_range=(0.08, 0.70)), glow_mat)
        # Clean machined miniature spine jimping/serrations integrated tightly along upper spine (NOT giant spikes!)
        if has_jimping:
            z_j = [z_b0 + (z_b1 - z_b0) * (0.24 + 0.048 * k) for k in range(8)]
            sawback_row(forge, z_j, lambda z: -0.0135, lambda z: 0.0032, trim_mat, depth=0.0024)

    elif style == "stiletto_clean":
        def shape_fn(t):
            # Razor-clean symmetrical designer dagger/stiletto (OUTCAST / ARCADE / PANNORA)
            hw = 0.0195 * (1.0 - 0.14 * t) if t < 0.74 else 0.0168 * (1.0 - ((t - 0.74) / 0.26) ** 1.35)
            hw = max(0.0012, hw)
            hy = max(0.0007, 0.0046 * (1.0 - 0.72 * (t ** 1.25)))
            return -hw, 0.0, hw, 0.0004, hy
        forge.put(blade_loft(z_b0, z_b1, shape_fn, steps=44, double_edge=True, fuller_depth=0.0010, hollow_grind=0.30), b_mat)
        forge.put(glow_spine_strip(z_b0, z_b1, shape_fn, steps=36, placement="center", width=0.0016, proud=0.0005, t_range=(0.06, 0.86)), glow_mat)

    else:
        # 'cyber_tanto': Aerospace VIREX-grade precision American Tanto / Tactical Armor Knife!
        def shape_fn(t):
            # Crisp straight angular spine with subtle tactical drop near tip
            if t < 0.78:
                x_sp = -0.0138 + 0.0012 * t
            else:
                u = (t - 0.78) / 0.22
                x_sp = -0.0128 + 0.0150 * (u ** 1.35)
            # Crisp two-stage American Tanto primary edge + sharp diagonal tip transition at t=0.72
            if t < 0.72:
                x_ed = 0.0225 - 0.0025 * (t / 0.72)
            else:
                u = (t - 0.72) / 0.28
                x_ed = 0.0200 * (1.0 - u) + 0.0022 * u
            x_ed = max(x_sp + 0.0016, x_ed)
            x_mid = x_sp + 0.44 * (x_ed - x_sp)
            hy = max(0.0007, 0.0046 * (1.0 - 0.72 * (t ** 1.3)))
            return x_sp, x_mid, x_ed, hy * 0.74, hy
        forge.put(blade_loft(z_b0, z_b1, shape_fn, steps=48, double_edge=False, fuller_depth=0.0011, hollow_grind=0.25), b_mat)
        # Sleek molded aerospace armor spine shroud covering the lower 42% of the spine (-X) like VIREX/ARCADE!
        z_sh1 = z_b0 + (z_b1 - z_b0) * 0.44
        shroud_2d = [
            (-0.0158, z_b0 - 0.002),
            (-0.0015, z_b0 - 0.002),
            (0.0025, z_b0 + 0.018),
            (-0.0038, z_sh1 - 0.016),
            (-0.0132, z_sh1),
            (-0.0154, z_sh1 - 0.008),
        ]
        forge.put(extrude_poly_2d(shroud_2d, 0.0115, bevel=0.0011, segs=2, plane="XZ"), body_mat)
        # Razor-thin flush inlaid glow pinstripe tracing along the armor seam & fuller!
        forge.put(glow_spine_strip(z_b0, z_b1, shape_fn, steps=38, placement="fuller", width=0.0017, proud=0.00055, t_range=(0.05, 0.86)), glow_mat)
        # Subtle dark precision vent slits on the blade shroud
        for k in range(4):
            zv = z_b0 + 0.026 + k * 0.0065
            forge.put(molded_box(0.0042, 0.0124, 0.0022, fillet=0.0004, segs=1), panel_mat, Matrix.Translation((-0.0085, 0.0, zv)))
        if has_jimping:
            # Tiny subtle CNC thumb-ramp notches at the base of spine (2 mm machined ticks, NOT spikes!)
            z_j = [z_b0 + 0.008 + k * 0.0048 for k in range(5)]
            sawback_row(forge, z_j, lambda z: -0.0152, lambda z: 0.0040, trim_mat, depth=0.0016)

    tag_anchor = (xb_t - 0.002, 0.0, z_g1 + 0.001)
    if has_hangtag:
        sculpt_ball_chain_tag(forge, tag_anchor, tag_w=0.0135, tag_h=0.0205, chain_len=0.032,
                              beads=9, angle_deg=-22.0, chain_mat=trim_mat, tag_mat=tag_mat, rim_mat=trim_mat)

    return {
        "z0": z0, "z1": z1,
        "guard_z": z_g1, "pivot_pt": (0.001, 0.0, z_g1 - 0.001),
        "blade_z0": z_b0, "blade_z1": z_b1,
        "hangtag_anchor": tag_anchor, "pommel_z": z0,
    }


def sculpt_sleek_bat(forge, style="clean_tech", z0=-0.140, z1=0.670,
                     body_mat="body", grip_mat="grip", trim_mat="chrome",
                     panel_mat="panel", glow_mat="glow", decal_mat=None):
    """Pro-studio clean FiveM commercial baseball bat chassis (VIREX / OUTCAST / REFLEX / THUNDER)."""
    def r_fn(z):
        t = max(0.0, min(1.0, (z - z0) / max(1e-4, z1 - z0)))
        if t < 0.04:
            return 0.0215 - 0.0075 * (t / 0.04)
        if t < 0.30:
            return 0.0138 + 0.0020 * ((t - 0.04) / 0.26)
        if t < 0.66:
            u = (t - 0.30) / 0.36
            return 0.0158 + 0.0172 * (3 * u * u - 2 * u * u * u)
        if t < 0.96:
            return 0.0330 - 0.0015 * ((t - 0.66) / 0.30)
        u = (t - 0.96) / 0.04
        return max(0.003, 0.0315 * math.sqrt(max(0.0, 1.0 - u * u)))

    # Pommel knob + knurled grip [-0.140..+0.115]
    z_g_end = 0.115
    pts_g = [(r_fn(z0 + (z_g_end - z0) * i / 20.0), z0 + (z_g_end - z0) * i / 20.0) for i in range(21)]
    forge.put(lathe(pts_g, seg=36), grip_mat)
    # Recessed glow ring on pommel knob
    forge.put(lathe([(0.019, z0 + 0.004), (0.0222, z0 + 0.006), (0.0222, z0 + 0.010), (0.019, z0 + 0.012)], seg=32), glow_mat)
    # Barrel (clean graphic / ceramic body)
    pts_b = [(r_fn(z_g_end + (z1 - z_g_end) * i / 36.0), z_g_end + (z1 - z_g_end) * i / 36.0) for i in range(37)]
    forge.put(lathe(pts_b, seg=40), decal_mat if decal_mat else body_mat)
    # Precision CNC transition vents & glowing pinstripe
    for k in range(5):
        zv = z_g_end + 0.012 + k * 0.0075
        rv = r_fn(zv)
        forge.put(lathe([(rv * 0.98, zv - 0.0015), (rv * 1.045, zv - 0.0008), (rv * 1.045, zv + 0.0008), (rv * 0.98, zv + 0.0015)], seg=32), panel_mat)
    for sx in (-1.0, 1.0):
        gl_pts = [(sx * (r_fn(0.22 + 0.38 * i / 18.0) * 1.016), 0.0, 0.22 + 0.38 * i / 18.0) for i in range(19)]
        forge.put(tube_along_path(gl_pts, 0.0014, seg=6, aspect=0.65), glow_mat)
    return {"z0": z0, "z1": z1, "grip_end_z": z_g_end, "r_fn": r_fn}


def render_vector_decal(out_path, w=2048, h=2048, bg_hex="#f2f5f8", commands=None):
    """Render razor-sharp anti-aliased TrueType & vector graphic decals via Windows .NET System.Drawing (zero extra Python deps!).

    Each command is a dict with 'op':
      - 'gradient': {'axis':'v'|'u', 'stops':[(pos, '#rrggbb'), ...], optional 'u0','u1','v0','v1' to fill only that band}
      - 'rect': {'u0':0, 'v0':0, 'u1':1, 'v1':1, 'fill':'#...', 'stroke':'#...', 'sw':3, 'alpha':255}
      - 'line': {'u0':0, 'v0':0, 'u1':1, 'v1':1, 'color':'#...', 'sw':4, 'alpha':255}
      - 'poly': {'pts':[(u,v),...], 'fill':'#...', 'stroke':'#...', 'sw':2, 'alpha':255}
      - 'ellipse': {'uc':0.5, 'vc':0.5, 'ru':0.1, 'rv':0.1, 'fill':'#...', 'stroke':'#...', 'sw':3, 'alpha':255}
      - 'text': {'text':'GLACIA', 'u':0.5, 'v':0.5, 'size':72, 'font':'Bahnschrift', 'bold':True, 'color':'#...', 'rot':-90, 'scale_x':1.0, 'scale_y':1.0, 'alpha':255}
      - 'stripes': {'u0':0, 'v0':0, 'u1':1, 'v1':1, 'color':'#...', 'count':6, 'angle':45, 'alpha':255}
      - 'checker': {'u0':0, 'v0':0, 'u1':1, 'v1':1, 'color_a':'#...', 'color_b':'#...', 'cols':6, 'rows':12}
      - 'barcode': {'u0':0.1, 'v0':0.1, 'u1':0.3, 'v1':0.2, 'color':'#...', 'seed':7, 'bars':24}
    Note: UV coords use u in [0..1] left->right and v in [0..1] bottom->top (matching DecalCanvas & Blender UV!).
    """
    import json as _json
    import subprocess as _sp
    import tempfile as _tf

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if os.environ.get("INFRONTOFX_CACHE"):
        os.makedirs(os.environ["INFRONTOFX_CACHE"], exist_ok=True)
    spec = {"out": os.path.abspath(out_path), "w": int(w), "h": int(h), "bg": bg_hex, "commands": commands or []}
    ps_code = r'''
param([string]$SpecPath)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$spec = Get-Content -LiteralPath $SpecPath -Raw -Encoding UTF8 | ConvertFrom-Json
$W = [int]$spec.w; $H = [int]$spec.h
function ParseCol([string]$hex, [int]$a = 255) {
    $s = $hex.Trim().TrimStart('#')
    if ($s.Length -eq 3) { $s = "$($s[0])$($s[0])$($s[1])$($s[1])$($s[2])$($s[2])" }
    return [System.Drawing.Color]::FromArgb([Math]::Max(0,[Math]::Min(255,$a)), [Convert]::ToInt32($s.Substring(0,2),16), [Convert]::ToInt32($s.Substring(2,2),16), [Convert]::ToInt32($s.Substring(4,2),16))
}
$bmp = New-Object System.Drawing.Bitmap $W, $H, ([System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
$g.Clear((ParseCol $spec.bg 255))

foreach ($c in $spec.commands) {
    $op = [string]$c.op
    $a = if ($null -ne $c.alpha) { [int]$c.alpha } else { 255 }
    if ($op -eq 'gradient') {
        $gu0 = if ($null -ne $c.u0) { [float]($c.u0 * $W) } else { [float]0 }
        $gu1 = if ($null -ne $c.u1) { [float]($c.u1 * $W) } else { [float]$W }
        $gy0 = if ($null -ne $c.v1) { [float]((1.0 - $c.v1) * $H) } else { [float]0 }
        $gy1 = if ($null -ne $c.v0) { [float]((1.0 - $c.v0) * $H) } else { [float]$H }
        $p1 = if ($c.axis -eq 'u') { New-Object System.Drawing.PointF ($gu0 - 1), 0 } else { New-Object System.Drawing.PointF 0, ($gy1 + 1) }
        $p2 = if ($c.axis -eq 'u') { New-Object System.Drawing.PointF ($gu1 + 1), 0 } else { New-Object System.Drawing.PointF 0, ($gy0 - 1) }
        $br = New-Object System.Drawing.Drawing2D.LinearGradientBrush $p1, $p2, ([System.Drawing.Color]::White), ([System.Drawing.Color]::Black)
        $cb = New-Object System.Drawing.Drawing2D.ColorBlend $c.stops.Count
        for ($i = 0; $i -lt $c.stops.Count; $i++) {
            $cb.Positions[$i] = [float]$c.stops[$i][0]
            $cb.Colors[$i] = ParseCol ([string]$c.stops[$i][1]) $a
        }
        $br.InterpolationColors = $cb
        $g.FillRectangle($br, $gu0, $gy0, ($gu1 - $gu0), ($gy1 - $gy0))
        $br.Dispose()
    } elseif ($op -eq 'rect') {
        $x0 = [float]($c.u0 * $W); $x1 = [float]($c.u1 * $W)
        $y0 = [float]((1.0 - $c.v1) * $H); $y1 = [float]((1.0 - $c.v0) * $H)
        $rw = [Math]::Abs($x1 - $x0); $rh = [Math]::Abs($y1 - $y0)
        $rx = [Math]::Min($x0, $x1); $ry = [Math]::Min($y0, $y1)
        if ($c.fill) { $br = New-Object System.Drawing.SolidBrush (ParseCol $c.fill $a); $g.FillRectangle($br, $rx, $ry, $rw, $rh); $br.Dispose() }
        if ($c.stroke) { $sw = if ($c.sw) { [float]$c.sw } else { 3.0 }; $pn = New-Object System.Drawing.Pen (ParseCol $c.stroke $a), $sw; $g.DrawRectangle($pn, $rx, $ry, $rw, $rh); $pn.Dispose() }
    } elseif ($op -eq 'line') {
        $sw = if ($c.sw) { [float]$c.sw } else { 4.0 }
        $pn = New-Object System.Drawing.Pen (ParseCol $c.color $a), $sw
        $g.DrawLine($pn, [float]($c.u0 * $W), [float]((1.0 - $c.v0) * $H), [float]($c.u1 * $W), [float]((1.0 - $c.v1) * $H))
        $pn.Dispose()
    } elseif ($op -eq 'poly') {
        $pts = New-Object 'System.Drawing.PointF[]' $c.pts.Count
        for ($i = 0; $i -lt $c.pts.Count; $i++) {
            $pts[$i] = New-Object System.Drawing.PointF ([float]($c.pts[$i][0] * $W)), ([float]((1.0 - $c.pts[$i][1]) * $H))
        }
        if ($c.fill) { $br = New-Object System.Drawing.SolidBrush (ParseCol $c.fill $a); $g.FillPolygon($br, $pts); $br.Dispose() }
        if ($c.stroke) { $sw = if ($c.sw) { [float]$c.sw } else { 2.0 }; $pn = New-Object System.Drawing.Pen (ParseCol $c.stroke $a), $sw; $g.DrawPolygon($pn, $pts); $pn.Dispose() }
    } elseif ($op -eq 'ellipse') {
        $rx = [float](($c.uc - $c.ru) * $W); $ry = [float]((1.0 - $c.vc - $c.rv) * $H)
        $rw = [float](2.0 * $c.ru * $W); $rh = [float](2.0 * $c.rv * $H)
        if ($c.fill) { $br = New-Object System.Drawing.SolidBrush (ParseCol $c.fill $a); $g.FillEllipse($br, $rx, $ry, $rw, $rh); $br.Dispose() }
        if ($c.stroke) { $sw = if ($c.sw) { [float]$c.sw } else { 3.0 }; $pn = New-Object System.Drawing.Pen (ParseCol $c.stroke $a), $sw; $g.DrawEllipse($pn, $rx, $ry, $rw, $rh); $pn.Dispose() }
    } elseif ($op -eq 'text') {
        $fn = if ($c.font) { [string]$c.font } else { 'Bahnschrift' }
        $sz = if ($c.size) { [float]$c.size } else { 72.0 }
        $st = if ($c.bold -eq $false) { [System.Drawing.FontStyle]::Regular } else { [System.Drawing.FontStyle]::Bold }
        $fnt = New-Object System.Drawing.Font $fn, $sz, $st, ([System.Drawing.GraphicsUnit]::Pixel)
        $sf = New-Object System.Drawing.StringFormat
        $sf.Alignment = [System.Drawing.StringAlignment]::Center
        $sf.LineAlignment = [System.Drawing.StringAlignment]::Center
        $br = New-Object System.Drawing.SolidBrush (ParseCol $c.color $a)
        $state = $g.Save()
        $g.TranslateTransform([float]($c.u * $W), [float]((1.0 - $c.v) * $H))
        if ($c.rot) { $g.RotateTransform([float]$c.rot) }
        $sx = if ($c.scale_x) { [float]$c.scale_x } else { 1.0 }
        $sy = if ($c.scale_y) { [float]$c.scale_y } else { 1.0 }
        if ($sx -ne 1.0 -or $sy -ne 1.0) { $g.ScaleTransform($sx, $sy) }
        $g.DrawString([string]$c.text, $fnt, $br, 0.0, 0.0, $sf)
        $g.Restore($state)
        $fnt.Dispose(); $br.Dispose(); $sf.Dispose()
    } elseif ($op -eq 'checker') {
        $x0 = [float]($c.u0 * $W); $x1 = [float]($c.u1 * $W)
        $y0 = [float]((1.0 - $c.v1) * $H); $y1 = [float]((1.0 - $c.v0) * $H)
        $cols = [int]$c.cols; $rows = [int]$c.rows
        $cw = ($x1 - $x0) / $cols; $ch = ($y1 - $y0) / $rows
        $ba = New-Object System.Drawing.SolidBrush (ParseCol $c.color_a $a)
        $bb = New-Object System.Drawing.SolidBrush (ParseCol $c.color_b $a)
        for ($r = 0; $r -lt $rows; $r++) {
            for ($k = 0; $k -lt $cols; $k++) {
                $bUse = if ((($r + $k) % 2) -eq 0) { $ba } else { $bb }
                $g.FillRectangle($bUse, [float]($x0 + $k * $cw), [float]($y0 + $r * $ch), [float]($cw + 0.5), [float]($ch + 0.5))
            }
        }
        $ba.Dispose(); $bb.Dispose()
    } elseif ($op -eq 'stripes') {
        $x0 = [float]($c.u0 * $W); $x1 = [float]($c.u1 * $W)
        $y0 = [float]((1.0 - $c.v1) * $H); $y1 = [float]((1.0 - $c.v0) * $H)
        $rw = [Math]::Abs($x1 - $x0); $rh = [Math]::Abs($y1 - $y0)
        $rx = [Math]::Min($x0, $x1); $ry = [Math]::Min($y0, $y1)
        $state = $g.Save()
        $g.SetClip((New-Object System.Drawing.RectangleF $rx, $ry, $rw, $rh))
        $br = New-Object System.Drawing.SolidBrush (ParseCol $c.color $a)
        $n = if ($c.count) { [int]$c.count } else { 6 }
        $ang = if ($c.angle) { [float]$c.angle } else { 45.0 }
        $g.TranslateTransform([float]($rx + $rw * 0.5), [float]($ry + $rh * 0.5))
        $g.RotateTransform($ang)
        $span = [Math]::Sqrt($rw * $rw + $rh * $rh)
        $step = $span / [Math]::Max(1, $n)
        for ($i = -$n; $i -le $n; $i++) {
            $g.FillRectangle($br, [float]($i * $step), [float](-$span), [float]($step * 0.48), [float]($span * 2.0))
        }
        $br.Dispose()
        $g.Restore($state)
    } elseif ($op -eq 'barcode') {
        $x0 = [float]($c.u0 * $W); $x1 = [float]($c.u1 * $W)
        $y0 = [float]((1.0 - $c.v1) * $H); $y1 = [float]((1.0 - $c.v0) * $H)
        $seedVal = if ($c.seed) { [int]$c.seed } else { 7 }
        $rng = New-Object System.Random $seedVal
        $bars = if ($c.bars) { [int]$c.bars } else { 24 }
        $br = New-Object System.Drawing.SolidBrush (ParseCol $c.color $a)
        $step = ($x1 - $x0) / $bars
        for ($i = 0; $i -lt $bars; $i++) {
            if ($rng.NextDouble() -gt 0.34) {
                $bw = $step * (0.38 + 0.42 * $rng.NextDouble())
                $g.FillRectangle($br, [float]($x0 + $i * $step), $y0, [float]$bw, [float]($y1 - $y0))
            }
        }
        $br.Dispose()
    }
}
$g.Dispose()
$bmp.Save($spec.out, [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
'''
    with _tf.TemporaryDirectory(dir=os.environ.get("INFRONTOFX_CACHE") or None) as td:
        sp_p = os.path.join(td, "spec.json")
        ps_p = os.path.join(td, "draw.ps1")
        with open(sp_p, "w", encoding="utf-8") as f:
            _json.dump(spec, f)
        with open(ps_p, "w", encoding="utf-8") as f:
            f.write(ps_code)
        _sp.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_p, "-SpecPath", sp_p], check=True)
    return out_path


# ---------------------------------------------------------------------------
# 3. Universal Pure-NumPy 2D Vector Decal & Pattern Engine (Aspect-Corrected!)
# ---------------------------------------------------------------------------

FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


class DecalCanvas:
    """Anti-aliased Pure-NumPy SDF texture canvas for ANY bespoke weapon surface pattern."""

    def __init__(self, w=1024, h=1024, bg_hex="#f3ddc1"):
        self.w, self.h = w, h
        self.rgb = np.zeros((h, w, 3), dtype=np.float32)
        self.rgb[...] = hex_srgb(bg_hex)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.u = (xx + 0.5) / float(w)
        self.v = 1.0 - (yy + 0.5) / float(h)

    def blend(self, mask, color_hex, alpha=1.0):
        m = np.clip(mask * alpha, 0.0, 1.0)[..., None]
        c = np.array(hex_srgb(color_hex), dtype=np.float32)[None, None, :]
        self.rgb = self.rgb * (1.0 - m) + c * m
        return self

    def gradient_stops(self, stops, axis="v"):
        """Fill canvas with ANY N-stop smooth gradient [(pos_0..1, '#rrggbb'), ...]."""
        coord = self.v if axis == "v" else self.u
        out = np.zeros_like(self.rgb)
        c_first = np.array(hex_srgb(stops[0][1]), dtype=np.float32)
        c_last = np.array(hex_srgb(stops[-1][1]), dtype=np.float32)
        out[coord < stops[0][0]] = c_first
        out[coord > stops[-1][0]] = c_last
        n_seg = len(stops) - 1
        for idx, ((p0, h0), (p1, h1)) in enumerate(zip(stops, stops[1:])):
            c0 = np.array(hex_srgb(h0), dtype=np.float32)
            c1 = np.array(hex_srgb(h1), dtype=np.float32)
            t = np.clip((coord - p0) / max(1e-5, p1 - p0), 0.0, 1.0)[..., None]
            m = ((coord >= p0) & (coord <= p1 if idx == n_seg - 1 else coord < p1)).astype(np.float32)[..., None]
            out += (c0 * (1.0 - t) + c1 * t) * m
        self.rgb = np.clip(out, 0.0, 1.0)
        return self

    def rect(self, u0, v0, u1, v1, color_hex, radius=0.0, border_hex=None, border_w=0.004, alpha=1.0):
        uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        hw, hh = 0.5 * abs(u1 - u0), 0.5 * abs(v1 - v0)
        dx = np.abs(self.u - uc) - max(0.0, hw - radius)
        dy = np.abs(self.v - vc) - max(0.0, hh - radius)
        sdf = np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0)) + np.minimum(np.maximum(dx, dy), 0.0) - radius
        aa = 1.4 / float(min(self.w, self.h))
        self.blend(np.clip(0.5 - sdf / aa, 0.0, 1.0), color_hex, alpha)
        if border_hex:
            self.blend(np.clip(0.5 - (np.abs(sdf) - border_w * 0.5) / aa, 0.0, 1.0), border_hex, alpha)
        return self

    def circle(self, uc, vc, r, color_hex, border_hex=None, border_w=0.004, aspect_v=1.0, alpha=1.0):
        sdf = np.hypot(self.u - uc, (self.v - vc) * aspect_v) - r
        aa = 1.4 / float(min(self.w, self.h))
        self.blend(np.clip(0.5 - sdf / aa, 0.0, 1.0), color_hex, alpha)
        if border_hex:
            self.blend(np.clip(0.5 - (np.abs(sdf) - border_w * 0.5) / aa, 0.0, 1.0), border_hex, alpha)
        return self

    def segment(self, u0, v0, u1, v1, width, color_hex, aspect_v=1.0, alpha=1.0):
        px, py = self.u, self.v * aspect_v
        ax, ay, bx, by = u0, v0 * aspect_v, u1, v1 * aspect_v
        bax, bay = bx - ax, by - ay
        h = np.clip(((px - ax) * bax + (py - ay) * bay) / max(1e-6, bax * bax + bay * bay), 0.0, 1.0)
        d = np.hypot((px - ax) - bax * h, (py - ay) - bay * h) - width * 0.5
        aa = 1.4 / float(min(self.w, self.h))
        return self.blend(np.clip(0.5 - d / aa, 0.0, 1.0), color_hex, alpha)

    def star(self, uc, vc, r_out, r_in, points, color_hex, border_hex=None, rot_deg=0.0, aspect_v=1.0):
        dx, dy = self.u - uc, (self.v - vc) * aspect_v
        dist = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx) - math.radians(rot_deg + 90.0)
        sec = TAU / float(points)
        am = np.abs(((ang % sec) + sec) % sec - sec * 0.5)
        r_edge = r_out * (1.0 - am / (sec * 0.5)) + r_in * (am / (sec * 0.5))
        sdf = dist - r_edge
        aa = 1.6 / float(min(self.w, self.h))
        self.blend(np.clip(0.5 - sdf / aa, 0.0, 1.0), color_hex)
        if border_hex:
            self.blend(np.clip(0.5 - (np.abs(sdf) - 0.0035) / aa, 0.0, 1.0), border_hex)
        return self

    def hazard_stripes(self, u0, v0, u1, v1, color_a, color_b, period=0.05, angle_deg=45.0, aspect_v=1.0):
        in_b = (self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)
        ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
        proj = (self.u * ca + self.v * aspect_v * sa) / period
        stripe = np.clip((0.5 - np.abs((proj - np.floor(proj)) - 0.25)) * 28.0, 0.0, 1.0)
        self.blend(in_b.astype(np.float32), color_b)
        return self.blend(in_b.astype(np.float32) * stripe, color_a)

    def checker_band(self, u0, v0, u1, v1, color_a, color_b, cell_u=0.045, aspect_v=1.0):
        in_b = (self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)
        iu = np.floor((self.u - u0) / max(1e-4, cell_u)).astype(np.int32)
        iv = np.floor(((self.v - v0) * aspect_v) / max(1e-4, cell_u)).astype(np.int32)
        self.blend(in_b.astype(np.float32), color_b)
        return self.blend(in_b.astype(np.float32) * ((iu + iv) & 1).astype(np.float32), color_a)

    def halftone_band(self, u0, v0, u1, v1, color_hex, pitch=0.03, fade_axis="v", aspect_v=1.0):
        in_b = (self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)
        gu = ((self.u / pitch) % 1.0) - 0.5
        gv = (((self.v * aspect_v) / pitch) % 1.0) - 0.5
        t = np.clip(((self.v - v0) / max(1e-4, v1 - v0)) if fade_axis == "v" else ((self.u - u0) / max(1e-4, u1 - u0)), 0.0, 1.0)
        dot = np.clip((0.42 * t - np.hypot(gu, gv)) * 18.0, 0.0, 1.0)
        return self.blend(in_b.astype(np.float32) * dot, color_hex)

    def grid_lines(self, u0, v0, u1, v1, color_hex, pitch_u=0.12, pitch_v=0.08, width=0.004, alpha=0.85):
        """Crisp mecha armor panel lines or sci-fi circuit grid."""
        in_b = (self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)
        du = np.abs(((self.u / pitch_u) % 1.0) - 0.5) * pitch_u
        dv = np.abs(((self.v / pitch_v) % 1.0) - 0.5) * pitch_v
        m = ((du < width * 0.5) | (dv < width * 0.5)).astype(np.float32) * in_b
        return self.blend(m, color_hex, alpha)

    def camo_blobs(self, colors_hex, scale=6.0, seed=7, aspect_v=1.0):
        """Stylized crisp organic streetwear / tactical camo blobs."""
        rng = np.random.RandomState(seed)
        field = np.zeros_like(self.u)
        for freq, amp in [(scale, 0.55), (scale * 2.1, 0.30), (scale * 4.3, 0.15)]:
            ph1, ph2, ang = rng.uniform(0, TAU), rng.uniform(0, TAU), rng.uniform(0, math.pi)
            ca, sa = math.cos(ang), math.sin(ang)
            rx = (self.u * ca + self.v * aspect_v * sa) * freq
            ry = (-self.u * sa + self.v * aspect_v * ca) * freq
            field += (np.sin(rx + ph1) * np.cos(ry + ph2)) * amp
        norm = (field - field.min()) / max(1e-5, field.max() - field.min())
        n = len(colors_hex)
        for i, hx in enumerate(colors_hex):
            lo = i / float(n)
            hi = (i + 1) / float(n)
            m = np.clip((norm - lo) * 45.0, 0.0, 1.0) * np.clip((hi - norm) * 45.0, 0.0, 1.0)
            self.blend(m, hx)
        return self

    def wave_stripes(self, color_a, color_b, freq=14.0, amp=0.04, angle_deg=35.0, aspect_v=1.0):
        """Candy swirl, Damascus wave, or marble ribbons."""
        ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
        p = self.u * ca + self.v * aspect_v * sa
        q = -self.u * sa + self.v * aspect_v * ca
        w = np.sin((p + amp * np.sin(q * freq * 1.4)) * freq * TAU)
        self.blend((w > 0.0).astype(np.float32), color_a)
        return self.blend((w <= 0.0).astype(np.float32), color_b)

    def lightning_veins(self, color_hex, core_hex="#ffffff", count=5, seed=11, aspect_v=1.0):
        """Crisp jagged electric lightning veins with soft neon halo."""
        rng = np.random.RandomState(seed)
        for _ in range(count):
            u_cur = rng.uniform(0.15, 0.85)
            pts = [(u_cur, 0.0)]
            for step in range(1, 16):
                v_cur = step / 15.0
                u_cur = float(np.clip(u_cur + rng.uniform(-0.08, 0.08), 0.05, 0.95))
                pts.append((u_cur, v_cur))
            for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
                self.segment(u0, v0, u1, v1, 0.022, color_hex, aspect_v=aspect_v, alpha=0.32)
                self.segment(u0, v0, u1, v1, 0.008, color_hex, aspect_v=aspect_v, alpha=0.85)
                self.segment(u0, v0, u1, v1, 0.003, core_hex, aspect_v=aspect_v, alpha=0.98)
        return self

    def text(self, text_str, u0, v0, cell_u, cell_v, color_hex, vertical=False, spacing=1.30):
        for idx, ch in enumerate(text_str.upper()):
            grid = FONT_5X7.get(ch, FONT_5X7[" "])
            for r, row in enumerate(grid):
                for c, bit in enumerate(row):
                    if bit == "1":
                        cu = u0 + (c * cell_u if vertical else idx * (5.0 * cell_u * spacing) + c * cell_u)
                        cv = v0 - (idx * (7.0 * cell_v * spacing) + r * cell_v if vertical else r * cell_v)
                        m = (self.u >= cu) & (self.u <= cu + cell_u * 1.05) & (self.v <= cv) & (self.v >= cv - cell_v * 1.05)
                        self.blend(m.astype(np.float32), color_hex)
        return self

    def filigree_scroll(self, u0, v0, u1, v1, color_hex, shadow_hex=None, repeats_v=4,
                        stroke=0.008, aspect_v=1.0, alpha=1.0):
        """Ornate symmetric gothic/luxury baroque scrollwork with ogee vines, volute curls & diamond medallions."""
        in_b = ((self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)).astype(np.float32)
        uc = 0.5 * (u0 + u1)
        hw = max(1e-4, 0.5 * abs(u1 - u0))
        cell_v = max(1e-4, abs(v1 - v0) / max(1, int(repeats_v)))
        aa = 1.6 / float(min(self.w, self.h))

        def eval_mask(off_u=0.0, off_v=0.0):
            uu = self.u - off_u
            vv = self.v - off_v
            du = np.abs(uu - uc)
            lv = (((vv - v0) / cell_v) % 1.0) - 0.5
            # Outer gothic double border frame
            d_bor1 = np.abs(du - hw * 0.90) - stroke * 0.60
            d_bor2 = np.abs(du - hw * 0.78) - stroke * 0.30
            # Mirrored ogee S-scroll vine
            vine_u = hw * (0.14 + 0.52 * (0.5 - 0.5 * np.cos(lv * TAU)))
            d_vine = np.abs(du - vine_u) - stroke * 0.55
            # Secondary interlaced counter-vine
            vine2_u = hw * (0.10 + 0.44 * (0.5 + 0.5 * np.cos(lv * TAU)))
            d_vine2 = np.abs(du - vine2_u) - stroke * 0.34
            # Twin curling volute rings & pearl cores inside each bay
            curl_v = (np.abs(lv) - 0.25) * cell_v * aspect_v
            curl_u = du - hw * 0.46
            r_curl = min(hw * 0.22, cell_v * aspect_v * 0.19)
            d_curl = np.abs(np.hypot(curl_u, curl_v) - r_curl) - stroke * 0.38
            d_dot = np.hypot(curl_u, curl_v) - r_curl * 0.32
            # Central gothic diamond fleur rosette
            d_dia = (du / max(1e-4, hw * 0.24) + np.abs(lv) * cell_v * aspect_v / max(1e-4, hw * 0.34) - 1.0) * hw * 0.20
            d_dia_ring = np.abs(d_dia) - stroke * 0.42
            d_all = np.minimum(np.minimum(d_bor1, d_bor2), np.minimum(d_vine, d_vine2))
            d_all = np.minimum(d_all, np.minimum(d_curl, np.minimum(d_dot, d_dia_ring)))
            return np.clip(0.5 - d_all / aa, 0.0, 1.0) * in_b

        if shadow_hex:
            self.blend(eval_mask(stroke * 0.45, -stroke * 0.45 / max(0.1, aspect_v)), shadow_hex, alpha * 0.72)
        return self.blend(eval_mask(0.0, 0.0), color_hex, alpha)

    def petal_scatter(self, u0, v0, u1, v1, color_hex, inner_hex=None, count=14, size=0.038,
                      seed=19, aspect_v=1.0, alpha=0.95):
        """Anti-aliased organic sakura / floral notched petals scattered cleanly inside [u0..u1, v0..v1]."""
        rng = np.random.RandomState(int(seed))
        in_b = ((self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)).astype(np.float32)
        aa = 1.6 / float(min(self.w, self.h))
        for _ in range(int(count)):
            pu = rng.uniform(u0 + size * 0.3, max(u0 + size * 0.31, u1 - size * 0.3))
            pv = rng.uniform(v0 + size * 0.15 / max(0.2, aspect_v), max(v0 + 0.01, v1 - size * 0.15 / max(0.2, aspect_v)))
            s = float(size) * rng.uniform(0.65, 1.25)
            ang = rng.uniform(0.0, TAU)
            ca, sa = math.cos(ang), math.sin(ang)
            dx = self.u - pu
            dy = (self.v - pv) * aspect_v
            lx = dx * ca + dy * sa
            ly = -dx * sa + dy * ca
            px = np.abs(lx) / max(1e-4, s)
            py = ly / max(1e-4, s)
            pinch = px * (1.32 + 0.55 * np.clip(-py, 0.0, 1.0))
            d_body = np.hypot(pinch, py - 0.05) - 0.72
            d_notch = 0.20 - np.hypot(px, py - 0.80)
            sdf = np.maximum(d_body, d_notch) * s
            pm = np.clip(0.5 - sdf / aa, 0.0, 1.0) * in_b
            self.blend(pm, color_hex, alpha)
            if inner_hex:
                heart = pm * np.clip(0.55 - py * 0.85, 0.0, 1.0)
                self.blend(heart, inner_hex, alpha * 0.65)
        return self

    def tiger_stripes(self, u0, v0, u1, v1, color_hex, accent_hex=None, count=9, thickness=0.022,
                      angle_deg=14.0, seed=23, aspect_v=1.0, alpha=1.0):
        """Organic brush-tapered mythic tiger/beast stripes with subtle wave flutter & occasional forked tips."""
        rng = np.random.RandomState(int(seed))
        in_b = ((self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)).astype(np.float32)
        bw = max(1e-4, abs(u1 - u0))
        bh = max(1e-4, abs(v1 - v0))
        aa = 1.6 / float(min(self.w, self.h))
        slope = math.tan(math.radians(angle_deg)) / max(0.1, aspect_v)
        n_s = max(2, int(count))
        for i in range(n_s):
            side = -1.0 if (i % 2 == 0) else 1.0
            v_base = v0 + bh * (0.06 + 0.88 * (i + rng.uniform(-0.18, 0.18)) / float(n_s))
            reach = bw * rng.uniform(0.68, 0.96)
            u_start = u0 if side < 0 else u1
            t_along = ((self.u - u_start) * (-side)) / max(1e-4, reach)
            valid = (t_along >= -0.04) & (t_along <= 1.02)
            tc = np.clip(t_along, 0.0, 1.0)
            wave = (0.018 / max(0.1, aspect_v)) * np.sin(tc * math.pi * rng.uniform(1.6, 2.6) + rng.uniform(0, TAU))
            v_curve = v_base + (self.u - u_start) * slope + wave
            half_w = float(thickness) * 0.5 * (1.0 - 0.88 * (tc ** 1.25)) * (0.45 + 0.55 * np.sin(np.clip(tc, 0.02, 0.98) * math.pi) ** 0.35)
            d = np.abs(self.v - v_curve) * aspect_v - half_w
            m = np.clip(0.5 - d / aa, 0.0, 1.0) * valid.astype(np.float32) * in_b
            self.blend(m, color_hex, alpha)
            if accent_hex:
                d_in = np.abs(self.v - v_curve) * aspect_v - half_w * 0.28
                self.blend(np.clip(0.5 - d_in / aa, 0.0, 1.0) * valid.astype(np.float32) * in_b, accent_hex, alpha * 0.75)
            if i % 3 == 1:
                v_fork = v_curve + (0.022 / max(0.1, aspect_v)) * np.clip((tc - 0.35) / 0.65, 0.0, 1.0) * (1.0 if i % 2 else -1.0)
                hw2 = half_w * 0.58 * np.clip((tc - 0.32) / 0.25, 0.0, 1.0)
                df = np.abs(self.v - v_fork) * aspect_v - hw2
                self.blend(np.clip(0.5 - df / aa, 0.0, 1.0) * (tc >= 0.32).astype(np.float32) * valid.astype(np.float32) * in_b, color_hex, alpha)
        return self

    def circuit_traces(self, u0, v0, u1, v1, color_hex, node_hex="#ffffff", traces=10,
                       width=0.0055, seed=31, aspect_v=1.0, alpha=0.95):
        """Clean sci-fi / mecha 0/45/90-degree PCB circuit traces with circular via pads, clipped to [u0..u1, v0..v1]."""
        rng = np.random.RandomState(int(seed))
        in_b = ((self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)).astype(np.float32)
        aa = 1.5 / float(min(self.w, self.h))
        bw, bh = abs(u1 - u0), abs(v1 - v0)
        pad_r = width * 1.85

        def seg_clipped(ax, ay, bx, by):
            px, py = self.u, self.v * aspect_v
            a_y, b_y = ay * aspect_v, by * aspect_v
            bax, bay = bx - ax, b_y - a_y
            h = np.clip(((px - ax) * bax + (py - a_y) * bay) / max(1e-6, bax * bax + bay * bay), 0.0, 1.0)
            d = np.hypot((px - ax) - bax * h, (py - a_y) - bay * h) - width * 0.5
            self.blend(np.clip(0.5 - d / aa, 0.0, 1.0) * in_b, color_hex, alpha)

        def via_clipped(cu, cv):
            d = np.hypot(self.u - cu, (self.v - cv) * aspect_v)
            self.blend(np.clip(0.5 - (d - pad_r) / aa, 0.0, 1.0) * in_b, color_hex, alpha)
            self.blend(np.clip(0.5 - (d - pad_r * 0.52) / aa, 0.0, 1.0) * in_b, node_hex, alpha)

        for i in range(int(traces)):
            cu = u0 + bw * (0.10 + 0.80 * (i + rng.uniform(-0.2, 0.2)) / max(1, int(traces)))
            cv = v0 + bh * rng.uniform(0.06, 0.24)
            pts = [(cu, cv)]
            for _ in range(rng.randint(3, 5)):
                step_v = bh * rng.uniform(0.14, 0.28)
                nv = min(v1 - bh * 0.05, cv + step_v)
                if rng.rand() < 0.55:
                    du = (nv - cv) * aspect_v * rng.choice([-1.0, 1.0]) * 0.45
                    nu = float(np.clip(cu + du, u0 + bw * 0.06, u1 - bw * 0.06))
                    # True 45-degree dogleg then straight vertical
                    dv_diag = abs(nu - cu) / max(0.1, aspect_v)
                    vm = min(nv, cv + dv_diag)
                    pts.append((nu, vm))
                    if nv > vm + 1e-4:
                        pts.append((nu, nv))
                    cu, cv = nu, nv
                else:
                    pts.append((cu, nv))
                    cv = nv
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                seg_clipped(ax, ay, bx, by)
            via_clipped(*pts[0])
            via_clipped(*pts[-1])
        return self

    def graffiti_drips(self, u0, v0, u1, v1, color_hex, rim_hex=None, highlight_hex="#ffffff",
                       drips=9, max_drop=0.22, seed=37, aspect_v=1.0, alpha=1.0):
        """Thick glossy urban paint/slime drips with smooth-min fillets, optional outline & specular bulb glints."""
        rng = np.random.RandomState(int(seed))
        in_b = ((self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)).astype(np.float32)
        bw, bh = max(1e-4, abs(u1 - u0)), max(1e-4, abs(v1 - v0))
        aa = 1.5 / float(min(self.w, self.h))
        pool_h = min(bh * 0.22, max_drop * 0.28)
        sdf = ((v1 - pool_h) - self.v + (0.008 / max(0.1, aspect_v)) * np.sin((self.u - u0) / bw * TAU * 2.0)) * aspect_v
        k_smooth = min(bw * 0.065, 0.022)
        bulbs = []
        nd = max(2, int(drips))
        for i in range(nd):
            du_c = u0 + bw * (0.06 + 0.88 * (i + rng.uniform(-0.22, 0.22)) / float(nd))
            drop = min(bh * 0.88, float(max_drop) * rng.uniform(0.32, 1.0))
            rad = min(bw / float(nd) * 0.34, rng.uniform(0.014, 0.026))
            v_top = v1 - pool_h * 0.4
            v_end = min(v_top - 1e-4, v1 - drop)
            py_cl = np.clip(self.v, v_end, v_top)
            d_cap = np.hypot(self.u - du_c, (self.v - py_cl) * aspect_v) - rad * 0.82
            d_bulb = np.hypot(self.u - du_c, (self.v - v_end) * aspect_v) - rad * 1.08
            d_one = np.minimum(d_cap, d_bulb)
            h_sm = np.maximum(k_smooth - np.abs(sdf - d_one), 0.0)
            sdf = np.minimum(sdf, d_one) - (h_sm * h_sm) / max(1e-6, 4.0 * k_smooth)
            bulbs.append((du_c, v_end, rad))
        if rim_hex:
            self.blend(np.clip(0.5 - (sdf - 0.0045) / aa, 0.0, 1.0) * in_b, rim_hex, alpha)
        self.blend(np.clip(0.5 - sdf / aa, 0.0, 1.0) * in_b, color_hex, alpha)
        if highlight_hex:
            for du_c, v_end, rad in bulbs:
                d_hl = np.hypot((self.u - (du_c - rad * 0.32)) * 1.6, ((self.v - (v_end + rad * 0.14 / max(0.1, aspect_v))) * aspect_v) * 0.85) - rad * 0.30
                self.blend(np.clip(0.5 - d_hl / aa, 0.0, 1.0) * in_b, highlight_hex, alpha * 0.68)
        return self

    def micro_barcode(self, u0, v0, u1, v1, color_hex="#14161c", bg_hex=None, bars=22,
                      seed=41, vertical=False, alpha=1.0):
        """Crisp streetwear / mecha technical micro-barcode strip with variable module widths."""
        if bg_hex:
            self.rect(u0, v0, u1, v1, bg_hex, radius=0.0, alpha=alpha)
        rng = np.random.RandomState(int(seed))
        pad_u = abs(u1 - u0) * 0.06
        pad_v = abs(v1 - v0) * 0.08
        iu0, iu1 = min(u0, u1) + pad_u, max(u0, u1) - pad_u
        iv0, iv1 = min(v0, v1) + pad_v, max(v0, v1) - pad_v
        nb = max(8, int(bars))
        weights = [1.0 if i in (0, 1, nb // 2, nb - 2, nb - 1) else float(rng.choice([1.0, 1.5, 2.2, 3.0])) for i in range(nb)]
        total = sum(weights) + nb * 0.9
        cur = 0.0
        for idx, bw_m in enumerate(weights):
            t0 = cur / total
            t1 = (cur + bw_m) / total
            guard = idx in (0, 1, nb // 2, nb - 2, nb - 1)
            if vertical:
                bu0 = iu0 if guard else iu0 + (iu1 - iu0) * 0.10
                self.rect(bu0, iv0 + (iv1 - iv0) * t0, iu1, iv0 + (iv1 - iv0) * t1, color_hex, alpha=alpha)
            else:
                bv0 = iv0 if guard else iv0 + (iv1 - iv0) * 0.12
                self.rect(iu0 + (iu1 - iu0) * t0, bv0, iu0 + (iu1 - iu0) * t1, iv1, color_hex, alpha=alpha)
            cur += bw_m + float(rng.choice([0.7, 0.9, 1.2]))
        return self

    def rivet_seam_plate(self, u0, v0, u1, v1, seam_hex="#0c0e14", highlight_hex="#ffffff",
                         rivet_hex="#cfd6e2", rows=2, cols=2, rivet_r=0.009, aspect_v=1.0, alpha=0.92):
        """Mecha / industrial subdivided armor plate seams with crisp specular bevel highlight & corner rivets."""
        in_b = ((self.u >= u0) & (self.u <= u1) & (self.v >= v0) & (self.v <= v1)).astype(np.float32)
        nr, nc = max(1, int(rows)), max(1, int(cols))
        du_p = abs(u1 - u0) / float(nc)
        dv_p = abs(v1 - v0) / float(nr)
        sw = max(0.003, min(du_p, dv_p * aspect_v) * 0.032)
        aa = 1.4 / float(min(self.w, self.h))
        # Seam lines + bright micro-highlight edge
        for c in range(nc + 1):
            su = u0 + c * du_p
            d = np.abs(self.u - su) - sw * 0.5
            self.blend(np.clip(0.5 - d / aa, 0.0, 1.0) * in_b, seam_hex, alpha)
            if c < nc and highlight_hex:
                dh = np.abs(self.u - (su + sw * 0.95)) - sw * 0.30
                self.blend(np.clip(0.5 - dh / aa, 0.0, 1.0) * in_b, highlight_hex, alpha * 0.36)
        for r in range(nr + 1):
            sv = v0 + r * dv_p
            d = np.abs(self.v - sv) * aspect_v - sw * 0.5
            self.blend(np.clip(0.5 - d / aa, 0.0, 1.0) * in_b, seam_hex, alpha)
            if r < nr and highlight_hex:
                dh = np.abs(self.v - (sv + sw * 0.95 / max(0.1, aspect_v))) * aspect_v - sw * 0.30
                self.blend(np.clip(0.5 - dh / aa, 0.0, 1.0) * in_b, highlight_hex, alpha * 0.36)
        # Corner fasteners inside each sub-panel
        inset_u = min(du_p * 0.16, rivet_r * 2.6)
        inset_v = min(dv_p * 0.16, rivet_r * 2.6 / max(0.1, aspect_v))
        for r in range(nr):
            for c in range(nc):
                pu0, pu1 = u0 + c * du_p + inset_u, u0 + (c + 1) * du_p - inset_u
                pv0, pv1 = v0 + r * dv_p + inset_v, v0 + (r + 1) * dv_p - inset_v
                for ru in (pu0, pu1):
                    for rv in (pv0, pv1):
                        self.circle(ru, rv, rivet_r * 1.25, seam_hex, aspect_v=aspect_v, alpha=alpha * 0.85)
                        self.circle(ru, rv, rivet_r * 0.85, rivet_hex, aspect_v=aspect_v, alpha=alpha)
        return self

    def edge_gleam_fade(self, stops, axis="u", brush_strength=0.08, brush_freq=220.0,
                        gleam_pos=0.92, gleam_width=0.07, gleam_hex="#ffffff", gleam_strength=0.72, aspect_v=1.0):
        """Metallic anodized gradient + anisotropic hairline brush grain + razor specular edge gleam."""
        self.gradient_stops(stops, axis=axis)
        coord = self.u if axis == "u" else self.v
        perp = (self.v * aspect_v) if axis == "u" else self.u
        # Fine anisotropic hairline brush micro-grain (Nyquist-clamped to prevent Moire at high aspect_v)
        if brush_strength > 0.0:
            max_f = (0.18 * float(self.h) / max(0.25, float(aspect_v))) if axis == "u" else (0.18 * float(self.w))
            eff_f = min(float(brush_freq), max(8.0, max_f))
            grain = (
                0.55 * np.sin(perp * eff_f * TAU)
                + 0.30 * np.sin(perp * eff_f * 1.73 * TAU + coord * 9.0)
                + 0.15 * np.cos(perp * eff_f * 2.41 * TAU - coord * 17.0)
            )
            self.rgb = np.clip(self.rgb * (1.0 + grain[..., None] * float(brush_strength)), 0.0, 1.0)
        # Subtle fuller/shinogi contrast shadow behind the cutting bevel
        shinogi_shadow = np.exp(-(((coord - (gleam_pos - gleam_width * 2.4)) / max(1e-3, gleam_width * 1.4)) ** 2))
        self.rgb = np.clip(self.rgb * (1.0 - shinogi_shadow[..., None] * 0.18), 0.0, 1.0)
        # Razor edge specular gleam
        gleam = np.exp(-(((coord - gleam_pos) / max(1e-3, gleam_width)) ** 2))
        self.blend(gleam, gleam_hex, float(gleam_strength))
        return self

    def save(self, path):
        u8 = np.empty((self.h, self.w, 4), dtype=np.uint8)
        u8[..., :3] = np.clip(np.round(self.rgb * 255.0), 0, 255).astype(np.uint8)
        u8[..., 3] = 255
        return save_rgba_png(path, u8)


# ---------------------------------------------------------------------------
# 4. Universal Symmetric Dual-Softbox MaterialKit (for GTA V emissive.sps Bake)
# ---------------------------------------------------------------------------

class NodeBuilder:
    def __init__(self, mat):
        mat.use_nodes = True
        self.tree = mat.node_tree
        self.tree.nodes.clear()

    def node(self, kind, **props):
        n = self.tree.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.tree.links.new(a, b)

    def rgb(self, col):
        n = self.node("ShaderNodeRGB")
        n.outputs[0].default_value = col
        return n.outputs[0]

    def math(self, op, a, b=None):
        n = self.node("ShaderNodeMath", operation=op)
        if isinstance(a, (int, float)):
            n.inputs[0].default_value = a
        else:
            self.link(a, n.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                n.inputs[1].default_value = b
            else:
                self.link(b, n.inputs[1])
        return n.outputs[0]

    def mix(self, a, b, fac, blend="MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = fac
        else:
            self.link(fac, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return n.outputs[2]

    def ramp(self, fac, stops):
        n = self.node("ShaderNodeValToRGB")
        cr = n.color_ramp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[0])
        c0 = stops[0][1]
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (c0, c0, c0, 1.0) if isinstance(c0, (int, float)) else c0
        for pos, val in stops[1:]:
            e = cr.elements.new(pos)
            e.color = (val, val, val, 1.0) if isinstance(val, (int, float)) else val
        self.link(fac, n.inputs[0])
        return n.outputs[0]


def _studio_rig(g):
    geo = g.node("ShaderNodeNewGeometry")
    tc = g.node("ShaderNodeTexCoord")
    bevel = g.node("ShaderNodeBevel", samples=6)
    bevel.inputs["Radius"].default_value = 0.0018
    sep = g.node("ShaderNodeSeparateXYZ")
    g.link(bevel.outputs[0], sep.inputs[0])
    # Symmetric dual-softbox lighting (both -Y front & +Y back bake equally vivid!)
    abs_ny = g.math("ABSOLUTE", sep.outputs[1])
    key_l = g.math("ADD", g.math("MULTIPLY", sep.outputs[2], 0.42), g.math("MULTIPLY", abs_ny, 0.62))
    key_l = g.math("ADD", key_l, g.math("MULTIPLY", g.math("ABSOLUTE", sep.outputs[0]), 0.18))
    fill_l = g.math("ADD", g.math("MULTIPLY", sep.outputs[2], -0.10), g.math("MULTIPLY", abs_ny, 0.35))
    rim = g.math("POWER", g.math("MAXIMUM", g.math("SUBTRACT", 1.0, abs_ny), 0.0), 3.0)
    light = g.math("ADD", key_l, g.math("MULTIPLY", g.math("MAXIMUM", fill_l, 0.0), 0.30))
    dotn = g.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    g.link(bevel.outputs[0], dotn.inputs[0])
    g.link(geo.outputs["Normal"], dotn.inputs[1])
    edge = g.math("MINIMUM", g.math("MULTIPLY", g.math("SUBTRACT", 1.0, dotn.outputs["Value"]), 2.8), 1.0)
    ao1 = g.node("ShaderNodeAmbientOcclusion", samples=8)
    ao1.inputs["Distance"].default_value = 0.015
    ao2 = g.node("ShaderNodeAmbientOcclusion", samples=8)
    ao2.inputs["Distance"].default_value = 0.0038
    occl = g.math("MULTIPLY", g.ramp(ao1.outputs["AO"], [(0.0, 0.42), (1.0, 1.0)]), g.ramp(ao2.outputs["AO"], [(0.0, 0.50), (1.0, 1.0)]))
    return tc.outputs["Object"], geo.outputs["Normal"], light, rim, edge, occl


def _out_emit(g, col_sock, strength=1.0):
    em = g.node("ShaderNodeEmission")
    em.inputs["Strength"].default_value = float(strength)
    g.link(col_sock, em.inputs["Color"])
    out = g.node("ShaderNodeOutputMaterial")
    g.link(em.outputs[0], out.inputs["Surface"])


class MaterialKit:
    """Composable shader factory for ANY bespoke weapon concept."""

    def __init__(self):
        self.mats = {}

    def __getitem__(self, key):
        return self.mats[key]

    def get(self, key, default=None):
        return self.mats.get(key, default)

    def satin(self, key, col_hex, spec_pow=14.0, spec_amt=0.28, rim_hex="#ffffff", rim_amt=0.14):
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        _, _, light, rim, edge, occl = _studio_rig(g)
        c = g.rgb(hex_linear(col_hex))
        spec = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), spec_pow), spec_amt)
        base = g.mix(c, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.24)), 0.72))
        base = g.mix(base, g.rgb(hex_linear(rim_hex)), g.math("MULTIPLY", rim, rim_amt))
        lit = g.math("ADD", g.math("MULTIPLY", light, 0.34), 0.80)
        _out_emit(g, g.mix(base, g.math("MULTIPLY", lit, occl), 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def gloss(self, key, col_hex, rim_hex="#ffffff"):
        return self.satin(key, col_hex, spec_pow=26.0, spec_amt=0.68, rim_hex=rim_hex, rim_amt=0.24)

    def rubber(self, key, col_hex="#15171e"):
        return self.satin(key, col_hex, spec_pow=8.0, spec_amt=0.12, rim_hex="#465066", rim_amt=0.10)

    def metal(self, key, col_hex="#d4dce8", floor=0.30):
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        _, _, light, _, edge, occl = _studio_rig(g)
        band = g.math("MINIMUM", g.math("MAXIMUM", g.math("ADD", g.math("MULTIPLY", light, 0.48), 0.48), 0.0), 1.0)
        ramp = g.ramp(band, [(0.0, floor), (0.30, floor + 0.22), (0.52, 0.96), (0.68, floor + 0.24), (0.88, 0.92), (1.0, 1.0)])
        base = g.mix(g.rgb(hex_linear(col_hex)), ramp, 1.0, "MULTIPLY")
        base = g.mix(base, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MULTIPLY", edge, 0.55))
        _out_emit(g, g.mix(base, occl, 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def carbon(self, key, dark_hex="#101218", sheen_hex="#2c3240", weave_scale=180.0):
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, _, light, rim, edge, occl = _studio_rig(g)
        chk = g.node("ShaderNodeTexChecker")
        chk.inputs["Scale"].default_value = weave_scale
        g.link(obj, chk.inputs["Vector"])
        base = g.mix(g.rgb(hex_linear(dark_hex)), g.rgb(hex_linear(sheen_hex)), g.math("MULTIPLY", chk.outputs["Fac"], 0.45))
        spec = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 18.0), 0.32)
        base = g.mix(base, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.28)), 0.65))
        lit = g.math("ADD", g.math("MULTIPLY", light, 0.34), 0.78)
        _out_emit(g, g.mix(base, g.math("MULTIPLY", lit, occl), 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def crystal(self, key, col_a="#8cf0ff", col_b="#d89eff", rim_hex="#ffffff"):
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        _, _, light, rim, edge, occl = _studio_rig(g)
        base = g.mix(g.rgb(hex_linear(col_a)), g.rgb(hex_linear(col_b)), rim)
        base = g.mix(base, g.rgb(hex_linear(rim_hex)), g.math("MINIMUM", g.math("ADD", g.math("MULTIPLY", edge, 0.55), g.math("MULTIPLY", rim, 0.35)), 0.85))
        _out_emit(g, g.mix(base, g.ramp(occl, [(0.0, 0.70), (1.0, 1.0)]), 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def emissive_core(self, key, core_hex="#ffffff", edge_hex="#29e8ff", boost=1.25):
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        _, _, _, rim, _, _ = _studio_rig(g)
        col = g.mix(g.rgb(hex_linear(core_hex)), g.rgb(hex_linear(edge_hex)), g.math("POWER", rim, 0.8))
        _out_emit(g, col, strength=boost)
        self.mats[key] = m
        return m

    def image_panel(self, key, img_path, mapping="cyl", u_range=(-0.02, 0.02), v_range=(0.0, 0.5),
                    flip_back=True, metallic=False, ao_floor=0.45):
        """Map ANY DecalCanvas or gradient image onto cylindrical or planar weapon surfaces (zero back-face text mirroring!)."""
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, nrm, light, _, edge, occl = _studio_rig(g)
        pos = g.node("ShaderNodeSeparateXYZ")
        g.link(obj, pos.inputs[0])
        v_norm = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("SUBTRACT", pos.outputs[2], v_range[0]), max(1e-4, v_range[1] - v_range[0])), 0.0), 1.0)
        if mapping == "cyl":
            ang = g.math("ARCTAN2", pos.outputs[1], pos.outputs[0])
            u_norm = g.math("DIVIDE", g.math("ADD", ang, math.pi), TAU)
        else:
            u_raw = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("SUBTRACT", pos.outputs[0], u_range[0]), max(1e-4, u_range[1] - u_range[0])), 0.0), 1.0)
            if flip_back:
                ns = g.node("ShaderNodeSeparateXYZ")
                g.link(nrm, ns.inputs[0])
                mx = g.node("ShaderNodeMix", data_type="FLOAT")
                g.link(g.math("GREATER_THAN", ns.outputs[1], 0.0), mx.inputs[0])
                g.link(u_raw, mx.inputs[2])
                g.link(g.math("SUBTRACT", 1.0, u_raw), mx.inputs[3])
                u_norm = mx.outputs[0]
            else:
                u_norm = u_raw
        comb = g.node("ShaderNodeCombineXYZ")
        g.link(u_norm, comb.inputs[0])
        g.link(v_norm, comb.inputs[1])
        img = bpy.data.images.load(img_path, check_existing=True)
        img.colorspace_settings.name = "sRGB"
        tex = g.node("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "REPEAT" if mapping == "cyl" else "EXTEND"
        g.link(comb.outputs[0], tex.inputs["Vector"])
        if metallic:
            band = g.math("MINIMUM", g.math("MAXIMUM", g.math("ADD", g.math("MULTIPLY", light, 0.36), 0.64), 0.0), 1.0)
            met = g.ramp(band, [(0.0, 0.82), (0.45, 0.95), (0.75, 1.0), (1.0, 1.0)])
            col = g.mix(tex.outputs["Color"], met, 1.0, "MULTIPLY")
            col = g.mix(col, g.rgb((1.0, 0.98, 1.0, 1.0)), g.math("MULTIPLY", edge, 0.42))
            _out_emit(g, g.mix(col, g.ramp(occl, [(0.0, max(ao_floor, 0.72)), (1.0, 1.0)]), 1.0, "MULTIPLY"))
        else:
            spec = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 14.0), 0.24)
            col = g.mix(tex.outputs["Color"], g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.20)), 0.55))
            lit = g.math("ADD", g.math("MULTIPLY", light, 0.32), 0.82)
            _out_emit(g, g.mix(col, g.math("MULTIPLY", lit, g.ramp(occl, [(0.0, ao_floor), (1.0, 1.0)])), 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def pearl_iridescent(self, key, col_a="#ffe6f4", col_b="#bfe8ff", col_c="#e2c8ff",
                         sheen=0.45, rim_hex="#ffffff"):
        """Pastel holographic / mother-of-pearl iridescent sheen (symmetric dual-softbox bake-safe)."""
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, _, light, rim, edge, occl = _studio_rig(g)
        pos = g.node("ShaderNodeSeparateXYZ")
        g.link(obj, pos.inputs[0])
        sweep = g.math("SINE", g.math("ADD", g.math("MULTIPLY", pos.outputs[2], 16.0), g.math("MULTIPLY", pos.outputs[0], 24.0)))
        phase = g.math("MINIMUM", g.math("MAXIMUM", g.math("ADD", g.math("ADD", g.math("MULTIPLY", light, 0.48), 0.50), g.math("MULTIPLY", sweep, 0.14)), 0.0), 1.0)
        irid = g.ramp(phase, [(0.0, hex_linear(col_a)), (0.50, hex_linear(col_b)), (1.0, hex_linear(col_c))])
        spec = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 22.0), float(sheen))
        base = g.mix(irid, g.rgb(hex_linear(rim_hex)), g.math("MINIMUM", g.math("ADD", spec, g.math("ADD", g.math("MULTIPLY", rim, 0.34), g.math("MULTIPLY", edge, 0.36))), 0.85))
        _out_emit(g, g.mix(base, g.ramp(occl, [(0.0, 0.68), (1.0, 1.0)]), 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def damascus_steel(self, key, dark_hex="#232833", bright_hex="#b8c4d6", fold_scale=36.0,
                       distortion=7.5, edge_hex="#eef6ff"):
        """Folded Damascus steel wave-layered metallurgy with refined acid-etched contrast & crisp edge gleam."""
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, _, light, _, edge, occl = _studio_rig(g)
        wave = g.node("ShaderNodeTexWave", wave_type="RINGS", rings_direction="Y")
        wave.inputs["Scale"].default_value = float(fold_scale)
        wave.inputs["Distortion"].default_value = float(distortion)
        wave.inputs["Detail"].default_value = 3.2
        g.link(obj, wave.inputs["Vector"])
        folds = g.ramp(wave.outputs["Fac"], [(0.0, 0.28), (0.34, 0.36), (0.50, 0.92), (0.66, 0.38), (0.86, 0.78), (1.0, 0.30)])
        steel = g.mix(g.rgb(hex_linear(dark_hex)), g.rgb(hex_linear(bright_hex)), g.math("MULTIPLY", folds, 0.52))
        band = g.math("MINIMUM", g.math("MAXIMUM", g.math("ADD", g.math("MULTIPLY", light, 0.46), 0.52), 0.0), 1.0)
        met_r = g.ramp(band, [(0.0, 0.44), (0.35, 0.74), (0.55, 1.0), (0.74, 0.70), (1.0, 0.98)])
        base = g.mix(steel, met_r, 1.0, "MULTIPLY")
        base = g.mix(base, g.rgb(hex_linear(edge_hex)), g.math("MINIMUM", g.math("MULTIPLY", edge, 0.68), 0.92))
        _out_emit(g, g.mix(base, occl, 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def quilted_grip(self, key, col_hex="#18161d", stitch_hex="#d8b464", scale=155.0, puff=0.36):
        """Orientation-agnostic diamond-quilted puffed leather grip (crisp on XZ pistol, YZ knuckle & cylindrical handles)."""
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, nrm, light, rim, edge, occl = _studio_rig(g)
        w_scale = float(scale) * 0.45

        # XZ-plane 45-deg diamond lattice (faces with +-Y normal: pistol grips, front/back of shafts)
        rot_y = g.node("ShaderNodeVectorRotate", rotation_type="Y_AXIS")
        rot_y.inputs["Angle"].default_value = math.radians(45.0)
        g.link(obj, rot_y.inputs["Vector"])
        wx_xz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X", wave_profile="SIN")
        wx_xz.inputs["Scale"].default_value = w_scale
        wx_xz.inputs["Distortion"].default_value = 0.0
        g.link(rot_y.outputs[0], wx_xz.inputs["Vector"])
        wz_xz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SIN")
        wz_xz.inputs["Scale"].default_value = w_scale
        wz_xz.inputs["Distortion"].default_value = 0.0
        g.link(rot_y.outputs[0], wz_xz.inputs["Vector"])
        pillow_xz = g.math("MULTIPLY", wx_xz.outputs["Fac"], wz_xz.outputs["Fac"])

        # YZ-plane 45-deg diamond lattice (faces with +-X normal: knuckle palm bars, left/right of shafts)
        rot_x = g.node("ShaderNodeVectorRotate", rotation_type="X_AXIS")
        rot_x.inputs["Angle"].default_value = math.radians(45.0)
        g.link(obj, rot_x.inputs["Vector"])
        wy_yz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y", wave_profile="SIN")
        wy_yz.inputs["Scale"].default_value = w_scale
        wy_yz.inputs["Distortion"].default_value = 0.0
        g.link(rot_x.outputs[0], wy_yz.inputs["Vector"])
        wz_yz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SIN")
        wz_yz.inputs["Scale"].default_value = w_scale
        wz_yz.inputs["Distortion"].default_value = 0.0
        g.link(rot_x.outputs[0], wz_yz.inputs["Vector"])
        pillow_yz = g.math("MULTIPLY", wy_yz.outputs["Fac"], wz_yz.outputs["Fac"])

        # Smooth normal-weighted triplanar blend by |N.x| vs |N.y|
        sep_n = g.node("ShaderNodeSeparateXYZ")
        g.link(nrm, sep_n.inputs[0])
        ax = g.math("ABSOLUTE", sep_n.outputs[0])
        ay = g.math("ABSOLUTE", sep_n.outputs[1])
        ratio = g.math("DIVIDE", ax, g.math("ADD", g.math("ADD", ax, ay), 1e-4))
        w_x = g.ramp(ratio, [(0.35, 0.0), (0.65, 1.0)])
        mx_p = g.node("ShaderNodeMix", data_type="FLOAT")
        g.link(w_x, mx_p.inputs[0])
        g.link(pillow_xz, mx_p.inputs[2])
        g.link(pillow_yz, mx_p.inputs[3])
        pillow = mx_p.outputs[0]

        seam = g.ramp(pillow, [(0.0, 1.0), (0.04, 0.85), (0.14, 0.0), (1.0, 0.0)])
        dome = g.math("ADD", 1.0 - float(puff) * 0.45, g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", pillow, 0.0), 0.65), float(puff) * 0.92))
        base = g.mix(g.rgb(hex_linear(col_hex)), g.rgb(hex_linear(stitch_hex)), g.math("MULTIPLY", seam, 0.36))
        spec = g.math("MULTIPLY", g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 14.0), 0.28), pillow)
        base = g.mix(base, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.18)), 0.58))
        base = g.mix(base, g.rgb(hex_linear(stitch_hex)), g.math("MULTIPLY", rim, 0.10))
        lit = g.math("ADD", g.math("MULTIPLY", light, 0.34), 0.78)
        shade = g.math("MULTIPLY", g.math("MULTIPLY", lit, occl), dome)
        _out_emit(g, g.mix(base, shade, 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def obsidian_veins(self, key, stone_hex="#0c0d12", vein_hex="#ff3448", core_hex="#ffd27d",
                       scale=28.0, vein_width=0.055, boost=1.18):
        """Dark volcanic obsidian stone laced with crisp incandescent glowing fissures (veins resist AO darkening)."""
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, _, light, rim, edge, occl = _studio_rig(g)
        warp = g.node("ShaderNodeTexNoise")
        warp.inputs["Scale"].default_value = float(scale) * 0.75
        warp.inputs["Detail"].default_value = 5.0
        g.link(obj, warp.inputs["Vector"])
        v_scale = g.node("ShaderNodeVectorMath", operation="SCALE")
        v_scale.inputs["Scale"].default_value = 0.012
        g.link(warp.outputs["Color"], v_scale.inputs[0])
        v_add = g.node("ShaderNodeVectorMath", operation="ADD")
        g.link(obj, v_add.inputs[0])
        g.link(v_scale.outputs["Vector"], v_add.inputs[1])
        vor = g.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        vor.inputs["Scale"].default_value = float(scale)
        g.link(v_add.outputs["Vector"], vor.inputs["Vector"])
        vw = max(0.012, float(vein_width))
        fissure = g.ramp(vor.outputs["Distance"], [(0.0, 1.0), (vw * 0.38, 0.92), (vw, 0.0), (1.0, 0.0)])
        hot = g.ramp(vor.outputs["Distance"], [(0.0, 1.0), (vw * 0.16, 0.95), (vw * 0.36, 0.0), (1.0, 0.0)])
        # Glossy volcanic stone base
        spec = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 22.0), 0.42)
        stone = g.mix(g.rgb(hex_linear(stone_hex)), g.rgb((0.72, 0.76, 0.84, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.30)), 0.65))
        stone = g.mix(stone, g.rgb(hex_linear(vein_hex)), g.math("MULTIPLY", rim, 0.14))
        lit = g.math("ADD", g.math("MULTIPLY", light, 0.34), 0.74)
        stone_lit = g.mix(stone, g.math("MULTIPLY", lit, occl), 1.0, "MULTIPLY")
        # Blend incandescent veins AFTER AO so cracks always glow crisp at night
        vein_col = g.mix(g.rgb(hex_linear(vein_hex)), g.rgb(hex_linear(core_hex)), hot)
        out_col = g.mix(stone_lit, vein_col, fissure)
        _out_emit(g, out_col, strength=float(boost))
        self.mats[key] = m
        return m

    def velvet_lacquer(self, key, col_hex="#3c081c", deep_hex="#120309", coat_hex="#ff8ab4", rim_amt=0.36):
        """Deep automotive/piano clearcoat lacquer with velvety dark troughs & mirror specular sweep."""
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, _, light, rim, edge, occl = _studio_rig(g)
        pos = g.node("ShaderNodeSeparateXYZ")
        g.link(obj, pos.inputs[0])
        sweep = g.math("POWER", g.math("MAXIMUM", g.math("SINE", g.math("ADD", g.math("MULTIPLY", pos.outputs[2], 18.0), g.math("MULTIPLY", pos.outputs[0], 30.0))), 0.0), 10.0)
        tone_t = g.math("MINIMUM", g.math("MAXIMUM", g.math("ADD", g.math("MULTIPLY", light, 0.55), 0.48), 0.0), 1.0)
        velvet = g.mix(g.rgb(hex_linear(deep_hex)), g.rgb(hex_linear(col_hex)), tone_t)
        glint = g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 34.0), 0.78)
        spec = g.math("MINIMUM", g.math("ADD", glint, g.math("MULTIPLY", sweep, 0.24)), 0.92)
        coated = g.mix(velvet, g.rgb((1.0, 0.98, 1.0, 1.0)), spec)
        coated = g.mix(coated, g.rgb(hex_linear(coat_hex)), g.math("MINIMUM", g.math("ADD", g.math("MULTIPLY", rim, float(rim_amt)), g.math("MULTIPLY", edge, 0.34)), 0.82))
        _out_emit(g, g.mix(coated, occl, 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    def glass_shell(self, key, tint_hex="#d4f4ff", edge_hex="#ffffff", inner_hex="#7ce2ff", thickness_glow=0.48):
        """Clean specular translucent glass/acrylic look engineered for GTA V opaque emissive.sps bake."""
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        obj, _, light, rim, edge, occl = _studio_rig(g)
        pos = g.node("ShaderNodeSeparateXYZ")
        g.link(obj, pos.inputs[0])
        sweep = g.math("POWER", g.math("MAXIMUM", g.math("SINE", g.math("ADD", g.math("MULTIPLY", pos.outputs[2], 22.0), g.math("MULTIPLY", pos.outputs[0], 26.0))), 0.0), 14.0)
        core = g.mix(g.rgb(hex_linear(tint_hex)), g.rgb(hex_linear(inner_hex)), g.math("MULTIPLY", g.math("SUBTRACT", 1.0, rim), 0.42))
        rim_f = g.math("MINIMUM", g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", rim, 0.0), 1.6), float(thickness_glow)), 0.90)
        glass = g.mix(core, g.rgb(hex_linear(edge_hex)), rim_f)
        spec = g.math("MINIMUM", g.math("ADD", g.math("MULTIPLY", g.math("POWER", g.math("MAXIMUM", light, 0.0), 36.0), 0.85), g.math("MULTIPLY", sweep, 0.32)), 0.95)
        glass = g.mix(glass, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MINIMUM", g.math("ADD", spec, g.math("MULTIPLY", edge, 0.55)), 0.96))
        _out_emit(g, g.mix(glass, g.ramp(occl, [(0.0, 0.72), (1.0, 1.0)]), 1.0, "MULTIPLY"))
        self.mats[key] = m
        return m

    # --- AAA Cycles PBR Studio Shaders (use with setup_pbr_studio + bake_texture(..., pbr=True)) ---

    def _pbr_base(self, key):
        m = bpy.data.materials.new(f"wc_{key}")
        g = NodeBuilder(m)
        bsdf = g.node("ShaderNodeBsdfPrincipled")
        out = g.node("ShaderNodeOutputMaterial")
        g.link(bsdf.outputs["BSDF"], out.inputs["Surface"])
        geo = g.node("ShaderNodeNewGeometry")
        tc = g.node("ShaderNodeTexCoord")
        bevel = g.node("ShaderNodeBevel", samples=8)
        bevel.inputs["Radius"].default_value = 0.0022
        dotn = g.node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        g.link(bevel.outputs[0], dotn.inputs[0])
        g.link(geo.outputs["Normal"], dotn.inputs[1])
        edge = g.math("MINIMUM", g.math("MULTIPLY", g.math("SUBTRACT", 1.0, dotn.outputs["Value"]), 3.4), 1.0)
        ao1 = g.node("ShaderNodeAmbientOcclusion", samples=12)
        ao1.inputs["Distance"].default_value = 0.022
        ao2 = g.node("ShaderNodeAmbientOcclusion", samples=12)
        ao2.inputs["Distance"].default_value = 0.005
        occl = g.math("MULTIPLY", g.ramp(ao1.outputs["AO"], [(0.0, 0.24), (1.0, 1.0)]), g.ramp(ao2.outputs["AO"], [(0.0, 0.36), (1.0, 1.0)]))
        return m, g, bsdf, tc.outputs["Object"], geo.outputs["Normal"], bevel.outputs[0], edge, occl

    def pbr_metal(self, key, col_hex="#dce8f8", shadow_hex="#263248", roughness=0.16, metallic=0.96,
                  brush_scale=240.0, brush_bump=0.06, edge_bright=0.62, coat=0.35):
        """True forged Cycles PBR metal (platinum, chrome, titanium, gold) with brushed micro-grain, rich dark reflections & bright bevel wear."""
        m, g, bsdf, obj, _, bev_n, edge, occl = self._pbr_base(key)
        # Fine anisotropic brushed metal micro-grain
        mp = g.node("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0, 1.0, 8.0)
        g.link(obj, mp.inputs["Vector"])
        noise = g.node("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = float(brush_scale)
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.65
        g.link(mp.outputs[0], noise.inputs["Vector"])
        # Rich base color darkened in crevices by AO + bright edge highlight on bevels
        c_main = g.mix(g.rgb(hex_linear(shadow_hex)), g.rgb(hex_linear(col_hex)), g.ramp(occl, [(0.0, 0.18), (0.65, 0.88), (1.0, 1.0)]))
        c_main = g.mix(c_main, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MULTIPLY", edge, float(edge_bright)))
        g.link(c_main, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = float(metallic)
        r_var = g.math("ADD", float(roughness) * 0.78, g.math("MULTIPLY", noise.outputs["Fac"], float(roughness) * 0.45))
        g.link(r_var, bsdf.inputs["Roughness"])
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = float(coat)
            bsdf.inputs["Coat Roughness"].default_value = 0.08
        if brush_bump > 0.0:
            bump = g.node("ShaderNodeBump")
            bump.inputs["Strength"].default_value = float(brush_bump)
            bump.inputs["Distance"].default_value = 0.0008
            g.link(noise.outputs["Fac"], bump.inputs["Height"])
            g.link(bev_n, bump.inputs["Normal"])
            g.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            g.link(bev_n, bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_ice_crystal(self, key, deep_hex="#062154", mid_hex="#1898f2", bright_hex="#b8f4ff",
                        vein_hex="#8cf2ff", fracture_scale=34.0, glow_strength=0.65, bump_strength=0.22):
        """True carved AAA translucent glacier crystal: deep sapphire interior, Voronoi F2-F1 internal fracture facets, icy bump, glowing veins & diamond rim."""
        m, g, bsdf, obj, nrm, bev_n, edge, occl = self._pbr_base(key)
        # Warped coordinates for organic natural ice fractures
        warp = g.node("ShaderNodeTexNoise")
        warp.inputs["Scale"].default_value = float(fracture_scale) * 0.48
        warp.inputs["Detail"].default_value = 5.0
        warp.inputs["Roughness"].default_value = 0.58
        g.link(obj, warp.inputs["Vector"])
        v_sc = g.node("ShaderNodeVectorMath", operation="SCALE")
        v_sc.inputs["Scale"].default_value = 0.014
        g.link(warp.outputs["Color"], v_sc.inputs[0])
        v_w = g.node("ShaderNodeVectorMath", operation="ADD")
        g.link(obj, v_w.inputs[0])
        g.link(v_sc.outputs["Vector"], v_w.inputs[1])

        # Voronoi Distance-to-Edge for razor internal fracture planes
        vor_e = g.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        vor_e.inputs["Scale"].default_value = float(fracture_scale)
        g.link(v_w.outputs["Vector"], vor_e.inputs["Vector"])
        # Voronoi F1 Color/Distance for angular faceted crystalline volume shading
        vor_f1 = g.node("ShaderNodeTexVoronoi", feature="F1")
        vor_f1.inputs["Scale"].default_value = float(fracture_scale) * 0.72
        g.link(v_w.outputs["Vector"], vor_f1.inputs["Vector"])

        # Clouded frost micro-inclusion noise
        frost_n = g.node("ShaderNodeTexNoise")
        frost_n.inputs["Scale"].default_value = float(fracture_scale) * 2.4
        frost_n.inputs["Detail"].default_value = 7.0
        frost_n.inputs["Roughness"].default_value = 0.65
        g.link(obj, frost_n.inputs["Vector"])

        # Rich depth gradient: deep sapphire core -> electric cyan facets -> luminous snow-ice bevel edges
        sep_n = g.node("ShaderNodeSeparateXYZ")
        g.link(bev_n, sep_n.inputs[0])
        rim_f = g.math("POWER", g.math("MAXIMUM", g.math("SUBTRACT", 1.0, g.math("ABSOLUTE", sep_n.outputs[1])), 0.0), 1.8)
        depth_t = g.math("MINIMUM", g.math("MAXIMUM", g.math("ADD", g.math("MULTIPLY", vor_f1.outputs["Distance"], 0.65), g.math("MULTIPLY", frost_n.outputs["Fac"], 0.42)), 0.0), 1.0)
        c_ice = g.mix(g.rgb(hex_linear(deep_hex)), g.rgb(hex_linear(mid_hex)), g.ramp(depth_t, [(0.15, 0.0), (0.58, 0.85), (0.95, 1.0)]))
        c_ice = g.mix(c_ice, g.rgb(hex_linear(bright_hex)), g.math("MINIMUM", g.math("ADD", g.math("MULTIPLY", edge, 0.72), g.math("MULTIPLY", rim_f, 0.45)), 0.92))
        c_ice = g.mix(c_ice, g.ramp(occl, [(0.0, 0.46), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_ice, bsdf.inputs["Base Color"])

        bsdf.inputs["Metallic"].default_value = 0.14
        bsdf.inputs["Roughness"].default_value = 0.10
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.33
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Coat Roughness"].default_value = 0.04
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.85

        # Crisp internal fracture veins + edge ice-glow (resists dark shadow muddiness in daytime GTA V)
        crack = g.ramp(vor_e.outputs["Distance"], [(0.0, 1.0), (0.025, 0.85), (0.065, 0.0), (1.0, 0.0)])
        glow_fac = g.math("MINIMUM", g.math("ADD", g.math("MULTIPLY", crack, 0.90), g.math("MULTIPLY", edge, 0.48)), 1.0)
        em_col = g.mix(g.rgb(hex_linear(mid_hex)), g.rgb(hex_linear(vein_hex)), crack)
        em_col = g.mix(em_col, g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MULTIPLY", edge, 0.55))
        if "Emission Color" in bsdf.inputs:
            g.link(em_col, bsdf.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", g.math("ADD", 0.22, glow_fac), float(glow_strength)), bsdf.inputs["Emission Strength"])

        bump = g.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = float(bump_strength)
        bump.inputs["Distance"].default_value = 0.0022
        b_h = g.math("ADD", g.math("MULTIPLY", vor_e.outputs["Distance"], 0.65), g.math("MULTIPLY", frost_n.outputs["Fac"], 0.35))
        g.link(b_h, bump.inputs["Height"])
        g.link(bev_n, bump.inputs["Normal"])
        g.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_quilted_leather(self, key, col_hex="#091122", stitch_hex="#56aee8", scale=155.0, bump_strength=0.45):
        """True 3D bump-mapped puffed diamond-quilted luxury leather grip with pore micro-grain & metallic thread valleys."""
        m, g, bsdf, obj, nrm, bev_n, edge, occl = self._pbr_base(key)
        w_scale = float(scale) * 0.45
        rot_y = g.node("ShaderNodeVectorRotate", rotation_type="Y_AXIS")
        rot_y.inputs["Angle"].default_value = math.radians(45.0)
        g.link(obj, rot_y.inputs["Vector"])
        wx_xz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X", wave_profile="SIN")
        wx_xz.inputs["Scale"].default_value = w_scale
        g.link(rot_y.outputs[0], wx_xz.inputs["Vector"])
        wz_xz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SIN")
        wz_xz.inputs["Scale"].default_value = w_scale
        g.link(rot_y.outputs[0], wz_xz.inputs["Vector"])
        pillow_xz = g.math("MULTIPLY", wx_xz.outputs["Fac"], wz_xz.outputs["Fac"])

        rot_x = g.node("ShaderNodeVectorRotate", rotation_type="X_AXIS")
        rot_x.inputs["Angle"].default_value = math.radians(45.0)
        g.link(obj, rot_x.inputs["Vector"])
        wy_yz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y", wave_profile="SIN")
        wy_yz.inputs["Scale"].default_value = w_scale
        g.link(rot_x.outputs[0], wy_yz.inputs["Vector"])
        wz_yz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SIN")
        wz_yz.inputs["Scale"].default_value = w_scale
        g.link(rot_x.outputs[0], wz_yz.inputs["Vector"])
        pillow_yz = g.math("MULTIPLY", wy_yz.outputs["Fac"], wz_yz.outputs["Fac"])

        sep_n = g.node("ShaderNodeSeparateXYZ")
        g.link(nrm, sep_n.inputs[0])
        ax = g.math("ABSOLUTE", sep_n.outputs[0])
        ay = g.math("ABSOLUTE", sep_n.outputs[1])
        ratio = g.math("DIVIDE", ax, g.math("ADD", g.math("ADD", ax, ay), 1e-4))
        mx_p = g.node("ShaderNodeMix", data_type="FLOAT")
        g.link(g.ramp(ratio, [(0.35, 0.0), (0.65, 1.0)]), mx_p.inputs[0])
        g.link(pillow_xz, mx_p.inputs[2])
        g.link(pillow_yz, mx_p.inputs[3])
        pillow = mx_p.outputs[0]

        pore = g.node("ShaderNodeTexNoise")
        pore.inputs["Scale"].default_value = 420.0
        pore.inputs["Detail"].default_value = 6.0
        g.link(obj, pore.inputs["Vector"])

        seam = g.ramp(pillow, [(0.0, 1.0), (0.04, 0.9), (0.14, 0.0), (1.0, 0.0)])
        puff_h = g.math("POWER", g.math("MAXIMUM", pillow, 0.0), 0.52)
        c_leather = g.mix(g.rgb(hex_linear(col_hex)), g.rgb(hex_linear(stitch_hex)), g.math("MULTIPLY", seam, 0.42))
        c_leather = g.mix(c_leather, g.ramp(occl, [(0.0, 0.28), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_leather, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.08
        r_out = g.mix(g.math("ADD", 0.34, g.math("MULTIPLY", pore.outputs["Fac"], 0.14)), g.rgb((0.72, 0.72, 0.72, 1.0)), seam)
        bsdf.inputs["Roughness"].default_value = 0.38
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.25
            bsdf.inputs["Coat Roughness"].default_value = 0.28

        bump = g.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = float(bump_strength)
        bump.inputs["Distance"].default_value = 0.0024
        b_h = g.math("ADD", g.math("MULTIPLY", puff_h, 0.85), g.math("MULTIPLY", pore.outputs["Fac"], 0.15))
        g.link(b_h, bump.inputs["Height"])
        g.link(bev_n, bump.inputs["Normal"])
        g.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_obsidian_enamel(self, key, col_hex="#0c1b36", rim_hex="#4ecaff", roughness=0.22, metallic=0.32, coat=0.95):
        """Luxury automotive/obsidian satin-clearcoat armor enamel with deep crevice AO & crisp bevel rim."""
        m, g, bsdf, _, _, bev_n, edge, occl = self._pbr_base(key)
        c_base = g.mix(g.rgb(hex_linear(col_hex)), g.rgb(hex_linear(rim_hex)), g.math("MULTIPLY", edge, 0.32))
        c_base = g.mix(c_base, g.ramp(occl, [(0.0, 0.26), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_base, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = float(metallic)
        bsdf.inputs["Roughness"].default_value = float(roughness)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = float(coat)
            bsdf.inputs["Coat Roughness"].default_value = 0.06
        g.link(bev_n, bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_emissive_core(self, key, core_hex="#ffffff", edge_hex="#00c8ff", strength=2.2):
        """High-energy glowing core material for PBR studio bake (vivid saturated halo + hot core)."""
        m, g, bsdf, _, _, bev_n, edge, _ = self._pbr_base(key)
        sep_n = g.node("ShaderNodeSeparateXYZ")
        g.link(bev_n, sep_n.inputs[0])
        rim = g.math("POWER", g.math("MAXIMUM", g.math("SUBTRACT", 1.0, g.math("ABSOLUTE", sep_n.outputs[1])), 0.0), 1.4)
        col = g.mix(g.rgb(hex_linear(core_hex)), g.rgb(hex_linear(edge_hex)), g.math("MINIMUM", g.math("ADD", rim, g.math("MULTIPLY", edge, 0.35)), 1.0))
        g.link(col, bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.12
        if "Emission Color" in bsdf.inputs:
            g.link(col, bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = float(strength)
        g.link(bev_n, bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_image_blade(self, key, img_path, mapping="planar_xz", u_range=(-0.03, 0.04), v_range=(0.06, 0.30),
                        flip_back=True, metallic=0.45, roughness=0.14, coat=0.92, emissive_boost=0.32, bump_strength=0.14):
        """Map rich artwork/gradient texture onto a Cycles PBR metallic-crystal blade with bevel highlights & micro-bump."""
        m, g, bsdf, obj, nrm, bev_n, edge, occl = self._pbr_base(key)
        pos = g.node("ShaderNodeSeparateXYZ")
        g.link(obj, pos.inputs[0])
        v_norm = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("SUBTRACT", pos.outputs[2], v_range[0]), max(1e-4, v_range[1] - v_range[0])), 0.0), 1.0)
        if mapping == "cyl":
            ang = g.math("ARCTAN2", pos.outputs[1], pos.outputs[0])
            u_norm = g.math("DIVIDE", g.math("ADD", ang, math.pi), TAU)
        else:
            u_raw = g.math("MINIMUM", g.math("MAXIMUM", g.math("DIVIDE", g.math("SUBTRACT", pos.outputs[0], u_range[0]), max(1e-4, u_range[1] - u_range[0])), 0.0), 1.0)
            if flip_back:
                ns = g.node("ShaderNodeSeparateXYZ")
                g.link(nrm, ns.inputs[0])
                mx = g.node("ShaderNodeMix", data_type="FLOAT")
                g.link(g.math("GREATER_THAN", ns.outputs[1], 0.0), mx.inputs[0])
                g.link(u_raw, mx.inputs[2])
                g.link(g.math("SUBTRACT", 1.0, u_raw), mx.inputs[3])
                u_norm = mx.outputs[0]
            else:
                u_norm = u_raw
        comb = g.node("ShaderNodeCombineXYZ")
        g.link(u_norm, comb.inputs[0])
        g.link(v_norm, comb.inputs[1])
        img = bpy.data.images.load(img_path, check_existing=True)
        img.colorspace_settings.name = "sRGB"
        tex = g.node("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "REPEAT" if mapping == "cyl" else "EXTEND"
        g.link(comb.outputs[0], tex.inputs["Vector"])

        c_col = g.mix(tex.outputs["Color"], g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MULTIPLY", edge, 0.35))
        c_col = g.mix(c_col, g.ramp(occl, [(0.0, 0.42), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_col, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = float(metallic)
        bsdf.inputs["Roughness"].default_value = float(roughness)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = float(coat)
            bsdf.inputs["Coat Roughness"].default_value = 0.05
        if "Emission Color" in bsdf.inputs and emissive_boost > 0.0:
            g.link(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = float(emissive_boost)
        if bump_strength > 0.0:
            bw = g.node("ShaderNodeRGBToBW")
            g.link(tex.outputs["Color"], bw.inputs["Color"])
            bump = g.node("ShaderNodeBump")
            bump.inputs["Strength"].default_value = float(bump_strength)
            bump.inputs["Distance"].default_value = 0.0012
            g.link(bw.outputs["Val"], bump.inputs["Height"])
            g.link(bev_n, bump.inputs["Normal"])
            g.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
        else:
            g.link(bev_n, bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_clean_ceramic(self, key, col_hex="#f0f4f8", seam_ao=0.58, roughness=0.22, coat=0.45, edge_lift=0.22):
        """Ultra-clean noise-free aerospace ceramic / matte-satin designer coating (VIREX / SWAG / ARCADE)."""
        m, g, bsdf, _, _, bev_n, edge, occl = self._pbr_base(key)
        c_main = g.mix(g.rgb(hex_linear(col_hex)), g.rgb((1.0, 1.0, 1.0, 1.0)), g.math("MULTIPLY", edge, float(edge_lift)))
        c_main = g.mix(c_main, g.ramp(occl, [(0.0, float(seam_ao)), (0.65, 0.94), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_main, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.04
        bsdf.inputs["Roughness"].default_value = float(roughness)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = float(coat)
            bsdf.inputs["Coat Roughness"].default_value = 0.14
        g.link(bev_n, bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_clean_anodized(self, key, col_hex="#151820", edge_hex="#68768c", roughness=0.26, metallic=0.58, coat=0.32):
        """Ultra-clean CNC anodized charcoal / slate / obsidian aluminum (ZERO procedural noise)."""
        m, g, bsdf, _, _, bev_n, edge, occl = self._pbr_base(key)
        c_main = g.mix(g.rgb(hex_linear(col_hex)), g.rgb(hex_linear(edge_hex)), g.math("MULTIPLY", edge, 0.42))
        c_main = g.mix(c_main, g.ramp(occl, [(0.0, 0.32), (0.70, 0.92), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_main, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = float(metallic)
        bsdf.inputs["Roughness"].default_value = float(roughness)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = float(coat)
            bsdf.inputs["Coat Roughness"].default_value = 0.12
        g.link(bev_n, bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_knurled_grip(self, key, col_hex="#101218", scale=260.0, bump_strength=0.34):
        """Crisp matte-black tactical diamond-knurled rubber grip (SWAG / VIREX / APEX)."""
        m, g, bsdf, obj, nrm, bev_n, edge, occl = self._pbr_base(key)
        w_sc = float(scale) * 0.45
        rot_y = g.node("ShaderNodeVectorRotate", rotation_type="Y_AXIS")
        rot_y.inputs["Angle"].default_value = math.radians(45.0)
        g.link(obj, rot_y.inputs["Vector"])
        wx = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X", wave_profile="TRI")
        wx.inputs["Scale"].default_value = w_sc
        g.link(rot_y.outputs[0], wx.inputs["Vector"])
        wz = g.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="TRI")
        wz.inputs["Scale"].default_value = w_sc
        g.link(rot_y.outputs[0], wz.inputs["Vector"])
        knurl = g.math("MULTIPLY", wx.outputs["Fac"], wz.outputs["Fac"])
        c_g = g.mix(g.rgb(hex_linear(col_hex)), g.rgb((0.028, 0.032, 0.042, 1.0)), g.math("MULTIPLY", knurl, 0.45))
        c_g = g.mix(c_g, g.ramp(occl, [(0.0, 0.25), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_g, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.02
        bsdf.inputs["Roughness"].default_value = 0.64
        bump = g.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = float(bump_strength)
        bump.inputs["Distance"].default_value = 0.0014
        g.link(knurl, bump.inputs["Height"])
        g.link(bev_n, bump.inputs["Normal"])
        g.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_brushed_chrome(self, key, col_hex="#e6ecf4", shadow_hex="#2c3340", roughness=0.14):
        """Neutral luxury studio brushed titanium / chrome (clean neutral reflections without color wash)."""
        return self.pbr_metal(key, col_hex=col_hex, shadow_hex=shadow_hex, roughness=roughness,
                              metallic=0.94, brush_scale=320.0, brush_bump=0.03, edge_bright=0.55, coat=0.25)

    def pbr_clean_frost_glass(self, key, deep_hex="#0d5ca8", mid_hex="#68d2ff", bright_hex="#eef9ff",
                              edge_hex="#ffffff", glow_strength=0.28, roughness=0.12):
        """Sleek modern frosted glacier-sapphire / crystal finish (ZERO muddy Voronoi crack soup!)."""
        m, g, bsdf, obj, _, bev_n, edge, occl = self._pbr_base(key)
        sep_n = g.node("ShaderNodeSeparateXYZ")
        g.link(bev_n, sep_n.inputs[0])
        # Crisp Fresnel-like edge sheen + clean smooth vertical frost depth gradient
        rim = g.math("POWER", g.math("MAXIMUM", g.math("SUBTRACT", 1.0, g.math("ABSOLUTE", sep_n.outputs[1])), 0.0), 1.65)
        pos = g.node("ShaderNodeSeparateXYZ")
        g.link(obj, pos.inputs[0])
        z_t = g.math("MINIMUM", g.math("MAXIMUM", g.math("MULTIPLY", g.math("ADD", pos.outputs[2], 0.05), 1.45), 0.0), 1.0)
        c_ice = g.mix(g.rgb(hex_linear(deep_hex)), g.rgb(hex_linear(mid_hex)), g.ramp(z_t, [(0.0, 0.15), (0.65, 0.85), (1.0, 1.0)]))
        c_ice = g.mix(c_ice, g.rgb(hex_linear(bright_hex)), g.math("MINIMUM", g.math("ADD", g.math("MULTIPLY", rim, 0.55), g.math("MULTIPLY", edge, 0.72)), 0.92))
        c_ice = g.mix(c_ice, g.ramp(occl, [(0.0, 0.56), (1.0, 1.0)]), 1.0, "MULTIPLY")
        g.link(c_ice, bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.22
        bsdf.inputs["Roughness"].default_value = float(roughness)
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Coat Roughness"].default_value = 0.04
        if "Emission Color" in bsdf.inputs and glow_strength > 0.0:
            em = g.mix(g.rgb(hex_linear(mid_hex)), g.rgb(hex_linear(edge_hex)), g.math("MINIMUM", g.math("ADD", edge, g.math("MULTIPLY", rim, 0.5)), 1.0))
            g.link(em, bsdf.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", g.math("ADD", 0.18, g.math("MULTIPLY", edge, 0.75)), float(glow_strength)), bsdf.inputs["Emission Strength"])
        g.link(bev_n, bsdf.inputs["Normal"])
        self.mats[key] = m
        return m

    def pbr_inlay_glow(self, key, core_hex="#f2ffff", edge_hex="#38dcff", strength=2.4):
        """Precision flush recessed emissive pinstripe accent (clean controlled bloom)."""
        return self.pbr_emissive_core(key, core_hex=core_hex, edge_hex=edge_hex, strength=strength)

    def pbr_clean_decal(self, key, img_path, mapping="cyl", u_range=(-0.02, 0.02), v_range=(0.06, 0.64),
                        flip_back=True, roughness=0.22, metallic=0.14, coat=0.42, emissive_boost=0.06):
        """Map razor-sharp 2048px TrueType vector decals onto clean matte ceramic/anodized/blade surfaces."""
        return self.pbr_image_blade(key, img_path, mapping=mapping, u_range=u_range, v_range=v_range,
                                    flip_back=flip_back, metallic=metallic, roughness=roughness,
                                    coat=coat, emissive_boost=emissive_boost, bump_strength=0.0)


# ---------------------------------------------------------------------------
# 5. Universal Composable 1920x1080 ScreenCanvas (Hard-Asserts center60_max_alpha==0!)
# ---------------------------------------------------------------------------

class ScreenCanvas:
    """Composable Pure-NumPy SDF 1920x1080 RGBA Hit/Kill Screen Overlay builder (never blocks crosshair!)."""

    def __init__(self, w=1920, h=1080):
        self.w, self.h = w, h
        self.yy, self.xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.cx, self.cy = w * 0.5, h * 0.5
        self.ax = np.abs(self.xx - self.cx)
        self.ay = np.abs(self.yy - self.cy)
        self.rgb = np.zeros((h, w, 3), dtype=np.float32)
        self.a = np.zeros((h, w), dtype=np.float32)

    def over(self, col_rgb, alpha_mask):
        sa = np.clip(alpha_mask, 0.0, 1.0)
        oa = sa + self.a * (1.0 - sa)
        safe = np.maximum(oa, 1e-6)
        if col_rgb.ndim == 1:
            col_rgb = np.broadcast_to(col_rgb, self.rgb.shape)
        self.rgb = np.clip((col_rgb * sa[..., None] + self.rgb * self.a[..., None] * (1.0 - sa[..., None])) / safe[..., None], 0.0, 1.0)
        self.a = np.clip(oa, 0.0, 1.0)
        return self

    def vignette(self, col_hex, strength=0.45, power=2.0):
        nx = (self.xx - self.cx) / self.cx
        ny = (self.yy - self.cy) / self.cy
        box_d = np.maximum(np.abs(nx) - 0.66, np.abs(ny) - 0.66)
        return self.over(np.array(hex_srgb(col_hex), dtype=np.float32), (np.clip(box_d / 0.34, 0.0, 1.0) ** power) * strength)

    def cloud_scallop_border(self, col_hex="#fff6fb", rim_hex="#ff9ec6", depth_px=95.0, puffs=14):
        """Cute pastel scalloped cloud-and-lace perimeter border leaving an open center oval."""
        ex = np.minimum(self.xx, self.w - self.xx)
        ey = np.minimum(self.yy, self.h - self.yy)
        w_top = depth_px + 22.0 * np.abs(np.sin(self.xx / float(self.w) * puffs * math.pi))
        w_side = depth_px * 1.15 + 24.0 * np.abs(np.sin(self.yy / float(self.h) * (puffs * 0.6) * math.pi))
        d = np.minimum(ey - w_top, ex - w_side)
        self.over(np.array(hex_srgb(rim_hex), dtype=np.float32), np.clip(0.5 - (d - 6.0) / 2.0, 0.0, 1.0) * 0.85)
        return self.over(np.array(hex_srgb(col_hex), dtype=np.float32), np.clip(0.5 - d / 2.0, 0.0, 1.0) * 0.94)

    def save_verified(self, path):
        safe_margin = np.maximum(self.ax - 576.0, self.ay - 324.0)
        self.a *= np.clip(safe_margin / 40.0, 0.0, 1.0)
        rgba = np.empty((self.h, self.w, 4), dtype=np.uint8)
        rgba[..., :3] = np.clip(np.round(self.rgb * 255.0), 0, 255).astype(np.uint8)
        rgba[..., 3] = np.clip(np.round(self.a * 255.0), 0, 255).astype(np.uint8)
        c60 = int(rgba[216:864, 384:1536, 3].max())
        assert c60 == 0, f"Center 60% not clear! max={c60}"
        save_rgba_png(path, rgba)
        return path, c60, float((rgba[..., 3] > 8).mean() * 100.0)


# ---------------------------------------------------------------------------
# 6. Universal 7-Slot & Kill.Prop Bake, Icon, Skeleton & YDR/YTD Pipeline
# ---------------------------------------------------------------------------

def setup_cycles(samples=28):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.use_adaptive_sampling = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"


def setup_pbr_studio(samples=48, sky_hex="#b8dcff", mid_hex="#0c172b", rim_hex="#58dcff",
                     exposure=-0.28, world_strength=1.10, key_energy=72.0, rim_energy=58.0):
    """Symmetric 360-deg luxury PBR studio world + multi-bounce Cycles rig for rich chrome, crystal & leather COMBINED bakes."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(samples)
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 3
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = float(exposure)

    # Procedural symmetric 360-deg studio HDR softbox environment (dramatic reflection bands on ALL angles!)
    world = bpy.data.worlds.new("_wc_pbr_studio")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])

    # High-contrast horizontal studio softbox reflection bands (dark horizon + blinding overhead & 45-deg key strips!)
    # Elevation band from Z normal: [-1..+1] -> [0..1]
    z_m = nt.nodes.new("ShaderNodeMapRange")
    z_m.inputs["From Min"].default_value = -1.0
    z_m.inputs["From Max"].default_value = 1.0
    nt.links.new(sep.outputs[2], z_m.inputs[0])
    ramp_v = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp_v.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = hex_linear(mid_hex)
    e1 = cr.elements.new(0.26)
    e1.color = (0.04, 0.07, 0.13, 1.0)
    e2 = cr.elements.new(0.42)
    e2.color = hex_linear(rim_hex)
    e3 = cr.elements.new(0.52)
    e3.color = (0.03, 0.06, 0.11, 1.0)
    e4 = cr.elements.new(0.68)
    e4.color = hex_linear(sky_hex)
    e5 = cr.elements.new(0.80)
    e5.color = (1.6, 1.85, 2.1, 1.0)
    cr.elements[1].position = 1.0
    cr.elements[1].color = (2.2, 2.5, 2.8, 1.0)
    nt.links.new(z_m.outputs[0], ramp_v.inputs[0])

    # Azimuthal dual-softbox modulation so both -Y front and +Y back catch crisp diagonal specular streaks
    wave_a = nt.nodes.new("ShaderNodeTexWave")
    wave_a.wave_type = "BANDS"
    wave_a.bands_direction = "DIAGONAL"
    wave_a.inputs["Scale"].default_value = 1.8
    wave_a.inputs["Distortion"].default_value = 0.0
    nt.links.new(tc.outputs["Generated"], wave_a.inputs["Vector"])
    soft_s = nt.nodes.new("ShaderNodeValToRGB")
    soft_s.color_ramp.elements[0].position = 0.55
    soft_s.color_ramp.elements[0].color = (0.68, 0.72, 0.78, 1.0)
    soft_s.color_ramp.elements[1].position = 0.92
    soft_s.color_ramp.elements[1].color = (2.1, 2.25, 2.45, 1.0)
    nt.links.new(wave_a.outputs["Fac"], soft_s.inputs[0])

    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    nt.links.new(ramp_v.outputs[0], mul.inputs[6])
    nt.links.new(soft_s.outputs[0], mul.inputs[7])

    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = float(world_strength)
    nt.links.new(mul.outputs[2], bg.inputs["Color"])
    wout = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs[0], wout.inputs["Surface"])
    sc.world = world

    # Add symmetric dual-side area softbox key + rim lights (no baked directional bias!)
    lights = []
    for name, loc, rot, energy, size, col in [
        ("_wc_key_f", (0.55, -1.15, 0.85), (58, 0, 26), float(key_energy), 0.75, "#eef8ff"),
        ("_wc_key_b", (-0.55, 1.15, 0.85), (58, 0, -154), float(key_energy), 0.75, "#eef8ff"),
        ("_wc_rim_l", (-1.10, -0.15, 0.45), (78, 0, -82), float(rim_energy), 0.55, rim_hex),
        ("_wc_rim_r", (1.10, 0.15, 0.45), (78, 0, 98), float(rim_energy), 0.55, rim_hex),
    ]:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = hex_linear(col)[:3]
        lo = bpy.data.objects.new(name, ld)
        lo.matrix_world = xform(loc=loc, rot_deg=rot)
        sc.collection.objects.link(lo)
        lights.append(lo)
    return world, lights


def setup_clean_studio(samples=48, accent_hex="#cceeff", exposure=-0.16, world_strength=1.08, key_energy=76.0, rim_energy=46.0):
    """Crisp neutral white-silver commercial product-photography HDR studio (VIREX / SWAG / ARCADE grade).

    Keeps matte white PURE WHITE, matte black RICH JET BLACK, brushed titanium neutral metallic,
    and thin emissive accent pinstripes clean without muddy color wash!
    """
    return setup_pbr_studio(
        samples=samples,
        sky_hex="#f4f8fc",
        mid_hex="#10131a",
        rim_hex=accent_hex,
        exposure=exposure,
        world_strength=world_strength,
        key_energy=key_energy,
        rim_energy=rim_energy,
    )


def extract_screen_overlay(src_path, out_path, mode="dark_bg", center_rx=0.36, center_ry=0.35,
                           feather=0.14, gain=1.08, gamma=0.92):
    """Convert a 16:9 studio-rendered/AI-painted perimeter frame into a clean 1920x1080 RGBA overlay (center60_max_alpha == 0)."""
    img = bpy.data.images.load(src_path, check_existing=False)
    try:
        img.scale(1920, 1080)
        buf = np.empty(1920 * 1080 * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
    finally:
        bpy.data.images.remove(img)

    arr = buf.reshape((1080, 1920, 4))[::-1, :, :].copy()
    rgb = np.clip(arr[..., :3], 0.0, 1.0)

    yy, xx = np.mgrid[0:1080, 0:1920].astype(np.float32)
    nx = (xx - 960.0) / 960.0
    ny = (yy - 540.0) / 540.0

    if mode == "dark_bg":
        # True inverse-alpha un-premultiplication over #000000 black (ZERO grey halo on bright skies!)
        lum = np.max(rgb, axis=-1)
        sat = np.max(rgb, axis=-1) - np.min(rgb, axis=-1)
        raw_a = np.clip((lum - 0.025) / 0.62, 0.0, 1.0) ** gamma
        raw_a = np.clip(raw_a + sat * 0.35, 0.0, 1.0)
        # Full un-premultiply so semi-transparent frost vapor stays bright luminous cyan/white instead of grey!
        safe_a = np.maximum(raw_a, 0.045)[..., None]
        out_rgb = np.clip((rgb / safe_a) * float(gain), 0.0, 1.0)
        # Soften low-alpha dark noise cleanly to zero
        raw_a *= np.clip((lum - 0.022) / 0.055, 0.0, 1.0)
    else:
        out_rgb = np.clip(rgb * float(gain), 0.0, 1.0)
        raw_a = arr[..., 3]

    # Organic smooth elliptical center fade + strict center-60% guarantee (|x-960|<=576, |y-540|<=324 -> alpha == 0!)
    ax = np.abs(xx - 960.0)
    ay = np.abs(yy - 540.0)
    # Honor center_rx / center_ry (default >= 0.64 -> 615px x 350px; clean PvP mode uses 0.76-0.84 for sleek corners!)
    rx_px = max(615.0, 960.0 * float(center_rx))
    ry_px = max(350.0, 540.0 * float(center_ry))
    se = ((ax / rx_px) ** 3.2 + (ay / ry_px) ** 3.2) ** (1.0 / 3.2)
    soft_ell = np.clip((se - 1.00) / max(0.06, float(feather)), 0.0, 1.0)
    box_d = np.maximum(ax - 576.0, ay - 324.0)
    hard_box = np.clip(box_d / 28.0, 0.0, 1.0)
    alpha = np.clip(raw_a * soft_ell * hard_box, 0.0, 1.0)

    rgba = np.empty((1080, 1920, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(np.round(out_rgb * 255.0), 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    c60 = int(rgba[216:864, 384:1536, 3].max())
    assert c60 == 0, f"Center 60% not clear! max={c60}"
    save_rgba_png(out_path, rgba)
    return out_path, c60, float((rgba[..., 3] > 8).mean() * 100.0)


def render_3d_ptfx_sprite(ob, out_path, size=512, view="front", pad=1.22, samples=32,
                          rot_deg=(0.0, 0.0, 0.0), edge_fade_px=10):
    """Render ANY 3D sculpted Blender mesh into a crisp 512x512 transparent RGBA PTFX sprite (guaranteed maxEdgeAlpha == 0)."""
    sc = bpy.context.scene
    pre = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
    for o in pre:
        o.hide_render = True
    inst = bpy.data.objects.new(ob.name + "_ptfx", ob.data)
    sc.collection.objects.link(inst)
    rot_m = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    inst.matrix_world = rot_m
    lo, hi = compute_bounds(ob)
    pts = [rot_m @ Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]

    cam_d = bpy.data.cameras.new("_ptfxc")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("_ptfxc", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    if view == "top":
        xs, ys = [p.x for p in pts], [p.y for p in pts]
        cam_d.ortho_scale = max(max(xs) - min(xs), max(ys) - min(ys)) * float(pad)
        cam.matrix_world = Matrix.Translation((0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), max(p.z for p in pts) + 2.0))
    else:
        xs, zs = [p.x for p in pts], [p.z for p in pts]
        cam_d.ortho_scale = max(max(xs) - min(xs), max(zs) - min(zs)) * float(pad)
        cam.matrix_world = Matrix.Translation((0.5 * (min(xs) + max(xs)), min(p.y for p in pts) - 2.0, 0.5 * (min(zs) + max(zs)))) @ Matrix.Rotation(math.radians(90.0), 4, "X")

    tmp = out_path + ".tmp.png"
    old_trans = sc.render.film_transparent
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = int(size), int(size)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = tmp
    sc.cycles.samples = int(samples)
    bpy.ops.render.render(write_still=True)

    img = bpy.data.images.load(tmp, check_existing=False)
    buf = np.empty(int(size) * int(size) * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    try:
        os.remove(tmp)
    except OSError:
        pass

    arr = buf.reshape((int(size), int(size), 4))[::-1, :, :].copy()
    # Strictly zero border pixels (required by FiveM PTFX lint maxEdgeAlpha == 0)
    ef = max(2, int(edge_fade_px))
    yy, xx = np.mgrid[0:int(size), 0:int(size)].astype(np.float32)
    d_edge = np.minimum(np.minimum(xx, int(size) - 1 - xx), np.minimum(yy, int(size) - 1 - yy))
    arr[..., 3] *= np.clip((d_edge - 2.0) / float(ef), 0.0, 1.0)
    u8 = np.clip(np.round(arr * 255.0), 0, 255).astype(np.uint8)
    u8[0, :, 3] = u8[-1, :, 3] = u8[:, 0, 3] = u8[:, -1, 3] = 0
    save_rgba_png(out_path, u8)

    sc.render.film_transparent = old_trans
    sc.render.image_settings.color_mode = "RGB"
    bpy.data.objects.remove(inst)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cam_d)
    for o in pre:
        o.hide_render = False
    return out_path


def compute_bounds(ob):
    flat = [0.0] * (len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", flat)
    return (
        Vector((min(flat[0::3]), min(flat[1::3]), min(flat[2::3]))),
        Vector((max(flat[0::3]), max(flat[1::3]), max(flat[2::3]))),
    )


def finalize_mesh(forge, name, mats, sharp_deg=42.0):
    bm = bmesh.new()
    me = bpy.data.meshes.new(name)
    for idx, key in enumerate(sorted(forge.parts.keys())):
        part, flat_s = forge.parts[key]
        bmesh.ops.recalc_face_normals(part, faces=part.faces)
        tmp = bpy.data.meshes.new("_p")
        part.to_mesh(tmp)
        part.free()
        before = len(bm.faces)
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[before:]:
            f.material_index = idx
            f.smooth = not flat_s
        me.materials.append(mats[key])

    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    degen = [f for f in bm.faces if f.calc_area() < 1e-10]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")
    limit = math.radians(sharp_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > limit:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.update()

    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap 0")
    me.color_attributes.new(name="Color 1", type="BYTE_COLOR", domain="CORNER")
    col = me.color_attributes["Color 1"]
    col.data.foreach_set("color", [1.0] * (len(col.data) * 4))
    ob = bpy.data.objects.new(name, me)
    return ob, sum(len(p.vertices) - 2 for p in me.polygons)


def bake_texture(ob, size, out_dir, samples=32, pbr=False):
    import export_ydr

    sc = bpy.context.scene
    sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58.0), island_margin=0.005)
    try:
        bpy.ops.uv.pack_islands(margin=0.004, shape_method="CONCAVE")
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")

    img = bpy.data.images.new(f"{ob.name}_d", size, size, alpha=True)
    img.generated_color = (0.0, 0.0, 0.0, 1.0)
    img.colorspace_settings.name = "sRGB"
    for m in ob.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = img
        m.node_tree.nodes.active = n

    sc.cycles.samples = samples
    sc.render.bake.margin = 8
    sc.render.bake.use_clear = True
    if pbr:
        sc.render.bake.use_pass_direct = True
        sc.render.bake.use_pass_indirect = True
        sc.render.bake.use_pass_diffuse = True
        sc.render.bake.use_pass_glossy = True
        sc.render.bake.use_pass_transmission = True
        sc.render.bake.use_pass_emit = True
        bpy.ops.object.bake(type="COMBINED", use_clear=True, margin=8)
    else:
        bpy.ops.object.bake(type="EMIT", use_clear=True, margin=8)

    png_path = os.path.join(out_dir, f"{ob.name}_d.png")
    img.filepath_raw = png_path
    img.file_format = "PNG"
    img.save()

    dds_path = os.path.join(out_dir, f"{ob.name}_d.dds")
    export_ydr.image_to_dxt5(img, dds_path=dds_path, bloom=False)

    img.filepath = png_path
    final_mat = bpy.data.materials.new(f"{ob.name}_body")
    g = NodeBuilder(final_mat)
    tex = g.node("ShaderNodeTexImage")
    tex.image = img
    _out_emit(g, tex.outputs[0])
    ob.data.materials.clear()
    ob.data.materials.append(final_mat)
    ob.select_set(False)
    sc.collection.objects.unlink(ob)
    return png_path, dds_path


def add_skeleton(ob, model_name, slot):
    arm = bpy.data.armatures.new(model_name)
    rig = bpy.data.objects.new(model_name, arm)
    sc = bpy.context.scene
    sc.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bones = list(SKELETONS["revolver" if slot == "revolver" else "melee"])
    if slot == "poolcue":
        bones.append(("Gun_GripL", "Gun_Root", (0.0, 0.0, 0.412707)))
    for bname, parent, head in bones:
        eb = arm.edit_bones.new(bname)
        eb.head = head
        eb.tail = Vector(head) + Vector((0.0, 0.0, 0.03))
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    sc.collection.objects.unlink(rig)

    ob.name = "Gun_Root"
    rig.name = model_name
    arm.name = model_name
    ob.parent = rig
    ob.vertex_groups.clear()
    vg = ob.vertex_groups.new(name="Gun_Main_Bone")
    vg.add(range(len(ob.data.vertices)), 1.0, "REPLACE")
    return rig


def render_showcase(items, out_path, yaw_deg=0.0, bg_hex="#13141c", samples=28):
    sc = bpy.context.scene
    pre = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
    for o in pre:
        o.hide_render = True
    cam_d = bpy.data.cameras.new("_c")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("_c", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    placed = []
    cursor, tall, gap = 0.0, 0.0, 0.12
    for slot, ob in items:
        inst = bpy.data.objects.new(ob.name + "_sh", ob.data)
        sc.collection.objects.link(inst)
        placed.append(inst)
        extra_yaw = -90.0 if slot == "knuckle" else 0.0
        rot = Matrix.Rotation(math.radians(yaw_deg + extra_yaw), 4, "Z")
        lo, hi = compute_bounds(ob)
        pts = [rot @ Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        xs, zs = [p.x for p in pts], [p.z for p in pts]
        w, h = max(xs) - min(xs), max(zs) - min(zs)
        inst.matrix_world = Matrix.Translation((cursor - min(xs), 0.0, -min(zs))) @ rot
        cursor += w + gap
        tall = max(tall, h)

    total = max(0.05, cursor - gap)
    cam_d.ortho_scale = max(total, tall * (16.0 / 9.0)) * 1.14
    cam.matrix_world = Matrix.Translation((total * 0.5, -2.5, tall * 0.5)) @ Matrix.Rotation(math.radians(90), 4, "X")
    old_world = sc.world
    tmp_world = None
    if old_world and old_world.use_nodes and "_wc_pbr_studio" in old_world.name:
        # Keep the PBR studio HDR lighting/reflections intact while rendering a clean dark bg behind camera rays!
        nt = old_world.node_tree
        wout = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD"), None)
        if wout and wout.inputs["Surface"].is_linked:
            orig_sock = wout.inputs["Surface"].links[0].from_socket
            lp = nt.nodes.new("ShaderNodeLightPath")
            cam_bg = nt.nodes.new("ShaderNodeBackground")
            cam_bg.inputs[0].default_value = hex_linear(bg_hex)
            cam_bg.inputs[1].default_value = 1.0
            mix_s = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(lp.outputs["Is Camera Ray"], mix_s.inputs["Fac"])
            nt.links.new(orig_sock, mix_s.inputs[1])
            nt.links.new(cam_bg.outputs[0], mix_s.inputs[2])
            nt.links.new(mix_s.outputs[0], wout.inputs["Surface"])
            tmp_world = (nt, wout, orig_sock, lp, cam_bg, mix_s)
    else:
        w_new = bpy.data.worlds.new("_w")
        w_new.use_nodes = True
        w_new.node_tree.nodes["Background"].inputs[0].default_value = hex_linear(bg_hex)
        sc.world = w_new
        tmp_world = w_new

    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = out_path
    sc.cycles.samples = samples
    bpy.ops.render.render(write_still=True)

    for p in placed:
        bpy.data.objects.remove(p)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cam_d)
    if isinstance(tmp_world, tuple):
        nt, wout, orig_sock, lp, cam_bg, mix_s = tmp_world
        nt.links.new(orig_sock, wout.inputs["Surface"])
        for n in (lp, cam_bg, mix_s):
            nt.nodes.remove(n)
    elif tmp_world is not None:
        sc.world = old_world
        bpy.data.worlds.remove(tmp_world)
    for o in pre:
        o.hide_render = False
    return out_path


def render_dual_icons(slot, ob, comp_path, card_path, accent_hex="#ff3a98", glow_hex="#29e8ff", samples=28):
    sc = bpy.context.scene
    pre = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
    for o in pre:
        o.hide_render = True
    inst = bpy.data.objects.new(ob.name + "_ic", ob.data)
    sc.collection.objects.link(inst)
    cam_d = bpy.data.cameras.new("_icc")
    cam_d.type = "ORTHO"
    cam = bpy.data.objects.new("_icc", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    lo, hi = compute_bounds(ob)

    def render_96(rot_m, pad, z_bias=0.0):
        inst.matrix_world = rot_m
        pts = [rot_m @ Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        xs, zs = [p.x for p in pts], [p.z for p in pts]
        sp = max(max(xs) - min(xs), max(zs) - min(zs)) * pad
        cam_d.ortho_scale = sp
        cam.matrix_world = Matrix.Translation((0.5 * (min(xs) + max(xs)), -2.0, 0.5 * (min(zs) + max(zs)) + sp * z_bias)) @ Matrix.Rotation(math.radians(90), 4, "X")
        tmp = comp_path + ".tmp.png"
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y = 192, 192
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.filepath = tmp
        sc.cycles.samples = samples
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(tmp, check_existing=False)
        buf = np.empty(192 * 192 * 4, dtype=np.float32)
        img.pixels.foreach_get(buf)
        bpy.data.images.remove(img)
        try:
            os.remove(tmp)
        except OSError:
            pass
        h_arr = buf.reshape((192, 192, 4))[::-1, :, :]
        return 0.25 * (h_arr[0::2, 0::2] + h_arr[1::2, 0::2] + h_arr[0::2, 1::2] + h_arr[1::2, 1::2])

    # Slot-aware icon orientation (matches weapon-anatomy.md Dual Icon Standard)
    if slot == "knuckle":
        comp_rot = Matrix.Rotation(math.radians(-90.0), 4, "Y") @ Matrix.Rotation(math.radians(-90.0), 4, "Z")
        card_rot = Matrix.Rotation(math.radians(16.0), 4, "Y") @ Matrix.Rotation(math.radians(-90.0), 4, "Z")
    elif slot == "revolver":
        comp_rot = Matrix.Rotation(math.radians(-42.0), 4, "Y") @ Matrix.Rotation(math.radians(12.0), 4, "Z")
        card_rot = Matrix.Rotation(math.radians(-22.0), 4, "Y") @ Matrix.Rotation(math.radians(12.0), 4, "Z")
    else:
        comp_rot = Matrix.Rotation(math.radians(40.0), 4, "Y") @ Matrix.Rotation(math.radians(14.0), 4, "Z")
        card_rot = Matrix.Rotation(math.radians(16.0), 4, "Y") @ Matrix.Rotation(math.radians(16.0), 4, "Z")

    wep = render_96(comp_rot, pad=1.14)
    sh = np.roll(np.roll(wep[..., 3], 3, axis=0), 3, axis=1)
    sh[:3, :], sh[:, :3] = 0.0, 0.0
    for _ in range(3):
        sh = (np.pad(sh, 1)[:-2, 1:-1] + np.pad(sh, 1)[2:, 1:-1] + np.pad(sh, 1)[1:-1, :-2] + np.pad(sh, 1)[1:-1, 2:] + sh * 2.0) / 6.0
    sha, fga = np.clip(sh * 0.62, 0.0, 1.0), wep[..., 3]
    oa = fga + sha * (1.0 - fga)
    orgb = np.where(oa[..., None] > 1e-4, (wep[..., :3] * fga[..., None]) / np.maximum(oa[..., None], 1e-4), 0.0)
    save_rgba_png(comp_path, np.clip(np.round(np.concatenate([orgb, oa[..., None]], axis=-1) * 255.0), 0, 255).astype(np.uint8))

    # Luxury tilted 3D blister-pack card matching commercial server standard (large readable weapon + molded plastic highlight!)
    wep_c = render_96(card_rot, pad=1.40, z_bias=-0.055)
    yy, xx = np.mgrid[0:96, 0:96].astype(np.float32)
    ang = math.radians(-16.0)
    ca, sa = math.cos(ang), math.sin(ang)
    ux = (xx - 48.0) * ca - (yy - 48.0) * sa
    uy = (xx - 48.0) * sa + (yy - 48.0) * ca
    hw, hh, cr = 27.5, 39.0, 4.2
    sdf = np.hypot(np.maximum(np.abs(ux) - (hw - cr), 0.0), np.maximum(np.abs(uy) - (hh - cr), 0.0)) - cr
    cm = np.clip(0.5 - sdf, 0.0, 1.0)
    # Authentic T-slot blister hanger punch at top
    hang_bar = np.hypot(np.maximum(np.abs(ux) - 5.2, 0.0), np.maximum(np.abs(uy + 32.8) - 0.9, 0.0)) - 1.1
    hang_mid = np.hypot(ux, uy + 34.0) - 1.7
    hang = np.clip(0.5 - np.minimum(hang_bar, hang_mid), 0.0, 1.0)
    card_a = cm * (1.0 - hang)
    # Soft outer card drop shadow
    sdf_sh = np.hypot(np.maximum(np.abs(ux - 2.2) - (hw - cr), 0.0), np.maximum(np.abs(uy - 2.6) - (hh - cr), 0.0)) - cr
    card_sh = np.clip((2.5 - sdf_sh) / 4.2, 0.0, 1.0) * 0.48 * (1.0 - card_a)

    gt = np.clip((uy + hh) / (2.0 * hh), 0.0, 1.0)
    ac = np.array(hex_srgb(accent_hex), dtype=np.float32)
    gc = np.array(hex_srgb(glow_hex), dtype=np.float32)
    # Rich luxury dark velvet-tinted card backing (high contrast so weapon pops at 64px in UI!)
    rgb = np.zeros((96, 96, 3), dtype=np.float32)
    base_dark = ac * 0.16 + np.array([0.035, 0.045, 0.08], dtype=np.float32)
    base_deep = ac * 0.05 + np.array([0.015, 0.020, 0.04], dtype=np.float32)
    rad_v = np.clip(np.hypot(ux / hw, uy / hh), 0.0, 1.2)
    rgb = base_dark[None, None, :] * (1.0 - 0.56 * rad_v[..., None]) + base_deep[None, None, :] * (0.56 * rad_v[..., None])
    # Subtle inner ornamental hairline frame + soft glowing crest ring behind weapon (like commercial eclipse/elys cards!)
    rim_line = np.clip(0.5 - (np.abs(sdf + 2.4) - 0.70), 0.0, 1.0) * card_a
    bcol = ac * 0.55 + gc * 0.45
    rgb = rgb * (1.0 - rim_line[..., None] * 0.76) + bcol[None, None, :] * (rim_line[..., None] * 0.76)
    # Sculpted molded clear-plastic blister shell cavity
    b_sdf = np.hypot(np.maximum(np.abs(ux) - 19.5, 0.0), np.maximum(np.abs(uy - 2.0) - 24.5, 0.0)) - 4.0
    bubble = np.clip(0.5 - b_sdf, 0.0, 1.0) * card_a
    bubble_rim = np.clip(0.5 - (np.abs(b_sdf) - 0.85), 0.0, 1.0) * card_a
    rgb += bubble[..., None] * 0.10
    # Crisp luminous emblem halo ring centered inside the blister behind the weapon
    c_rad = np.hypot(ux, uy - 2.0)
    emblem_ring = np.exp(-((c_rad - 12.2) ** 2) / 5.5) * bubble * 0.42
    emblem_fill = np.exp(-(c_rad ** 2) / 145.0) * bubble * 0.22
    rgb += emblem_ring[..., None] * gc[None, None, :] + emblem_fill[..., None] * ac[None, None, :]
    # Soft drop shadow under weapon inside the blister so weapon pops with 3D depth!
    w_sh = np.roll(np.roll(wep_c[..., 3], 2, axis=0), 2, axis=1)
    w_sh[:2, :], w_sh[:, :2] = 0.0, 0.0
    rgb *= (1.0 - w_sh[..., None] * 0.62)
    # Soft rim backlight behind weapon silhouette
    w_rim = np.clip((np.pad(wep_c[..., 3], 1)[:-2, 1:-1] + np.pad(wep_c[..., 3], 1)[2:, 1:-1] + np.pad(wep_c[..., 3], 1)[1:-1, :-2] + np.pad(wep_c[..., 3], 1)[1:-1, 2:]) * 0.28, 0.0, 1.0)
    rgb += (w_rim[..., None] * 0.34) * gc[None, None, :]
    # Composite LARGE vivid weapon on top
    wa = wep_c[..., 3:4]
    comp = rgb * (1.0 - wa) + np.clip(wep_c[..., :3] * 1.08, 0.0, 1.0) * wa
    # Curved clear-plastic specular reflection sheen OVER the blister dome
    sheen1 = np.clip(1.0 - np.abs((ux + uy * 0.42) + 8.5) / 4.2, 0.0, 1.0) * bubble * 0.22
    sheen2 = np.clip(1.0 - np.abs((ux + uy * 0.42) - 10.0) / 2.2, 0.0, 1.0) * bubble * 0.12
    comp = np.clip(comp + (sheen1 + sheen2 + bubble_rim * 0.32)[..., None], 0.0, 1.0)
    # Composite card over soft outer drop shadow
    tot_a = np.clip(np.maximum(card_a, wep_c[..., 3]) + card_sh, 0.0, 1.0)
    fg_a = np.maximum(card_a, wep_c[..., 3])
    final_rgb = np.where(tot_a[..., None] > 1e-4, (comp * fg_a[..., None]) / np.maximum(tot_a[..., None], 1e-4), 0.0)
    save_rgba_png(card_path, np.clip(np.round(np.concatenate([final_rgb, tot_a[..., None]], axis=-1) * 255.0), 0, 255).astype(np.uint8))

    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = "RGB"
    bpy.data.objects.remove(inst)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cam_d)
    for o in pre:
        o.hide_render = False


def finish_weapon(forge, mats, sid, slot, out_dir, ydr_dir="", bake=0, icons=False,
                  samples=32, accent_hex="#ff3a98", glow_hex="#29e8ff", sharp_deg=42.0, pbr=False, prepared=None):
    """One-call universal finalizer for ANY custom weapon across all 7 slots."""
    import export_ydr

    os.makedirs(out_dir, exist_ok=True)
    m_prefix = "w_pi" if slot == "revolver" else "w_me"
    mname = f"{m_prefix}_{sid}_{slot}"
    if prepared is None:
        ob, tris = finalize_mesh(forge, mname, mats, sharp_deg=sharp_deg)
    else:
        ob, tris = prepared, sum(len(p.vertices) - 2 for p in prepared.data.polygons)
        ob.name = ob.data.name = mname
    lo, hi = compute_bounds(ob)
    info = {
        "model": mname, "slot": slot, "tris": tris,
        "bbox_min": [round(v, 4) for v in lo], "bbox_max": [round(v, 4) for v in hi],
        "length_z": round(hi.z - lo.z, 4),
    }

    if bake:
        png_p, dds_p = bake_texture(ob, int(bake), out_dir, samples=samples, pbr=pbr)
        info["diffuse_png"], info["diffuse_dds"] = png_p, dds_p
        if icons:
            items_dir = os.path.join(os.path.dirname(os.path.abspath(out_dir)), "assets", "items")
            os.makedirs(items_dir, exist_ok=True)
            pref = SLOT_PREFIX.get(slot, slot[0])
            comp_p = os.path.join(items_dir, f"COMPONENT_SKIN_{slot.upper()}_{sid.upper()}.png")
            card_p = os.path.join(items_dir, f"skin_{pref}_{sid}.png")
            render_dual_icons(slot, ob, comp_p, card_p, accent_hex=accent_hex, glow_hex=glow_hex, samples=samples)
            info["component_icon"], info["card_icon"] = comp_p, card_p

        rig = add_skeleton(ob, mname, slot)
        sc = bpy.data.scenes.new(rig.name)
        sc.collection.objects.link(rig)
        sc.collection.objects.link(ob)
        ob.name = "Gun_Root"
        export_ydr.attach_sollumz_hierarchy(rig, ob, slot, dds_path=dds_p)
        for ch in rig.children:
            if ch.name not in sc.collection.objects:
                sc.collection.objects.link(ch)
            for sub in ch.children:
                if sub.name not in sc.collection.objects:
                    sc.collection.objects.link(sub)
        blend_p = os.path.join(out_dir, f"{mname}.blend")
        bpy.data.libraries.write(blend_p, {sc}, path_remap="RELATIVE", fake_user=True, compress=True)
        bpy.data.scenes.remove(sc)
        info["blend"] = blend_p
        if ydr_dir:
            os.makedirs(ydr_dir, exist_ok=True)
            info["ydr_export"] = export_ydr.export_ydr_from_objects(rig, ob, slot, ydr_dir, make_hi=True, dds_out_dir=out_dir)
    return ob, info


def finish_kill_prop(forge, mats, prop_name, out_dir, ydr_dir="", bake=512, samples=28, pbr=False, prepared=None):
    """Build, bake and export a standalone low-poly 3D Kill.Prop finisher (sword_drop, black_hole, chrome_cross, winged_emblem)."""
    import export_ydr

    os.makedirs(out_dir, exist_ok=True)
    if prepared is None:
        ob, tris = finalize_mesh(forge, prop_name, mats, sharp_deg=42.0)
    else:
        ob, tris = prepared, sum(len(p.vertices) - 2 for p in prepared.data.polygons)
        ob.name = ob.data.name = prop_name
    png_p, dds_p = bake_texture(ob, int(bake), out_dir, samples=samples, pbr=pbr)
    rig = add_skeleton(ob, prop_name, "bottle")
    sc = bpy.data.scenes.new(prop_name)
    sc.collection.objects.link(rig)
    sc.collection.objects.link(ob)
    ob.name = "Gun_Root"
    export_ydr.attach_sollumz_hierarchy(rig, ob, "bottle", dds_path=dds_p)
    blend_p = os.path.join(out_dir, f"{prop_name}.blend")
    bpy.data.libraries.write(blend_p, {sc}, path_remap="RELATIVE", fake_user=True, compress=True)
    bpy.data.scenes.remove(sc)
    res = {"prop": prop_name, "tris": tris, "blend": blend_p, "diffuse_png": png_p, "diffuse_dds": dds_p}
    if ydr_dir:
        os.makedirs(ydr_dir, exist_ok=True)
        res["ydr_export"] = export_ydr.export_ydr_from_objects(rig, ob, "bottle", ydr_dir, make_hi=False, dds_out_dir=out_dir)
    return ob, res
