"""Find clear, flat spots for an object near a point (ref): ground under the whole footprint within `flat` m and no
live triangle inside the object's real shape (or its box). Uses the same World and checks as the gate.

    python -I map_find_spot.py <world.csv>[,<more.csv>] <model .ydr|.obj> <x> <y> [--radius 40] [--step 4] [--heading 0]
           [--flat 0.10] [--top 5] [--vanilla] [--z <ped or ground z> [--dz 2]]
--z keeps the search on the level of the original point (ref: without it the highest surface wins, so the best
spots for a ground kiosk at v6 came back on a canopy roof 5 m up).
Prints the best spots (clearance order) as JSON lines {x, y, z, heading, slope}. Read-only.
"""
import json
import os
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
import mapkit  # noqa: E402


def _fast(a):
    """studio-fast.exe map-find-spot (optional accelerator, not included): main() in Rust, same stdout, stderr,
    exit code and side files. STUDIO_FAST=off forces Python; STUDIO_FAST=<path>
    picks another exe; exit 4 (or any unexpected failure) returns None so the Python path below answers."""
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return None
    import subprocess
    try:
        r = subprocess.run([exe, 'map-find-spot'] + list(a), capture_output=True)
        if r.returncode not in (0, 1):
            sys.stderr.write('studio-fast failed (%s), using Python: %s\n' % (r.returncode, r.stderr[:300].decode('utf-8', 'replace').strip()))
            return None
        if r.stdout:
            sys.stdout.write(r.stdout.decode('utf-8'))
        if r.stderr:
            sys.stderr.write(r.stderr.decode('utf-8'))
        return r.returncode
    except Exception as e:  # noqa: BLE001 - locked/missing exe: the Python path still gives the right answer
        sys.stderr.write('studio-fast failed (%s), using Python\n' % e)
        return None


def model_tris(path, tmp):
    if path.lower().endswith('.obj'):
        import map_area
        v, f = map_area.read_obj(path)
        v = np.array(v, float)
        v -= [(v[:, 0].min() + v[:, 0].max()) / 2, (v[:, 1].min() + v[:, 1].max()) / 2, v[:, 2].min()]
        return v[np.array(f)]
    csv = os.path.join(tmp, 'spot_model.csv')
    mapkit.dump([path], csv)
    return np.array([list(map(float, p[2:11])) for p in mapkit.read_rows([csv]).get('T', []) if p[1].startswith('ydr:')], float).reshape(-1, 3, 3)


def main(a):
    rc = _fast(a)
    if rc is not None:
        return rc
    opt = {'--radius': 40.0, '--step': 4.0, '--heading': 0.0, '--flat': 0.10, '--top': 5, '--z': None, '--dz': 2.0}
    pos, i, van = [], 0, False
    while i < len(a):
        if a[i] in opt:
            opt[a[i]] = float(a[i + 1])
            i += 2
        elif a[i] == '--vanilla':
            van, i = True, i + 1
        else:
            pos.append(a[i])
            i += 1
    worlds, model, x0, y0 = pos[0].split(','), pos[1], float(pos[2]), float(pos[3])
    tmp = os.path.dirname(os.path.abspath(worlds[0]))
    r = opt['--radius']
    if van and os.path.isdir(mapkit.GTA_DIR):
        v = os.path.join(tmp, 'spot_vanilla.csv')
        mapkit.vanilla([(x0 - r - 20, y0 - r - 20, x0 + r + 20, y0 + r + 20)], v)
        worlds.append(v)
    w = mapkit.World(worlds, region=(x0 - r - 30, y0 - r - 30, x0 + r + 30, y0 + r + 30))
    m = model_tris(model, tmp)
    lo, hi = m.reshape(-1, 3).min(0), m.reshape(-1, 3).max(0)
    q = mapkit.quat_heading(opt['--heading'])
    found = []
    st = opt['--step']
    for dx in np.arange(-r, r + 0.01, st):
        for dy in np.arange(-r, r + 0.01, st):
            x, y = x0 + dx, y0 + dy
            if opt['--z'] is None:
                g = w.ground(x, y, None, up=500, down=500)
            else:
                g = w.ground(x, y, opt['--z'], up=opt['--dz'], down=opt['--dz'])
            if g is None:
                continue
            corners = mapkit.box_corners(lo, hi, (x, y, g[0]), q)[[0, 2, 4, 6]]
            gz = [w.ground(c[0], c[1], g[0]) for c in corners]
            if any(v is None for v in gz):
                continue
            zs = [v[0] for v in gz] + [g[0]]
            slope = max(zs) - min(zs)
            if slope > opt['--flat']:
                continue
            z = max(zs)
            if w.shape_hits(m, (x, y, z), q, floor_z=z):
                continue
            found.append({'x': round(x, 2), 'y': round(y, 2), 'z': round(z, 3), 'heading': opt['--heading'], 'slope': round(slope, 3),
                          'dist': round(float(np.hypot(dx, dy)), 1)})
    found.sort(key=lambda s: (s['dist'], s['slope']))
    for s in found[:int(opt['--top'])]:
        print(json.dumps(s))
    print('%d clear flat spots of %d probed' % (len(found), int((2 * r / st + 1) ** 2)), file=sys.stderr)
    return 0 if found else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
