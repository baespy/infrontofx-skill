"""map_game_check: what map_gate cannot see. Reads the files that SHIP (.ydr/.ymap/.ytyp of one map), compares them with limits measured on the base game (game_limits.json).

    python -X utf8 -I map_game_check.py check --stream <dir> --scene <scene.csv> [--json out.json]      exit 0 only when every check passes
    python -X utf8 -I map_game_check.py ref <scene.csv ...> --ymaps <dir of vanilla *.ymap.xml>         rewrites game_limits.json

Checks: drawn (base-game DRAWN meshes over our drawn ground), reflectance (ground / walls, linear), white (light x reflectance too high), lit (light of 0.5 on 97 % of the ground one can see, median at most 1.8), lights (how many reach one spot,
how many cast shadows), entities per ymap, lod, interior (furniture in an outdoor ymap = the building should be an MLO),
facing (the first face a person sees from where people stand must show its front: GTA draws no back; --flip proves it can see), interiors (a game interior under our ground must be switched off by DisableInterior in the pack's client script).
The light numbers are a model (no shadows, bloom or exposure): a pass here never replaces pictures from the game.
The base-game scene comes from the map_render cache: run map_render once for the site, with no scene the drawn check FAILS."""
import fnmatch, argparse, collections, csv, functools, glob, hashlib, json, math, os, re, subprocess, sys
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); LOCAL = os.environ.get('LOCALAPPDATA', os.path.expanduser('~')).replace('\\', '/') + '/infrontofx/'
CACHE, MK, CW = LOCAL + 'maprender/cache', LOCAL + 'mapkit/MapKit.exe', os.environ.get('INF_CW_DIR', os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/cw')
YDR, LIMITS, RES = os.environ.get('INF_CW_DIR', os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/cw') + '/YdrXmlTool.exe', HERE + '/game_limits.json', 0.25
GAME_YTYP = ()          # .ytyp overrides of base-game files need no request; add a name here only with proof
OFF = .083          # sample points off the round coordinates edges are drawn on: an edge on a grid line counted as a strip one cell wide


def joaat(s):
    h = 0
    for c in s.lower().encode(): h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11; return (h + (h << 15)) & 0xffffffff


def key(name): return int(name[5:], 16) if name.startswith('hash_') else joaat(name)


def to_xml(path, work):
    """the shipped binary as XML, cached by content"""
    h = hashlib.md5(open(path, 'rb').read()).hexdigest()[:10]; b = os.path.basename(path); d = '%s/%s_%s' % (work, h, b); out = d + '/' + b + '.xml'
    if not os.path.exists(out):
        os.makedirs(d, exist_ok=True)
        cmd = [YDR, CW, 'toxml', path, out] if b.endswith('.ydr') else [MK, CW, 'bin2xml', path, out]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if not os.path.exists(out): raise SystemExit('cannot read %s: %s' % (b, (r.stdout + r.stderr)[-200:]))
    return out


@functools.lru_cache(None)
def reflect(path):
    """mean linear luminance of a texture, None when it cannot be read"""
    try: a = np.asarray(Image.open(path).convert('RGB').resize((32, 32)), float) / 255
    except Exception: return None
    return float((np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4) @ [.2126, .7152, .0722]).mean())


def place(V, pos, q, sxy=1.0, sz=1.0):
    """ymap rotation is stored conjugated outside an MLO"""
    V = V * [sxy, sxy, sz]; u = -np.array(q[:3]); t = 2 * np.cross(u, V); return V + q[3] * t + np.cross(u, t) + pos


def cached(names):
    """one base-game model from the render cache: [(triangles, reflectance, bucket)], lights"""
    f = next((p for k in names for p in ('%s/models/%s.json' % (CACHE, k),) if os.path.exists(p)), None)
    if not f: return None
    m = json.load(open(f, encoding='utf-8')); raw = open(f[:-5] + '.bin', 'rb').read(); G = []
    for g in m['geoms']:
        nv, ni, o = g['nv'], g['ni'] // 3 * 3, g['off']
        if not nv or not ni or o + 48 * nv + 4 * ni > len(raw): continue
        V = np.nan_to_num(np.frombuffer(raw, np.float32, nv * 3, o).reshape(-1, 3).astype(float)); I = np.frombuffer(raw, np.uint32, ni, o + 48 * nv).reshape(-1, 3)
        t = g['tex'].get('diffusesampler'); G.append((V[I[(I < nv).all(1)]], reflect('%s/tex/%s.png' % (CACHE, t)) if t else None, g.get('bucket', 0)))
    return G, m.get('lights') or [], str(m.get('src', ''))


def own_ydr(path, work):
    """one of our drawables: geometry, lights, number of detail levels"""
    x = to_xml(path, work); r = ET.parse(x).getroot(); d = os.path.dirname(x); sh = r.find('ShaderGroup/Shaders'); G = []
    tex = [next((p.findtext('Name') for p in s.find('Parameters') if p.get('name') == 'DiffuseSampler'), None) for s in sh] if sh is not None else []
    buck = [int(s.find('RenderBucket').get('value')) for s in sh] if sh is not None else []
    for g in r.iterfind('DrawableModelsHigh/Item/Geometries/Item'):
        i = int(g.find('ShaderIndex').get('value')); vb = g.find('VertexBuffer'); rows = (vb.findtext('Data') or '').strip().split('\n')
        V = np.array([[float(q) for q in l.split()[:3]] for l in rows]); I = np.array([int(q) for q in g.findtext('IndexBuffer/Data').split()]).reshape(-1, 3)
        G.append((V[I], reflect('%s/%s.dds' % (d, tex[i])) if tex[i] else None, buck[i]))
    L = []
    for l in r.iterfind('Lights/Item'):
        v = lambda k, e=None: float(l.find(k).get('value')) if l.find(k) is not None and l.find(k).get('value') else e
        w = lambda k: [float(l.find(k).get(a)) for a in 'xyz']
        L.append({'type': l.findtext('Type'), 'pos': w('Position'), 'dir': w('Direction'), 'intensity': v('Intensity'), 'falloff': v('Falloff'), 'exp': v('FalloffExponent'),
                  'cone_inner': v('ConeInnerAngle', 0), 'cone_outer': v('ConeOuterAngle', 90), 'flags': int(v('Flags', 0))})
    return G, L, 1 + sum(r.find('DrawableModels' + k) is not None for k in ('Medium', 'Low', 'VeryLow'))


def lamps(L, pos, q, exp):
    out = []
    for l in L:
        p, d = place(np.array([l['pos']], float), pos, q)[0], place(np.array([l['dir']], float), np.zeros(3), q)[0]; spot = l['type'] == 'Spot'
        out.append([*p, *d, l['intensity'], l['falloff'], l.get('exp') or exp, math.cos(math.radians(l['cone_inner'])) if spot else -2, math.cos(math.radians(l['cone_outer'])) if spot else -2, l['flags']])
    return out


def light_at(P, N, L):
    """(light level, number of lights in range) per point: intensity * saturate((1-d)/(1+d^2 exp)) * cone * cos"""
    E, C = np.zeros(len(P)), np.zeros(len(P), int)
    for x, y, z, dx, dy, dz, I, R, ex, ci, co, _ in L:
        m = np.flatnonzero((abs(P[:, 0] - x) < R) & (abs(P[:, 1] - y) < R) & (abs(P[:, 2] - z) < R))
        if not len(m): continue
        D = P[m] + (0, 0, .05) - (x, y, z); r = np.maximum(np.linalg.norm(D, axis=1), 1e-6); d = r / R; f = np.clip((1 - d) / (1 + d * d * ex), 0, 1)
        if ci > -1.5: t = np.clip(((D @ (dx, dy, dz)) / r - co) / max(ci - co, 1e-6), 0, 1); f = f * t * t * (3 - 2 * t)
        e = I * f * np.clip(-(D * N[m]).sum(1) / r, 0, 1); E[m] += e; C[m] += e > .01
    return E, C


def samples(G, step, up):
    """(points, normals, reflectance) on the opaque ground (up) or wall triangles"""
    P, N, A = [], [], []; rng = np.random.default_rng(1)
    for T, a, b, *_ in G:
        if b or a is None or not len(T): continue
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ar = np.linalg.norm(n, axis=1) / 2; k = ar > 1e-4
        nz = n[:, 2] / np.maximum(2 * ar, 1e-9); k &= (nz > .7) if up else (abs(nz) < .3); T, n, ar = T[k], n[k] / (2 * ar[k, None]), ar[k]
        c = np.floor(ar / step ** 2 + rng.random(len(ar))).astype(int); i = np.repeat(np.arange(len(T)), c); u, v = rng.random(len(i)), rng.random(len(i)); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]
        P.append(T[i, 0] + u[:, None] * (T[i, 1] - T[i, 0]) + v[:, None] * (T[i, 2] - T[i, 0])); N.append(n[i]); A.append(np.full(len(i), a))
    return (np.concatenate(P), np.concatenate(N), np.concatenate(A)) if P else (np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0))


def scene_rows(path):
    for r in csv.reader(open(path, encoding='utf-8', errors='replace')):
        if r and r[0] == 'S': yield r[1], r[3], (r[4], r[4].replace('@', '_'), r[3]), np.array([float(v) for v in r[5:8]]), [float(v) for v in r[8:12]], float(r[12]), float(r[13]), r[15]


def pct(a, *q): return [round(float(v), 3) for v in np.percentile(a, q)] if len(a) else [0.0] * len(q)


def street_exp(): return json.load(open(HERE + '/light_ranges.json'))['groups']['street']['Spot']['FalloffExponent']['p50']


def ref(a):
    exp = street_exp(); gA, wA, cnt = [], [], []; shadow = [0, 0]
    for s in a.scenes:
        G, L = [], []
        for ym, name, names, pos, q, sxy, sz, lod in scene_rows(s):
            if 'HD' not in lod: continue
            m = cached((name,))
            if not m or not m[2].startswith('vanilla:'): continue      # the plain cache key is the base-game file; keys with @ are server files
            if not name.startswith(('prop_', 'v_')): G += [(place(T.reshape(-1, 3), pos, q, sxy, sz).reshape(-1, 3, 3), r, b, name) for T, r, b in m[0]]
            L += lamps(m[1], pos, q, exp)
        for l in L: shadow[0] += 1; shadow[1] += bool(l[-1] & 448)
        road = [g[:3] for g in G if re.search(r'_rd|road', g[3])]; P, N, A = samples(road, 1.5, True); E, C = light_at(P, N, L); gA.append(A); cnt.append(C[E > .05])
        wA.append(samples([g[:3] for g in G if not re.search(r'_rd|road', g[3])], 3.0, False)[2]); print(os.path.basename(s), 'ground samples', len(P), 'lights', len(L))
    n = [len(ET.parse(f).getroot().findall('entities/Item')) for f in glob.glob(a.ymaps + '/*.ymap.xml') if not os.path.basename(f).startswith('pack_')]; n = [v for v in n if v]; gA, wA, cnt = map(np.concatenate, (gA, wA, cnt))
    pave = [v for f in glob.glob(CACHE + '/tex/**/*sidewalk*.png', recursive=True) if not f.endswith(('_n.png', '_s.png')) for v in (reflect(f),) if v is not None]
    out = {'source': [os.path.basename(s) for s in a.scenes], 'ground_reflectance_p50_p95_p99': pct(gA, 50, 95, 99), 'pavement_texture_p50_p95_max': pct(pave, 50, 95, 100), 'wall_reflectance_p50_p95_p99': pct(wA, 50, 95, 99),
           'lights_per_lit_spot_p50_p95_p99_max': pct(cnt, 50, 95, 99, 100), 'shadow_share': round(shadow[1] / max(shadow[0], 1), 2),
           'entities_per_ymap_p50_p95_max': pct(n, 50, 95, 100), 'ymaps': len(n)}
    out.update(drawn_m2=2.0, night_white=1.2, night_share=0.10, lit_min=0.5, lit_share=0.97, lit_median=1.8, lit_from='a map must be bright everywhere but not blown out (a court floor at a median of 4.05 was too bright)', night_from='in-game picture of a night map: over 1.2 half the wall pixels are white (240+); a version with 31-32 % over 1.2 was too bright', indoor_props_per_site=20); json.dump(out, open(a.out, 'w'), indent=1); print(json.dumps(out, indent=1))


def top_cells(T):
    for a, b, c in T:
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-5: continue
        lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
        X, Y = np.meshgrid(np.arange(math.ceil((lo[0] - OFF) / RES), math.floor((hi[0] - OFF) / RES) + 1), np.arange(math.ceil((lo[1] - OFF) / RES), math.floor((hi[1] - OFF) / RES) + 1)); X, Y = X.ravel(), Y.ravel()
        if not len(X): continue
        x, y = X * RES + OFF, Y * RES + OFF; u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d; v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d; m = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)          # a point on a shared edge must not miss both triangles
        yield from zip(X[m].tolist(), Y[m].tolist(), (a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]))[m].tolist())


def upward(T, lim=.6):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); return T[n[:, 2] > lim * np.linalg.norm(n, axis=1)]


def ymap_rows(path, work):
    """entities of a shipped ymap: name hash, position, rotation, scales, lod distance, has a lod parent, is an MLO, lod level"""
    for e in ET.parse(to_xml(path, work)).getroot().iterfind('entities/Item'):
        v = lambda k: float(e.find(k).get('value'))
        yield (key(e.findtext('archetypeName')), np.array([float(e.find('position').get(k)) for k in 'xyz']), [float(e.find('rotation').get(k)) for k in 'xyzw'],
               v('scaleXY'), v('scaleZ'), v('lodDist'), v('parentIndex') >= 0, e.get('type') == 'CMloInstanceDef', e.findtext('lodLevel'))


def late_parents(path, work):
    """entities that stand before their LOD parent in the same file: (child index, parent index). The base game never does this (0 of 3,852 links); such a child
    stays unlinked, so its far model is drawn over the near one at every distance (seen in game on a police-station map)"""
    L = [(i, int(e.find('parentIndex').get('value')), int(e.find('flags').get('value')) & 8) for i, e in enumerate(ET.parse(to_xml(path, work)).getroot().iterfind('entities/Item'))]
    return [(i, p) for i, p, up in L if p > i and not up]


def rooms(path, work):
    """interiors of a shipped .ytyp: {name hash: [(room name, [(archetype, position, rotation, scales)], rooms it shares a portal with)]}"""
    out = {}
    for a in ET.parse(to_xml(path, work)).getroot().iter('Item'):
        if a.get('type') != 'CMloArchetypeDef': continue
        E = [(key(e.findtext('archetypeName')), np.array([float(e.find('position').get(k)) for k in 'xyz']), [float(e.find('rotation').get(k)) for k in 'xyzw'], float(e.find('scaleXY').get('value')), float(e.find('scaleZ').get('value'))) for e in a.iterfind('entities/Item')]
        link = collections.defaultdict(set); idx = lambda q: [int(v) for v in (q.findtext('attachedObjects') or '').split() if int(v) < len(E)]; via = collections.defaultdict(list)
        for q in a.iterfind('portals/Item'): f, t = (int(q.find(k).get('value')) for k in ('roomFrom', 'roomTo')); link[f].add(t); link[t].add(f); via[f] += idx(q)
        out[key(a.findtext('name'))] = [(q.findtext('name'), [E[v] for v in idx(q) + via[i]], link[i]) for i, q in enumerate(a.iterfind('rooms/Item'))]
        loose = [e for q in a.iterfind('entitySets/Item/entities/Item') for e in (q,)]
        if loose: print('note         %d entities in entity sets are not read' % len(loose))
    return out


def judge_rooms(name, rs, lim, say):
    """rs: [(room, geometry, lights, linked rooms, entity count)] without limbo. Interior lights stay inside; the room's timecycle adds light we cannot compute, so dark is only a warning"""
    if not rs: return
    bad, pale, dim, rows = [], [], [], []
    for i, (room, G, L, link, n) in rs.items():
        P, N, A = samples(G, .7, True); WP, WN, W = samples(G, 1.0, False); near = L + [l for j in link if j in rs for l in rs[j][2]]
        if len(P) < 20: rows.append('%s: no floor read' % room); continue
        E, C = light_at(P, N, near); EW, _ = light_at(WP, WN, near); hot = float((E * A > lim['night_white']).mean()), float((EW * W > lim['night_white']).mean()) if len(W) else 0.0; lit = float((E >= lim['lit_min']).mean())
        if max(hot) > lim['night_share']: bad.append(room)
        if np.median(A) > lim['pavement_texture_p50_p95_max'][2] or len(W) and np.median(W) > lim['wall_reflectance_p50_p95_p99'][1]: pale.append(room)
        if lit < lim['lit_share']: dim.append(room)
        rows.append('%s: %d things, floor %.2f, walls %.2f, white floor %.0f %% walls %.0f %%, lit %.0f %%, lights on a spot p95 %d' % (room, n, np.median(A), np.median(W) if len(W) else 0, hot[0] * 100, hot[1] * 100, lit * 100, pct(C, 95)[0]))
    say('mlo-white', not bad, '%s: rooms that go white: %s' % (name, bad or 'none')); say('~mlo-pale', not pale, 'rooms with floor or walls paler than the outdoor limits: %s' % (pale or 'none')); say('~mlo-dark', not dim, 'rooms with less than %.0f %% of the floor at %.1f, timecycle light not counted: %s' % (lim['lit_share'] * 100, lim['lit_min'], dim or 'none'))
    for t in rows: print('             ' + t)


def teller(R):
    """a name with ~ is a warning: it prints WARN and does not stop the ship, because no measurement ties it to a fault in the game yet"""
    def say(name, ok, text):
        w = name[0] == '~'; R.append({'check': name.lstrip('~'), 'ok': bool(ok), 'warn': w, 'text': text}); print('%-12s %s  %s' % (name.lstrip('~'), 'PASS' if ok else 'WARN' if w else 'FAIL', text))
    return say


def reached(up, street, walls):
    """surfaces a player can walk to: spread from the game's own ground where nothing of ours is above it, over game ground and ours, over steps of at most 0.6 m, stopped by walls and glass at body height"""
    stop = set(zip(np.round(walls[:, 0] / RES).astype(int).tolist(), np.round(walls[:, 1] / RES).astype(int).tolist(), np.floor(walls[:, 2] / .5).astype(int).tolist())) if len(walls) else set()
    free = lambda x, y, z: not all((x, y, math.floor((z + h) / .5)) in stop for h in (.6, 1.1))
    seen = {(x, y, z) for (x, y), zs in street.items() for z in zs if z > max(up.get((x, y), (-1e9,))) - .02 and free(x, y, z)}; al = {k: (*up.get(k, ()), *street.get(k, ())) for k in (*up, *street)}; todo = list(seen)
    while todo:
        x, y, z = todo.pop()
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            for w in al.get(q, ()):
                if abs(w - z) <= .6 and (*q, w) not in seen and free(*q, w): seen.add((*q, w)); todo.append((*q, w))
    out = collections.defaultdict(list)
    for x, y, z in seen: out[x, y].append(z)
    return out


def unregistered(manifest, ytyps):
    """the .ytyp files the game never reads: not in a DLC_ITYP_REQUEST line, or not under files. Without both the models are not drawn, only their collision is there"""
    text = re.sub(r'--[^\n]*', '', manifest); q = r"""['"]([^'"]+)['"]"""; has = lambda globs, n: any(fnmatch.fnmatch('stream/' + n, g.lstrip('/')) or fnmatch.fnmatch(n, os.path.basename(g)) and '**' in g for g in globs)
    listed = [g for b in re.findall(r'\bfiles\s*\{(.*?)\}', text, re.S) for g in re.findall(q, b)] + re.findall(r'\bfile\s*\(?\s*' + q, text); asked = re.findall(r"data_file\s*\(?\s*['\"]DLC_ITYP_REQUEST['\"]\s*\)?\s*\(?\s*" + q, text)
    return ['%s (%s)' % (n, 'no DLC_ITYP_REQUEST' if not has(asked, n) else 'not under files') for n in ytyps if not (has(asked, n) and has(listed, n))]


def collision(files, G, work):
    """the triangles of our .ybn files that stop a body, within the site; None when the map ships none there"""
    files = [f for f in files if not os.path.basename(f).startswith(('hi@', 'ma@'))]
    if not files: return None
    import mapkit; out = work + '/solid_%d.csv' % os.getpid(); mapkit.dump(files, out); T = np.array([[float(v) for v in r[2:11]] for r in mapkit.read_rows([out])['T'] if 'MAP_DYNAMIC' in r[1]]).reshape(-1, 3, 3); os.remove(out)
    box = np.concatenate([g[0].reshape(-1, 3)[:, :2] for g in G if len(g[0])]); T = T[((T[:, :, :2].max(1) > box.min(0)) & (T[:, :, :2].min(1) < box.max(0))).all(1)]; return T if len(T) else None


def judge(G, L, K, cut, lim, counts, big, inside, unread, R, cover=(), placed=(), solid=None, walk=None):
    say = teller(R)
    # drawn: the base scene with our overriding ymaps applied, against our ground
    street = collections.defaultdict(set); box = np.concatenate([T.reshape(-1, 3)[:, :2] for T, *_ in G if len(T)]); lo2, hi2 = (box.min(0) - 5) / RES, (box.max(0) + 5) / RES          # the game's own ground in and around the site
    if K:
        ours = {}
        for T, r, b, *_ in G:
            if b: continue
            for x, y, z in top_cells(upward(T)): ours.setdefault((x, y), []).append(z)
        hit, worst, film, near = collections.Counter(), {}, collections.Counter(), set(); lost = set(); mid = np.mean([T.reshape(-1, 3).mean(0) for T, *_ in G if len(T)], 0)
        for h, n, pos, q, sxy, sz, lod in K:
            if (h, tuple(pos.round(2))) in placed or re.match(r'(\w*_)?prop_|v_', n[-1]): continue
            if h not in cut and not cached(n) and math.dist(pos[:2], mid[:2]) < 150: lost.add(n[-1]); continue
            m = cut[h] if h in cut else (cached(n) or [[]])[0]; cells, thin = set(), set()
            for T, r, b in m:
                if not len(T): continue
                for x, y, z in top_cells(upward(place(T.reshape(-1, 3), pos, q, sxy, sz).reshape(-1, 3, 3))):
                    if b != 2 and lo2[0] < x < hi2[0] and lo2[1] < y < hi2[1]: street[x, y].add(round(z, 2))
                    for o in ours.get((x, y), ()):
                        if -.004 < z - o < 1.0 and not any(z + .004 < t < z + 1.0 for t in ours[x, y]):
                            if b == 2: thin.add((x, y)); continue          # a decal: dirt or a line lying on our paving, it needs our paving under it
                            cells.add((x, y)); z - o < .004 and near.add((x, y)); worst[n[-1]] = max(worst.get(n[-1], (0,)), (round(z - o, 2), x * RES, y * RES))
            hit[n[-1]] += len(cells); film[n[-1]] += len(thin - cells)
        m2 = sum(hit.values()) * RES ** 2; say('drawn', m2 <= lim['drawn_m2'] and street, ('' if street else 'NOT MEASURED, the scene has no game ground here; ') + ('%d game models near the site could not be read: %s; ' % (len(lost), sorted(lost)[:6]) if lost else '') + 'base-game meshes drawn over our ground: %.1f m2 (limit %.1f), %.1f m2 of it within 4 mm (flickers) %s' % (m2, lim['drawn_m2'], len(near) * RES ** 2, [(k, '%.1f m2' % (c * RES ** 2), 'up to %.2f m at %.1f %.1f' % worst[k]) for k, c in hit.most_common(6) if c]))
    if K: f2 = sum(film.values()) * RES ** 2; say('~decals', f2 <= lim['drawn_m2'], 'game decals (road dirt, lines) lying on our ground: %.1f m2 %s; never cut our ground under them, that opens a hole' % (f2, [(k, '%.1f m2' % (c * RES ** 2)) for k, c in film.most_common(4) if c]))
    flat = sum(float(np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2) for T in (upward(g[0], .7) for g in G if not g[2]) if len(T)); step = min(1.5, math.sqrt(flat / 5000))          # a small piece is sampled finer
    parts = [(n, samples([g for g in G if (g[3] if len(g) > 3 else '') == n], step, True)) for n in sorted({g[3] if len(g) > 3 else '' for g in G})]
    P, N, A = (np.concatenate([q[1][i] for q in parts]) for i in range(3)); tag = np.concatenate([np.full(len(q[1][0]), q[0], object) for q in parts]); WP, WN, W = samples(G, 3.0, False)
    roof = collections.defaultdict(list)          # our own floors, the rooms of an MLO included: ground under them is never seen
    for T, r, b, *_ in (*G, *cover):
        if not b:
            for x, y, z in top_cells(upward(T)): roof[x, y].append(z)
    open_ = reached(roof, street, samples([(solid, 0, 0)] * (solid is not None) + [(g[0], 0, 0) for g in (*(G if solid is None else ()), *cover) if g[2] < 2], .08, False)[0])      # what stops a body is the collision; without any, and in an MLO (its .ybn is in local coordinates), the modelled walls and glass. 19 points per cell and height bin: no pinholes
    if walk is not None: walk.update({k: [z for z in zs if not any(.1 < r - z < 1.8 for r in roof.get(k, ()))] for k, zs in open_.items()})          # facing() stands on the same ground, minus what lies under a floor of ours (game ground hidden by our floor)
    see = np.array([any(abs(z - p[2]) < .12 for x in (0, 1) for y in (0, 1) for z in open_.get((math.floor(p[0] / RES) + x, math.floor(p[1] / RES) + y), ())) and not any(.02 < z - p[2] < 1.2 for z in roof.get((round(p[0] / RES), round(p[1] / RES)), ())) for p in P], bool); P, N, A, tag = P[see], N[see], A[see], tag[see]; left = 1 - see.mean()
    if len(P) < 20: say('lit', False, 'no ground of ours joins the game ground (%d game cells): wrong scene for this site?' % len(street)); return R
    lo3, hi3 = P.min(0), P.max(0); L = [l for l in L if all(lo3[i] - l[7] < l[i] < hi3[i] + l[7] for i in range(3))]
    g, w = pct(A, 50, 95), pct(W, 50, 95); gl, wl = lim['pavement_texture_p50_p95_max'][2], lim['wall_reflectance_p50_p95_p99']
    say('reflectance', g[0] <= gl and w[0] <= wl[1], 'ground median %.2f (limit %.2f), walls median %.2f (limit %.2f)' % (g[0], gl, w[0], wl[1]))
    E, C = light_at(P, N, L); EW, _ = light_at(WP, WN, L); hi, share = lim['night_white'], lim['night_share']
    hot, hw = float((E * A > hi).mean()), float((EW * W > hi).mean())
    say('white', max(hot, hw) <= share, 'light x reflectance over %.1f (goes white in the game): ground %.0f %%, walls %.0f %%; limit %.0f %% each; ground median %.2f (good: 0.1 to 0.8)' % (hi, hot * 100, hw * 100, share * 100, np.median(E * A)))
    over = {t: round(float(np.median(E[tag == t])), 2) for t in sorted(set(tag)) if (tag == t).sum() >= 200 and np.median(E[tag == t]) > lim['lit_median']}; lit = float((E >= lim['lit_min']).mean())
    say('lit', lit >= lim['lit_share'] and not over, 'light of %.1f or more on %.1f %% of the ground one can walk to (limit %.0f %%); pieces with a median over %.1f: %s%s' % (lim['lit_min'], lit * 100, lim['lit_share'] * 100, lim['lit_median'], over or 'none', '; darkest places (10 m squares): %s' % [('%d %d' % (k[0] * 10 + 5, k[1] * 10 + 5), '%d m2' % math.ceil(v * step * step)) for k, v in collections.Counter(map(tuple, np.floor(P[E < lim['lit_min']][:, :2] / 10).astype(int).tolist())).most_common(5)] if lit < lim['lit_share'] else ('; %.0f %% of our up-facing surface cannot be reached on foot and is left out' % (left * 100) if left > .01 else '')))
    c = pct(C, 50, 95, 100); cl = lim['lights_per_lit_spot_p50_p95_p99_max']; sh = sum(bool(l[-1] & 448) for l in L)
    say('~lights', c[1] <= cl[2] and c[2] <= cl[3], '%d lights, %d cast shadows; on one spot: median %d, p95 %d (limit %d), most %d (limit %d)' % (len(L), sh, c[0], c[1], cl[2], c[2], cl[3]))
    n = counts; nl = lim['entities_per_ymap_p50_p95_max'][1]; say('~entities', max(n.values()) <= nl, 'per ymap %s (limit %d, game p95)' % (n, nl))
    say('~lod', not big, 'pieces of 2,000+ triangles seen past 200 m with one detail level and no LOD parent: %s' % (big or 'none'))
    say('~interior', inside <= lim['indoor_props_per_site'], '%d interior props (v_*) placed outdoors, limit %d: a walk-in building must be an MLO' % (inside, lim['indoor_props_per_site']))
    if unread: print('note         lights of %d models not read: %s' % (len(unread), sorted(unread)[:8]))
    return R


FACING = (1.0, 5.0, 200)          # most % of the rays that hit, for the map and for one model, and how many hits a model needs before it is judged alone
SHEET = .05          # a front face this close behind a back face: a thin sheet written twice back to back, it is drawn from either side


def trace(T, O, D, reach=150.):
    """for every ray O + t D (both sides count): t of the first triangle, its index (-1 none), t of the nearest front face. A uniform grid walked cell by cell, a chunk of rays at a time"""
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; lo = np.minimum(T.min((0, 1)), O.min(0)) - .1; hi = np.maximum(T.max((0, 1)), O.max(0)) + .1; cell = (hi - lo).max() / 64
    while True:
        n = np.ceil((hi - lo) / cell).astype(int); a = np.floor((T.min(1) - lo) / cell).astype(int); b = np.minimum(np.floor((T.max(1) - lo) / cell).astype(int), n - 1); s = b - a + 1
        if s.prod(1).sum() < 4e6: break
        cell *= 1.4          # a model of big triangles would list each one in too many cells
    tri = np.repeat(np.arange(len(T)), s.prod(1)); k = np.arange(len(tri)) - np.repeat(np.cumsum(s.prod(1)) - s.prod(1), s.prod(1)); sx, sy = s[tri, 0], s[tri, 1]
    cid = ((a[tri, 0] + k % sx) * n[1] + a[tri, 1] + k // sx % sy) * n[2] + a[tri, 2] + k // (sx * sy); o = np.argsort(cid, kind='stable'); ids = tri[o]; first = np.concatenate([[0], np.cumsum(np.bincount(cid, minlength=n.prod()))])
    t_, who, front = np.full(len(O), np.inf), np.full(len(O), -1), np.full(len(O), np.inf); D = np.where(abs(D) < 1e-9, 1e-9, D); st = np.sign(D).astype(int)
    for c0 in range(0, len(O), 20000):
        r0 = np.arange(c0, min(c0 + 20000, len(O))); ix = np.clip(np.floor((O[r0] - lo) / cell).astype(int), 0, n - 1); dl = cell / abs(D[r0]); tm = ((ix + (st[r0] > 0)) * cell + lo - O[r0]) / D[r0]; live = np.arange(len(r0))
        while len(live):
            r = r0[live]; q = (ix[live, 0] * n[1] + ix[live, 1]) * n[2] + ix[live, 2]; cnt = first[q + 1] - first[q]; cum = np.cumsum(cnt)
            for g0, g1 in zip(*(lambda e: (e[:-1], e[1:]))(np.unique(np.r_[0, np.searchsorted(cum, np.arange(1.5e6, cum[-1], 1.5e6)), len(r)]))):          # at most 1.5 M ray x triangle pairs in memory
                pr, pc = np.repeat(r[g0:g1], cnt[g0:g1]), np.repeat(first[q[g0:g1]], cnt[g0:g1]); pi = ids[pc + np.arange(len(pr)) - np.repeat(np.cumsum(cnt[g0:g1]) - cnt[g0:g1], cnt[g0:g1])]
                d, v1, v2 = D[pr], e1[pi], e2[pi]; p = np.cross(d, v2); det = (v1 * p).sum(1); w = O[pr] - T[pi, 0]; u = (w * p).sum(1) / np.where(abs(det) < 1e-12, 1, det); qq = np.cross(w, v1); v = (qq * d).sum(1) / np.where(abs(det) < 1e-12, 1, det)
                t = (v2 * qq).sum(1) / np.where(abs(det) < 1e-12, 1, det); h = (abs(det) > 1e-12) & (u >= -1e-7) & (v >= -1e-7) & (u + v <= 1 + 1e-7) & (t > .02) & (t < reach)
                np.minimum.at(t_, pr[h], t[h]); m = h & (t <= t_[pr]); who[pr[m]] = pi[m]; f = h & (det > 0); np.minimum.at(front, pr[f], t[f])          # det > 0: the ray runs against the normal, it meets the front
            out = tm[live].min(1); ax = tm[live].argmin(1); go = (t_[r] + SHEET > out) & (out < reach); l = live[go]; ax = ax[go]; ix[l, ax] += st[r0[l], ax]; tm[l, ax] += dl[l, ax]; live = l[((ix[l] >= 0) & (ix[l] < n)).all(1)]
    return t_, who, front


def spread(C, n, rng):
    """about n of the points C, one from every square of the same size, so that no spot of the walkable ground is over-sampled"""
    k = np.floor(C / np.sqrt(len(C) * RES ** 2 / n)).astype(int); k[:, 2] = np.floor(C[:, 2] / 3).astype(int); o = rng.permutation(len(C)); return C[o[np.unique(k[o], axis=0, return_index=True)[1]]]


def facing(G, walk, R, rays=80, eyes=1500, aerial=150, seed=1):
    """what a person sees: rays from 1.65 m over the walkable ground (and from 14 m up); the first face hit must show its front, because the game draws no back. Opaque models of G only: glass, alpha, decals, leaves and plants have their own buckets"""
    say = teller(R); use = [g for g in G if not g[2] and len(g[0]) and len(g) > 3]
    if not use or not walk: say('facing', False, 'NOT MEASURED: no opaque model of ours or no walkable ground'); return R
    T = np.concatenate([g[0].reshape(-1, 3, 3) for g in use]); names = sorted({g[3] for g in use}); mod = np.concatenate([np.full(len(g[0]), names.index(g[3])) for g in use]); nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); k = np.linalg.norm(nrm, axis=1) > 1e-6; T, mod, nrm = T[k], mod[k], nrm[k]
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0); rng = np.random.default_rng(seed); C = np.array([(x * RES, y * RES, z) for (x, y), zs in walk.items() for z in zs]); C = C[((C[:, :2] > lo[:2] - 25) & (C[:, :2] < hi[:2] + 25)).all(1)]
    if not len(C): say('facing', False, 'NOT MEASURED: no walkable ground within 25 m of the models'); return R
    A = C[rng.choice(len(C), min(len(C), aerial), replace=False)]; t, w, _ = trace(T, np.c_[A[:, :2], np.full(len(A), hi[2] + 1)], np.tile([0., 0, -1], (len(A), 1)))          # 14 m over the ground, or 1.65 m over whatever of ours stands there if that is higher
    low = spread(C, eyes, rng) + [0, 0, 1.65]; E = np.concatenate([low, np.c_[A[:, :2], np.maximum(A[:, 2] + 14, np.where(w >= 0, hi[2] + 1 - t, -9e9) + 1.65)]]); O = np.repeat(E, rays, 0); D = rng.normal(size=O.shape); D[:, 2] *= .45; D[len(low) * rays:, 2] = -abs(D[len(low) * rays:, 2]); D /= np.linalg.norm(D, axis=1)[:, None]
    t, w, front = trace(T, O, D); hit = w >= 0; boxed = (t < 1.5).reshape(len(E), rays).mean(1) >= .85          # an eye with a face within 1.5 m on every side is inside a solid thing, whichever way the faces point
    back = hit & ((nrm[np.maximum(w, 0)] * D).sum(1) > 0) & ~(front <= t + SHEET); ok = hit & ~np.repeat(boxed, rays); n = np.bincount(mod[w[ok]], minlength=len(names)); b = np.bincount(mod[w[ok & back]], minlength=len(names)); share = 100 * b.sum() / max(ok.sum(), 1); each = 100 * b / np.maximum(n, 1); judged = n >= FACING[2]
    bad = [(names[i], '%.1f %% of %d' % (each[i], n[i]), 'e.g. at %.1f %.1f %.1f' % tuple(O[q] + D[q] * t[q])) for i in np.argsort(-each) if judged[i] and each[i] > .5 for q in (np.flatnonzero(ok & back & (mod[np.maximum(w, 0)] == i))[0],)][:5]
    say('facing', share <= FACING[0] and not (each[judged] > FACING[1]).any(), 'first face a person sees shows its BACK (the game draws none) on %.1f %% of %d rays that hit (limit %.1f %%), from %d eyes on the walkable ground and %d at 14 m, %d eyes inside something solid left out; models over 0.5 %% with %d hits or more (limit %.0f %% each): %s' % (share, ok.sum(), FACING[0], len(low), len(A), boxed.sum(), FACING[2], FACING[1], bad or 'none')); return R


GTA, MLO = os.environ.get('INF_GTA_DIR', 'C:/Program Files (x86)/Steam/steamapps/common/Grand Theft Auto V'), LOCAL + 'mapkit/MloNear.exe'          # MloNear.exe is built from MloNear.cs like MapVanilla.exe (mapkit.ensure_vanilla_exe)


def mlo_near(box):
    """game interiors (MLO) in box (x0, y0, x1, y1): [(name, low corner, high corner, ymaps that place it)], cached per box because a run takes up to a minute"""
    src, out = os.path.join(HERE, 'MloNear.cs'), CACHE + '/mlonear/%d_%d_%d_%d.csv' % box
    if not os.path.exists(out):
        import mapkit; fw = os.path.dirname(mapkit.CSC); os.makedirs(os.path.dirname(out), exist_ok=True)
        if not os.path.exists(MLO) or os.path.getmtime(MLO) < os.path.getmtime(src):
            r = subprocess.run([mapkit.CSC, '-nologo', '-optimize', '-nowarn:1701,1702'] + ['-r:' + CW + '/' + d for d in ('CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll')] + ['-r:' + fw + '/netstandard.dll', '-r:System.Xml.dll', '-out:' + MLO, src], capture_output=True, text=True)
            if r.returncode: raise SystemExit('MloNear compile failed: ' + r.stdout[-300:])
        r = subprocess.run([MLO, CW, GTA, out + '.tmp', ','.join(map(str, box))], capture_output=True, text=True)
        if r.returncode or not os.path.exists(out + '.tmp'): raise SystemExit('MloNear failed: ' + (r.stdout + r.stderr)[-300:])
        os.replace(out + '.tmp', out)
    rows = [r for r in csv.reader(open(out, encoding='utf-8', errors='replace')) if r]; at = [(r[1], r[3], np.array(r[4:7], float)) for r in rows if r[0] == 'M']; box_ = {}
    for r in rows:
        if r[0] == 'I': lo, hi = np.array(r[7:10], float), np.array(r[10:13], float); box_[r[1], *lo.round(2)] = (r[1], lo, hi, sorted({y for y, n, p in at if n == r[1] and (lo - 1 <= p).all() and (p <= hi + 1).all()}))
    return list(box_.values())


def switched_off(root):
    """points named in .lua files beside the stream folder (its folder and the ones just under it) that call DisableInterior: the map's client script"""
    out = []
    for f in glob.glob(glob.escape(root) + '/*.lua') + glob.glob(glob.escape(root) + '/*/*.lua'):
        t = re.sub(r'--[^\n]*', '', open(f, encoding='utf-8', errors='replace').read())
        if 'DisableInterior' in t: out += [(os.path.relpath(f, root).replace('\\', '/'), np.array(p, float)) for p in re.findall(r'(?:vector3|vec3|GetInteriorAtCoords)\s*\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)', t)]
    return out


def interiors(G, root, R, near=mlo_near):
    """a removed building's interior stays in the game's own cache and keeps its collision: players hit walls nobody sees, although our placement ymap is empty (that alone did not help). Every game interior whose box overlaps our drawn ground, from 3 m below it to 30 m above, must be switched off by a DisableInterior call at a point inside its box"""
    say = teller(R); P = samples([(g[0], 1, 0) for g in G if not g[2] and len(g[0])], 1.0, True)[0]
    if not len(P): say('interiors', False, 'NOT MEASURED: no ground of ours'); return R
    lo, hi = P.min(0)[:2], P.max(0)[:2]; box = (math.floor(lo[0] / 10) * 10 - 10, math.floor(lo[1] / 10) * 10 - 10, math.ceil(hi[0] / 10) * 10 + 10, math.ceil(hi[1] / 10) * 10 + 10); off = switched_off(root); under, done = [], []
    try: found = near(box)
    except SystemExit as e: say('interiors', False, 'NOT MEASURED: %s' % e); return R
    for name, a, b, ym in found:
        if not ((P[:, :2] >= a[:2]).all(1) & (P[:, :2] <= b[:2]).all(1) & (P[:, 2] >= a[2] - 30) & (P[:, 2] <= b[2] + 3)).any(): continue
        f = next((f for f, p in off if (a <= p).all() and (p <= b).all()), None); (done if f else under).append('%s (ymap %s, box %s to %s%s)' % (name, ', '.join(ym) or 'unknown', a.round(1).tolist(), b.round(1).tolist(), ', switched off in ' + f if f else ''))
    say('interiors', not under, '%d game interiors under our ground, %d not switched off by a DisableInterior at a point inside their box (a client script beside the stream folder; an emptied ymap does not count): %s%s' % (len(under) + len(done), len(under), under or 'none', '; switched off: %s' % done if done else '')); return R

def check(a):
    lim, exp = json.load(open(LIMITS)), street_exp(); work = a.work; os.makedirs(work, exist_ok=True); R = []; say = teller(R)
    files = [a.stream.replace('\\', '/').rstrip('/') + '/' + f for f in os.listdir(a.stream)]; own = {}; names = {}
    for f in files:
        if f.endswith('.ydr'): n = os.path.basename(f)[:-4]; names[key(n)] = n; own[key(n)] = own_ydr(f, work)
    sys.path.insert(0, HERE); import ymap_entities as Y
    names_ = {os.path.basename(f).lower() for f in files}; twin = []
    for d in a.live:
        for dp, _, fs in os.walk(d):
            same = names_ & {f.lower() for f in fs if not f.endswith(('.lua', '.ymf'))}
            if same and not any(f.startswith('inf_') for f in same): twin += ['%s/%s' % (os.path.basename(dp), f) for f in sorted(same)]          # a folder with our inf_ files is our own older version
    say('~twins', not twin, 'file names another live pack also streams (which one the game takes is not proven): %s' % (twin[:8] or 'none'))
    man = os.path.dirname(a.stream.replace('\\', '/').rstrip('/')) + '/fxmanifest.lua'; ty = [os.path.basename(f) for f in files if f.endswith('.ytyp') and not rooms(f, work)]          # an MLO registers through its _manifest .ymf
    if os.path.exists(man): un = unregistered(open(man, encoding='utf-8').read(), [t for t in ty if joaat(t[:-5]) not in {joaat(g) for g in GAME_YTYP}]); say('registered', not un, 'model files the fxmanifest does not register (their models are NOT drawn in the game): %s' % (un or 'none'))
    elif ty: say('~registered', False, 'no fxmanifest.lua beside the stream folder: cannot tell whether the game will load %s' % ty[:8])
    yb = ['%s: %d of %d entries resolve%s' % (os.path.basename(f), q['distinct'], q['declared'], ', entity blocks split (our readers stop there)' if q['split'] else '') for f in files if f.endswith('.ymap') for q in (Y.entities(f),) if Y.fault(q)]
    say('ymap', not yb, 'entities in the raw files: %s' % (yb or 'all complete, blocks in one run'))
    lp = {os.path.basename(f): q for f in files if f.endswith('.ymap') for q in (late_parents(f, work),) if q}; say('lodorder', not lp, 'far models listed after their children (drawn over the near model in the game): %s' % ({k: v[:4] for k, v in lp.items()} or 'none'))
    maps = {os.path.basename(f)[:-5].lower(): list(ymap_rows(f, work)) for f in files if f.endswith('.ymap')}
    vname = {}; live = {os.path.basename(f)[:-5].lower(): f for d in a.live for dp, _, fs in os.walk(d) for f in (dp + '/' + q for q in fs) if f.endswith('.ymap')}; live = {n: list(ymap_rows(f, work)) for n, f in live.items() if n not in maps}
    for s in a.scene: vname.update({joaat(r[1]): r[2] for r in scene_rows(s)})
    for p in glob.glob(CACHE + '/models/*.json'): b = os.path.basename(p)[:-5]; '@' in b or vname.setdefault(joaat(b), (b,))
    # a ymap that places none of our new drawables is an override of a base-game one: its entities are kept game ones, not ours
    with open(CACHE + '/catalog_vanilla.csv', encoding='utf-8', errors='replace') as f: game = {joaat(w) for ln in f for w in ln.lower().split(',')[:3] if w}
    gm = set(own) & game; new = set(own) - gm        # an edited game model (a cut road) stays a game model
    inner = {}
    for f in files:
        if f.endswith('.ytyp'): inner.update(rooms(f, work))
    mine = {n: E for n, E in maps.items() if any(e[0] in new or e[0] in inner for e in E)}
    G, L, big, inside, unread, cover = [], [], [], 0, set(), []
    for n, E in mine.items():
        for h, pos, q, sxy, sz, ld, parent, mlo, lev in E:
            if mlo:
                if h not in inner: unread.add('MLO %08X' % h); continue
                conj = lambda v: [-v[0], -v[1], -v[2], v[3]]; rs = {}          # rotations of an MLO and of what stands in it are stored as they are
                for i, (room, ents, link) in enumerate(inner[h]):
                    Gr, Lr = [], []
                    for eh, ep, eq, a1, a2 in ents:
                        if eh in own: g, l = own[eh][:2]
                        else:
                            nm = vname.get(eh); c = nm and cached(nm)
                            if not c: unread.add(nm[0] if nm else '%08X' % eh); continue
                            g, l = c[:2]
                        for T, rf, bk in g: Gr.append((place(place(T.reshape(-1, 3), ep, conj(eq), a1, a2), pos, conj(q)).reshape(-1, 3, 3), rf, bk))
                        for v in lamps(l, ep, conj(eq), exp): v[:3] = place(np.array([v[:3]]), pos, conj(q))[0]; v[3:6] = place(np.array([v[3:6]]), np.zeros(3), conj(q))[0]; Lr.append(v)
                    cover += Gr
                    if i: rs[i] = (room, Gr, Lr, link, len(ents))
                judge_rooms(n, rs, lim, say); continue
            if h in new:
                g, l, levels = own[h]; tris = sum(len(T) for T, _, _ in g); L += lamps(l, pos, q, exp)
                if lev in ('LODTYPES_DEPTH_HD', 'LODTYPES_DEPTH_ORPHANHD'): G += [(place(T.reshape(-1, 3), pos, q, sxy, sz).reshape(-1, 3, 3), r, b, names[h]) for T, r, b in g]
                if tris >= 2000 and levels == 1 and not parent and ld > 200: big.append('%s (%d tris, %d m)' % (names[h], tris, ld))
            else:
                nm = vname.get(h); m = nm and cached(nm)
                if not m and h not in gm: unread.add(nm[0] if nm else '%08X' % h)
                inside += bool(nm and nm[-1].startswith('v_'))
    if not G: say('read', False, 'no drawable of ours is placed by a ymap of ours'); return R
    K = [(key(n[2]), n, pos, q, sxy, sz, lod) for s in a.scene for ym, name, n, pos, q, sxy, sz, lod in scene_rows(s) if ym.lower() not in maps and ym.lower() not in live]
    K += [(h, vname.get(h), pos, q, sxy, sz, lev) for E in (*maps.values(), *live.values()) for h, pos, q, sxy, sz, ld, parent, mlo, lev in E if h not in new]
    ours = {(e[0], tuple(e[1].round(2))) for n, E in mine.items() if n.startswith('inf_') for e in E}          # furniture we placed ourselves: its lamps count, its surfaces are not game ground
    K = list({(k[0], tuple(k[2].round(2))): k for k in K if k[1] and 'HD' in k[6]}.values())
    for h, n, pos, q, sxy, sz, lev in K: L += lamps(own[h][1] if h in own else (cached(n) or (0, []))[1], pos, q, exp)
    if not a.scene: say('drawn', False, 'no base-game scene (run map_render once for the site)')
    walk = {}; judge(G, L, K, {h: own[h][0] for h in gm}, lim, {k: len(v) for k, v in mine.items()}, big, inside, unread, R, cover, ours, collision([f for f in files if f.endswith('.ybn')], G, work), walk)
    facing(G if not getattr(a, 'flip', 0) else [(g[0][:, ::-1], *g[1:]) for g in G], walk, R); interiors(G, os.path.dirname(a.stream.replace('\\', '/').rstrip('/')), R)
    return R

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest='cmd', required=True)
    c = sp.add_parser('check'); c.add_argument('--stream', required=True); c.add_argument('--scene', nargs='*', default=[]); c.add_argument('--live', nargs='*', default=[], help='folders with the ymaps of the other live maps'); c.add_argument('--flip', action='store_true', help='turn every model inside out: facing must then read over 90 %%'); c.add_argument('--json'); c.add_argument('--work', default=LOCAL + 'maprender/gamecheck')
    r = sp.add_parser('ref'); r.add_argument('scenes', nargs='+'); r.add_argument('--ymaps', required=True); r.add_argument('--out', default=LIMITS)
    a = ap.parse_args()
    if a.cmd == 'ref': ref(a); sys.exit(0)
    R = check(a); bad = [x['check'] for x in R if not x['ok'] and not x['warn']]
    if a.json: json.dump(R, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('GAMECHECK ' + ('FAIL ' + ', '.join(bad) if bad else 'OK (still needs pictures from the game)')); sys.exit(bool(bad))
