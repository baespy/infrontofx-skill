"""compare fragment link attachments (Physics/LOD1/Transforms, translation part) of two .yft.xml files.
Doors, bonnet and boot are articulated links: their attachment = bound position minus the link's centre of gravity.

usage: python -I link_check.py <ref.yft.xml> <ours.yft.xml> [--tol 0.01]
"""
import os
import sys
import xml.etree.ElementTree as ET


def load(p):
    r = ET.parse(p).getroot()
    bones = {int(b.find("Tag").get("value")): b.findtext("Name") for b in r.findall("Drawable/Skeleton/Bones/Item")}
    P = r.find("Physics/LOD1")
    tr = []
    for t in P.findall("Transforms/Item"):
        rows = [[float(x) for x in ln.split()] for ln in (t.text or "").strip().splitlines() if ln.strip()]
        tr.append(rows[3][:3] if len(rows) >= 4 else None)
    ch = [bones.get(int(c.find("BoneTag").get("value")), "?") for c in P.findall("Children/Item")]
    return dict(zip(ch, tr))


def main():
    if len(sys.argv) < 3 or sys.argv[1] in ('-h', '--help'):
        sys.exit(__doc__ if sys.argv[1:2] in (['-h'], ['--help']) else 'usage: see %s --help' % os.path.basename(__file__))
    a = sys.argv[1:]
    tol = float(a[a.index("--tol") + 1]) if "--tol" in a else 0.01
    R, O = load(a[0]), load(a[1])
    bad = 0
    for n in R:
        if n not in O or R[n] is None or O[n] is None:
            continue
        d = max(abs(x - y) for x, y in zip(R[n], O[n]))
        flag = d > tol
        bad += flag
        if flag or n.startswith(("door", "bonnet", "boot")):
            print("%-14s ref %s ours %s diff %.3f%s" % (n, [round(x, 3) for x in R[n]], [round(x, 3) for x in O[n]], d, "  BAD" if flag else ""))
    print("LINK_DIFFS", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
