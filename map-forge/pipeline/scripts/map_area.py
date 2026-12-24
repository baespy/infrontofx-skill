"""Area route (ref): a new piece of map (plaza, platform, building shell) = .ydr + .ytyp (prop-pipeline) + world-space
.ybn collision (<KIT>/tools/mapcol/make_ybn.py, house layout) + .ymap (map_build.py), every file read back.

    python -I map_area.py area.json [--no-preview]

area.json:
  name        archetype name (ez_ prefix); the ymap is <name>_map, the collision <name>_col
  out         output folder
  mesh        visual model (.obj/.glb/.fbx/.blend), front +Y, origin at the base centre, metres
  collision   collision mesh (.obj, same frame; default: the visual mesh). Keep it simple: floors and walls
  at          {"x", "y", "heading"}; the base is snapped to the real ground (map_build gate checks it)
  world       live-map snapshot CSVs (as map_build); max_tris, texture_max, lod_dist (default 300) go to prop-pipeline
Steps: prop (build_prop.py, collision none) -> ground z -> collision .ybn (make_ybn + MapKit xml2bin + read-back:
triangle count and world box) -> ymap + gate + preview (map_build.py with the ybn in archetypes).
Writes <out>/area.json (seconds per step, checks). Exit 0 only when every step passed.
"""
import json
import os
import subprocess
import sys
import time

import numpy as np

_SELF = os.path.dirname(os.path.abspath(__file__))
HERE = _SELF
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

PROP = os.path.join(os.path.dirname(HERE), '..', '..', 'prop-forge', 'pipeline', 'scripts', 'build_prop.py')
MAKE_YBN = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/mapcol/make_ybn.py'


def _fast(a):
    """studio-fast.exe map-area (optional accelerator, not included): main() in Rust, same stdout, stderr,
    exit code and side files. STUDIO_FAST=off forces Python; STUDIO_FAST=<path>
    picks another exe; exit 4 (or any unexpected failure) returns None so the Python path below answers."""
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return None
    try:
        child_env = dict(os.environ, STUDIO_FAST_PY=sys.executable)
        r = subprocess.run([exe, 'map-area'] + list(a), capture_output=True, env=child_env)
        if r.returncode not in (0, 1):
            sys.stderr.write('studio-fast failed (%s), using Python: %s\n' % (r.returncode, ' '.join(r.stderr[:300].decode('utf-8', 'replace').split())))
            return None
        if r.stdout:
            sys.stdout.write(r.stdout.decode('utf-8'))
        if r.stderr:
            sys.stderr.write(r.stderr.decode('utf-8'))
        return r.returncode
    except Exception as e:  # noqa: BLE001 - locked/missing exe: the Python path still gives the right answer
        sys.stderr.write('studio-fast failed (%s), using Python\n' % e)
        return None


def read_obj(path):
    v, f = [], []
    for ln in open(path, encoding='utf-8', errors='replace'):
        p = ln.split()
        if not p:
            continue
        if p[0] == 'v':
            # OBJ is Y-up; Blender's importer (and so the .ydr) turns (x, y, z) into (x, -z, y). Do the same here, or the
            # collision lies flat while the model stands up (ref: the test stage became a wall and only the
            # visual/collision agreement check caught it)
            x_, y_, z_ = (float(x) for x in p[1:4])
            v.append([x_, -z_, y_])
        elif p[0] == 'f':
            idx = [int(x.split('/')[0]) for x in p[1:]]
            idx = [i - 1 if i > 0 else len(v) + i for i in idx]
            for k in range(1, len(idx) - 1):
                f.append([idx[0], idx[k], idx[k + 1]])
    return v, f


def main(path, preview=True):
    rc = _fast([path] + ([] if preview else ['--no-preview']))
    if rc is not None:
        return rc
    a = json.load(open(path, encoding='utf-8'))
    out, name = a['out'], a['name']
    os.makedirs(out, exist_ok=True)
    T, checks = {}, []
    t0 = time.time()

    # 1 visual prop through prop-pipeline (its own gate: lint, CodeWalker read-back, triangles, archetype)
    t = time.time()
    pspec = {'name': name, 'out': os.path.join(out, 'prop').replace('\\', '/'), 'source': {'type': 'file', 'path': a['mesh']},
             'max_tris': a.get('max_tris', 20000), 'texture_max': a.get('texture_max', 1024), 'collision': 'none',
             'lod_dist': a.get('lod_dist', 300), 'flags': 32}
    sp = os.path.join(out, 'prop_spec.json')
    json.dump(pspec, open(sp, 'w'), indent=1)
    r = subprocess.run([sys.executable, '-I', os.path.abspath(PROP), sp], capture_output=True, text=True)
    T['prop'] = time.time() - t
    ok = r.returncode == 0
    checks.append({'check': 'prop-pipeline gate', 'ok': ok, 'detail': (r.stdout.strip().splitlines() or ['?'])[-1][:300]})
    if not ok:
        print(r.stdout[-1500:] + r.stderr[-500:])
        return finish(out, T, checks, t0)
    ydr = os.path.join(pspec['out'], 'stream', name + '.ydr')
    ytyp = os.path.join(pspec['out'], 'stream', name + '.ytyp')

    # 2 ground z at the origin (collision first, live snapshot + base game around it)
    t = time.time()
    x, y, hd = a['at']['x'], a['at']['y'], a['at'].get('heading', 0.0)
    worlds = list(a.get('world', []))
    vcsv = os.path.join(out, 'vanilla_area.csv')
    if os.path.isdir(mapkit.GTA_DIR):
        mapkit.vanilla([(x - 40, y - 40, x + 40, y + 40)], vcsv, entities=False)
        worlds.append(vcsv)
    w = mapkit.World(worlds, region=(x - 60, y - 60, x + 60, y + 60))
    g = w.ground(x, y, a['at'].get('z'), up=500 if a['at'].get('z') is None else 1.5, down=500 if a['at'].get('z') is None else 6)
    T['ground'] = time.time() - t
    if g is None:
        checks.append({'check': 'ground', 'ok': False, 'detail': 'no ground under (%.1f, %.1f): give at.z measured in game' % (x, y)})
        return finish(out, T, checks, t0)
    z = g[0]

    # 3 collision ybn in world space, read back
    t = time.time()
    cv, cf = read_obj(a.get('collision') or a['mesh'])
    # prop-pipeline puts the origin at the base centre (XY box centre, lowest z = 0): apply the same shift to the
    # collision, measured on the visual mesh when it is an OBJ
    ref = np.array(read_obj(a['mesh'])[0] if a['mesh'].lower().endswith('.obj') else cv, float)
    shift = np.array([(ref[:, 0].min() + ref[:, 0].max()) / 2, (ref[:, 1].min() + ref[:, 1].max()) / 2, ref[:, 2].min()])
    cv = (np.array(cv, float) - shift).tolist()
    # the visual model (CodeWalker's ydr box) and the collision mesh must occupy the same space in model coordinates
    dcsv = os.path.join(out, 'ydr_box.csv')
    mapkit.dump([ydr], dcsv)
    drow = mapkit.read_rows([dcsv]).get('D', [])
    cva = np.array(cv, float)
    if drow and len(cva):
        dmin, dmax = np.array(list(map(float, drow[0][2:5]))), np.array(list(map(float, drow[0][5:8])))
        gap = float(max(np.abs(dmin - cva.min(0)).max(), np.abs(dmax - cva.max(0)).max()))
        tolm = a.get('agree_m', 0.10)
        checks.append({'check': 'visual = collision', 'ok': gap <= tolm,
                       'detail': 'ydr box %s..%s vs collision %s..%s (largest gap %.2f m, limit %.2f)' % (
                           np.round(dmin, 2).tolist(), np.round(dmax, 2).tolist(), np.round(cva.min(0), 2).tolist(), np.round(cva.max(0), 2).tolist(), gap, tolm)})
        if gap > tolm:
            return finish(out, T, checks, t0)
        if a.get('expect_size_m'):  # width (x), depth (y), height (z) the design calls for: catches a model lying on its side
            size, want_s = dmax - dmin, np.array(a['expect_size_m'], float)
            bad = float(np.abs(size - want_s).max())
            checks.append({'check': 'size as designed', 'ok': bad <= tolm,
                           'detail': 'ydr size %s m, design %s m (largest gap %.2f m)' % (np.round(size, 2).tolist(), want_s.tolist(), bad)})
            if bad > tolm:
                return finish(out, T, checks, t0)
    mesh = {'verts': cv, 'tris': cf, 'frame': {'origin': [x, y, z], 'heading': hd}}
    mj = os.path.join(out, name + '_col.mesh.json')
    json.dump(mesh, open(mj, 'w'))
    xml = os.path.join(out, name + '_col.ybn.xml')
    r = subprocess.run([sys.executable, '-I', MAKE_YBN, mj, xml], capture_output=True, text=True)
    ybn = os.path.join(out, 'collision', name + '_col.ybn')
    ok = r.returncode == 0
    if ok:
        mapkit.xml2bin(xml, ybn)
        rb = os.path.join(out, 'collision_readback.csv')
        mapkit.dump([ybn], rb)
        rows = mapkit.read_rows([rb])
        tris = np.array([list(map(float, p[2:11])) for p in rows.get('T', [])], float).reshape(-1, 3, 3)
        R = mapkit.rot_matrix(mapkit.quat_heading(hd))
        want = np.array(cv, float) @ R.T + [x, y, z]
        d_lo = np.abs(tris.reshape(-1, 3).min(0) - want.min(0)).max() if len(tris) else 99
        d_hi = np.abs(tris.reshape(-1, 3).max(0) - want.max(0)).max() if len(tris) else 99
        ok = bool(len(tris) > 0 and d_lo < 0.03 and d_hi < 0.03)
        detail = 'CodeWalker read %d triangles (make_ybn: %s); world box matches the mesh within %.3f m' % (
            len(tris), (r.stdout.strip().splitlines() or [''])[-1].split(':', 1)[-1].strip()[:80], max(d_lo, d_hi))
    else:
        detail = (r.stdout + r.stderr)[-300:]
    checks.append({'check': 'collision ybn', 'ok': ok, 'detail': detail})
    T['collision'] = time.time() - t
    if not ok:
        return finish(out, T, checks, t0)

    # 4 ymap + gate + preview through map_build (the ybn ships beside the ydr/ytyp)
    t = time.time()
    bspec = {'name': name + '_map', 'out': os.path.join(out, 'map').replace('\\', '/'), 'world': a.get('world', []),
             'archetypes': [ytyp, ydr], 'extra_stream': [ybn],
             'placements': [{'id': name, 'archetype': name, 'x': x, 'y': y, 'z': z, 'heading': hd, 'lod': a.get('lod_dist', 300)}],
             'tolerance': a.get('tolerance', {'ground_m': 0.10, 'clear_m': 0.05}), 'ignore_owners': [name + '_col']}
    bp = os.path.join(out, 'map_spec.json')
    json.dump(bspec, open(bp, 'w'), indent=1)
    args = [sys.executable, '-I', os.path.join(HERE, 'map_build.py'), bp] + ([] if preview else ['--no-preview'])
    r = subprocess.run(args, capture_output=True, text=True)
    T['map'] = time.time() - t
    print(r.stdout[-2500:])
    checks.append({'check': 'map gate', 'ok': r.returncode == 0, 'detail': [ln for ln in r.stdout.splitlines() if ln.startswith('GATE')][-1:] or r.stderr[-300:]})
    return finish(out, T, checks, t0)


def finish(out, T, checks, t0):
    T['total'] = time.time() - t0
    ok = all(c['ok'] for c in checks)
    json.dump({'pass': ok, 'seconds': {k: round(v, 2) for k, v in T.items()}, 'checks': checks}, open(os.path.join(out, 'area.json'), 'w'), indent=1)
    for c in checks:
        print('%-5s %-20s %s' % ('PASS' if c['ok'] else 'FAIL', c['check'], c['detail']))
    print('AREA %s  %.1f s' % ('PASS' if ok else 'FAIL', T['total']))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], preview='--no-preview' not in sys.argv))
