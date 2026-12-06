"""map-forge: vertical raycast QA against static .ybn collision (floor Z, prop seating, walk grid).

Run with Blender 4.2.3 (WITHOUT --factory-startup so Sollumz + PyMateria load):
  blender.exe -b -P probe_floor.py -- --ybn <file.ybn|stream_dir> [--points points.json] [--ymap file.ymap]
                                      [--grid x0,y0,x1,y1,step --zlo Z --zhi Z] [--json out.json]

points.json: [{"name": "warp", "x": -300.0, "y": -900.0, "z": 30.26, "offset": 0.0, "tol": 0.02}, ...]
  z is the world Z the script uses; offset is how far above the floor it is meant to sit (1.0 for script
  coords placed at floor + 1.0); tol is the allowed |z - offset - floorZ| in metres.
"""

import argparse
import json
import os
import sys

import numpy as np


def _to_idx(x):
    if isinstance(x, (int, np.integer)):
        return int(x)
    for a in ("index", "vertex_index", "value"):
        if hasattr(x, a):
            return int(getattr(x, a))
    return int(x)


def _vert_xyz(v):
    p = getattr(v, "position", v)
    if hasattr(p, "x"):
        return [float(p.x), float(p.y), float(p.z)]
    return [float(p[0]), float(p[1]), float(p[2])]


def _apply_matrix(verts, mat):
    m = np.array([[mat[r][c] for c in range(4)] for r in range(4)], dtype=np.float64)
    if np.linalg.norm(m[:3, 3]) > 1.0 and np.linalg.norm(m[3, :3]) < 1e-3:
        return (verts @ m[:3, :3].T) + m[:3, 3]
    return (verts @ m[:3, :3]) + m[3, :3]


def load_ybn_tris(paths):
    import pymateria.gta5 as pmg

    tris = []

    def walk(bound, mat=None):
        children = getattr(bound, "bounds", None)
        if children:
            for ch in children:
                walk(ch.bound, getattr(ch, "matrix", None))
            return
        if not (hasattr(bound, "primitives") and hasattr(bound, "vertices") and len(bound.vertices) > 0):
            return
        gc = getattr(bound, "geometry_center", None)
        off = np.array([gc.x, gc.y, gc.z], dtype=np.float64) if gc is not None else np.zeros(3)
        verts = np.array([_vert_xyz(v) for v in bound.vertices], dtype=np.float64) + off
        if mat is not None:
            verts = _apply_matrix(verts, mat)
        for pr in bound.primitives:
            idxs = list(pr.indices) if hasattr(pr, "indices") else (list(pr.vertices) if hasattr(pr, "vertices") else None)
            if idxs and len(idxs) == 3:
                tris.append([verts[_to_idx(idxs[0])], verts[_to_idx(idxs[1])], verts[_to_idx(idxs[2])]])

    for p in paths:
        walk(pmg.Bound.import_rsc(p).result)
    if not tris:
        return np.zeros((0, 3, 3), dtype=np.float64)
    return np.array(tris, dtype=np.float64)


class FloorProbe:
    def __init__(self, tris):
        self.tris = tris
        self.lo = tris.min(axis=1) if len(tris) else np.zeros((0, 3))
        self.hi = tris.max(axis=1) if len(tris) else np.zeros((0, 3))

    def hits(self, x, y, z_lo, z_hi):
        if not len(self.tris):
            return []
        sel = (self.lo[:, 0] <= x) & (self.hi[:, 0] >= x) & (self.lo[:, 1] <= y) & (self.hi[:, 1] >= y)
        sel &= (self.hi[:, 2] >= z_lo) & (self.lo[:, 2] <= z_hi)
        t = self.tris[sel]
        if not len(t):
            return []
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        v0x, v0y = b[:, 0] - a[:, 0], b[:, 1] - a[:, 1]
        v1x, v1y = c[:, 0] - a[:, 0], c[:, 1] - a[:, 1]
        den = v0x * v1y - v1x * v0y
        ok = np.abs(den) > 1e-10
        den = np.where(ok, den, 1.0)
        px, py = x - a[:, 0], y - a[:, 1]
        u = (px * v1y - v1x * py) / den
        v = (v0x * py - px * v0y) / den
        inside = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
        z = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
        z = z[inside & (z >= z_lo) & (z <= z_hi)]
        return sorted(float(q) for q in z)

    def floor(self, x, y, z_ref, below=2.0, above=1.5):
        hs = self.hits(x, y, z_ref - below, z_ref + 12.0)
        floors = [h for h in hs if h <= z_ref + above]
        ceils = [h for h in hs if h > z_ref + above]
        return (max(floors) if floors else None), (min(ceils) if ceils else None)


def _ybn_paths(arg):
    out = []
    for item in arg:
        if os.path.isdir(item):
            out += [os.path.join(item, f) for f in sorted(os.listdir(item)) if f.lower().endswith(".ybn")]
        else:
            out.append(item)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Vertical raycast QA against static .ybn collision")
    ap.add_argument("--ybn", nargs="+", required=True, help=".ybn files or folders holding them")
    ap.add_argument("--points", default="", help="JSON list of script/warp points to check against the floor")
    ap.add_argument("--ymap", nargs="*", default=[], help=".ymap files whose entities must sit on the floor")
    ap.add_argument("--float-tol", type=float, default=0.10, help="entity origin above floor counted as REAL_FLOAT (m)")
    ap.add_argument("--sink-tol", type=float, default=0.25, help="entity origin below floor reported as SUNK warning (m)")
    ap.add_argument("--min-z", type=float, default=-100.0, help="skip entities below this Z (sunk vanilla overrides)")
    ap.add_argument("--grid", default="", help="x0,y0,x1,y1,step world rectangle for a walk-coverage scan")
    ap.add_argument("--zlo", type=float, default=-1000.0, help="lowest Z that counts as walkable floor in --grid")
    ap.add_argument("--zhi", type=float, default=2000.0, help="highest Z that counts as walkable floor in --grid")
    ap.add_argument("--json", dest="json_out", default="", help="optional JSON report path")
    args = ap.parse_args(argv)

    paths = _ybn_paths(args.ybn)
    probe = FloorProbe(load_ybn_tris(paths))
    print(f"PROBE_LOAD ybn={len(paths)} tris={len(probe.tris)}", flush=True)
    fails, warns = [], []
    report = {"points": [], "entities": {}, "grid": {}}

    if args.points:
        with open(args.points, "r", encoding="utf-8") as f:
            pts = json.load(f)
        for p in pts:
            off = float(p.get("offset", 0.0))
            tol = float(p.get("tol", 0.02))
            target = float(p["z"]) - off
            fz, cz = probe.floor(float(p["x"]), float(p["y"]), target)
            row = {"name": p.get("name", ""), "floor_z": fz, "ceil_z": cz}
            if fz is None:
                fails.append(f"POINT {row['name']}: NO_FLOOR under ({p['x']}, {p['y']})")
            else:
                row["dz_mm"] = round((target - fz) * 1000.0, 1)
                if abs(target - fz) > tol:
                    fails.append(f"POINT {row['name']}: floor {fz:.3f} vs expected {target:.3f} (dz {row['dz_mm']} mm > {tol * 1000:.0f} mm)")
                if cz is not None and cz - fz < 2.1:
                    warns.append(f"POINT {row['name']}: headroom {cz - fz:.2f} m under ceiling")
            report["points"].append(row)
            print(f"POINT {row['name']:<20} floorZ={fz} dz_mm={row.get('dz_mm')} ceilZ={cz}", flush=True)

    if args.ymap:
        import pymateria.gta5 as pmg

        checked = no_floor = real_float = sunk = 0
        max_gap = 0.0
        for ym in args.ymap:
            md = pmg.MapData.import_rsc(ym).result
            for e in md.entities:
                x, y, z = float(e.position.x), float(e.position.y), float(e.position.z)
                if z < args.min_z:
                    continue
                checked += 1
                name = getattr(e.archetype_name, "string", None) or str(e.archetype_name)
                fz, _ = probe.floor(x, y, z, below=2.0, above=0.6)
                if fz is None:
                    no_floor += 1
                    fails.append(f"ENTITY {os.path.basename(ym)} {name} ({x:.2f}, {y:.2f}, {z:.2f}): NO_FLOOR")
                    continue
                gap = z - fz
                max_gap = max(max_gap, abs(gap))
                if gap > args.float_tol:
                    real_float += 1
                    fails.append(f"ENTITY {os.path.basename(ym)} {name}: floats {gap * 1000:.0f} mm above floor")
                elif -gap > args.sink_tol:
                    sunk += 1
                    warns.append(f"ENTITY {os.path.basename(ym)} {name}: sunk {-gap * 1000:.0f} mm below floor")
        report["entities"] = {"checked": checked, "no_floor": no_floor, "real_float": real_float, "sunk": sunk, "max_abs_gap_mm": round(max_gap * 1000.0, 1)}
        print(f"PROPS checked={checked} NO_FLOOR={no_floor} REAL_FLOAT={real_float} SUNK={sunk} max_abs_gap={max_gap * 1000:.1f}mm", flush=True)

    if args.grid:
        x0, y0, x1, y1, step = [float(v) for v in args.grid.split(",")]
        total = holes = 0
        samples = []
        xs = np.arange(min(x0, x1), max(x0, x1) + 1e-6, step)
        ys = np.arange(min(y0, y1), max(y0, y1) + 1e-6, step)
        for gx in xs:
            for gy in ys:
                total += 1
                if not probe.hits(float(gx), float(gy), args.zlo, args.zhi):
                    holes += 1
                    if len(samples) < 12:
                        samples.append(f"({gx:.1f},{gy:.1f})")
        report["grid"] = {"points": total, "holes": holes, "samples": samples}
        print(f"WALK_GRID points={total} holes={holes} {' '.join(samples)}", flush=True)
        if holes:
            fails.append(f"WALK_GRID {holes}/{total} points have no floor between Z {args.zlo} and {args.zhi}")

    for w in warns:
        print("WARN " + w, flush=True)
    for fl in fails:
        print("FAIL " + fl, flush=True)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump({"fails": fails, "warns": warns, **report}, f, indent=2, ensure_ascii=False)
    if fails:
        print(f"PROBE_FAIL fail={len(fails)} warn={len(warns)}", flush=True)
        os._exit(1)
    print(f"PROBE_PASS fail=0 warn={len(warns)}", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
