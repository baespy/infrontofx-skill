"""Asset side of map_render.py / map_catalog.py (ref): the render_assets.exe bridge, the per-name model cache and
the live-server snapshot index.

Cache root: env EZ_MAPRENDER_CACHE or %LOCALAPPDATA%/infrontofx/maprender/cache
    models/<key>.json + .bin   one textured model (all geometries of the high LOD, model space)
    tex/<txd>/<texture>.png    textures at most 512 px (embedded ones under "@<key>")
    scenes/<id>.csv            base-game entities of a region (render_assets.exe S rows)
    names.json                 hash -> archetype name learnt from earlier runs
    server/<snapshot>.pkl      live-server entities and archetype names from the snapshot's world CSV
key = archetype name for a base-game model, name@<bytes>_<mtime s> for a loose server/new file (the loose file wins).
"""
import atexit
import hashlib
import json
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

LOCAL = os.environ.get('LOCALAPPDATA', os.path.expanduser('~')).replace('\\', '/')
EXE = LOCAL + '/infrontofx/maprender/render_assets.exe'
CACHE = os.environ.get('EZ_MAPRENDER_CACHE', LOCAL + '/infrontofx/maprender/cache').replace('\\', '/')
SNAPSHOT_PTR = os.environ.get('EZ_MAP_SNAPSHOT_PTR', (os.environ.get('EZ_SNAPSHOT_ROOT') or os.path.expanduser('~/map-kit-data/map-snapshot')).replace(os.sep, '/').rstrip('/') + '/latest.json')  # ref: render against a what-if copy of the live maps
MODEL_EXT = ('.ydr', '.yft')


def ensure_exe():
    src = os.path.join(HERE, 'render_assets.cs')
    if os.path.exists(EXE) and os.path.getmtime(EXE) >= os.path.getmtime(src):
        return EXE
    os.makedirs(os.path.dirname(EXE), exist_ok=True)
    fw = os.path.dirname(mapkit.CSC)
    cw = mapkit.CW_DIR
    refs = ['-r:' + cw + '/' + d for d in ('CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll')]
    r = subprocess.run([mapkit.CSC, '-nologo', '-optimize', '-nowarn:1701,1702'] + refs +
                       ['-r:' + fw + '/netstandard.dll', '-r:System.Xml.dll', '-r:System.Drawing.dll', '-out:' + EXE, src],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('render_assets compile failed: ' + r.stdout[-2000:])
    return EXE


# ---------------------------------------------------------------- loose files (server snapshot, new build files)

class Loose:
    """name.ext -> path over several folders. The NEWEST file of a name wins (a model rebuilt in its source folder must beat
    the older copy in the build's stream/ folder, ref); equal mtimes: the earlier folder wins. render_assets.exe takes the
    first folder that holds a name, so where the newest file is not in the first folder holding that name, hard links of the
    winners (same mtime, so the same cache key) go into a pick folder that is passed first in `dirs`."""

    def __init__(self, dirs):
        given = [d for d in dirs if d and os.path.isdir(d)]
        allf = {}
        for d in given:
            for root, _, fs in os.walk(d):
                for f in fs:
                    n = f.lower()
                    if n.endswith(MODEL_EXT + ('.ytd', '.ytyp')):
                        allf.setdefault(n, []).append(os.path.join(root, f).replace('\\', '/'))
        self.files, self.overrides, self.pick = {}, [], None
        for n, ps in allf.items():
            best = ps[0]
            for p in ps[1:]:
                if os.path.getmtime(p) > os.path.getmtime(best):
                    best = p
            self.files[n] = best
            if best != ps[0]:
                self.overrides.append({'file': n, 'used': best, 'shadowed': ps[0]})
        self.dirs = given
        if self.overrides:
            self.pick = tempfile.mkdtemp(prefix='loose_pick_')
            atexit.register(shutil.rmtree, self.pick, True)
            for o in self.overrides:
                dst = os.path.join(self.pick, o['file'])
                try:
                    os.link(o['used'], dst)
                except OSError:
                    shutil.copy2(o['used'], dst)
            self.dirs = [self.pick.replace('\\', '/')] + given

    def names(self):
        """joaat -> name for every loose model (server ymaps only store the hash)."""
        return {mapkit.joaat(n.rsplit('.', 1)[0]): n.rsplit('.', 1)[0] for n in self.files if n.endswith(MODEL_EXT)}

    def model(self, name):
        for ext in MODEL_EXT:
            p = self.files.get(name + ext)
            if p:
                return p
        return None

    def key(self, name):
        p = self.model(name)
        if not p:
            return name
        st = os.stat(p)
        return '%s@%d_%d' % (name, st.st_size, int(st.st_mtime))


def model_path(key, cache=CACHE):
    return cache + '/models/' + key + '.json'


def have(key, cache=CACHE):
    return os.path.exists(model_path(key, cache))


def load_names(cache=CACHE):
    p = cache + '/names.json'
    if os.path.exists(p):
        with open(p, encoding='utf-8') as f:
            return {int(k): v for k, v in json.load(f).items()}
    return {}


def save_names(names, cache=CACHE):
    os.makedirs(cache, exist_ok=True)
    tmp = cache + '/names.json.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({str(k): v for k, v in names.items()}, f)
    os.replace(tmp, cache + '/names.json')


def load_missing(cache=CACHE):
    """Requests render_assets.exe could not resolve or export before (an unknown hash, an escrow-encrypted file):
    skipped on later runs so one bad name does not cost a 15-50 s CodeWalker start every time. EZ_RENDER_RETRY=1 retries."""
    p = cache + '/missing.json'
    if os.environ.get('EZ_RENDER_RETRY') or not os.path.exists(p):
        return {}
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def add_missing(reqs, cache=CACHE):
    m = load_missing(cache)
    m.update({r: time.strftime('%Y-%m-%dT%H:%M:%S') for r in reqs})
    with open(cache + '/missing.json', 'w', encoding='utf-8') as f:
        json.dump(m, f, indent=0)


def run_exe(cache=CACHE, region=None, scene_out=None, exclude=None, dirs=(), jobs=(), maxtex=512, log=None):
    """One render_assets.exe run: scene listing for `region` and/or model export for `jobs` (names or '#hash').
    Returns {request: (hash, name, key, status)} for the jobs, and the stdout tail."""
    ensure_exe()
    os.makedirs(cache, exist_ok=True)
    stamp = '%d_%d' % (os.getpid(), int(time.time() * 1000))
    args = [EXE, mapkit.CW_DIR, mapkit.GTA_DIR, cache, 'run', '--maxtex', str(maxtex)]
    if region is not None:
        args += ['--region', ','.join('%.2f' % v for v in region), '--scene-out', scene_out]
        if exclude:
            args += ['--exclude', exclude]
    for d in dirs:
        args += ['--files', d]
    jp = rp = None
    if jobs:
        jp = cache + '/jobs_%s.txt' % stamp
        rp = cache + '/resolved_%s.csv' % stamp
        with open(jp, 'w', encoding='utf-8') as f:
            f.write('\n'.join(jobs))
        args += ['--jobs', jp, '--resolved-out', rp]
    r = subprocess.run(args, capture_output=True, text=True)
    out = '\n'.join(ln for ln in r.stdout.splitlines() if not ln.startswith('[cache]') and not ln.startswith('   at '))
    if log:
        with open(log, 'a', encoding='utf-8') as f:
            f.write(out + '\n' + r.stderr)
    if r.returncode != 0 or 'ok models' not in out:
        raise RuntimeError('render_assets failed: ' + out[-1500:] + r.stderr[-800:])
    res = {}
    if rp and os.path.exists(rp):
        with open(rp, encoding='utf-8') as f:
            for ln in f:
                p = ln.rstrip('\n').split(',')
                res[p[1]] = (int(p[2]), p[3], p[4], p[5])
        names = load_names(cache)
        for req, (h, name, key, st) in res.items():
            if name:
                names[h] = name
        save_names(names, cache)
        add_missing([req for req, v in res.items() if v[3] != 'ok'], cache)
    for p in (jp, rp):
        if p and os.path.exists(p):
            os.remove(p)
    return res, out[-600:]


# ---------------------------------------------------------------- live server snapshot

def snapshot_dir():
    with open(SNAPSHOT_PTR, encoding='utf-8') as f:
        return json.load(f)['snapshot'].replace('\\', '/')


def server_index(snap=None, cache=CACHE):
    """Live-server entities (E rows) and archetype names (A rows, ydr D rows) from the snapshot world CSV, cached as a
    small pickle (the CSV cache pickle holds 3.7 M triangles we do not need)."""
    snap = snap or snapshot_dir()
    sid = os.path.basename(snap.rstrip('/'))
    out = cache + '/server/' + sid + '.pkl'
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(__file__):
        with open(out, 'rb') as f:
            return pickle.load(f)
    csv = snap + '/world_live.csv'
    rows = None
    pk = csv + '.cache.pkl'
    if os.path.exists(pk):
        with open(pk, 'rb') as f:
            rows = pickle.load(f)['rows']
    else:
        rows = {}
        with open(csv, encoding='utf-8') as f:
            for ln in f:
                if ln[:2] in ('E,', 'A,', 'D,', 'M,'):
                    p = ln.rstrip('\n').split(',')
                    rows.setdefault(p[0], []).append(p)
    names = {}
    for p in rows.get('D', []):
        names[mapkit.joaat(p[1])] = p[1].lower()
    for p in rows.get('A', []):
        if not p[3].isdigit():  # MapKit writes the hash when CodeWalker does not know the name
            names[int(p[2])] = p[3].lower()
    ents, seen = [], set()
    for p in rows.get('E', []):
        if p[15] not in ('LODTYPES_DEPTH_HD', 'LODTYPES_DEPTH_ORPHANHD'):
            continue
        pos = tuple(map(float, p[3:6]))
        k = (p[2], tuple(round(v, 2) for v in pos))
        if k in seen:  # map resources often ship the same entity in several ymaps
            continue
        seen.add(k)
        ents.append((p[1], int(p[2]), pos, tuple(map(float, p[6:10])), float(p[10]), float(p[11]), float(p[12]), p[15]))
    data = {'snapshot': snap, 'names': names, 'entities': ents, 'ymaps': sorted({p[1] for p in rows.get('M', [])})}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'wb') as f:
        pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
    return data


def region_id(region, exclude_path):
    ex = ''
    if exclude_path and os.path.exists(exclude_path):
        with open(exclude_path, encoding='utf-8') as f:
            ex = f.read()
    h = hashlib.sha1((','.join('%.0f' % v for v in region) + '|' + ex).encode()).hexdigest()[:10]
    return '%.0f_%.0f_%.0f_%.0f_%s' % (tuple(region) + (h,))


def read_scene(path):
    out = []
    with open(path, encoding='utf-8') as f:
        for ln in f:
            p = ln.rstrip('\n').split(',')
            if p[0] != 'S':
                continue
            out.append({'ymap': p[1], 'hash': int(p[2]), 'name': p[3], 'key': p[4], 'pos': tuple(map(float, p[5:8])),
                        'rot': tuple(map(float, p[8:12])), 'sxy': float(p[12]), 'sz': float(p[13]), 'lod': float(p[14]),
                        'level': p[15], 'time': int(p[16])})
    return out


def load_model(key, cache=CACHE):
    """(meta json, bin bytes as numpy uint8) of a cached model."""
    with open(model_path(key, cache), encoding='utf-8') as f:
        meta = json.load(f)
    return meta, np.fromfile(cache + '/models/' + key + '.bin', dtype=np.uint8)


def model_bounds(key, cache=CACHE):
    """(lo, hi) of the model's real vertices (some drawables carry a box that misses part of the mesh: prop_bench_07)."""
    meta, raw = load_model(key, cache)
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for g in meta['geoms']:
        nv, o = g['nv'], g['off']
        if nv == 0:
            continue
        P = np.frombuffer(raw[o:o + nv * 12].tobytes(), dtype=np.float32).reshape(nv, 3)
        P = P[np.isfinite(P).all(1)]
        if len(P):
            lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
    if not np.isfinite(lo).all():
        return list(meta['bbmin']), list(meta['bbmax'])
    return lo.tolist(), hi.tolist()
