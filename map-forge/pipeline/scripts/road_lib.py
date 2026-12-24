"""Road helpers for map_road.py (ref road track): base-game collision with materials, vehicle path nodes (.ynd),
road cross-sections, and the RoadKit bridge (road_kit.cs, CodeWalker.Core, read-only on the Steam GTA V files).
"""
import glob
import math
import os
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict

import numpy as np

import mapkit

HERE = os.path.dirname(os.path.abspath(__file__))
ROADKIT = os.path.dirname(mapkit.EXE) + '/RoadKit.exe'

# GTA V materials.dat indices (read from the game by RoadKit: MAT rows)
ROAD_MATS = {4, 5, 6, 7, 26, 30}          # TARMAC, TARMAC_PAINTED, TARMAC_POTHOLE, RUMBLE_STRIP, ICE_TARMAC, SNOW_TARMAC
PAVE_MATS = {1, 2, 3, 12, 15}             # CONCRETE*, COBBLESTONE, PAVING_SLAB
TRACK_MATS = {21, 31, 32, 35, 36}         # SAND_TRACK, GRAVEL_*, DIRT_TRACK, MUD_HARD (unsealed tracks)
MAT = {'tarmac': 4, 'tarmac_painted': 5, 'concrete': 1, 'paving': 15, 'grass': 47, 'sand': 19, 'dirt': 35}


def ensure_roadkit():
    src = os.path.join(HERE, 'road_kit.cs')
    if os.path.exists(ROADKIT) and os.path.getmtime(ROADKIT) >= os.path.getmtime(src):
        return ROADKIT
    fw = os.path.dirname(mapkit.CSC)
    cw = mapkit.CW_DIR
    refs = ['-r:' + cw + '/' + d for d in ('CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll')]
    r = subprocess.run([mapkit.CSC, '-nologo', '-optimize', '-nowarn:1701,1702'] + refs + ['-r:' + fw + '/netstandard.dll', '-r:System.Xml.dll', '-out:' + ROADKIT, src],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('RoadKit compile failed: ' + r.stdout[-2000:])
    return ROADKIT


def roadkit(*args):
    a = [ensure_roadkit(), mapkit.CW_DIR] + [str(x) for x in args]
    r = subprocess.run(a, capture_output=True, text=True)
    ok = [ln for ln in r.stdout.splitlines() if ln.startswith('ok ')]
    if r.returncode != 0 or not ok:
        raise RuntimeError('RoadKit %s failed: %s' % (args[0], (r.stdout[-1500:] + r.stderr[-500:])))
    return r.stdout


def area_id(x, y):
    """GTA path area (32 x 32 grid of 512 m cells from -8192): nodes<id>.ynd."""
    return int((y + 8192) // 512) * 32 + int((x + 8192) // 512)


def areas_around(x0, y0, x1, y1, pad=512):
    s = set()
    for x in np.arange(x0 - pad, x1 + pad + 1, 256):
        for y in np.arange(y0 - pad, y1 + pad + 1, 256):
            s.add(area_id(x, y))
    return sorted(s)


# ---------------------------------------------------------------- collision with materials

def _fast_surface(csv, cell):
    """studio-fast.exe road-geom surface (optional accelerator, not included) parses coll.csv and builds the grid
    natively, bit-identical to Surface._load + World._index.
    STUDIO_FAST=off forces Python; STUDIO_FAST=<path> picks another exe; a failing exe falls back to Python."""
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(HERE, '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return None
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix='surf-')
    try:
        r = subprocess.run([exe, 'road-geom', 'surface', csv, d, '--cell', repr(cell)], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0:
            print('studio-fast failed (%s), using Python: %s' % (r.returncode, r.stderr[:300]))
            return None
        L = lambda n: np.load(os.path.join(d, n + '.npy'))  # noqa: E731
        names = open(os.path.join(d, 'owners.txt'), encoding='utf-8').read().split('\n')[:-1]
        owner = [names[i] for i in L('owner_id').tolist()]
        matnames = {}
        for ln in open(os.path.join(d, 'matnames.tsv'), encoding='utf-8'):
            k, v = ln.rstrip('\n').split('\t', 1)
            matnames[int(k)] = v
        ids, off = L('idx_ids'), L('idx_off').tolist()
        idx = {(a, b): ids[off[i]:off[i + 1]] for i, (a, b) in enumerate(L('idx_keys').tolist())}
        return L('tri'), L('mat'), owner, matnames, idx
    except Exception as e:  # noqa: BLE001 - locked/missing exe or bad output: Python still gives the right answer
        print('studio-fast failed (%s), using Python' % e)
        return None
    finally:
        shutil.rmtree(d, ignore_errors=True)


class Surface:
    """Base-game static collision with material per triangle (RoadKit `coll` CSV). Only layers that stop peds and
    vehicles (MAP_DYNAMIC) count, as in mapkit.World. sample() = highest surface in a z window."""

    def __init__(self, csv, cell=4.0):
        fast = _fast_surface(csv, cell)
        if fast:
            self.tri, self.mat, self.owner, self.matnames, self.idx = fast
        else:
            self._load(csv)
        n = np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0])
        self.nrm = n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        self.cell = cell
        if not fast:
            self.idx = mapkit.World._index(self.tri, cell)

    def _load(self, csv):
        tri, mat, own = [], [], []
        self.matnames = {}
        for ln in open(csv, encoding='utf-8'):
            if ln.startswith('C,'):
                p = ln.rstrip('\n').split(',')
                if p[2] and 'MAP_DYNAMIC' not in p[2].split('|'):
                    continue
                tri.append(p[5:14])
                mat.append(int(p[3]))
                own.append(p[1])
            elif ln.startswith('MAT,'):
                p = ln.rstrip('\n').split(',')
                self.matnames[int(p[1])] = p[2]
        self.tri = np.array(tri, float).reshape(-1, 3, 3)
        self.mat = np.array(mat, int)
        self.owner = own

    def _near(self, x, y, r=0.01):
        c = self.cell
        ids = [self.idx[(gx, gy)] for gx in range(int(math.floor((x - r) / c)), int(math.floor((x + r) / c)) + 1)
               for gy in range(int(math.floor((y - r) / c)), int(math.floor((y + r) / c)) + 1) if (gx, gy) in self.idx]
        return np.unique(np.concatenate(ids)) if ids else np.zeros(0, int)

    def all_at(self, x, y):
        """[(z, material, normal z, triangle id)] of every triangle above or below (x, y)."""
        out = []
        for i in self._near(x, y):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = self.tri[i]
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue
            u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den
            v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
            w = 1 - u - v
            if min(u, v, w) < -1e-7:
                continue
            out.append((u * az + v * bz + w * cz, int(self.mat[i]), float(abs(self.nrm[i, 2])), int(i)))
        return out

    def sample(self, x, y, z_hint=None, up=1.5, down=3.0, walk=0.6):
        hs = [h for h in self.all_at(x, y) if h[2] >= walk]
        if z_hint is not None:
            hs = [h for h in hs if z_hint - down <= h[0] <= z_hint + up]
        return max(hs) if hs else None

    def plane(self, x, y, z_hint, r=1.0, up=0.6, down=0.6):
        """Least-squares plane z = a x + b y + c of the surface around (x, y): returns (gradient (a, b), rms)."""
        P = []
        for dx in (-r, 0, r):
            for dy in (-r, 0, r):
                h = self.sample(x + dx, y + dy, z_hint, up, down)
                if h:
                    P.append((x + dx, y + dy, h[0]))
        if len(P) < 4:
            return None
        P = np.array(P)
        A = np.c_[P[:, 0] - x, P[:, 1] - y, np.ones(len(P))]
        sol, *_ = np.linalg.lstsq(A, P[:, 2], rcond=None)
        rms = float(np.sqrt(np.mean((A @ sol - P[:, 2]) ** 2)))
        return (float(sol[0]), float(sol[1])), rms


# ---------------------------------------------------------------- vehicle path nodes (.ynd)

class Ynd:
    """CodeWalker YndXml of one area: nodes in file order (vehicle nodes first, then ped nodes)."""

    def __init__(self, path):
        self.path = path
        self.tree = ET.parse(path)
        r = self.tree.getroot()
        self.root = r
        self.area = None
        self.vc = int(r.find('VehicleNodeCount').get('value'))
        self.pc = int(r.find('PedNodeCount').get('value'))
        self.items = list(r.find('Nodes'))
        self.nodes = [node_info(it) for it in self.items]
        if self.nodes:
            self.area = self.nodes[0]['area']


def node_info(it):
    g = lambda k: int(it.find(k).get('value'))  # noqa: E731
    p = it.find('Position')
    links = []
    for l in it.find('Links'):
        links.append({'area': int(l.find('ToAreaID').get('value')), 'node': int(l.find('ToNodeID').get('value')),
                      'f': [int(l.find('Flags%d' % i).get('value')) for i in range(3)], 'len': int(l.find('LinkLength').get('value'))})
    f = [g('Flags%d' % i) for i in range(6)]
    return {'area': g('AreaID'), 'id': g('NodeID'), 'street': it.findtext('StreetName') or '', 'pos': np.array([float(p.get(k)) for k in 'xyz']),
            'f': f, 'links': links, 'water': bool(f[2] & 32), 'offroad': bool(f[0] & 8)}


def lanes(link):
    """(forward, backward) lane counts of a link (Flags2 bits 5-7 and 2-4, CodeWalker YndLink)."""
    f2 = link['f'][2]
    return (f2 >> 5) & 7, (f2 >> 2) & 7


def load_ynds(folder):
    out = {}
    for f in glob.glob(os.path.join(folder, 'nodes*.ynd.xml')):
        y = Ynd(f)
        if y.area is not None:
            out[y.area] = y
    return out


def vehicle_links(ynds):
    """Unique undirected vehicle links (a, b) between land nodes: ((area, id), (area, id), node a, node b, link)."""
    idx = {(y.area, n['id']): n for y in ynds.values() for n in y.nodes[:y.vc]}
    seen, out = set(), []
    for k, n in idx.items():
        for l in n['links']:
            o = idx.get((l['area'], l['node']))
            if o is None or o['water'] or n['water']:
                continue
            key = tuple(sorted([k, (l['area'], l['node'])]))
            if key in seen:
                continue
            seen.add(key)
            out.append((k, (l['area'], l['node']), n, o, l))
    return out


# ---------------------------------------------------------------- geometry helpers

def heading_deg(dx, dy):
    """GTA heading of a direction (0 = +Y north, 90 = west)."""
    return (math.degrees(math.atan2(-dx, dy)) + 360) % 360


def ang_diff(a, b):
    return abs((a - b + 180) % 360 - 180)


def cross_section(surf, c, d, z_hint, half=12.0, step=0.25):
    """Walk across the road at point c (x, y) with direction d (unit, along the road). Returns offsets (left +),
    z, material per sample (None where nothing walkable within +-1.5 m of the previous sample)."""
    nrm = np.array([-d[1], d[0]])
    offs = np.arange(-half, half + 1e-9, step)
    zs, ms = [], []
    for o in offs:
        p = np.asarray(c, float) + o * nrm
        h = surf.sample(p[0], p[1], z_hint, 1.5, 1.5)
        zs.append(h[0] if h else np.nan)
        ms.append(h[1] if h else -1)
    return offs, np.array(zs), np.array(ms)


def road_band(offs, zs, ms, road=ROAD_MATS | TRACK_MATS, max_step=0.12):
    """Contiguous band around offset 0 whose material is road-like and has no kerb-sized step: (left edge, right
    edge) offsets, or None when the centre is not on road."""
    i0 = int(np.argmin(np.abs(offs)))
    if ms[i0] not in road:
        return None

    def walk(sgn):
        i = i0
        while 0 <= i + sgn < len(offs) and ms[i + sgn] in road and abs(zs[i + sgn] - zs[i]) <= max_step:
            i += sgn
        return offs[i]
    return walk(-1), walk(1)
