"""Small mesh builder for MLO shells (ref): boxes, quads and cylinders with per-face materials and world-scale UVs
(planar projection by face direction, `tile` metres per texture repeat), written as Y-up OBJ like map_mlo.write_obj.

    m = Mesh(tiles={'facade': (2.0, 1.0)})
    m.box((x0,y0,z0), (x1,y1,z1), 'facade', mats={'+y': 'int_wall'}, skip={'-z'})
    m.write('part.obj')
"""
import math
import os

import numpy as np

AX = {'-x': (0, -1), '+x': (0, 1), '-y': (1, -1), '+y': (1, 1), '-z': (2, -1), '+z': (2, 1)}


def _f(v):
    return ('%.5f' % float(v)).rstrip('0').rstrip('.') or '0'


class Mesh:
    def __init__(self, tiles=None, default_tile=2.0):
        self.tiles = tiles or {}
        self.default_tile = default_tile
        self.faces = []   # (mat, [p...], [uv...])

    def tile(self, mat):
        t = self.tiles.get(mat, self.default_tile)
        return (t, t) if isinstance(t, (int, float)) else tuple(t)

    def poly(self, mat, pts, normal=None, uv=None):
        """pts in order; flipped if `normal` is given and the winding disagrees (outward = counter-clockwise seen
        from outside). uv: explicit per-point UVs, else planar projection on the dominant axis of the normal."""
        P = np.asarray(pts, float)
        n = np.zeros(3)
        for i in range(1, len(P) - 1):
            n += np.cross(P[i] - P[0], P[i + 1] - P[0])
        if normal is not None and float(np.dot(n, normal)) < 0:
            P = P[::-1]
            n = -n
            if uv is not None:
                uv = list(uv)[::-1]
        if uv is None:
            ax = int(np.argmax(np.abs(n)))
            tu, tv = self.tile(mat)
            sgn = 1.0 if n[ax] >= 0 else -1.0
            if ax == 0:
                uv = [(sgn * p[1] / tu, p[2] / tv) for p in P]
            elif ax == 1:
                uv = [(-sgn * p[0] / tu, p[2] / tv) for p in P]
            else:
                uv = [(p[0] / tu, sgn * p[1] / tv) for p in P]
        self.faces.append((mat, [tuple(p) for p in P], [tuple(u) for u in uv]))

    def quad(self, mat, a, b, c, d, normal=None, uv=None):
        self.poly(mat, [a, b, c, d], normal, uv)

    def box(self, lo, hi, mat, mats=None, skip=()):
        """Axis-aligned box; mats overrides the material per side ('-x', '+x', '-y', '+y', '-z', '+z'), skip drops sides."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        if not (x1 > x0 and y1 > y0 and z1 > z0):
            raise ValueError('empty box %s %s' % (lo, hi))
        mats = mats or {}
        sides = {
            '-x': ([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0)),
            '+x': ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0)),
            '-y': ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)),
            '+y': ([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], (0, 1, 0)),
            '-z': ([(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], (0, 0, -1)),
            '+z': ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1)),
        }
        for k, (pts, n) in sides.items():
            if k in skip:
                continue
            self.poly(mats.get(k, mat), pts, n)

    def cylinder(self, c, r, z0, z1, mat_top, mat_side, seg=32):
        cx, cy = c
        ring = [(cx + r * math.cos(2 * math.pi * i / seg), cy + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        tu, tv = self.tile(mat_side)
        for i in range(seg):
            a, b = ring[i], ring[(i + 1) % seg]
            s0, s1 = 2 * math.pi * r * i / seg / tu, 2 * math.pi * r * (i + 1) / seg / tu
            self.poly(mat_side, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)],
                      normal=((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy, 0), uv=[(s0, z0 / tv), (s1, z0 / tv), (s1, z1 / tv), (s0, z1 / tv)])
        self.poly(mat_top, [(x, y, z1) for x, y in ring], normal=(0, 0, 1))

    def extend(self, other):
        self.faces += other.faces

    def tris(self):
        out = []
        for _, P, _ in self.faces:
            for i in range(1, len(P) - 1):
                out.append([P[0], P[i], P[i + 1]])
        return np.array(out, float).reshape(-1, 3, 3)

    def mats(self):
        return sorted({f[0] for f in self.faces})

    def write(self, path, mtl_colors=None):
        """Y-up OBJ (design (x, y, z) -> OBJ (x, z, -y)), one usemtl group per material, vt per corner."""
        by = {}
        for f in self.faces:
            by.setdefault(f[0], []).append(f)
        mtl = os.path.splitext(path)[0] + '.mtl'
        L = ['mtllib %s' % os.path.basename(mtl)]
        nv = 0
        for mat in sorted(by):
            L.append('usemtl %s' % mat)
            for _, P, U in by[mat]:
                L += ['v %s %s %s' % (_f(x), _f(z), _f(-y)) for x, y, z in P]
                L += ['vt %s %s' % (_f(u), _f(v)) for u, v in U]
                L.append('f ' + ' '.join('%d/%d' % (nv + 1 + i, nv + 1 + i) for i in range(len(P))))
                nv += len(P)
        open(path, 'w').write('\n'.join(L) + '\n')
        cols = mtl_colors or {}
        open(mtl, 'w').write(''.join('newmtl %s\nKd %s\n' % (m, ' '.join(_f(c) for c in cols.get(m, (0.7, 0.7, 0.7)))) for m in sorted(by)))
        return path
