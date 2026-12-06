"""prop-forge: stamp collision material + flags on every bound of an exported native .ydr, then verify by round-trip.

Run WITHOUT --factory-startup so Sollumz's PyMateria and szio load:
  blender -b -t 4 -P patch_bounds.py -- --ydr stream/<id>.ydr [--material CARPET_SOLID] [--flags NO_DECAL,NO_PTFX,NOT_COVER] [--rules rules.json]

rules.json is a list checked top to bottom, first match wins, unmatched bounds use --material/--flags:
  [{"when": {"z_max": 0.5}, "material": "CARPET_SOLID", "flags": ["NO_DECAL", "NO_PTFX", "NOT_COVER"]},
   {"when": {"abs_x_min": 0.5}, "material": "CARPET_SOLID", "flags": ["NO_DECAL", "NO_PTFX", "NOT_CLIMBABLE", "NOT_COVER"]},
   {"when": {}, "material": "CLOTH", "flags": ["NO_DECAL", "NO_PTFX", "NOT_CLIMBABLE", "NOT_COVER", "NO_CAM_COLLISION"]}]
"when" keys test the bound centre: z_min, z_max, abs_x_min, abs_x_max, abs_y_min, abs_y_max, index.
"""

import argparse
import json
import sys

import numpy as np
import pymateria.gta5 as pmg
import pymateria.gta5.gen8 as pmg8
import szio.gta5 as szg

MATERIALS = {
    "PLASTIC": 86,
    "CARPET_SOLID": 97,
    "CLOTH": 100,
    "FOAM": 106,
}


def material_index(value):
    if isinstance(value, int) or str(value).isdigit():
        return int(value)
    key = str(value).upper()
    if key not in MATERIALS:
        raise SystemExit(f"unknown material {value}; use an index or one of {sorted(MATERIALS)}")
    return MATERIALS[key]


def flag_bits(names):
    F = szg.CollisionMaterialFlags
    bits = F(0)
    for name in names:
        bits |= getattr(F, name.strip().upper())
    return bits


def matches(when, idx, loc):
    x, y, z = abs(float(loc.x)), abs(float(loc.y)), float(loc.z)
    tests = {
        "index": lambda v: idx == int(v),
        "z_min": lambda v: z >= v,
        "z_max": lambda v: z < v,
        "abs_x_min": lambda v: x > v,
        "abs_x_max": lambda v: x <= v,
        "abs_y_min": lambda v: y > v,
        "abs_y_max": lambda v: y <= v,
    }
    return all(tests[k](v) for k, v in when.items())


def pack(mat_idx, flags):
    return int(
        szg.CollisionMaterial(
            material_index=mat_idx,
            material_color_index=0,
            procedural_id=0,
            room_id=0,
            ped_density=0,
            material_flags=flags,
        ).to_packed()
    )


def snapshot(d):
    lod = d.lods[pmg.LodType.HIGH]
    geoms = []
    for m in lod.models:
        for g in m.geometries:
            buf = g.vb.buffer
            names = set(buf.dtype.names or ())
            uv = float(np.ptp(buf["TEXTURE0"])) if "TEXTURE0" in names else 0.0
            geoms.append({"fvf": sorted(names), "uv_span": round(uv, 4)})
    td = d.shader_group.texture_dictionary
    tex = {t.name: f"{t.width}x{t.height}" for t in td.textures.values()} if td else {}
    return geoms, tex


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--ydr", required=True)
    ap.add_argument("--material", default="CARPET_SOLID")
    ap.add_argument("--flags", default="NO_DECAL,NO_PTFX,NOT_COVER")
    ap.add_argument("--rules", default="")
    args = ap.parse_args(argv)

    rules = json.load(open(args.rules, encoding="utf-8")) if args.rules else []
    fallback = (material_index(args.material), flag_bits([f for f in args.flags.split(",") if f]))

    d = pmg8.Drawable.import_rsc(args.ydr).result
    if d.bound is None or not getattr(d.bound, "bounds", None):
        raise SystemExit("no composite bounds in " + args.ydr)
    geoms_before, tex_before = snapshot(d)

    expected = []
    for idx, elem in enumerate(d.bound.bounds):
        loc = elem.matrix.col3
        mat_idx, flags = fallback
        for rule in rules:
            if matches(rule.get("when", {}), idx, loc):
                mat_idx, flags = material_index(rule["material"]), flag_bits(rule.get("flags", []))
                break
        packed = pack(mat_idx, flags)
        try:
            elem.bound.material_id_packed = packed
        except Exception:
            pass
        for prim in elem.bound.primitives:
            prim.material_id = packed
        expected.append(packed)

    pmg8.Drawable.export_rsc(d, args.ydr)

    d2 = pmg8.Drawable.import_rsc(args.ydr).result
    report = []
    for idx, (packed, elem) in enumerate(zip(expected, d2.bound.bounds)):
        got = {int(p.material_id) for p in elem.bound.primitives}
        if got != {packed}:
            raise SystemExit(f"bound[{idx}] round-trip mismatch {[hex(v) for v in got]} != {hex(packed)}")
        loc = elem.matrix.col3
        bb = elem.bound.bounding_box
        cm = szg.CollisionMaterial.from_packed(packed)
        report.append({
            "idx": idx,
            "loc": [round(float(loc.x), 3), round(float(loc.y), 3), round(float(loc.z), 3)],
            "size": [round(float(bb.max.x - bb.min.x), 3), round(float(bb.max.y - bb.min.y), 3), round(float(bb.max.z - bb.min.z), 3)],
            "material": int(cm.material_index),
            "flags": hex(int(cm.material_flags)),
            "packed": hex(packed),
        })

    geoms_after, tex_after = snapshot(d2)
    if geoms_after != geoms_before or tex_after != tex_before:
        raise SystemExit("geometry or embedded textures changed during patch")
    if any("TEXTURE0" not in g["fvf"] or g["uv_span"] < 1e-4 for g in geoms_after):
        raise SystemExit("a geometry lost TEXTURE0 or has collapsed UVs")

    print("PATCH_BOUNDS_OK " + json.dumps({"ydr": args.ydr, "textures": tex_after, "bounds": report}), flush=True)


if __name__ == "__main__":
    main()
