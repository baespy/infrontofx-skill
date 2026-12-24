"""Shared map library (ref): CodeWalker bridge (MapKit.exe), world geometry from map dumps, ground height,
oriented-box overlap, ymap XML. Used by map_build.py, map_gate.py, map_borrow.py, map_preview.py.

World CSV rows come from `MapKit.exe dump` (see MapKit.cs header). Collision (ybn) is in world space; ydr meshes are in
model space and are placed by the ymap entities whose archetype hash = joaat(ydr name).
"""
import math
import os
import subprocess
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CW_DIR = os.environ.get('EZ_CW_DIR', os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/cw')
CSC = os.environ.get('CSC', 'C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe')
EXE = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'infrontofx', 'mapkit', 'MapKit.exe').replace('\\', '/')


# ---------------------------------------------------------------- CodeWalker bridge

def ensure_exe():
    src = os.path.join(HERE, 'MapKit.cs')
    if os.path.exists(EXE) and os.path.getmtime(EXE) >= os.path.getmtime(src):
        return EXE
    os.makedirs(os.path.dirname(EXE), exist_ok=True)
    r = subprocess.run([CSC, '-nologo', '-optimize', '-r:System.Xml.dll', '-out:' + EXE, src], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('MapKit compile failed: ' + r.stdout[-2000:])
    return EXE


def mapkit(*args, check=True):
    r = subprocess.run([ensure_exe(), CW_DIR] + [str(a) for a in args], capture_output=True, text=True)
    out = r.stdout.strip()
    if check and (r.returncode != 0 or 'FAIL' in out):
        raise RuntimeError('MapKit ' + ' '.join(map(str, args[:2])) + ' failed: ' + out[-1500:] + r.stderr[-500:])
    return out


GTA_DIR = os.environ.get('EZ_GTA_DIR', 'C:/Program Files (x86)/Steam/steamapps/common/Grand Theft Auto V')


def ensure_vanilla_exe():
    src = os.path.join(HERE, 'MapVanilla.cs')
    exe = os.path.dirname(EXE) + '/MapVanilla.exe'
    if os.path.exists(exe) and os.path.getmtime(exe) >= os.path.getmtime(src):
        return exe
    fw = os.path.dirname(CSC)
    refs = ['-r:' + CW_DIR + '/' + d for d in ('CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll')]
    r = subprocess.run([CSC, '-nologo', '-optimize', '-nowarn:1701,1702'] + refs + ['-r:' + fw + '/netstandard.dll', '-r:System.Xml.dll', '-out:' + exe, src],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('MapVanilla compile failed: ' + r.stdout[-2000:])
    return exe


def merge_regions(regions):
    """overlapping boxes joined into their common box, until none overlap"""
    out = []
    for g in regions:
        g = list(g)
        while True:
            hit = next((o for o in out if o[0] <= g[2] and g[0] <= o[2] and o[1] <= g[3] and g[1] <= o[3]), None)
            if hit is None:
                break
            out.remove(hit)
            g = [min(g[0], hit[0]), min(g[1], hit[1]), max(g[2], hit[2]), max(g[3], hit[3])]
        out.append(g)
    return out


assert merge_regions([(0, 0, 2, 2), (5, 5, 6, 6), (1, 1, 3, 3)]) == [[5, 5, 6, 6], [0, 0, 3, 3]]


def vanilla(region, out_csv, exclude=(), names=(), entities=True):
    """Base-game collision, HD entities and archetypes around region from the retail GTA V RPFs (read-only, ~15 s).
    exclude: base names the server streams itself (their vanilla copies are replaced on the server)."""
    d = os.path.dirname(os.path.abspath(out_csv))
    ex, nm = os.path.join(d, 'vanilla_exclude.txt'), os.path.join(d, 'vanilla_names.txt')
    with open(ex, 'w') as f:
        f.write('\n'.join(sorted(set(n.lower() for n in exclude))))
    with open(nm, 'w') as f:
        f.write('\n'.join(sorted(set(n.lower() for n in names))))
    regions = [region] if isinstance(region[0], (int, float)) else region
    if len(regions) > 600:  # Windows allows 32,767 characters on a command line: many overlapping boxes become one per cluster
        regions = merge_regions(regions)
    args = [ensure_vanilla_exe(), CW_DIR, GTA_DIR, out_csv, ';'.join(','.join('%.1f' % v for v in g) for g in regions), '--exclude', ex, '--names', nm]
    if not entities:
        args.append('--no-entities')
    r = subprocess.run(args, capture_output=True, text=True)
    last = [ln for ln in r.stdout.splitlines() if ln.startswith('ok ') or ln.startswith('FAIL')]
    if r.returncode != 0 or not any(ln.startswith('ok ') for ln in last):
        raise RuntimeError('MapVanilla failed: ' + r.stdout[-1500:] + r.stderr[-500:])
    return last[-1]


def dump(files, out_csv):
    return mapkit('dump', out_csv, *files)


def xml2bin(xml, out):
    return mapkit('xml2bin', xml, out)


def bin2xml(f, out):
    return mapkit('bin2xml', f, out)


# ---------------------------------------------------------------- math

def joaat(s):
    h = 0
    for c in s.lower():
        h = (h + ord(c)) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


def quat_heading(deg):
    """Orientation for a GTA heading (degrees, 0 = model front +Y faces north, 90 = west): rotation about +Z."""
    a = math.radians(deg) / 2
    return (0.0, 0.0, math.sin(a), math.cos(a))


def ymap_rot(q):
    """ymaps store the inverse orientation for entities outside an MLO (as CodeWalker reads them)."""
    return (-q[0], -q[1], -q[2], q[3])


def quat_mul(a, b):
    """Hamilton product a * b of (x, y, z, w) quaternions: b is applied first, then a (R(a*b) = R(a) @ R(b)). Used to
    fix an entity to a parent (ref): world orientation = parent's * the child's local one."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    x, y, z, w = (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                  aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    return (x / n, y / n, z / n, w / n)


def rot_matrix(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def box_corners(bbmin, bbmax, pos, q, sxy=1.0, sz=1.0):
    R = rot_matrix(q)
    c = np.array([[x, y, z] for x in (bbmin[0], bbmax[0]) for y in (bbmin[1], bbmax[1]) for z in (bbmin[2], bbmax[2])], float)
    c *= np.array([sxy, sxy, sz])
    return c @ R.T + np.asarray(pos, float)


def footprint_points(corners, step=0.5, cap=15, with_z=False):
    """Grid of (x, y), or (x, y, z of the bottom face) with_z, over the bottom face of a box_corners() result (edges included): spacing <= step, at most
    cap x cap points. Used to look at the ground across a piece's whole footprint (ref)."""
    c = np.asarray(corners, float)
    o, ex, ey = c[0], c[4] - c[0], c[2] - c[0]   # corner (xmin, ymin, zmin) and its x and y edges
    nu = int(np.clip(np.ceil(np.linalg.norm(ex[:2]) / step) + 1, 2, cap))
    nv = int(np.clip(np.ceil(np.linalg.norm(ey[:2]) / step) + 1, 2, cap))
    return [tuple(float(q) for q in p[:3 if with_z else 2]) for u in np.linspace(0, 1, nu) for v in np.linspace(0, 1, nv) for p in (o + u * ex + v * ey,)]


def _seg_seg(p1, q1, p2, q2):
    """Distances between segment pairs (n,3 each), vectorised (Ericson, Real-Time Collision Detection 5.1.9)."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = (d1 * d1).sum(1), (d2 * d2).sum(1), (d2 * r).sum(1)
    c, b = (d1 * r).sum(1), (d1 * d2).sum(1)
    den = a * e - b * b
    a_, e_ = np.maximum(a, 1e-18), np.maximum(e, 1e-18)
    s = np.where(den > 1e-12 * a_ * e_, np.clip((b * f - c * e) / np.where(den == 0, 1, den), 0, 1), 0.0)
    t = np.clip((b * s + f) / e_, 0, 1)
    s = np.clip((b * t - c) / a_, 0, 1)
    return np.linalg.norm(p1 + s[:, None] * d1 - p2 - t[:, None] * d2, axis=1)


def tri_pair_dist(A, B):
    """Exact distance between triangle pairs (n,3,3 each), 0 when they cross: edge against edge, vertex against face,
    edge through face."""
    d = np.full(len(A), 1e9)
    for i in range(3):
        for j in range(3):
            d = np.minimum(d, _seg_seg(A[:, i], A[:, (i + 1) % 3], B[:, j], B[:, (j + 1) % 3]))
    for P, T in ((A, B), (B, A)):
        u, v = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        n = np.cross(u, v)
        nn = (n * n).sum(1)
        ok, nn = nn > 1e-16, np.maximum(nn, 1e-16)

        def inside(x):
            w = x - T[:, 0]
            g = (np.cross(u, w) * n).sum(1) / nn
            h = (np.cross(w, v) * n).sum(1) / nn
            return ok & (g >= 0) & (h >= 0) & (g + h <= 1)
        side = [((P[:, k] - T[:, 0]) * n).sum(1) for k in range(3)]
        for k in range(3):
            foot = P[:, k] - (side[k] / nn)[:, None] * n
            d = np.where(inside(foot), np.minimum(d, np.abs(side[k]) / np.sqrt(nn)), d)
            m = (k + 1) % 3
            cross = side[k] * side[m] < 0
            t = side[k] / np.where(cross, side[k] - side[m], 1)
            d = np.where(cross & inside(P[:, k] + t[:, None] * (P[:, m] - P[:, k])), 0.0, d)
    return d


def shape_gap(a, b, reach=0.25):
    """Smallest distance between two triangle sets (n,3,3, same frame): exact triangle against triangle within `reach`,
    0 when they touch or cross. Farther apart: a sampled distance (only a number for the message), or 0 when one lies
    inside the other's closed solid. Used to see whether an entity fixed to a parent really touches it (ref; the first,
    sampled version failed a 2 cm bar through a 4 cm pole, review 2)."""
    a, b = np.asarray(a, float).reshape(-1, 3, 3), np.asarray(b, float).reshape(-1, 3, 3)
    if not len(a) or not len(b):
        return 1e9
    best = 1e9
    na = a[((a.min(1) <= b.max((0, 1)) + reach) & (a.max(1) >= b.min((0, 1)) - reach)).all(1)]
    nb = b[((b.min(1) <= a.max((0, 1)) + reach) & (b.max(1) >= a.min((0, 1)) - reach)).all(1)]
    if len(na) and len(nb):
        blo, bhi = nb.min(1) - reach, nb.max(1) + reach
        step = max(1, int(2e6 // len(nb)))
        for k in range(0, len(na), step):
            ch = na[k:k + step]
            ia, ib = np.nonzero(((ch.min(1)[:, None] <= bhi[None]) & (ch.max(1)[:, None] >= blo[None])).all(2))
            for m in range(0, len(ia), 100000):
                best = min(best, float(tri_pair_dist(ch[ia[m:m + 100000]], nb[ib[m:m + 100000]]).min()))
                if best <= 1e-9:
                    return 0.0
    for p_tris, t_tris in ((a, b), (b, a)):
        pts = sample_points(p_tris, 0.15)
        if len(pts) > 200:
            pts = pts[np.linspace(0, len(pts) - 1, 200).astype(int)]
        if best > 0.02 and points_inside_solid(t_tris, pts, clear=0.05, cap=200):
            return 0.0
        if best > reach:
            td = _TriDist(t_tris)
            best = min([best] + [float(td(p)) for p in pts])
    return float(best)


def tri_obb_hits(tris, center, R, half):
    """Separating-axis test, vectorised: which triangles (n,3,3 world) intersect the oriented box."""
    if len(tris) == 0:
        return np.zeros(0, bool)
    v = (tris - center) @ R  # into box frame
    h = np.asarray(half, float)
    hit = np.ones(len(v), bool)
    for k in range(3):  # box face axes
        hit &= ~((v[:, :, k].min(1) > h[k]) | (v[:, :, k].max(1) < -h[k]))
    e = [v[:, 1] - v[:, 0], v[:, 2] - v[:, 1], v[:, 0] - v[:, 2]]
    n = np.cross(e[0], e[1])
    d = (n * v[:, 0]).sum(1)
    r = (np.abs(n) * h).sum(1)
    hit &= ~(np.abs(d) > r + 1e-9)
    I = np.eye(3)
    for i in range(3):
        for ej in e:
            a = np.cross(np.broadcast_to(I[i], ej.shape), ej)
            p = np.stack([(a * v[:, k]).sum(1) for k in range(3)], 1)
            rr = (np.abs(a) * h).sum(1)
            hit &= ~((p.min(1) > rr + 1e-9) | (p.max(1) < -rr - 1e-9))
    return hit


_BARY = {}


def _bary(n):
    """Barycentric grid (u, v) with n steps per edge, cached (ref: building it per triangle was 80% of the gate)."""
    g = _BARY.get(n)
    if g is None:
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        m = (i + j) <= n
        g = _BARY[n] = (i[m] / n, j[m] / n)
    return g


def vox_keys(pts, vox):
    """Voxel index of each point (n,3). Rounded first (1e-6 of a voxel) so barycentric float noise on a face at a
    voxel boundary (z -2.8e-17 for a base at 0) stays in the voxel the face is in (ref: tool walls on a bay floor
    'hit' the ground 0.16 m below because their base filled voxel -1)."""
    return np.floor(np.round(np.asarray(pts, float) / vox, 6)).astype(np.int64)


def sample_points(tris, step, clip=None, cap=300):
    """Points covering triangles (n,3,3) at about `step` spacing (barycentric grid), optionally only inside clip=(lo, hi).
    Same points as the per-triangle loop of ref, computed per group of triangles with the same grid size."""
    tris = np.asarray(tris, float).reshape(-1, 3, 3)
    if len(tris) == 0:
        return np.zeros((0, 3))
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    L = np.maximum(np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(c - a, axis=1)), np.linalg.norm(c - b, axis=1))
    ns = np.minimum(cap, np.maximum(1, np.ceil(L / step))).astype(int)
    out = [None] * len(tris)
    for n in np.unique(ns):
        u, v = _bary(int(n))
        allk = np.nonzero(ns == n)[0]
        step_k = max(1, 2_000_000 // len(u))  # keep each block under about 2 M points
        for s0 in range(0, len(allk), step_k):
            k = allk[s0:s0 + step_k]
            p = a[k][:, None, :] + u[None, :, None] * (b[k] - a[k])[:, None, :] + v[None, :, None] * (c[k] - a[k])[:, None, :]
            for r, kk in enumerate(k):
                out[kk] = p[r]
    pts = np.concatenate(out)
    if clip is not None:
        pts = pts[((pts >= clip[0]) & (pts <= clip[1])).all(1)]
    return pts


# five slightly tilted ray directions for the parity test (exact axes run along grid-aligned edges and double-count)
RAY_DIRS = tuple(np.array(d, float) / np.linalg.norm(d) for d in
                 ((0.0131, 0.0217, 1.0), (1.0, 0.0173, 0.0119), (-1.0, 0.0229, 0.0137), (0.0191, 1.0, 0.0107), (0.0157, -1.0, 0.0127)))


def ray_crossings(tris, origin, d):
    """Number of triangles a ray from origin along d crosses (Moller-Trumbore, vectorised)."""
    v0, e1, e2 = tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    pv = np.cross(d, e2)
    det = (e1 * pv).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    s = origin - v0
    u = (s * pv).sum(1) * inv
    qv = np.cross(s, e1)
    v = (qv @ d) * inv
    t = (e2 * qv).sum(1) * inv
    return int((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)).sum())


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-18), 0.0, 1.0)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


class _TriDist:
    """Exact smallest distance from a point to many triangles (n,3,3); per-triangle terms are computed once.
    Zero-area and sliver triangles use their edges only (review, ref: one collapsed triangle used to give
    distance 0 for every point, so points_inside_solid kept nothing and a full interpenetration passed)."""

    def __init__(self, tris):
        self.a, self.b, self.c = tris[:, 0], tris[:, 1], tris[:, 2]
        self.e1, self.e2 = self.b - self.a, self.c - self.a
        self.d00, self.d01, self.d11 = (self.e1 * self.e1).sum(1), (self.e1 * self.e2).sum(1), (self.e2 * self.e2).sum(1)
        area2 = self.d00 * self.d11 - self.d01 * self.d01
        self.ok = area2 > 1e-12 * np.maximum(self.d00 * self.d11, 1e-18)
        self.den = np.where(self.ok, area2, 1.0)
        n = np.cross(self.e1, self.e2)
        nn = np.linalg.norm(n, axis=1)
        self.n = n / np.where(nn > 0, nn, 1.0)[:, None]

    def __call__(self, p):
        w = p - self.a
        d20, d21 = (w * self.e1).sum(1), (w * self.e2).sum(1)
        bu = (self.d11 * d20 - self.d01 * d21) / self.den   # weight of b
        bv = (self.d00 * d21 - self.d01 * d20) / self.den   # weight of c
        inside = self.ok & (bu >= 0) & (bv >= 0) & (bu + bv <= 1)
        plane = np.abs((w * self.n).sum(1))
        edge = np.minimum(np.minimum(_seg_dist(p, self.a, self.b), _seg_dist(p, self.b, self.c)), _seg_dist(p, self.c, self.a))
        return float(np.where(inside, plane, edge).min())


def _dist_to_tris(tris, p):
    """Smallest distance from point p to triangles (n,3,3)."""
    return _TriDist(np.asarray(tris, float).reshape(-1, 3, 3))(np.asarray(p, float))


def points_inside_solid(tris, pts, clear=0.05, cap=600):
    """How many of pts (same frame as tris) lie inside the closed solid by more than about `clear` (ref).
    Points within ~0.6*clear of the surface are touching, not inside: modular kit pieces share faces at their seams and
    must pass. Inside = odd crossings on at least 3 of the 5 tilted rays (one grazing ray cannot decide)."""
    tris = np.asarray(tris, float).reshape(-1, 3, 3)
    pts = np.asarray(pts, float).reshape(-1, 3)
    if not len(tris) or not len(pts):
        return 0
    lo, hi = tris.reshape(-1, 3).min(0) + clear * 0.6, tris.reshape(-1, 3).max(0) - clear * 0.6
    pts = pts[((pts > lo) & (pts < hi)).all(1)]
    if len(pts) > cap:
        pts = pts[np.linspace(0, len(pts) - 1, cap).astype(int)]
    if not len(pts):
        return 0
    # exact point-to-triangle distance (ref): the surface used to be sampled every clear/2 (2.5 cm) over the
    # points' box, which for a 32 m pad piece was tens of millions of points and a 256 x N distance matrix (render build
    # peaked at 23.6 GB). Same rule, measured exactly, memory = one row per triangle.
    # only triangles whose box comes within 0.6*clear of the points' box can decide (P2: all triangles per point)
    r = 0.6 * clear
    tl, th = tris.min(1), tris.max(1)
    near = ((th >= pts.min(0) - r) & (tl <= pts.max(0) + r)).all(1)
    td = _TriDist(tris[near]) if near.any() else None
    keep = [p for p in pts if td is None or td(p) > r]
    # a ray that leans at most 2.5 % only meets triangles in a narrow column along its main axis: same answer, 20x fewer triangles (ref)
    ends = (tl.min(0), th.max(0))

    def column(p, d):
        k = int(np.abs(d).argmax())
        o = [a for a in (0, 1, 2) if a != k]
        run_m = abs(ends[1 if d[k] > 0 else 0][k] - p[k])
        m = np.abs(d[o] / d[k]) * run_m + 1e-6
        ahead = th[:, k] >= p[k] - 1e-6 if d[k] > 0 else tl[:, k] <= p[k] + 1e-6
        return tris[ahead & (th[:, o[0]] >= p[o[0]] - m[0]) & (tl[:, o[0]] <= p[o[0]] + m[0])
                    & (th[:, o[1]] >= p[o[1]] - m[1]) & (tl[:, o[1]] <= p[o[1]] + m[1])]
    n = 0
    for p in keep:
        if sum(ray_crossings(column(p, d), p, d) % 2 for d in RAY_DIRS) >= 3:
            n += 1
    return n


def probe_points(pts, k=5):
    """A few points inside an object's sampled surface points: centre plus four points halfway to the extremes."""
    pts = np.asarray(pts, float)
    c = pts.mean(0)
    lo, hi = pts.min(0), pts.max(0)
    probes = [c]
    for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        probes.append(c + 0.25 * np.array([dx * (hi[0] - lo[0]), dy * (hi[1] - lo[1]), 0.0]))
    return np.array(probes[:k])


# faces of box_corners() (index = 4*x + 2*y + z, each 0 = min / 1 = max)
BOX_FACES = ((0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3))


def box_tris(lo, hi):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 5, 4), (0, 1, 5), (1, 6, 5), (1, 2, 6), (2, 7, 6), (2, 3, 7), (3, 4, 7), (3, 0, 4)]
    return [(c[a], c[b], c[d]) for a, b, d in f]


# ---------------------------------------------------------------- world

def read_rows(paths):
    rows = defaultdict(list)
    for p in paths:
        with open(p, encoding='utf-8') as f:
            for line in f:
                parts = line.rstrip('\n').split(',')
                rows[parts[0]].append(parts)
    return rows


CACHE_VERSION = 1


def _parse_csv(path):
    """One CSV -> (rows without T, (tags, tag index per triangle, float32 coords (n, 9)))."""
    rows, tags, tagid, idx, coords = defaultdict(list), [], {}, [], []
    with open(path, encoding='utf-8') as f:
        for line in f:
            if line.startswith('T,'):
                a = line.rstrip('\n').split(',', 2)
                k = tagid.get(a[1])
                if k is None:
                    k = tagid[a[1]] = len(tags)
                    tags.append(a[1])
                idx.append(k)
                coords.append(a[2])
            else:
                parts = line.rstrip('\n').split(',')
                rows[parts[0]].append(parts)
    xyz = np.array(','.join(coords).split(','), dtype=np.float32).reshape(-1, 9) if coords else np.zeros((0, 9), np.float32)
    return dict(rows), (tags, np.array(idx, np.int32), xyz)


def _fast_parse_csv(path):
    """studio-fast.exe map-gate csv (optional accelerator, not included): _parse_csv in Rust, bit-identical
    STUDIO_FAST=off forces Python;
    STUDIO_FAST=<path> picks another exe; any failure: None (the caller parses in Python)."""
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(HERE, '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return None
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix='mapcsv-')
    try:
        r = subprocess.run([exe, 'map-gate', 'csv', path, d], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0:
            print('studio-fast failed (%s), using Python: %s' % (r.returncode, r.stderr[:300]))
            return None
        rows = defaultdict(list)
        with open(os.path.join(d, 'rows.txt'), encoding='utf-8', newline='\n') as f:
            for line in f:
                parts = line.rstrip('\n').split(',')
                rows[parts[0]].append(parts)
        with open(os.path.join(d, 'tags.txt'), encoding='utf-8', newline='\n') as f:
            tags = f.read().split('\n')[:-1]
        return dict(rows), (tags, np.load(os.path.join(d, 'idx.npy')), np.load(os.path.join(d, 'xyz.npy')))
    except Exception as e:  # noqa: BLE001 - locked/missing exe or bad output: the Python parser still gives the right answer
        print('studio-fast failed (%s), using Python' % e)
        return None
    finally:
        shutil.rmtree(d, ignore_errors=True)


def read_rows_fast(paths):
    """Like read_rows, but T rows come back as arrays, and big CSVs (> 20 MB, a server snapshot) are parsed once into
    <csv>.cache.pkl beside them (rebuilt when the CSV is newer). ref: the 400 MB full snapshot took about 90 s to
    parse on every World(); the cache loads in a few seconds."""
    import pickle
    rows, blocks = defaultdict(list), []
    for p in paths:
        cache = p + '.cache.pkl'
        data = None
        big = os.path.getsize(p) > 20e6
        if big and os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(p):
            try:
                with open(cache, 'rb') as f:
                    data = pickle.load(f)
                if data.get('v') != CACHE_VERSION:
                    data = None
            except Exception:  # noqa: BLE001 - a broken cache is rebuilt
                data = None
        if data is None:
            r, b = _fast_parse_csv(p) or _parse_csv(p)
            data = {'v': CACHE_VERSION, 'rows': r, 'T': b}
            if big:
                tmp = cache + '.tmp'
                with open(tmp, 'wb') as f:
                    pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(tmp, cache)
        for k, v in data['rows'].items():
            rows[k].extend(v)
        blocks.append(data['T'])
    return rows, blocks


def archetypes_from_rows(rows, src):
    """hash -> archetype facts from ytyp A rows and ydr D rows (a ydr of the same name = model of that archetype)."""
    out = {}
    for p in rows.get('D', []):
        name = p[1]
        out[joaat(name)] = {'name': name, 'bbmin': tuple(map(float, p[2:5])), 'bbmax': tuple(map(float, p[5:8])), 'lod': None, 'src': src + ':ydr'}
    for p in rows.get('A', []):
        h = int(p[2])
        out[h] = {'name': p[3], 'bbmin': tuple(map(float, p[4:7])), 'bbmax': tuple(map(float, p[7:10])), 'lod': float(p[14]), 'src': src + ':ytyp:' + p[1]}
    return out


def entities_from_rows(rows):
    ents = []
    for p in rows.get('E', []):
        ents.append({'ymap': p[1], 'hash': int(p[2]), 'pos': tuple(map(float, p[3:6])), 'rot': tuple(map(float, p[6:10])),
                     'sxy': float(p[10]), 'sz': float(p[11]), 'lod': float(p[12]), 'flags': int(p[13]), 'parent': int(p[14]),
                     'lodLevel': p[15], 'childLod': float(p[16])})
    return ents


def _fast_xprims(paths, boxes):
    """studio-fast.exe map-gate xprims (optional accelerator, not included): the ybn X-row box prims inside the region
    boxes, bit-identical to the X loop in World.__init__, as
    (triangles (k,3,3), owners). STUDIO_FAST=off forces Python; STUDIO_FAST=<path> picks another exe; any failure: None."""
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(HERE, '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return None
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix='xprims-')
    try:
        bx, out = os.path.join(d, 'boxes.txt'), os.path.join(d, 'out')
        with open(bx, 'w') as f:
            f.writelines('%r,%r,%r,%r\n' % tuple(float(v) for v in b) for b in boxes)
        r = subprocess.run([exe, 'map-gate', 'xprims', '--boxes', bx, out] + list(paths), capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0:
            print('studio-fast failed (%s), using Python: %s' % (r.returncode, r.stderr[:300]))
            return None
        names = open(os.path.join(out, 'owners.txt'), encoding='utf-8').read().split('\n')[:-1]
        return np.load(os.path.join(out, 'tri.npy')), [names[i] + '#prim' for i in np.load(os.path.join(out, 'owner_id.npy')).tolist()]
    except Exception as e:  # noqa: BLE001 - locked/missing exe or bad output: the Python loop still gives the right answer
        print('studio-fast failed (%s), using Python' % e)
        return None
    finally:
        shutil.rmtree(d, ignore_errors=True)


class World:
    """Live-map geometry around a region: collision triangles (ybn, primitives as boxes) and placed custom meshes."""

    def __init__(self, csv_paths, region=None, cell=4.0):
        rows, tblocks = read_rows_fast(csv_paths)
        # region: one box (x0, y0, x1, y1) or a list of boxes (ref: a job spread over the map loads only the
        # ground around its clusters instead of the whole map)
        if region is not None and len(region) and isinstance(region[0], (list, tuple)):
            self.boxes = np.array(region, float).reshape(-1, 4)
        elif region is not None:
            self.boxes = np.array(region, float).reshape(1, 4)
        else:
            self.boxes = None
        self.region = region
        self.archetypes = archetypes_from_rows(rows, 'world')
        self.entities = entities_from_rows(rows)
        self.ymaps = {p[1]: p for p in rows.get('M', [])}
        self.stream_names = set()
        coll_parts, cown, mesh_model, col_model = [], [], {}, defaultdict(list)
        self.vehicle_only = set()
        for tags, idx, xyz in tblocks:
            cat, names = [], []
            for tg in tags:
                kind, name = tg.split(':', 1)
                name, _, fl = name.partition('@')
                names.append(name)
                if fl and 'MAP_DYNAMIC' not in fl.split('|'):
                    # type flags without MAP_DYNAMIC: vehicle-only (MAP_VEHICLE), bullet-only (MAP_WEAPON) or NONE layers.
                    # Peds and props neither stand on them nor are stopped by them, so they are not ground or obstacles.
                    self.vehicle_only.add(name + '@' + fl)
                    cat.append(0)
                else:
                    cat.append(1 if kind == 'ybn' else 2 if kind == 'ydrcol' else 3)
            cat = np.array(cat, np.int8)
            if len(idx) == 0:
                continue
            ci = cat[idx]
            used = np.unique(idx[ci == 1])
            self.stream_names |= {names[t] for t in used}
            m = ci == 1
            if m.any():
                tri = xyz[m].astype(float).reshape(-1, 3, 3)
                keep = self._in_region(tri)
                coll_parts.append(tri[keep])
                cown += [names[t] for t in idx[m][keep]]
            m = (ci == 2) | (ci == 3)
            if m.any():
                sel = np.nonzero(m)[0]
                order = sel[np.argsort(idx[sel], kind='stable')]
                ids, starts = np.unique(idx[order], return_index=True)
                ends = list(starts[1:]) + [len(order)]
                for t, a, b in zip(ids, starts, ends):
                    tri = xyz[order[a:b]].astype(float).reshape(-1, 3, 3)
                    if cat[t] == 2:
                        col_model[names[t]].append(tri)
                    else:
                        mesh_model.setdefault(names[t], []).append(tri)
        fx = _fast_xprims(csv_paths, self.boxes) if self.boxes is not None else None
        if fx and len(fx[0]):
            coll_parts.append(fx[0])
            cown += fx[1]
        for p in rows.get('X', []):
            kind, name = p[1].split(':', 1)
            name, _, fl = name.partition('@')
            if fl and 'MAP_DYNAMIC' not in fl.split('|'):
                continue
            if fx and kind == 'ybn':
                continue
            bt = np.array(box_tris(tuple(map(float, p[2:5])), tuple(map(float, p[5:8]))), float).reshape(-1, 3, 3)
            if kind == 'ybn':
                k = self._in_region(bt)
                if k.any():
                    coll_parts.append(bt[k])
                    cown += [name + '#prim'] * int(k.sum())
            else:
                col_model[name].append(bt)
        self.stream_names |= set(mesh_model) | set(self.ymaps)
        # place custom meshes and their embedded collision by the snapshot's ymap entities
        # (dedupe identical placements across ymaps: map resources often ship the same entity in several ymaps)
        by_hash = {joaat(n): n for n in set(mesh_model) | set(col_model)}
        models = {n: np.concatenate(t) for n, t in mesh_model.items()}
        self.models = models  # model-space meshes by name (snapshot ydrs, MapVanilla --names models)
        cmodels = {n: np.concatenate(t) for n, t in col_model.items()}
        mesh, mown, seen = [], [], set()
        self.placed = defaultdict(int)
        for e in self.entities:
            n = by_hash.get(e['hash'])
            if not n:
                continue
            # ref: SLOD entities only draw far away (LOD, then HD children replace them up close), so their drawable is
            # neither an obstacle nor visible ground (prison kiosk was "inside cs6_lod_slod2_07"). Plain LOD is kept: the
            # dump has no child count, and a childless LOD draws up close. far_only is in the key so an SLOD row cannot
            # dedupe away an HD placement of the same model at the same spot (review).
            far_only = e['lodLevel'].startswith('LODTYPES_DEPTH_SLOD')
            key = (n, tuple(round(v, 1) for v in e['pos']), far_only)
            if key in seen:
                continue
            seen.add(key)
            if not self._pt_in(e['pos'][0], e['pos'][1], 150):
                continue
            self.placed[n] += 1
            R = rot_matrix(ymap_rot(e['rot']))
            sc = np.array([e['sxy'], e['sxy'], e['sz']])
            for src, dst, own in ((models, mesh, mown), (cmodels, coll_parts, cown)):
                if n not in src or (far_only and src is models):
                    continue
                w = (src[n] * sc) @ R.T + np.array(e['pos'])
                k = self._in_region(w)
                dst.append(w[k])
                own += [n] * int(k.sum())
        self.coll = np.concatenate(coll_parts) if coll_parts else np.zeros((0, 3, 3))
        self.coll_owner = cown
        # entities whose model is not on this PC but whose archetype size is known (base-game props from MapVanilla,
        # or snapshot ymaps placing vanilla props) become oriented boxes: obstacles for the overlap check, never ground
        box, bown, boxc = [], [], []
        for e in self.entities:
            if e['hash'] in by_hash or e['lodLevel'] not in ('LODTYPES_DEPTH_HD', 'LODTYPES_DEPTH_ORPHANHD'):
                continue
            a = self.archetypes.get(e['hash'])
            if not a or not self._pt_in(e['pos'][0], e['pos'][1], 0):
                continue
            size = np.array(a['bbmax']) - np.array(a['bbmin'])
            if (size > 40).any() or (size <= 0).any():
                continue
            c = box_corners(a['bbmin'], a['bbmax'], e['pos'], ymap_rot(e['rot']), e['sxy'], e['sz'])
            boxc.append(c)
            for t in BOX_FACES:
                box.append(c[list(t)])
                bown.append('box:' + a['name'])
        self.box = np.array(box, float).reshape(-1, 3, 3) if box else np.zeros((0, 3, 3))
        self.box_owner = bown
        self.box_corners = np.array(boxc, float).reshape(-1, 8, 3)  # box k owns triangles k*len(BOX_FACES) ...
        self.mesh = np.concatenate(mesh) if mesh else np.zeros((0, 3, 3))
        self.mesh_owner = mown
        self._ci = self._index(self.coll, cell)
        self._mi = self._index(self.mesh, cell)
        self._bi = self._index(self.box, cell)
        self.cell = cell

    def _in_region(self, t):
        if self.boxes is None or len(t) == 0:
            return np.ones(len(t), bool)
        lo, hi = t.min(1), t.max(1)
        b = self.boxes
        # ref: test the block's own box first; most blocks touch no region box (64 of 95 s were this loop)
        near = b[(np.fmax.reduce(hi[:, 0]) >= b[:, 0]) & (np.fmin.reduce(lo[:, 0]) <= b[:, 2]) & (np.fmax.reduce(hi[:, 1]) >= b[:, 1]) & (np.fmin.reduce(lo[:, 1]) <= b[:, 3])]  # fmax/fmin skip NaN: one NaN row must not drop the block
        keep = np.zeros(len(t), bool)
        for x0, y0, x1, y1 in near:
            keep |= (hi[:, 0] >= x0) & (lo[:, 0] <= x1) & (hi[:, 1] >= y0) & (lo[:, 1] <= y1)
        return keep

    def _pt_in(self, x, y, margin=0.0):
        if self.boxes is None:
            return True
        b = self.boxes
        return bool(((b[:, 0] - margin <= x) & (x <= b[:, 2] + margin) & (b[:, 1] - margin <= y) & (y <= b[:, 3] + margin)).any())

    @staticmethod
    def _index(t, cell):
        """Grid of triangle ids per (cx, cy) cell. Vectorised for one-cell triangles (most of them, ref)."""
        if len(t) == 0:
            return {}
        lo = np.floor(t.min(1)[:, :2] / cell).astype(np.int64)
        hi = np.floor(t.max(1)[:, :2] / cell).astype(np.int64)
        span = hi - lo
        ok = (span[:, 0] <= 60) & (span[:, 1] <= 60)  # giant triangles (> 240 m) are LOD skirts, not walkable detail
        single = ok & (span[:, 0] == 0) & (span[:, 1] == 0)
        g = defaultdict(list)
        sid = np.nonzero(single)[0]
        if len(sid):
            key = lo[sid, 0] * 1000003 + lo[sid, 1]
            order = np.argsort(key, kind='stable')
            uk, st = np.unique(key[order], return_index=True)
            en = list(st[1:]) + [len(order)]
            for a, b in zip(st, en):
                i0 = sid[order[a]]
                g[(int(lo[i0, 0]), int(lo[i0, 1]))].append(sid[order[a:b]])
        for i in np.nonzero(ok & ~single)[0]:
            for gx in range(lo[i, 0], hi[i, 0] + 1):
                for gy in range(lo[i, 1], hi[i, 1] + 1):
                    g[(gx, gy)].append(np.array([i]))
        return {k: np.sort(np.concatenate(v)) for k, v in g.items()}

    def _near(self, idx, x0, y0, x1, y1):
        c = self.cell
        ids = [idx[(gx, gy)] for gx in range(int(math.floor(x0 / c)), int(math.floor(x1 / c)) + 1)
               for gy in range(int(math.floor(y0 / c)), int(math.floor(y1 / c)) + 1) if (gx, gy) in idx]
        if len(ids) == 1:
            return ids[0]   # one cell: _index keeps it sorted with each triangle once, so np.unique changes nothing (ref)
        return np.unique(np.concatenate(ids)) if ids else np.zeros(0, int)

    def heights_at(self, x, y, use_mesh=False, tol=0.0, signed=False):
        """All surfaces under (x, y): list of (z, owner, nz) from collision (or placed meshes). `tol` m: also accept a
        point up to tol outside a triangle's edge (measured perpendicular to that edge). nz is |normal z| unless
        `signed`: then it is negative for a face that looks down (ref: a ceiling is not ground)."""
        tris, own, idx = (self.mesh, self.mesh_owner, self._mi) if use_mesh else (self.coll, self.coll_owner, self._ci)
        ids = self._near(idx, x - 0.01, y - 0.01, x + 0.01, y + 0.01)
        out = []
        if len(ids) > 8:
            # ref: the loop below ran over every triangle of the 4 m cell in Python (ground_walk calls this every
            # 0.1 m; one 100 m ground piece took 11+ min). Same arithmetic on all of them at once drops the triangles
            # the point is not over; the few left still go through the loop, which decides and builds the result.
            t = tris[ids]
            ax, ay, bx, by, cx, cy = t[:, 0, 0], t[:, 0, 1], t[:, 1, 0], t[:, 1, 1], t[:, 2, 0], t[:, 2, 1]
            with np.errstate(divide='ignore', invalid='ignore'):
                den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den
                v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
                w = 1 - u - v
                drop = np.abs(den) < 1e-9
                if tol <= 0:
                    drop |= np.minimum(np.minimum(u, v), w) < -1e-6
                else:
                    ad = np.abs(den)
                    drop |= ((u * ad < -tol * np.hypot(bx - cx, by - cy)) | (v * ad < -tol * np.hypot(cx - ax, cy - ay))
                             | (w * ad < -tol * np.hypot(ax - bx, ay - by)))
            ids = ids[~drop]
        for i in ids:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tris[i]
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9:
                continue
            u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den
            v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
            w = 1 - u - v
            if tol <= 0:
                if min(u, v, w) < -1e-6:
                    continue
            else:
                # distance outside edge BC = -u * |den| / |BC| (likewise v with CA, w with AB)
                ad = abs(den)
                if (u * ad < -tol * np.hypot(bx - cx, by - cy) or v * ad < -tol * np.hypot(cx - ax, cy - ay)
                        or w * ad < -tol * np.hypot(ax - bx, ay - by)):
                    continue
            n = np.cross(tris[i][1] - tris[i][0], tris[i][2] - tris[i][0])
            nz = (n[2] if signed else abs(n[2])) / (np.linalg.norm(n) or 1)
            out.append((u * az + v * bz + w * cz, own[i], nz))
        return out

    def visible_ground(self, x, y, lo, hi):
        """Highest VISIBLE (drawable mesh, UPWARD-facing, normal z >= 0.6) surface at (x, y) with z in [lo, hi]:
        (z, owner) or None. A face that looks down (ceiling, overhang, underside) is never ground (ref).
        Collision can sit below what is drawn (Paleto beach: sand mesh +0.12 m over its collision, ref), so a piece
        set on the collision looks buried. Placed drawables only: it needs the ydr models and their ymap entities in
        the world CSVs (map_snapshot dump, MapVanilla --names)."""
        for tol in (0.0, 0.002):   # a point on a seam between two drawables falls through a 1 mm crack: retry 2 mm wide
            hs = [(h[0], h[1]) for h in self.heights_at(x, y, True, tol, signed=True) if h[2] >= 0.6 and lo <= h[0] <= hi]
            if hs:
                return max(hs)
        return None

    def visible_over(self, pts, lo, hi):
        """visible_ground over many (x, y): returns (highest z or None, owner, points that had a visible surface)."""
        best, own, n = None, None, 0
        for x, y in pts:
            v = self.visible_ground(x, y, lo, hi)
            if v:
                n += 1
                if best is None or v[0] > best:
                    best, own = v
        return best, own, n

    def visible_rise(self, pts, ref, vmax, outlier=0.10):
        """How far the drawable ground stands above the COLLISION at the same (x, y), over a footprint (ref).
        Per point: the collision z there (the walkable collision within [ref - 6, ref + 1.5]; `ref` only when NO point has
        any) and the highest upward drawable within [collision - 0.5, collision + vmax]. A point with collision and no
        drawable counts as rise 0 in the median, so one bench on bare collision cannot speak for the whole footprint (review 2). A point whose rise is more than `outlier` above the median rise is a bench, kerb or other prop standing on the ground, not the ground
        mesh: it is left out of the lift (the visible-ground check still sees it). Returns None when no point has a
        drawable, else {'rise' (max kept, never below 0), 'owner', 'n' points, 'outliers': [(rise, owner)]}."""
        pr, bare = [], 0
        czs = [c[0] if c and c[2] == 'collision' else None for c in (self.ground(x, y, ref, up=1.5, down=6.0) for x, y in pts)]
        none = all(cz is None for cz in czs)
        for (x, y), cz in zip(pts, czs):
            if cz is None and not none:
                continue
            base = ref if cz is None else cz
            v = self.visible_ground(x, y, base - 0.5, base + vmax)
            if v:
                pr.append((v[0] - base, v[1]))
            elif cz is not None:
                bare += 1
        if not pr:
            return None
        med = float(np.median([r for r, _ in pr] + [0.0] * bare))
        best = max([t for t in pr if t[0] <= med + outlier] or [(0.0, '')])
        return {'rise': max(0.0, best[0]), 'owner': best[1], 'n': len(pr),
                'outliers': sorted({(round(r, 3), o) for r, o in pr if r > med + outlier})}

    def ground(self, x, y, z_hint=None, up=1.5, down=6.0):
        """Highest walkable surface (normal z >= 0.6) at (x, y) within [z_hint-down, z_hint+up]; collision first,
        placed meshes second. Returns (z, owner, source) or None when the snapshot has nothing under the point."""
        for use_mesh, src in ((False, 'collision'), (True, 'mesh')):
            # primitives (#prim) are AABBs of rotated boxes/capsules: their tops overshoot, so they never count as ground
            # (a desert site, ref: a rock capsule's AABB top sat 0.5 m above the real terrain triangles)
            # strict first; only when that finds nothing, accept points up to 2 mm outside an edge: neighbouring collision
            # chunks read back from .ybn do not share bit-equal vertices, and a point on their seam fell through a 1 mm
            # crack (ref). Strict first so a point beside a kerb or wall cap never snaps up onto it.
            for tol in (0.0, 0.002):
                hs = [h for h in self.heights_at(x, y, use_mesh, tol) if h[2] >= 0.6 and not h[1].endswith('#prim')]
                if z_hint is not None:
                    hs = [h for h in hs if z_hint - down <= h[0] <= z_hint + up]
                if hs:
                    break
            if hs:
                z, owner, _ = max(hs)
                return z, owner, src
        return None

    def ground_walk(self, x0, y0, z0, x1, y1, step=0.1, rise=0.05, drop=0.5):
        """Collision ground followed from (x0, y0, z0) to (x1, y1) in `step` m steps; each step may rise `rise` m and
        drop `drop` m. Returns the ground z at the end, or None when the walk meets a gap or a jump (kerb, step, wall)."""
        n = max(1, int(np.ceil(float(np.hypot(x1 - x0, y1 - y0)) / step)))
        z = z0
        for s in range(1, n + 1):
            t = s / n
            g = self.ground(x0 + t * (x1 - x0), y0 + t * (y1 - y0), z, up=rise, down=drop)
            if g is None or g[2] != 'collision':
                return None
            z = g[0]
        return z

    def shape_hits(self, model, pos, q, sxy=1.0, sz=1.0, floor_z=None, vox=0.3):
        """Real-shape overlap: the entity's model is voxelised (vox m) in its own frame, the live triangles around it
        are sampled into points, and a point inside an occupied voxel is a clash. Flat surfaces below floor_z + 0.15
        are ground. Returns [(owner, kind, top z)]. Used when the model is on this PC (new prop, snapshot or MapVanilla)."""
        R = rot_matrix(q)
        sc = np.array([sxy, sxy, sz], float)
        mp = sample_points(model * sc, vox / 2)
        occ = set(map(tuple, vox_keys(mp, vox)))
        wp = mp @ R.T + np.asarray(pos, float)
        lo, hi = wp.min(0) - vox, wp.max(0) + vox
        found = {}
        for tris, own, idx, kind in ((self.coll, self.coll_owner, self._ci, 'collision'), (self.mesh, self.mesh_owner, self._mi, 'mesh'),
                                     (self.box, self.box_owner, self._bi, 'box')):
            ids = self._near(idx, lo[0], lo[1], hi[0], hi[1])
            if len(ids) == 0:
                continue
            t = tris[ids]
            tl, th = t.min(1), t.max(1)
            keep = (th >= lo).all(1) & (tl <= hi).all(1)
            flat = np.zeros(len(ids), bool)
            if floor_z is not None:
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                nz = np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
                flat = nz >= 0.6
                keep &= ~(flat & (th[:, 2] <= floor_z + 0.15))
            for i, fl in zip(ids[keep], flat[keep]):
                if own[i] in found:
                    continue
                p = sample_points(tris[i][None], vox / 2, clip=(lo, hi))
                if floor_z is not None:
                    p = p[p[:, 2] > floor_z + 0.15]
                if len(p) == 0:
                    continue
                keys = vox_keys((p - np.asarray(pos, float)) @ R, vox)
                ink = np.array([tuple(k) in occ for k in keys])
                if ink.any() and fl:
                    # sloping ground (ref): the band above was a flat plane at the origin's ground, so a beach
                    # whose visible sand is 0.12 m over its collision and rises 5 % under a 2.7 m tree counted as a clash.
                    # A flat point is ground only when the collision ground runs CONTINUOUSLY from the origin to it (walked
                    # in 0.1 m steps, each rising at most 5 cm) and the point is within 0.15 m of where that walk ends.
                    # A kerb, step, slab or another prop's top is a jump the walk does not climb, so it still hits
                    # (regression: a first version allowed any ground within a 35 % grade and passed ref v6's 0.22 m
                    # kerb 0.6 m from the kiosk; selftest case `kerb`).
                    seen = set()
                    for pt, kk in zip(p[ink], keys[ink]):
                        if tuple(kk) in seen:
                            continue
                        seen.add(tuple(kk))
                        zw = self.ground_walk(pos[0], pos[1], floor_z, pt[0], pt[1])
                        if zw is None or pt[2] > zw + 0.15:
                            break
                    else:
                        ink[:] = False
                if ink.any():
                    found[own[i]] = (own[i], kind, float(tris[i][:, 2].max()))
        inner = wp if floor_z is None else wp[wp[:, 2] > floor_z + 0.15]
        for own_ in self.boxes_containing(inner[::max(1, len(inner) // 400)]):
            found.setdefault(own_, (own_, 'box', float(hi[2])))
        if len(inner):
            for own_, kind in self.closed_containing(probe_points(inner)):
                found.setdefault(own_, (own_, kind + '-inside', float(hi[2])))
        return list(found.values())

    def closed_containing(self, pts, reach=40.0):
        """Owners of closed collision/visible meshes that hold a point in their solid (ref): a small object wholly
        inside a closed mesh with no inner parts touches no triangle, so the sampled-face test misses it. Ray parity:
        five rays (up and four sideways, slightly tilted so they do not run along edges) from each probe point; a point
        is inside an owner's solid only when every ray crosses that owner's triangles an odd number of times. Open
        surfaces (terrain, a roof overhead, one wall) give an even count on at least one ray, so they are not flagged.
        Triangles farther than `reach` m are not loaded, so a mesh larger than that can be missed (never invented)."""
        pts = np.asarray(pts, float).reshape(-1, 3)
        if len(pts) == 0:
            return []
        lo, hi = pts.min(0), pts.max(0)
        out = []
        for tris, own, idx, kind in ((self.coll, self.coll_owner, self._ci, 'collision'), (self.mesh, self.mesh_owner, self._mi, 'mesh')):
            ids = self._near(idx, lo[0] - reach, lo[1] - reach, hi[0] + reach, hi[1] + reach)
            if len(ids) == 0:
                continue
            groups = defaultdict(list)
            for i in ids:
                if not own[i].endswith('#prim'):
                    groups[own[i]].append(i)
            for o, gi in groups.items():
                t = tris[np.array(gi)]
                tl, th = t.min(1), t.max(1)
                # a solid that holds the probes must reach above and around them
                if not ((tl[:, 2].min() < lo[2]) and (th[:, 2].max() > hi[2])):
                    continue
                for p in pts:
                    if all(ray_crossings(t, p, d) % 2 == 1 for d in RAY_DIRS):
                        out.append((o, kind))
                        break
        return out

    def boxes_containing(self, pts, margin=0.05):
        """Owners of base-game prop boxes that contain any of the world points: a new object entirely inside a
        prop's box touches none of its faces, so the face tests alone miss it (ref real-session: a kiosk 0.26 m
        from the centre of prop_parking_hut_2 passed)."""
        pts = np.asarray(pts, float).reshape(-1, 3)
        if len(pts) == 0 or len(self.box_corners) == 0:
            return []
        lo, hi = pts.min(0), pts.max(0)
        ids = self._near(self._bi, lo[0] - 1, lo[1] - 1, hi[0] + 1, hi[1] + 1)
        out = []
        for k in sorted(set((np.asarray(ids) // len(BOX_FACES)).tolist())):
            c = self.box_corners[k]
            o, axes = c[0], np.array([c[4] - c[0], c[2] - c[0], c[1] - c[0]])
            ln = np.linalg.norm(axes, axis=1)
            if (ln < 1e-6).any():
                continue
            u = (pts - o) @ (axes / ln[:, None]).T  # metres along each box axis
            inside = ((u > margin) & (u < ln - margin)).all(1)
            if inside.any():
                own = self.box_owner[k * len(BOX_FACES)]
                if own not in out:
                    out.append(own)
        return out

    def box_hits(self, corners_center, R, half, ignore_floor_below=None):
        """Triangles (collision and meshes) intersecting an oriented box. Flat surfaces entirely below
        ignore_floor_below (world z) are ground, not obstacles."""
        r = float(np.linalg.norm(half)) + 0.01
        cx, cy = corners_center[0], corners_center[1]
        found = []
        for tris, own, idx, kind in ((self.coll, self.coll_owner, self._ci, 'collision'), (self.mesh, self.mesh_owner, self._mi, 'mesh'),
                                     (self.box, self.box_owner, self._bi, 'box')):
            ids = self._near(idx, cx - r, cy - r, cx + r, cy + r)
            if len(ids) == 0:
                continue
            t = tris[ids]
            hit = tri_obb_hits(t, np.asarray(corners_center, float), R, half)
            if ignore_floor_below is not None and hit.any():
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                nz = np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
                floor = (nz >= 0.6) & (t[:, :, 2].max(1) <= ignore_floor_below)
                hit &= ~floor
            for i in ids[hit]:
                found.append((own[i], kind, float(tris[i][:, 2].max())))
        g = np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)], float) * np.asarray(half, float) * 0.9
        pts = g @ np.asarray(R, float).T + np.asarray(corners_center, float)
        if ignore_floor_below is not None:
            pts = pts[pts[:, 2] > ignore_floor_below]
        have = {f[0] for f in found}
        for own_ in self.boxes_containing(pts):
            if own_ not in have:
                found.append((own_, 'box', float(pts[:, 2].max()) if len(pts) else 0.0))
        return found


# ---------------------------------------------------------------- ymap XML

def _f(v):
    return ('%.6f' % v).rstrip('0').rstrip('.') if v != 0 else '0'


def ymap_xml(name, entities, smin, smax, emin, emax, flags=0, content_flags=1):
    """entities: dicts with archetype, pos, rot (stored ymap quaternion), lod, flags."""
    L = ['<?xml version="1.0" encoding="UTF-8"?>', '<CMapData>', ' <name>%s</name>' % name, ' <parent />',
         ' <flags value="%d" />' % flags, ' <contentFlags value="%d" />' % content_flags]
    for tag, v in (('streamingExtentsMin', smin), ('streamingExtentsMax', smax), ('entitiesExtentsMin', emin), ('entitiesExtentsMax', emax)):
        L.append(' <%s x="%s" y="%s" z="%s" />' % (tag, _f(v[0]), _f(v[1]), _f(v[2])))
    L.append(' <entities>')
    for e in entities:
        q = e['rot']
        L += ['  <Item type="CEntityDef">', '   <archetypeName>%s</archetypeName>' % e['archetype'], '   <flags value="%d" />' % e.get('flags', 32),
              '   <guid value="0" />', '   <position x="%s" y="%s" z="%s" />' % tuple(_f(c) for c in e['pos']),
              '   <rotation x="%s" y="%s" z="%s" w="%s" />' % tuple(_f(c) for c in q), '   <scaleXY value="%s" />' % _f(e.get('sxy', 1.0)),
              '   <scaleZ value="%s" />' % _f(e.get('sz', 1.0)), '   <parentIndex value="-1" />', '   <lodDist value="%s" />' % _f(e['lod']),
              '   <childLodDist value="0" />', '   <lodLevel>LODTYPES_DEPTH_ORPHANHD</lodLevel>', '   <numChildren value="0" />',
              '   <priorityLevel>PRI_REQUIRED</priorityLevel>', '   <extensions />', '   <ambientOcclusionMultiplier value="255" />',
              '   <artificialAmbientOcclusion value="255" />', '   <tintValue value="0" />', '  </Item>']
    L += [' </entities>', ' <containerLods />', ' <boxOccluders />', ' <occludeModels />', ' <physicsDictionaries />',
          ' <instancedData>', '  <ImapLink />', '  <PropInstanceList />', '  <GrassInstanceList />', ' </instancedData>',
          ' <timeCycleModifiers />', ' <carGenerators />', ' <LODLightsSOA>', '  <direction />', '  <falloff />', '  <falloffExponent />',
          '  <timeAndStateFlags />', '  <hash />', '  <coneInnerAngle />', '  <coneOuterAngleOrCapExt />', '  <coronaIntensity />',
          ' </LODLightsSOA>', ' <DistantLODLightsSOA>', '  <position />', '  <RGBI />', '  <numStreetLights value="0" />',
          '  <category value="0" />', ' </DistantLODLightsSOA>', ' <block>', '  <version value="0" />', '  <flags value="0" />',
          '  <name>%s</name>' % name, '  <exportedBy>infrontofx map-forge</exportedBy>', '  <owner />', '  <time />', ' </block>', '</CMapData>']
    return '\n'.join(L) + '\n'


def extents(entities):
    """entities: dicts with world corners (8,3) and lod. Returns smin, smax, emin, emax:
    entities extents = union of the entity boxes; streaming extents = each box grown by its lodDist."""
    emin = np.min([e['corners'].min(0) for e in entities], 0)
    emax = np.max([e['corners'].max(0) for e in entities], 0)
    smin = np.min([e['corners'].min(0) - e['lod'] for e in entities], 0)
    smax = np.max([e['corners'].max(0) + e['lod'] for e in entities], 0)
    return smin, smax, emin, emax


if __name__ == '__main__':
    print(ensure_exe())
    if len(sys.argv) > 2 and sys.argv[1] == 'dump':
        print(dump(sys.argv[3:], sys.argv[2]))
