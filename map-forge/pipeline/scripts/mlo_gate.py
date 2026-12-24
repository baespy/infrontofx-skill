"""Gate checks for MLO buildings (ref), called by map_mlo when the spec has shell parts, portal kinds or a site:
textures read back from the .ydrs, glass shader and where glass sits, window and door portals against the read-back
visual and collision triangles, walkable floors per room, timecycle names that exist in the game, the real ground.
Also the read-back injections and collision edits the mutation tests use. `M` is the map_mlo module (shared helpers).
"""
import json
import math
import os

import numpy as np

import mapkit

GLASS = {mapkit.joaat(n) for n in ('glass', 'glass_pv', 'glass_env', 'glass_pv_env', 'glass_spec', 'glass_reflect', 'glass_emissive',
                                   'glass_emissivenight', 'glass_breakable', 'glass_normal_spec_reflect', 'glass_displacement')}
DXT = {'D3DFMT_DXT1', 'D3DFMT_DXT3', 'D3DFMT_DXT5', 'D3DFMT_ATI1', 'D3DFMT_ATI2', 'D3DFMT_BC7'}


def base_arch_xml(p, lod):
    lo, hi = np.array(p['bb'][0]), np.array(p['bb'][1])
    c, r = (lo + hi) / 2, float(np.linalg.norm(hi - lo) / 2)
    f = lambda v: ('%.6f' % float(v)).rstrip('0').rstrip('.') or '0'
    v3 = lambda tag, v: '   <%s x="%s" y="%s" z="%s" />' % (tag, f(v[0]), f(v[1]), f(v[2]))
    return '\n'.join(['  <Item type="CBaseArchetypeDef">', '   <lodDist value="%s" />' % f(lod), '   <flags value="0" />', '   <specialAttribute value="0" />',
                      v3('bbMin', lo), v3('bbMax', hi), v3('bsCentre', c), '   <bsRadius value="%s" />' % f(r), '   <hdTextureDist value="%s" />' % f(min(lod, 100)),
                      '   <name>%s</name>' % p['archetype'], '   <textureDictionary />', '   <clipDictionary />', '   <drawableDictionary />',
                      '   <physicsDictionary />', '   <assetType>ASSET_TYPE_DRAWABLE</assetType>', '   <assetName>%s</assetName>' % p['archetype'],
                      '   <extensions />', '  </Item>'])


def tcmods(M):
    """Every timecycle modifier name in the game's timecycle XML files (MapMlo tcmods, cached beside MapMlo.exe)."""
    p = os.path.dirname(M.EXE) + '/tcmods.json'
    if not os.path.exists(p):
        code, txt = M.mapmlo('tcmods', mapkit.GTA_DIR, p)
        if code != 0:
            raise RuntimeError('tcmods failed: ' + txt[-400:])
    d = json.load(open(p, encoding='utf-8'))
    return {mapkit.joaat(n.strip()): n.strip() for n in d['names']}, len(d['files'])


def hash_of(s):
    if s is None:
        return 0
    return int(s) if str(s).isdigit() else mapkit.joaat(s)


# ---------------------------------------------------------------- read-back geometry

def ydr_tris(rb, shell):
    """Shell triangles from the typed .ydr read-back, in interior space: (tris (n,3,3), is_glass (n,), texture name (n,))."""
    shift = {p['archetype'].lower(): np.array(p['shift'], float) for p in shell.get('parts', [])}
    T, G, N = [], [], []
    for f in rb['files']:
        if f.get('kind') != 'ydr':
            continue
        nm = os.path.splitext(os.path.basename(f['file']))[0].lower()
        sh = shift.get(nm, np.zeros(3))
        for gm in f['geometries']:
            s = f['shaders'][gm['shader']] if gm['shader'] < len(f['shaders']) else None
            t = np.array(gm.get('tri', []), float).reshape(-1, 3, 3) + sh
            T.append(t)
            G += [bool(s and s['name'] in GLASS)] * len(t)
            tex = next((x['texture'] for x in (s['textures'] if s else []) if x['texture']), '?')
            N += [tex] * len(t)
    if not T:
        return np.zeros((0, 3, 3)), np.zeros(0, bool), []
    return np.vstack(T), np.array(G, bool), N


def col_tris(rb):
    yb = next((f for f in rb['files'] if f.get('kind') == 'ybn'), None)
    if not yb or 'tri' not in yb:
        return np.zeros((0, 3, 3)), np.zeros(0, int)
    a = np.array(yb['tri'], float)
    return a[:, :9].reshape(-1, 3, 3), a[:, 9].astype(int)


def up_hits(tris, pts, zlo, zhi, min_nz=0.7):
    """For each point (x, y): index of an up-facing triangle under it with z in [zlo, zhi] (highest), else -1."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    nz = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    ids = np.nonzero(nz >= min_nz)[0]
    if len(ids) == 0 or len(pts) == 0:
        return np.full(len(pts), -1, int)
    t = tris[ids]
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    den = np.where(np.abs(den) < 1e-12, np.nan, den)
    P = np.asarray(pts, float)
    px, py = P[:, 0:1] - c[None, :, 0], P[:, 1:2] - c[None, :, 1]
    u = ((b[:, 1] - c[:, 1]) * px + (c[:, 0] - b[:, 0]) * py) / den
    v = ((c[:, 1] - a[:, 1]) * px + (a[:, 0] - c[:, 0]) * py) / den
    w = 1 - u - v
    z = u * a[:, 2] + v * b[:, 2] + w * c[:, 2]
    with np.errstate(invalid='ignore'):
        ok = (u >= -1e-6) & (v >= -1e-6) & (w >= -1e-6) & (z >= zlo) & (z <= zhi)
    zz = np.where(ok, z, -np.inf)
    best = np.argmax(zz, axis=1)
    return np.where(np.isfinite(zz[np.arange(len(P)), best]), ids[best], -1)


def portal_samples(c):
    c = np.asarray(c, float)
    uv = [(u, v) for u in (0.2, 0.4, 0.6, 0.8) for v in (0.2, 0.4, 0.6, 0.8)]
    return np.array([(1 - u) * (1 - v) * c[0] + u * (1 - v) * c[1] + u * v * c[2] + (1 - u) * v * c[3] for u, v in uv])


# ---------------------------------------------------------------- site (real ground)

def site_data(spec, shell, out):
    at = spec['at']
    hd = math.radians(at.get('heading', 0.0))
    R = np.array([[math.cos(hd), -math.sin(hd)], [math.sin(hd), math.cos(hd)]])
    lo, hi = np.array(shell['box'][0]), np.array(shell['box'][1])
    corners = np.array([[lo[0], lo[1]], [hi[0], lo[1]], [hi[0], hi[1]], [lo[0], hi[1]]]) @ R.T + (at['x'], at['y'])
    pad = 6.0
    region = (corners[:, 0].min() - pad, corners[:, 1].min() - pad, corners[:, 0].max() + pad, corners[:, 1].max() + pad)
    w = mapkit.World(list(spec['site']['world']), region=region)
    samples = []
    for lx in np.linspace(lo[0] + 0.05, hi[0] - 0.05, 25):
        for ly in np.linspace(lo[1] + 0.05, hi[1] - 0.05, 18):
            wx, wy = R @ np.array([lx, ly]) + (at['x'], at['y'])
            r = w.ground(wx, wy, at['z'], up=at['z'] - (at['z'] + lo[2]) + 5, down=40)
            samples.append([lx, ly, None if r is None else r[0], None if r is None else r[1]])
    inside = []
    for e in w.entities:
        if e['sxy'] < 0.01 and e['sz'] < 0.01:
            continue                       # neutered by a strip (scale 0.001): not drawn, not in the way
        p = np.linalg.solve(R, np.array(e['pos'][:2]) - (at['x'], at['y']))
        if lo[0] - 0.2 <= p[0] <= hi[0] + 0.2 and lo[1] - 0.2 <= p[1] <= hi[1] + 0.2 and at['z'] + lo[2] - 2 <= e['pos'][2] <= at['z'] + hi[2] + 2:
            inside.append({'hash': e['hash'], 'pos': [round(v, 2) for v in e['pos']]})
    return {'samples': samples, 'entities_inside': inside, 'world': spec['site']['world']}


# ---------------------------------------------------------------- mutation helpers

def inject(rb, kind, m, shell):
    """Change the read-back the way a broken file would read (mutation tests only)."""
    ydrs = [f for f in rb['files'] if f.get('kind') == 'ydr']
    if kind == 'no_mips' and ydrs and ydrs[0]['textures']:
        ydrs[0]['textures'][0]['levels'] = 1
    elif kind == 'glass_door':
        door = next(p for p in m['portals'] if p.get('kind', 'door') == 'door' and p['to'] == 0)
        f = next(f for f in ydrs if any(s and s['name'] in GLASS for s in f['shaders']))
        si = next(i for i, s in enumerate(f['shaders']) if s and s['name'] in GLASS)
        nm = os.path.splitext(os.path.basename(f['file']))[0].lower()
        sh = np.array(next(p['shift'] for p in shell['parts'] if p['archetype'].lower() == nm), float)
        c = np.array(door['corners'], float) - sh
        f['geometries'].append({'shader': si, 'triangles': 2, 'vertices': 4, 'layout': 'injected', 'tri': [c[[0, 1, 2]].ravel().tolist(), c[[0, 2, 3]].ravel().tolist()]})


def col_edit(path, kind, spec, out):
    """Write a broken copy of the collision OBJ (mutation tests only). Returns the new path."""
    L = open(path, encoding='utf-8').read().splitlines()
    V = [list(map(float, l.split()[1:4])) for l in L if l.startswith('v ')]
    to_z = lambda v: (v[0], -v[2], v[1])
    dst = os.path.join(out, 'collision_mut.obj')
    if kind == 'wall_in_door':
        door = next(p for p in spec['portals'] if p.get('kind', 'door') == 'door' and p['to'] == 'limbo')
        n0 = len(V)
        L += ['v %f %f %f' % (x, z, -y) for x, y, z in door['corners']]
        L.append('f %d %d %d %d' % (n0 + 1, n0 + 2, n0 + 3, n0 + 4))
    elif kind == 'no_floor':
        r = spec['rooms'][-1]
        keep = []
        for l in L:
            if l.startswith('f '):
                idx = [int(x.split('/')[0]) - 1 for x in l.split()[1:]]
                P = np.array([to_z(V[i]) for i in idx])
                c = P.mean(0)
                if np.ptp(P[:, 2]) < 1e-6 and r['bbMin'][2] - 0.1 <= c[2] <= max(r['bbMin'][2], 0.0) + 0.3 and (c[:2] >= np.array(r['bbMin'][:2])).all() and (c[:2] <= np.array(r['bbMax'][:2])).all():
                    continue
            keep.append(l)
        L = keep
    open(dst, 'w').write('\n'.join(L) + '\n')
    return dst


# ---------------------------------------------------------------- the checks

def gate_more(g, m, rb, shell, spec, base, M):
    files = {f['kind']: f for f in rb['files']}
    mh = mapkit.joaat(m['name'])
    x = next((y for y in files.get('ytyp', {}).get('mlos', []) if y['hash'] == mh), None)
    if x is None:
        return
    R, P = x['rooms'], x['portals']
    # timecycle names
    tc, nfiles = tcmods(M)
    bad = []
    for i, (a, b) in enumerate(zip(R, m['rooms'])):
        if i == 0:
            continue
        h = hash_of(a.get('timecycle'))
        want = mapkit.joaat(b['timecycle']) if b.get('timecycle') else None
        if not want or h != want or h not in tc:
            bad.append('%s: %s (read back %s)' % (b['name'], b.get('timecycle'), a.get('timecycle')))
    g.add('timecycle names exist', not bad, 'every room names a timecycle modifier defined in the game (%d names in %d timecycle XML files read through '
          'CodeWalker): %s' % (len(tc), nfiles, ', '.join('%s=%s' % (r['name'], r.get('timecycle')) for r in m['rooms'][1:]) if not bad else '; '.join(bad)))
    # textures read back from every shell .ydr
    ydrs = [f for f in rb['files'] if f.get('kind') == 'ydr']
    if ydrs:
        bad_t, bad_e, n_t, used = [], [], 0, set()
        for f in ydrs:
            names = {t['name'].lower() for t in f['textures']}
            for t in f['textures']:
                n_t += 1
                w, h, lv = t['w'], t['h'], t['levels']
                full = int(math.log2(min(w, h))) - 1 if min(w, h) >= 4 else 1
                if w & (w - 1) or h & (h - 1) or lv < max(2, full) or t['format'] not in DXT:
                    bad_t.append('%s %dx%d levels %d %s' % (t['name'], w, h, lv, t['format']))
            for s in f['shaders']:
                for p in (s['textures'] if s else []):
                    if p['texture'] is None:
                        continue
                    used.add(p['texture'].lower())
                    if not p['embedded'] or p['texture'].lower() not in names:
                        bad_e.append('%s:%s' % (os.path.basename(f['file']), p['texture']))
        g.add('textures power of two with mips', not bad_t and n_t > 0, '%d embedded textures in %d ydrs, sides power of two, full mip chain to 4 px, DXT: %s' % (
            n_t, len(ydrs), '; '.join(bad_t[:6]) or 'all'))
        g.add('every shader texture embedded', not bad_e, 'each texture a shader samples is in its ydr: missing %s' % bad_e[:6])
        sb = base.get('shell_build')
        if sb:
            want = {m_['diffuse_name'].lower() for m_ in sb['materials'].values() if m_.get('diffuse_name')}
            miss = sorted(want - used)
            g.add('every material read back', not miss, '%d materials of the spec, diffuse texture sampled by a shader in the ydrs; missing %s' % (len(want), miss))
            nb = {k: v for k, v in sb['normals'].items() if not v['flat'] and v['dx'] <= v['gl']}
            g.add('normal maps DirectX', not nb, 'curl-free share dx > gl per normal map (the game reads DirectX, ref): %s' % (
                nb or {k: v['dx'] for k, v in sb['normals'].items()}))
    # glass and windows
    vt, isg, tex = ydr_tris(rb, shell)
    wins = [k for k, p in enumerate(m['portals']) if p.get('kind') == 'window']
    doors = [k for k, p in enumerate(m['portals']) if p.get('kind', 'door') == 'door']
    if wins:
        gl = [s for f in ydrs for s in f['shaders'] if s and s['name'] in GLASS]
        gtex = {p['texture'].lower() for s in gl for p in s['textures'] if p['texture']}
        alpha = [t for f in ydrs for t in f['textures'] if t['name'].lower() in gtex and t['format'] == 'D3DFMT_DXT5']
        g.add('glass shader with alpha', isg.any() and bool(alpha), '%d glass triangles drawn by %s (alpha bucket %s), texture %s DXT5 alpha: %s' % (
            int(isg.sum()), sorted({s['fileStr'] for s in gl}), sorted({s['bucket'] for s in gl}), sorted(gtex), bool(alpha)))
    G, NG = vt[isg], vt[~isg]
    for k in wins:
        c = np.array(P[k]['corners'], float)
        n = M.portal_normal(c)
        pts = portal_samples(c)
        tag = 'window portal %d %s' % (k, m['portals'][k]['name'])
        dg = M.pt_tri_dist(pts, G) if len(G) else np.full(len(pts), 9.0)
        g.add(tag + ' glass fills it', float(dg.max()) <= 0.03, '16 points across the portal to the read-back glass: max %.3f m (limit 0.03): the portal sits in the glass plane' % float(dg.max()))
        ray = np.vstack([pts + n * t for t in np.linspace(-0.3, 0.3, 7)])
        dn = M.pt_tri_dist(ray, NG) if len(NG) else np.full(len(ray), 9.0)
        g.add(tag + ' no wall in it', float(dn.min()) > 0.05, 'nearest non-glass shell surface to 16 points and 0.3 m through them: %.3f m (must be > 0.05)' % float(dn.min()))
    if wins and len(G):
        cen = G.mean(1)
        ok = np.zeros(len(G), bool)
        for k in wins:
            c = np.array(P[k]['corners'], float)
            n = M.portal_normal(c)
            ok |= (np.abs((cen - c.mean(0)) @ n) <= 0.05) & (cen >= c.min(0) - 0.05).all(1) & (cen <= c.max(0) + 0.05).all(1)
        g.add('glass only in window portals', ok.all(), '%d of %d glass triangles lie in a window portal (plane within 0.05 m, inside its outline)%s' % (
            int(ok.sum()), len(G), '' if ok.all() else '; stray at %s' % np.round(cen[~ok][:3], 2).tolist()))
    ct, croom = col_tris(rb)
    for k in doors:
        c = np.array(P[k]['corners'], float)
        n = M.portal_normal(c)
        pts = portal_samples(c)
        ray = np.vstack([pts + n * t for t in np.linspace(-0.3, 0.3, 13)])
        tag = 'door portal %d %s' % (k, m['portals'][k]['name'])
        if len(vt):
            dv = M.pt_tri_dist(ray, vt)
            g.add(tag + ' open in the read-back ydrs', float(dv.min()) > 0.05, 'nearest shell triangle (glass included) to the door inside and 0.3 m through it: %.3f m' % float(dv.min()))
        if len(ct):
            dc = M.pt_tri_dist(ray, ct)
            g.add(tag + ' open in collision', float(dc.min()) > 0.05, 'nearest collision triangle (read back from the ybn) to the door inside and 0.3 m through it: %.3f m' % float(dc.min()))
            z0 = float(c[:, 2].min())
            e = c[np.argsort(c[:, 2])[:2]]
            walk = [e[0] + (e[1] - e[0]) * u + n * s for u in (0.15, 0.5, 0.85) for s in (-0.4, 0.0, 0.4)]
            hit = up_hits(ct, [(p[0], p[1]) for p in walk], z0 - 0.06, z0 + 0.06)
            g.add(tag + ' floor through it', (hit >= 0).all(), 'walkable collision at the threshold height %.2f: %d of 9 points (3 across, 0.4 m before, on and after the portal)' % (
                z0, int((hit >= 0).sum())))
    if len(ct):
        for i in range(1, len(R)):
            r = m['rooms'][i]
            lo, hi = np.array(r['bbMin']), np.array(r['bbMax'])
            xs = np.arange(lo[0] + 0.35, hi[0] - 0.35 + 1e-6, 0.5)
            ys = np.arange(lo[1] + 0.35, hi[1] - 0.35 + 1e-6, 0.5)
            pts = [(a, b) for a in xs for b in ys]
            hit = up_hits(ct, pts, lo[2], lo[2] + 1.0)
            good = hit >= 0
            wrong = int(sum(1 for h in hit[good] if croom[h] != i))
            cov = float(good.mean()) if len(pts) else 0.0
            g.add('floor walkable %s' % r['name'], cov >= 0.97 and wrong == 0, 'up-facing collision under %d of %d points (0.5 m grid, %.0f %%), %d with another room id (must be %d)' % (
                int(good.sum()), len(pts), cov * 100, wrong, i))
    # real ground
    sd = base.get('site')
    if sd:
        at = spec['at']
        zs = [s_[2] for s_ in sd['samples'] if s_[2] is not None]
        miss = sum(1 for s_ in sd['samples'] if s_[2] is None)
        lo, hi = np.array(shell['box'][0]), np.array(shell['box'][1])
        bottom = at['z'] + lo[2]
        g.add('site: ground under the whole footprint', miss == 0 and zs, '%d of %d footprint points have real ground (base game + snapshot): %.2f..%.2f m' % (
            len(zs), len(sd['samples']), min(zs) if zs else 0, max(zs) if zs else 0))
        if zs:
            g.add('site: plinth reaches the ground', bottom <= min(zs) - 0.1, 'lowest shell point %.2f m vs lowest ground %.2f m: no gap under the building' % (bottom, min(zs)))
            above = at['z'] - max(zs)
            lim = spec['site'].get('floor_above_ground_max', 0.6)
            g.add('site: floor on the ground', 0.0 <= above <= lim, 'floor z %.2f is %.2f m above the highest ground under it (0..%.2f): steps or a plinth cover the rest' % (at['z'], above, lim))
        g.add('site: nothing else in the footprint', not sd['entities_inside'], 'entities of the base game or the live snapshot inside the shell footprint: %s' % sd['entities_inside'][:5])
