"""compare two carsurvey JSON entries (reference vs ours) and print the differences that matter.

usage: python -I survey_diff.py <ref.json> <ours.json> [--ref-index N] [--ours-index N]
Exit 0 when nothing structural differs.
"""
import json
import os
import sys


def load(p, i):
    d = json.load(open(p, encoding="utf-8"))
    return d[i] if isinstance(d, list) else d


def main():
    if len(sys.argv) < 3 or sys.argv[1] in ('-h', '--help'):
        sys.exit(__doc__ if sys.argv[1:2] in (['-h'], ['--help']) else 'usage: see %s --help' % os.path.basename(__file__))
    a = sys.argv[1:]
    ri = int(a[a.index("--ref-index") + 1]) if "--ref-index" in a else 0
    oi = int(a[a.index("--ours-index") + 1]) if "--ours-index" in a else 0
    R, O = load(a[0], ri), load(a[1], oi)
    diffs = []
    rb = {b["name"]: b for b in R["bones"]}
    ob = {b["name"]: b for b in O["bones"]}
    for n in rb:
        if n not in ob:
            diffs.append("bone missing: %s" % n)
        elif rb[n]["tag"] != ob[n]["tag"]:
            diffs.append("bone tag %s: %s -> %s" % (n, rb[n]["tag"], ob[n]["tag"]))
        elif rb[n]["flags"] != ob[n]["flags"]:
            diffs.append("bone flags %s: %s -> %s" % (n, rb[n]["flags"], ob[n]["flags"]))
        elif max(abs(x - y) for x, y in zip(rb[n]["t"], ob[n]["t"])) > 1e-3:
            diffs.append("bone pos %s: %s -> %s" % (n, rb[n]["t"], ob[n]["t"]))
    for n in ob:
        if n not in rb:
            diffs.append("bone added: %s" % n)
    rj = {(j["kind"], str(j["bone"])): j for j in R["joints"]}
    oj = {(j["kind"], str(j["bone"])): j for j in O["joints"]}
    for k in set(rj) | set(oj):
        if k not in oj or k not in rj or rj[k]["min"] != oj[k]["min"] or rj[k]["max"] != oj[k]["max"]:
            diffs.append("joint %s: %s -> %s" % (k, rj.get(k), oj.get(k)))
    for k in R["lods"]:
        if R["lods"][k]["tris"] != O["lods"].get(k, {}).get("tris"):
            diffs.append("lod %s tris: %s -> %s" % (k, R["lods"][k]["tris"], O["lods"].get(k, {}).get("tris")))
    rs = sorted(s["name"] for s in R["shaders"])
    os_ = sorted(s["name"] for s in O["shaders"])
    if rs != os_:
        diffs.append("shaders: %s -> %s" % (rs, os_))
    rg = [(g["Name"], round(g["Mass"] or 0, 2)) for g in R["groups"]]
    og = [(g["Name"], round(g["Mass"] or 0, 2)) for g in O["groups"]]
    if sorted(rg) != sorted(og):
        diffs.append("groups: only ref %s / only ours %s" % (sorted(set(rg) - set(og)), sorted(set(og) - set(rg))))
    rc = sorted((str(c["bone"]), c["bound"], c["drawable_geoms"] > 0) for c in R["children"])
    oc = sorted((str(c["bone"]), c["bound"], c["drawable_geoms"] > 0) for c in O["children"])
    if rc != oc:
        diffs.append("children: only ref %s / only ours %s" % (sorted(set(rc) - set(oc)), sorted(set(oc) - set(rc))))
    if len(R["glass_windows"]) != len(O["glass_windows"]):
        diffs.append("glass windows: %d -> %d" % (len(R["glass_windows"]), len(O["glass_windows"])))
    if abs((R["archetype"]["mass"] or 0) - (O["archetype"]["mass"] or 0)) > 1:
        diffs.append("archetype mass: %s -> %s" % (R["archetype"]["mass"], O["archetype"]["mass"]))
    for d in diffs:
        print("DIFF", d)
    print("DIFFS", len(diffs))
    return 0 if not diffs else 1


if __name__ == "__main__":
    sys.exit(main())
