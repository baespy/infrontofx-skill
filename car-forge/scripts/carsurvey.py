"""survey GTA V vehicle fragments from CodeWalker XML (<car>.yft.xml, written by CodeWalker).

Facts per car: skeleton (bone name, tag, flags, parent), joint rotation limits, shaders (real names through a joaat
reverse map of Sollumz's Shaders.xml), textures per sampler, LOD geometry/vertex/triangle counts, physics groups and
children (bone, masses, damaged drawables), composite bound children by type, vehicle glass windows, lights.

usage: python -I carsurvey.py <out.json> <car.yft.xml> [...]
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET


def joaat(s):
    h = 0
    for ch in s.lower().encode():
        h = (h + ch) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


SHADERS_XML = os.path.join(os.environ.get("APPDATA", ""), "Blender Foundation", "Blender", "5.1", "config", "sollumz",
                           "data", "lib", "python3.13", "site-packages", "szio", "gta5", "Shaders.xml")


def shader_names():
    names = {}
    try:
        txt = open(SHADERS_XML, encoding="utf-8").read()
    except OSError:
        return names
    for n in set(re.findall(r"<Name>([a-z0-9_]+)</Name>", txt)) | set(re.findall(r"<Item>([a-z0-9_]+\.sps)</Item>", txt)):
        names["hash_%08X" % joaat(n)] = n
        if not n.endswith(".sps"):
            names["hash_%08X" % joaat(n + ".sps")] = n + ".sps"
    return names


SH = shader_names()


def nm(s):
    return SH.get(s, s) if s else s


def v(e, key, attr="value", cast=float):
    x = e.find(key)
    if x is None:
        return None
    a = x.get(attr)
    return cast(a) if a is not None else (x.text or "").strip()


def geo_stats(geos):
    out = []
    for g in geos:
        si = int(g.find("ShaderIndex").get("value"))
        ib = (g.findtext("IndexBuffer/Data") or "").split()
        layout = [c.tag for c in g.find("VertexBuffer/Layout")] if g.find("VertexBuffer/Layout") is not None else []
        vd = (g.findtext("VertexBuffer/Data") or g.findtext("VertexBuffer/Data2") or "").strip().count("\n") + 1
        out.append({"shader": si, "tris": len(ib) // 3, "verts": vd, "layout": layout})
    return out


def survey(path):
    r = ET.parse(path).getroot()
    D = r.find("Drawable")
    car = {"file": os.path.basename(path), "name": r.findtext("Name")}
    bones = []
    for b in D.findall("Skeleton/Bones/Item"):
        bones.append({"name": b.findtext("Name"), "tag": int(b.find("Tag").get("value")),
                      "index": int(b.find("Index").get("value")), "parent": int(b.find("ParentIndex").get("value")),
                      "flags": (b.findtext("Flags") or "").strip(),
                      "t": [round(float(b.find("Translation").get(k)), 4) for k in "xyz"]})
    car["bones"] = bones
    tag2name = {b["tag"]: b["name"] for b in bones}
    car["joints"] = []
    for kind in ("RotationLimits", "TranslationLimits"):
        for j in D.findall("Joints/%s/Item" % kind):
            bid = int(j.find("BoneId").get("value"))
            car["joints"].append({"kind": kind, "bone": tag2name.get(bid, bid),
                                  "min": [round(float(j.find("Min").get(k)), 4) for k in "xyz"],
                                  "max": [round(float(j.find("Max").get(k)), 4) for k in "xyz"]})
    shaders = []
    for s in D.findall("ShaderGroup/Shaders/Item"):
        tex = {p.get("name"): p.findtext("Name") for p in s.findall("Parameters/Item") if p.get("type") == "Texture"}
        shaders.append({"name": nm(s.findtext("Name")), "file": nm(s.findtext("FileName")),
                        "bucket": int(s.find("RenderBucket").get("value")), "tex": tex})
    car["shaders"] = shaders
    car["embedded_textures"] = [t.findtext("Name") for t in D.findall("ShaderGroup/TextureDictionary/Item")]
    car["lod_dist"] = {k: v(D, "LodDist" + k) for k in ("High", "Med", "Low", "Vlow")}
    lods = {}
    for k in ("High", "Medium", "Low", "VeryLow"):
        models = D.findall("DrawableModels%s/Item" % k)
        gs = [g for m in models for g in m.findall("Geometries/Item")]
        st = geo_stats(gs)
        lods[k] = {"models": len(models), "geometries": len(gs), "tris": sum(x["tris"] for x in st),
                   "verts": sum(x["verts"] for x in st),
                   "by_shader": {}}
        for x in st:
            sn = shaders[x["shader"]]["name"] if x["shader"] < len(shaders) else x["shader"]
            d = lods[k]["by_shader"].setdefault(sn, {"tris": 0, "layout": x["layout"]})
            d["tris"] += x["tris"]
    car["lods"] = lods
    P = r.find("Physics/LOD1")
    groups = []
    for g in P.findall("Groups/Item"):
        groups.append({k: g.findtext("Name") if k == "Name" else v(g, k) for k in
                       ("Name", "ParentIndex", "GlassWindowIndex", "GlassFlags", "Strength", "Mass", "MinDamageForce",
                        "DamageHealth", "LatchStrength", "JointStiffness", "MinSoftAngle1", "MaxSoftAngle1",
                        "RestoringStrength")})
    car["groups"] = groups
    bound_children = P.findall("Archetype/Bounds/Children/Item")
    children = []
    for i, c in enumerate(P.findall("Children/Item")):
        tag = int(c.find("BoneTag").get("value"))
        dr = c.find("Drawable")
        dgeos = len(dr.findall("DrawableModelsHigh/Item/Geometries/Item")) if dr is not None else 0
        dmg = c.find("Drawable2")
        bc = bound_children[i] if i < len(bound_children) else None
        children.append({"group": int(c.find("GroupIndex").get("value")), "bone": tag2name.get(tag, tag),
                         "mass": v(c, "PristineMass"), "damaged_mass": v(c, "DamagedMass"),
                         "drawable_geoms": dgeos, "damaged_drawable": dmg is not None,
                         "bound": bc.get("type") if bc is not None else None,
                         "bound_material": int(bc.find("MaterialIndex").get("value")) if bc is not None and bc.find("MaterialIndex") is not None else None})
    car["children"] = children
    car["archetype"] = {"mass": v(P, "Archetype/Mass"), "inertia": [float(P.find("Archetype/InertiaTensor").get(k)) for k in "xyz"]}
    car["position_offset"] = [float(P.find("PositionOffset").get(k)) for k in "xyz"]
    wins = r.findall("VehicleGlassWindows/Window")
    car["glass_windows"] = [{"item": int(w.find("ItemID").get("value")),
                             "tiling": v(w, "CracksTextureTiling")} for w in wins]
    car["lights"] = len(r.findall("Lights/Item"))
    car["fragment"] = {k: v(r, k) for k in ("GravityFactor", "BuoyancyFactor", "UnknownC0", "UnknownC4")}
    return car


def main():
    if len(sys.argv) < 3 or sys.argv[1] in ('-h', '--help'):
        sys.exit(__doc__ if sys.argv[1:2] in (['-h'], ['--help']) else 'usage: see %s --help' % os.path.basename(__file__))
    out = sys.argv[1]
    cars = [survey(p) for p in sys.argv[2:]]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(cars, f, indent=1)
    for c in cars:
        print(c["file"], "bones", len(c["bones"]), "shaders", len(c["shaders"]),
              "tris", {k: x["tris"] for k, x in c["lods"].items()}, "groups", len(c["groups"]),
              "children", len(c["children"]), "windows", len(c["glass_windows"]), "lights", c["lights"])


if __name__ == "__main__":
    main()
