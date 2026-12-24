"""weapon-forge: numeric QA gate for a weapon or prop mesh, run before bake and export. Never changes the scene.

Headless (Blender 4.2.3 and 5.x):
  blender -b --factory-startup -t 10 --python-exit-code 1 -P qa_weapon.py -- --blend model.blend --slot knife
      [--objects A B] [--exclude REGEX] [--length M] [--dims X Y Z] [--dim-tol 0.005] [--length-tol 0.08]
      [--max-tris N] [--eps 0.001] [--tol 0.002] [--merge-dist 0.0001] [--res 1024] [--max-materials 3]
      [--uv-grid 128] [--min-feature 0.004] [--max-spatial-tris 120000] [--no-modifiers]
      [--allow-floating] [--final] [--strict] [--json out.json]

Live session (runpy keeps __main__ from running):
  ns = runpy.run_path(r"<skill>/scripts/blender/qa_weapon.py"); result = ns["QaWeapon"]().run(slot="knife")

Slots: poolcue bat bottle knife machete knuckle revolver killprop (extents and budgets from weapon-anatomy.md and
universal-sculpt-craft.md). Without --slot only --length, --dims and --max-tris are judged.

Checks: scale and transforms, tris vs budget, dimensions vs slot or real size, NaN vertices, degenerate faces,
non-manifold and open edges, duplicate verts, loose geometry, inside-out shells, inconsistent winding, coplanar
z-fighting shells, floating parts, UV coverage, overlap, out-of-range and texel-density spread, material slots,
missing or non-power-of-two textures, tiny features, unbevelled hard edges, unapplied modifiers.
--final escalates missing UV, missing material, UV overlap or out-of-range and unapplied modifiers to errors.
Prints one line "@@QA_WEAPON {json}" and exits 1 when errors exist (--strict: warnings too).
"""

import argparse
import json
import math
import os
import re
import sys
from collections import Counter, deque

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MARK = "@@QA_WEAPON "


class QaWeapon:
    SLOTS = {
        "poolcue": {"box": ((-0.027, 0.027), (-0.027, 0.027), (-0.142, 0.695)), "cap": (-0.180, 0.780), "tris": (6000, 22000, 30000)},
        "bat": {"box": ((-0.035, 0.035), (-0.035, 0.035), (-0.140, 0.670)), "cap": (-0.180, 0.720), "tris": (6000, 20000, 30000)},
        "bottle": {"box": ((-0.042, 0.036), (-0.036, 0.036), (-0.052, 0.282)), "cap": (-0.065, 0.310), "tris": (5500, 20000, 30000)},
        "knife": {"box": ((-0.048, 0.038), (-0.0165, 0.0165), (-0.052, 0.238)), "cap": (-0.065, 0.270), "tris": (4500, 18000, 30000)},
        "machete": {"box": ((-0.038, 0.048), (-0.018, 0.018), (-0.046, 0.436)), "cap": (-0.060, 0.490), "tris": (7000, 24000, 30000)},
        "knuckle": {"box": ((0.011, 0.035), (-0.062, 0.024), (-0.066, 0.098)), "cap": (-0.075, 0.120), "tris": (5000, 18000, 30000)},
        "revolver": {"box": ((-0.118, 0.244), (-0.020, 0.020), (-0.129, 0.092)), "cap": (-0.140, 0.100), "tris": (8000, 25000, 30000), "xlen": (0.25, 0.42)},
        "killprop": {"box": None, "cap": None, "tris": (150, 2500, 4000)},
    }
    EXCLUDE = r"(^bound|\.col(\.|$)|_high(\.|$)|^cut|_cut(ter)?s?(\.|$)|^HS_|^QA_|^LD_)"
    CHECKS = ("scale", "tris", "dims", "nan", "degenerate", "nonmanifold", "open_edges", "duplicate_verts", "loose",
              "inside_out", "winding", "zfight", "floating", "uv", "materials", "textures", "modifiers", "tiny",
              "hard_edges", "edit_mode")

    def __init__(self):
        self.errors = []
        self.warnings = []
        self.checks = {}

    def flag(self, level, code, msg):
        if level == "error":
            self.errors.append(f"{code}: {msg}")
            self.checks[code] = "fail"
        elif level == "warn":
            self.warnings.append(f"{code}: {msg}")
            if self.checks.get(code) != "fail":
                self.checks[code] = "warn"

    def pick(self, names, exclude):
        if names:
            missing = [n for n in names if n not in bpy.data.objects]
            if missing:
                raise KeyError(f"objects not found: {missing}")
            return [bpy.data.objects[n] for n in names]
        rx = re.compile(exclude or self.EXCLUDE, re.I)
        out = []
        for ob in bpy.context.scene.objects:
            if ob.type != "MESH" or rx.search(ob.name) or ob.display_type in ("WIRE", "BOUNDS"):
                continue
            if not ob.visible_get():
                continue
            if any(c.name.lower() in ("cutters", "_dev") for c in ob.users_collection):
                continue
            out.append(ob)
        return out

    @staticmethod
    def world_bm(ob, use_mods):
        bm = bmesh.new()
        if use_mods:
            bm.from_object(ob, bpy.context.evaluated_depsgraph_get())
        else:
            bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        if ob.matrix_world.determinant() < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.verts.index_update()
        bm.faces.index_update()
        return bm

    @staticmethod
    def island_ids(bm):
        ids = [-1] * len(bm.verts)
        count = 0
        for v in bm.verts:
            if ids[v.index] != -1:
                continue
            ids[v.index] = count
            stack = [v]
            while stack:
                cur = stack.pop()
                for e in cur.link_edges:
                    other = e.other_vert(cur)
                    if ids[other.index] == -1:
                        ids[other.index] = count
                        stack.append(other)
            count += 1
        return ids, count

    @staticmethod
    def wpercentile(values, weights, q):
        order = np.argsort(values)
        v = np.asarray(values)[order]
        w = np.asarray(weights)[order]
        cum = np.cumsum(w)
        return float(v[min(len(v) - 1, int(np.searchsorted(cum, q * cum[-1])))])

    @staticmethod
    def inside_tri(p, a, b, c, n):
        for u, v in ((a, b), (b, c), (c, a)):
            if (v - u).cross(p - u).dot(n) < -1e-9:
                return False
        return True

    def uv_stats(self, bm, grid, res):
        layer = bm.loops.layers.uv.active
        if layer is None:
            return None
        owner = np.full((grid, grid), -1, dtype=np.int64)
        over = np.zeros((grid, grid), dtype=bool)
        oob = total = zero = 0
        dens = []
        wts = []
        step = max(1, len(bm.faces) // 40000)
        for fi in range(0, len(bm.faces), step):
            f = bm.faces[fi]
            pts = [l[layer].uv.copy() for l in f.loops]
            for p in pts:
                total += 1
                if p.x < -1e-4 or p.y < -1e-4 or p.x > 1.0001 or p.y > 1.0001:
                    oob += 1
            a2 = sum(pts[i].x * pts[(i + 1) % len(pts)].y - pts[(i + 1) % len(pts)].x * pts[i].y for i in range(len(pts)))
            if abs(a2) < 1e-12:
                zero += 1
                continue
            wa = f.calc_area()
            if wa > 1e-10:
                dens.append(math.sqrt(abs(a2) / 2.0 / wa) * res)
                wts.append(wa)
            xs = [p.x for p in pts]
            ys = [p.y for p in pts]
            x0, x1 = max(0, int(min(xs) * grid)), min(grid, int(max(xs) * grid) + 1)
            y0, y1 = max(0, int(min(ys) * grid)), min(grid, int(max(ys) * grid) + 1)
            if x0 >= x1 or y0 >= y1:
                continue
            cx, cy = np.meshgrid((np.arange(x0, x1) + 0.5) / grid, (np.arange(y0, y1) + 0.5) / grid, indexing="ij")
            inside = np.zeros(cx.shape, dtype=bool)
            for i in range(1, len(pts) - 1):
                t = (pts[0], pts[i], pts[i + 1])
                d = [(t[(k + 1) % 3].x - t[k].x) * (cy - t[k].y) - (t[(k + 1) % 3].y - t[k].y) * (cx - t[k].x) for k in range(3)]
                inside |= ((d[0] > 1e-12) & (d[1] > 1e-12) & (d[2] > 1e-12)) | ((d[0] < -1e-12) & (d[1] < -1e-12) & (d[2] < -1e-12))
            win = owner[x0:x1, y0:y1]
            ov = over[x0:x1, y0:y1]
            ov |= inside & (win >= 0) & (win != f.index)
            win[inside & (win < 0)] = f.index
        used = int((owner >= 0).sum())
        out = {
            "maps": len(bm.loops.layers.uv),
            "coverage_pct": round(100.0 * used / (grid * grid), 1),
            "overlap_pct": round(100.0 * int(over.sum()) / max(used, 1), 2),
            "oob_pct": round(100.0 * oob / max(total, 1), 2),
            "zero_area_faces": zero,
        }
        if dens:
            p5 = self.wpercentile(dens, wts, 0.05)
            p50 = self.wpercentile(dens, wts, 0.50)
            p95 = self.wpercentile(dens, wts, 0.95)
            out["texel_px_m"] = round(p50, 1)
            out["texel_spread"] = round(p95 / max(p5, 1e-6), 2)
        return out

    def material_stats(self, ob, bm, max_materials, final):
        slots = ob.material_slots
        used = Counter(f.material_index for f in bm.faces)
        bad = sum(c for i, c in used.items() if i >= len(slots) or slots[i].material is None)
        mats = {slots[i].material for i in used if i < len(slots) and slots[i].material}
        if not slots or bad:
            self.flag("error" if (final or slots) else "warn", "materials", f"{ob.name}: {bad or len(bm.faces)} faces on an empty or missing material slot")
        if len(mats) > max_materials:
            self.flag("warn", "materials", f"{ob.name}: {len(mats)} materials in use, budget {max_materials} (each is another draw call)")
        missing = []
        npot = []
        for m in mats:
            if not m.node_tree:
                continue
            for n in m.node_tree.nodes:
                if n.type != "TEX_IMAGE" or n.image is None:
                    continue
                img = n.image
                if img.source == "FILE" and not img.packed_file and not os.path.exists(bpy.path.abspath(img.filepath)):
                    missing.append(img.name)
                w, h = img.size
                if w and h and ((w & (w - 1)) or (h & (h - 1))):
                    npot.append(f"{img.name} {w}x{h}")
        if missing:
            self.flag("error", "textures", f"{ob.name}: missing texture file {missing}")
        if npot:
            self.flag("warn", "textures", f"{ob.name}: not power of two {npot}")
        return len(mats)

    def zfight(self, verts, tris, norms, isl, tri_obj, bvh, eps):
        same = set()
        back = set()
        for ti, t in enumerate(tris):
            n = norms[ti]
            if n.length < 0.5:
                continue
            a, b, c = (verts[i] for i in t)
            cen = (a + b + c) / 3.0
            for p in (cen, cen.lerp(a, 0.6), cen.lerp(b, 0.6), cen.lerp(c, 0.6)):
                for hit in bvh.find_nearest_range(p, eps):
                    tj = hit[2]
                    if tj is None or isl[tj] == isl[ti]:
                        continue
                    d = n.dot(norms[tj])
                    if abs(d) < 0.999:
                        continue
                    a2, b2, c2 = (verts[i] for i in tris[tj])
                    q = p - norms[tj] * norms[tj].dot(p - a2)
                    if self.inside_tri(q, a2, b2, c2, norms[tj]):
                        (same if d > 0 else back).add((min(ti, tj), max(ti, tj)))
        return self.describe(same, tri_obj), self.describe(back, tri_obj)

    @staticmethod
    def largest(island_info):
        best = None
        for g, info in island_info.items():
            if best is None or info["size"] > island_info[best]["size"]:
                best = g
        return best

    @staticmethod
    def describe(pairs, tri_obj):
        out = Counter()
        for i, j in pairs:
            a, b = tri_obj[i], tri_obj[j]
            out[a if a == b else f"{a}<->{b}"] += 1
        return [{"where": k, "pairs": v} for k, v in out.most_common(5)]

    def floating(self, verts, tris, isl, island_info, bvh, tol, limit):
        floating = []
        enclosed = []
        if len(island_info) < 2:
            return floating, enclosed
        biggest = self.largest(island_info)
        checked = 0
        direction = Vector((0.137, 0.271, 0.953)).normalized()
        for g, info in island_info.items():
            if g == biggest:
                continue
            checked += 1
            if checked > limit:
                break
            touching = False
            vs = info["verts"]
            step = max(1, len(vs) // 400)
            for vi in vs[::step]:
                for hit in bvh.find_nearest_range(verts[vi], tol):
                    if hit[2] is not None and isl[hit[2]] != g:
                        touching = True
                        break
                if touching:
                    break
            if not touching and info["tris"]:
                sub = BVHTree.FromPolygons(verts, [tris[t] for t in info["tris"]], epsilon=0.0)
                touching = any(isl[j] != g for _, j in sub.overlap(bvh))
            if touching:
                continue
            hits = 0
            p = info["center"].copy()
            for _ in range(64):
                loc, _n, tj, _d = bvh.ray_cast(p, direction)
                if loc is None:
                    break
                if isl[tj] != g:
                    hits += 1
                p = loc + direction * 1e-5
            rec = {"object": info["ob"], "verts": len(vs), "at": [round(v, 4) for v in info["center"]], "mm": round(info["size"] * 1000.0, 1)}
            (enclosed if hits % 2 == 1 else floating).append(rec)
        return floating, enclosed

    def run(self, blend=None, slot="", objects=None, exclude=None, length=0.0, dims=None, dim_tol=0.005, length_tol=0.08,
            max_tris=0, eps=0.001, tol=0.002, merge_dist=1e-4, res=1024, max_materials=3, uv_grid=128, min_feature=0.004,
            max_spatial_tris=120000, no_modifiers=False, allow_floating=False, final=False, strict=False, **_):
        self.errors = []
        self.warnings = []
        self.checks = {c: "pass" for c in self.CHECKS}
        if blend:
            bpy.ops.wm.open_mainfile(filepath=blend)
        if slot and slot not in self.SLOTS:
            raise ValueError(f"unknown slot {slot!r}, use one of {sorted(self.SLOTS)}")
        spec = self.SLOTS.get(slot)
        bpy.context.view_layer.update()
        obs = self.pick(objects, exclude)
        if not obs:
            raise ValueError("no mesh objects to check")
        if any(ob.mode == "EDIT" for ob in obs):
            self.flag("warn", "edit_mode", "an object is in Edit Mode, its mesh data may be stale")

        verts = []
        tris = []
        norms = []
        isl = []
        tri_obj = []
        island_info = {}
        per = {}
        gid_base = 0
        total_tris = 0
        hard_total = edge_total = tiny_total = 0
        for ob in obs:
            bm = self.world_bm(ob, not no_modifiers)
            m = {}
            if not len(bm.faces):
                self.flag("error", "tris", f"{ob.name}: mesh has no faces")
                bm.free()
                continue
            ids, n_isl = self.island_ids(bm)
            m["tris"] = sum(len(f.verts) - 2 for f in bm.faces)
            m["verts"] = len(bm.verts)
            m["islands"] = n_isl
            m["ngons"] = sum(1 for f in bm.faces if len(f.verts) > 4)
            total_tris += m["tris"]
            for s in (ob.scale.x, ob.scale.y, ob.scale.z):
                if abs(s - 1.0) > 1e-4:
                    self.flag("error", "scale", f"{ob.name}: unapplied scale {tuple(round(v, 3) for v in ob.scale)}")
                    break
            if ob.scale.x * ob.scale.y * ob.scale.z < 0:
                self.flag("error", "scale", f"{ob.name}: negative scale flips normals on export")
            if ob.location.length > 1e-5 or max(abs(v) for v in ob.rotation_euler) > 1e-5:
                self.flag("error" if final else "warn", "scale", f"{ob.name}: unapplied location or rotation")
            if not no_modifiers and any(md.type != "ARMATURE" for md in ob.modifiers):
                self.flag("error" if final else "warn", "modifiers", f"{ob.name}: unapplied modifiers {[md.type for md in ob.modifiers if md.type != 'ARMATURE']}")

            co = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
            if not np.isfinite(co).all():
                self.flag("error", "nan", f"{ob.name}: NaN or infinite vertex coordinates")
            counts = Counter(len(e.link_faces) for e in bm.edges)
            m["nonmanifold_edges"] = sum(c for k, c in counts.items() if k > 2)
            m["open_edges"] = counts.get(1, 0)
            m["wire_edges"] = counts.get(0, 0)
            m["loose_verts"] = sum(1 for v in bm.verts if not v.link_edges)
            m["degenerate_faces"] = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
            m["zero_length_edges"] = sum(1 for e in bm.edges if e.calc_length() < 1e-7)
            directed = Counter((l.vert.index, l.link_loop_next.vert.index) for f in bm.faces for l in f.loops)
            m["inconsistent_winding_edges"] = sum(1 for c in directed.values() if c > 1)
            bmc = bm.copy()
            n0 = len(bmc.verts)
            bmesh.ops.remove_doubles(bmc, verts=bmc.verts[:], dist=merge_dist)
            m["duplicate_verts"] = n0 - len(bmc.verts)
            bmc.free()
            hard = 0
            long_edges = 0
            for e in bm.edges:
                if len(e.link_faces) == 2:
                    long_edges += 1
                    if e.calc_face_angle(0.0) > math.radians(60.0):
                        hard += 1
            hard_total += hard
            edge_total += long_edges

            closed = {}
            for e in bm.edges:
                if len(e.link_faces) != 2:
                    closed[ids[e.verts[0].index]] = False
            bt = bm.copy()
            bmesh.ops.triangulate(bt, faces=bt.faces[:])
            bt.verts.ensure_lookup_table()
            vol = Counter()
            ref = {}
            for v in bm.verts:
                ref.setdefault(ids[v.index], v.co.copy())
            base_v = len(verts)
            verts.extend(v.co.copy() for v in bm.verts)
            seen = {}
            for f in bt.faces:
                g = ids[f.verts[0].index]
                a, b, c = (v.co - ref[g] for v in f.verts)
                vol[g] += a.dot(b.cross(c)) / 6.0
                tris.append(tuple(base_v + v.index for v in f.verts))
                norms.append(f.normal.copy())
                isl.append(gid_base + g)
                tri_obj.append(ob.name)
                seen.setdefault(g, []).append(len(tris) - 1)
            bt.free()
            m["inside_out_islands"] = sum(1 for g, tl in seen.items() if closed.get(g, True) and vol[g] < -1e-12)
            groups = {}
            for i, g in enumerate(ids):
                if g in seen:
                    groups.setdefault(g, []).append(i)
            for g, idx in groups.items():
                pts = co[idx]
                lo = pts.min(axis=0)
                hi = pts.max(axis=0)
                size = float(np.linalg.norm(hi - lo))
                island_info[gid_base + g] = {"ob": ob.name, "verts": [base_v + i for i in idx], "center": Vector((lo + hi) * 0.5),
                                             "size": size, "tris": seen[g]}
                if size < min_feature:
                    tiny_total += 1
            gid_base += n_isl

            if m["nonmanifold_edges"] or m["wire_edges"]:
                self.flag("warn", "nonmanifold", f"{ob.name}: edges with 3+ faces {m['nonmanifold_edges']}, wire edges {m['wire_edges']}")
            if m["open_edges"]:
                self.flag("warn", "open_edges", f"{ob.name}: {m['open_edges']} open boundary edges (bakes AO into holes)")
            if m["degenerate_faces"] or m["zero_length_edges"]:
                self.flag("error", "degenerate", f"{ob.name}: zero-area faces {m['degenerate_faces']}, zero-length edges {m['zero_length_edges']} (NaN normals)")
            if m["duplicate_verts"]:
                self.flag("warn", "duplicate_verts", f"{ob.name}: {m['duplicate_verts']} verts within {merge_dist} m (Merge by Distance)")
            if m["loose_verts"] or m["wire_edges"]:
                self.flag("warn", "loose", f"{ob.name}: loose verts {m['loose_verts']}, wire edges {m['wire_edges']}")
            if m["inside_out_islands"]:
                self.flag("error", "inside_out", f"{ob.name}: {m['inside_out_islands']} closed shells with normals pointing inward")
            if m["inconsistent_winding_edges"]:
                self.flag("error", "winding", f"{ob.name}: {m['inconsistent_winding_edges']} edges with inconsistent face winding")

            uv = self.uv_stats(bm, uv_grid, res)
            if uv is None:
                m["uv"] = None
                self.flag("error" if final else "warn", "uv", f"{ob.name}: no UV map")
            else:
                m["uv"] = uv
                if uv["zero_area_faces"]:
                    self.flag("error", "uv", f"{ob.name}: {uv['zero_area_faces']} zero-area UV faces")
                if uv["oob_pct"] > 0:
                    self.flag("error" if final else "warn", "uv", f"{ob.name}: {uv['oob_pct']}% of UVs outside 0-1")
                if uv["overlap_pct"] > 3.0:
                    self.flag("error" if (final and uv["overlap_pct"] > 10.0) else "warn", "uv", f"{ob.name}: {uv['overlap_pct']}% UV overlap (a unique bake needs none)")
                if final and uv["coverage_pct"] < 35.0:
                    self.flag("warn", "uv", f"{ob.name}: UV coverage {uv['coverage_pct']}% wastes texture area")
                if uv.get("texel_spread", 0.0) > 3.0:
                    self.flag("warn", "uv", f"{ob.name}: texel density spread {uv['texel_spread']}x (keep within 3x)")
            m["materials"] = self.material_stats(ob, bm, max_materials, final)
            per[ob.name] = m
            bm.free()

        if not per:
            raise ValueError("no mesh with faces to check")

        allco = np.array([v[:] for v in verts], dtype=np.float64)
        lo = allco.min(axis=0)
        hi = allco.max(axis=0)
        dim = hi - lo
        longest = float(dim.max())
        sane_lo, sane_hi = (0.01, 2.5) if spec else (0.005, 12.0)
        if not sane_lo <= longest <= sane_hi:
            self.flag("error" if spec else "warn", "dims", f"longest dimension {longest:.4f} m, check units and scale")
        if spec and spec["box"]:
            for axis, name in enumerate("XYZ"):
                e0, e1 = spec["box"][axis]
                out = max(e0 - lo[axis], hi[axis] - e1, 0.0)
                if out > dim_tol:
                    self.flag("warn", "dims", f"{name} {lo[axis]:.3f}..{hi[axis]:.3f} leaves slot {e0}..{e1} by {out * 1000:.0f} mm")
            c0, c1 = spec["cap"]
            if lo[2] < c0 or hi[2] > c1:
                self.flag("error", "dims", f"Z {lo[2]:.3f}..{hi[2]:.3f} exceeds the slot ceiling {c0}..{c1}")
            if "xlen" in spec and not spec["xlen"][0] <= dim[0] <= spec["xlen"][1]:
                self.flag("error", "dims", f"gun length on X {dim[0]:.3f} m outside {spec['xlen']}")
        if length and abs(longest - length) > length * length_tol:
            self.flag("error", "dims", f"longest dimension {longest:.4f} m, expected {length} m +-{length_tol * 100:.0f}%")
        if dims:
            for axis, name in enumerate("XYZ"):
                if dims[axis] > 0 and abs(dim[axis] - dims[axis]) > max(dim_tol, dims[axis] * length_tol):
                    self.flag("error", "dims", f"{name} size {dim[axis]:.4f} m, expected {dims[axis]} m")

        budget = (0, 0, 0)
        if spec:
            budget = spec["tris"]
        if max_tris:
            budget = (budget[0], max_tris, max_tris)
        if budget[2]:
            if total_tris > budget[2]:
                self.flag("error", "tris", f"{total_tris} tris over the hard cap {budget[2]}")
            elif total_tris > budget[1]:
                self.flag("warn", "tris", f"{total_tris} tris over the target {budget[1]} (cap {budget[2]})")

        if tiny_total:
            self.flag("warn", "tiny", f"{tiny_total} separate parts smaller than {min_feature * 1000:.0f} mm vanish in mips, make them a decal or delete")
        if edge_total > 200 and hard_total / edge_total > 0.35:
            self.flag("warn", "hard_edges", f"{round(100.0 * hard_total / edge_total)}% of edges are sharper than 60 deg, bevel them for rim highlights")

        zf = []
        back = []
        floats = []
        enclosed = []
        if len(tris) > max_spatial_tris:
            self.flag("warn", "zfight", f"{len(tris)} tris over {max_spatial_tris}, z-fighting and floating checks skipped")
            self.checks["floating"] = "skip"
        else:
            bvh = BVHTree.FromPolygons(verts, tris, epsilon=0.0)
            zf, back = self.zfight(verts, tris, norms, isl, tri_obj, bvh, eps)
            for z in zf:
                self.flag("error", "zfight", f"{z['where']}: {z['pairs']} overlapping coplanar triangle pairs closer than {eps * 1000:.1f} mm")
            for z in back:
                self.flag("warn", "zfight", f"hidden back-to-back faces {z['where']}: {z['pairs']} pairs, delete them")
            floats, enclosed = self.floating(verts, tris, isl, island_info, bvh, tol, 400)
            for f in floats:
                self.flag("warn" if allow_floating else "error", "floating", f"part in {f['object']} ({f['verts']} verts, {f['mm']} mm) touches nothing at {f['at']}")
            if enclosed:
                self.flag("warn", "floating", f"{len(enclosed)} parts fully inside another, not touching: {[e['object'] for e in enclosed][:5]}")

        ok = not self.errors and not (strict and self.warnings)
        return {
            "ok": True,
            "pass": ok,
            "slot": slot,
            "stage": "final" if final else "pre",
            "tris": total_tris,
            "budget": list(budget),
            "dims": [round(float(v), 4) for v in dim],
            "min": [round(float(v), 4) for v in lo],
            "max": [round(float(v), 4) for v in hi],
            "islands": len(island_info),
            "errors": self.errors,
            "warnings": self.warnings,
            "checks": self.checks,
            "objects": per,
        }


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--" not in sys.argv and "--blend" in sys.argv:
        raise SystemExit("qa_weapon: put -- before the options, or the default scene is judged instead of the model")
    p = argparse.ArgumentParser(description="weapon-forge numeric QA gate")
    p.add_argument("--blend", default=None)
    p.add_argument("--slot", default="", choices=[""] + sorted(QaWeapon.SLOTS))
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--exclude", default=None)
    p.add_argument("--length", type=float, default=0.0)
    p.add_argument("--dims", type=float, nargs=3, default=None)
    p.add_argument("--dim-tol", type=float, default=0.005)
    p.add_argument("--length-tol", type=float, default=0.08)
    p.add_argument("--max-tris", type=int, default=0)
    p.add_argument("--eps", type=float, default=0.001)
    p.add_argument("--tol", type=float, default=0.002)
    p.add_argument("--merge-dist", type=float, default=1e-4)
    p.add_argument("--res", type=int, default=1024)
    p.add_argument("--max-materials", type=int, default=3)
    p.add_argument("--uv-grid", type=int, default=128)
    p.add_argument("--min-feature", type=float, default=0.004)
    p.add_argument("--max-spatial-tris", type=int, default=120000)
    p.add_argument("--no-modifiers", action="store_true")
    p.add_argument("--allow-floating", action="store_true")
    p.add_argument("--final", action="store_true")
    p.add_argument("--strict", action="store_true")
    p.add_argument("--json", dest="json_out", default=None)
    args = p.parse_args(argv)
    try:
        data = QaWeapon().run(**vars(args))
    except Exception as e:
        data = {"ok": False, "pass": False, "error": f"{type(e).__name__}: {e}"}
    line = json.dumps(data, separators=(",", ":"), default=str)
    print(MARK + line, flush=True)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            fh.write(line)
    if not data.get("pass"):
        sys.exit(1)


if __name__ == "__main__":
    main()
