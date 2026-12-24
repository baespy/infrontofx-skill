"""split big geometries in a CodeWalker .yft.xml / .ydr.xml so none holds more than --limit vertices.

python -I cwxml_split.py <in.xml> <out.xml> [--limit 5000]

Why: Sollumz writes one geometry per shader per model, and a car is one skinned model, so the paint geometry of a
whole car reached 15,645 vertices; its buffer needed a "head16" page which new resource files should not need.
Game cars never have it: the largest geometry in sultan_hi/adder_hi/comet2_hi is 5,955 / 5,039 / 5,039 vertices
(several cars stop at exactly 5,039, so Rockstar's exporter splits there). Triangles are taken in order and a new
geometry starts when the next one would pass the limit; each chunk keeps the shader, bone ids and layout and gets
its own bounding box. Then rebuild the binary with CodeWalker (cw.ps1 frombin).
"""
import argparse
import re

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("dst")
ap.add_argument("--limit", type=int, default=5000)
a = ap.parse_args()
x = open(a.src, encoding="utf-8").read()
stats = {"split": 0, "made": 0, "max_before": 0, "max_after": 0}

GEOM = re.compile(r"(?s)(?P<ind>[ \t]*)<Item>\s*<ShaderIndex value=\"\d+\" />.*?<IndexBuffer>.*?</IndexBuffer>\s*</Item>")


def fmt_bb(tag, v):
    return '<%s x="%s" y="%s" z="%s" />' % (tag, repr(v[0]), repr(v[1]), repr(v[2]))


def split(m):
    g = m.group(0)
    ind = m.group("ind")
    dm = re.search(r"(?s)(<VertexBuffer>.*?<Data\d?>)(.*?)(</Data\d?>)", g)
    lines = [ln.strip() for ln in dm.group(2).strip().splitlines() if ln.strip()]
    stats["max_before"] = max(stats["max_before"], len(lines))
    if len(lines) <= a.limit:
        stats["max_after"] = max(stats["max_after"], len(lines))
        return g
    im = re.search(r"(?s)(<IndexBuffer>\s*<Data>)(.*?)(</Data>)", g)
    idx = [int(t) for t in im.group(2).split()]
    chunks, cur, remap = [], [], {}
    for t in range(0, len(idx), 3):
        tri = idx[t:t + 3]
        new = sum(1 for v in set(tri) if v not in remap)
        if len(remap) + new > a.limit:
            chunks.append((cur, remap))
            cur, remap = [], {}
        for v in tri:
            if v not in remap:
                remap[v] = len(remap)
            cur.append(remap[v])
    chunks.append((cur, remap))
    out = []
    pad = dm.group(2)[:len(dm.group(2)) - len(dm.group(2).lstrip())]
    vind = re.search(r"\n([ \t]*)\S", dm.group(2)).group(1)
    for tris, rm in chunks:
        order = sorted(rm, key=rm.get)
        vl = [lines[o] for o in order]
        pos = [[float(c) for c in ln.split()[:3]] for ln in vl]
        lo = [min(p[k] for p in pos) for k in range(3)]
        hi = [max(p[k] for p in pos) for k in range(3)]
        h = g
        h = re.sub(r"<BoundingBoxMin [^>]*/>", fmt_bb("BoundingBoxMin", lo), h, count=1)
        h = re.sub(r"<BoundingBoxMax [^>]*/>", fmt_bb("BoundingBoxMax", hi), h, count=1)
        body = "\n" + "\n".join(vind + ln for ln in vl) + "\n" + vind[:-2] if vind.endswith("  ") else "\n" + "\n".join(vind + ln for ln in vl) + "\n"
        h = h.replace(dm.group(0), dm.group(1) + body + dm.group(3), 1)
        rows = [" ".join(str(i) for i in tris[r:r + 24]) for r in range(0, len(tris), 24)]
        ibody = "\n" + "\n".join(vind + r for r in rows) + "\n" + (vind[:-2] if vind.endswith("  ") else "")
        cur_im = re.search(r"(?s)(<IndexBuffer>\s*<Data>)(.*?)(</Data>)", h)
        h = h[:cur_im.start(2)] + ibody + h[cur_im.end(2):]
        out.append(h)
        stats["max_after"] = max(stats["max_after"], len(vl))
    stats["split"] += 1
    stats["made"] += len(out)
    return ("\n").join(o if k == 0 else o.lstrip("\n") for k, o in enumerate(out))


y = GEOM.sub(split, x)
open(a.dst, "w", encoding="utf-8").write(y)
print("SPLIT", stats)
