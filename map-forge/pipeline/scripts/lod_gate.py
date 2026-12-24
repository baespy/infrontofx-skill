"""Gate for a LOD chain (ref). Everything is read back from the written binaries through CodeWalker, nothing from the builder's memory.

    python -I lod_gate.py <build.json>        (map_lod.py writes it; also the input of lod_selftest.py)

Checks (hard unless noted), the rules are measured in lod_rules.py:
  readback        CodeWalker reads both ymaps, every ytyp and every ydr; every entity archetype resolves to a ytyp archetype and a ydr
  parent-exists   every HD entity points at a parent entity that exists (HD -> LOD in the parent ymap, LOD -> SLOD1 in its own ymap)
  parent-level    the parent is exactly one level up (HD -> LOD -> SLOD1) and, inside one ymap, stands before its child
  distances       lodDist(child) <= childLodDist(parent) <= lodDist(parent), for every link
  numChildren     each parent's numChildren equals the number of entities that point at it
  ymap-kinds      HD ymap: flags 0, contentFlags has HD, parent = the LOD ymap; LOD ymap: flags 2, contentFlags has LOD (+ SLOD with SLOD1
                  entities); entity flag "LOD in parented ymap" (8) set exactly when the parent lives in the parent ymap
  extents         entity and streaming extents of both ymaps equal the values computed from the archetype boxes; a parent's box covers its children
  archetypes      LOD models: archetype flags and lodDist as measured in the base game (lodDist = entity lodDist)
  tri-budget      LOD model <= LOD_OVER_HD x its HD children (and an absolute cap), SLOD1 <= SLOD_OVER_LOD x its LOD children
  drawable-levels the HD drawables' own Med/Low levels: fewer triangles each step, distances rise, the switch happens inside the entity's range;
                  LOD models carry one High model with distance 9998 (soft: an HD drawable over 400 triangles without a Med level)
  drawable-level-shape  each Med/Low model of an HD drawable keeps the High model's top, front and side silhouettes (IoU >= 0.85)
  silhouette      top-view IoU between a LOD model and the union of what it replaces >= 0.9, at the pixel size seen at the swap distance
  coverage        no HD entity without a parent unless it is small (3 m, 500 triangles); a large area has LOD entities
  slod            with two or more LOD entities (or a 150 m footprint) every LOD entity has an SLOD1 parent
  texture         every LOD model has an embedded diffuse DDS with mips
"""
import hashlib
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPTS = HERE if os.path.exists(os.path.join(HERE, 'mapkit.py')) else os.path.join(
    os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _SCRIPTS)
import mapkit  # noqa: E402
import lod_rules as R  # noqa: E402
import lod_ymap  # noqa: E402

CW_DIR = os.environ.get('EZ_CW_DIR', os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/cw')
CW_PS1 = os.path.join(_SCRIPTS, '..', '..', '..', 'prop-forge', 'pipeline', 'scripts', 'cw.ps1')
LOD_TAGS = (('high', 'DrawableModelsHigh'), ('medium', 'DrawableModelsMedium'), ('low', 'DrawableModelsLow'), ('very_low', 'DrawableModelsVeryLow'))
IDX_RE = r'<IndexBuffer>\s*<Data>(.*?)</Data>'


def _fast(a):
    """studio-fast.exe lod-gate (optional accelerator, not included): CLI warm-cache path in Rust,
    same stdout, stderr, exit code and workdir files. STUDIO_FAST=off
    forces Python; STUDIO_FAST=<path> picks another exe; exit 4 (cold cache or any fallback) returns
    None so the Python path below answers."""
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(_SCRIPTS, '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return None
    try:
        r = subprocess.run([exe, 'lod-gate'] + list(a), capture_output=True)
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


def check(name, ok, detail, hard=True):
    return {'check': name, 'ok': bool(ok), 'hard': hard, 'detail': detail}


# ---------------------------------------------------------------- read-back of binaries (cached by content hash)

def _key(path):
    h = hashlib.sha1(open(path, 'rb').read()).hexdigest()[:16]
    return os.path.basename(path) + '.v2.' + h



def level_triangles(sec):
    """world-less (model space) triangles of one LOD section of CodeWalker's ydr XML: every geometry's vertex positions and index buffer"""
    out = []
    for g in re.split(r'<ShaderIndex', sec)[1:]:
        vd = re.search(r'<VertexBuffer>.*?<Data>(.*?)</Data>', g, re.S)
        ib = re.search(IDX_RE, g, re.S)
        if not vd or not ib:
            continue
        v = np.array([[float(t) for t in ln.split()[:3]] for ln in vd.group(1).strip().splitlines() if ln.strip()], float)
        idx = np.array(ib.group(1).split(), int).reshape(-1, 3)
        out.append(v[idx])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def read_ydr(path, cache_dir):
    """CodeWalker: drawable distances, triangles per level, bounding box, embedded textures, and the High model triangles (model space)."""
    os.makedirs(cache_dir, exist_ok=True)
    cf = os.path.join(cache_dir, _key(path) + '.json')
    if os.path.exists(cf):
        d = json.load(open(cf))
        d['tris_xyz'] = np.load(cf + '.npy')
        z = np.load(cf + '.levels.npz')
        d['level_xyz'] = {k: z[k] for k in z.files}
        return d
    name = os.path.splitext(os.path.basename(path))[0]
    xdir = os.path.join(cache_dir, _key(path) + '_xml')
    p = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.normpath(CW_PS1), 'toxml', path, xdir],
                       capture_output=True, text=True, timeout=240)
    xml_path = os.path.join(xdir, os.path.basename(path) + '.xml')
    if p.returncode != 0 or not os.path.exists(xml_path):
        raise RuntimeError('CodeWalker could not read %s: %s' % (path, (p.stdout + p.stderr)[-400:]))
    x = open(xml_path, encoding='utf-8', errors='replace').read()
    tris, level_xyz = {}, {}
    for key, tag in LOD_TAGS:
        sec = re.search(r'<%s>(.*?)</%s>' % (tag, tag), x, re.S)
        tris[key] = sum(len(d.split()) for d in re.findall(IDX_RE, sec.group(1), re.S)) // 3 if sec else 0
        level_xyz[key] = level_triangles(sec.group(1)) if sec else np.zeros((0, 3, 3))
    dist = [float(re.search(r'<LodDist%s value="([^"]+)"' % k, x).group(1)) for k in ('High', 'Med', 'Low', 'Vlow')]
    bmn = re.search(r'<BoundingBoxMin x="([^"]+)" y="([^"]+)" z="([^"]+)"', x)
    bmx = re.search(r'<BoundingBoxMax x="([^"]+)" y="([^"]+)" z="([^"]+)"', x)
    q = subprocess.run([os.path.join(CW_DIR, 'YdrDump.exe'), path], capture_output=True, text=True)
    tex = [(m[0], int(m[1]), int(m[2]), m[3], int(m[4])) for m in re.findall(r'^\s*TX (\S+) (\d+)x(\d+) fmt=(\S+) mips=(\d+)', q.stdout, re.M)]
    csv = os.path.join(cache_dir, _key(path) + '.csv')
    mapkit.dump([path], csv)
    rows = [ln.split(',') for ln in open(csv, encoding='utf-8') if ln.startswith('T,ydr:')]
    xyz = np.array([[float(v) for v in r[2:11]] for r in rows], float).reshape(-1, 3, 3)
    os.remove(csv)
    d = {'name': name, 'tris': tris, 'dist': dist, 'bbmin': [float(v) for v in bmn.groups()], 'bbmax': [float(v) for v in bmx.groups()], 'textures': tex}
    json.dump(d, open(cf, 'w'))
    np.save(cf + '.npy', xyz)
    np.savez(cf + '.levels.npz', **level_xyz)
    d['tris_xyz'] = xyz
    d['level_xyz'] = level_xyz
    return d


def read_ytyp(path, workdir, names):
    """archetypes of a ytyp as CodeWalker reads them; it prints the hash for names it does not know, so names resolve by joaat"""
    csv = os.path.join(workdir, os.path.basename(path) + '.csv')
    mapkit.dump([path], csv)
    out = {}
    byhash = {mapkit.joaat(n): n for n in names}
    for ln in open(csv, encoding='utf-8'):
        p = ln.rstrip('\n').split(',')
        if p[0] == 'A':
            out[byhash.get(int(p[2]), p[3])] = {'hash': int(p[2]), 'bbmin': tuple(map(float, p[4:7])), 'bbmax': tuple(map(float, p[7:10])), 'lod': float(p[14]), 'flags': int(p[15]), 'asset': p[16]}
    os.remove(csv)
    return out


# ---------------------------------------------------------------- geometry helpers

def entity_box(e, arch):
    q = mapkit.ymap_rot(e['rot'])
    return mapkit.box_corners(arch['bbmin'], arch['bbmax'], e['pos'], q, e['sxy'], e['sz'])


def world_tris(model, e):
    q = mapkit.ymap_rot(e['rot'])
    R_ = mapkit.rot_matrix(q)
    return (model * np.array([e['sxy'], e['sxy'], e['sz']])) @ R_.T + np.array(e['pos'])


def raster(tri_sets, px, lo, hi, axes=(0, 1)):
    from PIL import Image, ImageDraw
    a0, a1 = axes
    w, h = int(np.ceil((hi[a0] - lo[a0]) / px)) + 1, int(np.ceil((hi[a1] - lo[a1]) / px)) + 1
    # supersample 3x so thin parts keep their area
    s = 3
    img = Image.new('1', (w * s, h * s), 0)
    d = ImageDraw.Draw(img)
    for t in tri_sets:
        for tri in t:
            d.polygon([(float((v[a0] - lo[a0]) / px * s), float((v[a1] - lo[a1]) / px * s)) for v in tri], fill=1)
    return np.array(img, bool)


def iou_top(a_tris, b_tris, px, axes=(0, 1)):
    """intersection over union of the silhouettes of two triangle sets seen along the third axis (top view = axes (0, 1))"""
    allt = np.concatenate([x for x in a_tris + b_tris if len(x)])
    lo, hi = allt.reshape(-1, 3).min(0), allt.reshape(-1, 3).max(0)
    a, b = raster(a_tris, px, lo, hi, axes), raster(b_tris, px, lo, hi, axes)
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 1.0



def level_ious(d):
    """[(level, pixel size, (top, front, side) IoU against the High model)] for the Med / Low / Very low models of a read ydr"""
    out = []
    for k, key in enumerate(('medium', 'low', 'very_low')):
        if d['tris'][key] == 0:
            continue
        px = max(d['dist'][k] * R.PIXEL_RAD, 0.03)
        out.append((key, px, [iou_top([d['level_xyz'][key]], [d['level_xyz']['high']], px, ax) for ax in ((0, 1), (0, 2), (1, 2))]))
    return out


# ---------------------------------------------------------------- the gate

def run(ctx):
    """ctx: workdir, hd_ymap, lod_ymap (binary files), ytyps [files], ydrs {name: file}; optional rules overrides."""
    wd = ctx['workdir']
    os.makedirs(wd, exist_ok=True)
    cache = ctx.get('cache') or os.path.join(wd, 'readback_cache')
    res, info = [], {}
    arch = {}
    for y in ctx['ytyps']:
        arch.update(read_ytyp(y, wd, ctx['ydrs']))
    names = list(arch)
    ynames = [os.path.splitext(os.path.basename(ctx[k]))[0] for k in ('hd_ymap', 'lod_ymap')]
    hd = lod_ymap.read_ymap(ctx['hd_ymap'], names + ynames, wd)
    lo = lod_ymap.read_ymap(ctx['lod_ymap'], names + ynames, wd)
    HDe, LODe = hd['entities'], lo['entities']

    # 1 readback
    bad = []
    ydr = {}
    for e in HDe + LODe:
        a = e['archetype']
        if a not in arch:
            bad.append('archetype %s is in no ytyp' % a)
        elif a not in ydr:
            f = ctx['ydrs'].get(a)
            if not f or not os.path.exists(f):
                bad.append('no ydr file for %s' % a)
            else:
                try:
                    ydr[a] = read_ydr(f, cache)
                except RuntimeError as ex:
                    bad.append(str(ex))
    res.append(check('readback', not bad and HDe and LODe, bad or 'CodeWalker read %d HD + %d LOD/SLOD entities, %d ytyp archetypes, %d ydr' % (len(HDe), len(LODe), len(arch), len(ydr))))
    if bad:
        return {'pass': False, 'checks': res}

    # 2 parent-exists, 3 parent-level: resolve every link
    links = []   # (child ymap tag, child index, child, parent entity, parent ymap tag, parent index)
    miss, wrong = [], []
    nxt = {'HD': 'LOD', 'LOD': 'SLOD1'}
    for tag, ym, own in (('hd', hd, False), ('lod', lo, True)):
        for i, e in enumerate(ym['entities']):
            if e['level'] == 'ORPHANHD' or (e['level'] in ('SLOD1', 'SLOD2') and e['parent'] < 0):
                continue
            if e['level'] == 'HD' and e['parent'] < 0:
                miss.append('%s[%d] %s is HD with no parent' % (tag, i, e['archetype']))
                continue
            if e['parent'] < 0:
                continue
            in_parent_ymap = bool(e['flags'] & R.FLAG_PARENT_IN_PARENT_YMAP)
            if e['level'] == 'HD':
                target, ttag = LODe, 'lod'
            elif e['level'] == 'LOD' and not in_parent_ymap:
                target, ttag = LODe, 'lod'
            else:
                miss.append('%s[%d] %s %s points into a parent ymap that is not part of this build' % (tag, i, e['level'], e['archetype']))
                continue
            if e['parent'] >= len(target):
                miss.append('%s[%d] %s parentIndex %d >= %d entities of %s' % (tag, i, e['archetype'], e['parent'], len(target), ttag))
                continue
            p = target[e['parent']]
            links.append((tag, i, e, p, ttag, e['parent']))
            if ttag == tag and e['parent'] > i:
                wrong.append('%s[%d] %s stands before its parent [%d]: the game links only to a parent that already exists' % (tag, i, e['archetype'], e['parent']))
            if p['level'] != nxt.get(e['level']):
                wrong.append('%s[%d] %s (%s) -> %s[%d] %s is %s, expected %s' % (tag, i, e['archetype'], e['level'], ttag, e['parent'], p['archetype'], p['level'], nxt.get(e['level'])))
    res.append(check('parent-exists', not miss, miss or '%d links resolve' % len(links)))
    res.append(check('parent-level', not wrong, wrong or 'all parents are exactly one level up'))

    # 4 distances
    db = []
    for tag, i, c, p, ttag, pi in links:
        if c['lod'] > p['child_lod'] + 0.01:
            db.append('%s[%d] %s lodDist %.0f > parent childLodDist %.0f' % (tag, i, c['archetype'], c['lod'], p['child_lod']))
        if p['child_lod'] > p['lod'] + 0.01:
            db.append('%s[%d] parent %s childLodDist %.0f > its lodDist %.0f' % (ttag, pi, p['archetype'], p['child_lod'], p['lod']))
    res.append(check('distances', not db, db or 'lodDist(child) <= childLodDist(parent) <= lodDist(parent) on all %d links' % len(links)))

    # 5 numChildren
    cnt = {}
    for tag, i, c, p, ttag, pi in links:
        cnt[(ttag, pi)] = cnt.get((ttag, pi), 0) + 1
    nb = []
    for i, e in enumerate(LODe):
        if e['level'] in ('LOD', 'SLOD1') and cnt.get(('lod', i), 0) != e['num_children']:
            nb.append('lod[%d] %s numChildren %d but %d entities point at it' % (i, e['archetype'], e['num_children'], cnt.get(('lod', i), 0)))
        if e['level'] in ('LOD', 'SLOD1') and e['num_children'] == 0:
            nb.append('lod[%d] %s has no children' % (i, e['archetype']))
    for e in HDe:
        if e['num_children']:
            nb.append('HD entity %s has numChildren %d' % (e['archetype'], e['num_children']))
    res.append(check('numChildren', not nb, nb or 'every parent counts its children'))

    # 6 ymap kinds and entity flags
    kb = []
    if hd['flags'] != R.HD_YMAP['flags'] or not hd['contentFlags'] & 1:
        kb.append('HD ymap flags %d contentFlags %d (want %d and bit 1)' % (hd['flags'], hd['contentFlags'], R.HD_YMAP['flags']))
    if hd['parent'] != lo['name']:
        kb.append('HD ymap parent "%s" is not the LOD ymap "%s"' % (hd['parent'], lo['name']))
    has_slod = any(e['level'] == 'SLOD1' for e in LODe)
    if lo['flags'] != R.LOD_YMAP['flags']:
        kb.append('LOD ymap flags %d, want %d' % (lo['flags'], R.LOD_YMAP['flags']))
    if not lo['contentFlags'] & 2 or bool(lo['contentFlags'] & 16) != has_slod:
        kb.append('LOD ymap contentFlags %d (want LOD bit 2, and SLOD bit 16 exactly when it holds SLOD1 entities: %s)' % (lo['contentFlags'], has_slod))
    for tag, i, c, p, ttag, pi in links:
        want = c['level'] == 'HD'  # HD -> parent ymap; LOD -> own ymap
        got = bool(c['flags'] & R.FLAG_PARENT_IN_PARENT_YMAP)
        if want != got:
            kb.append('%s[%d] %s flag 8 "LOD in parented ymap" is %s, the parent is in %s' % (tag, i, c['archetype'], got, 'the parent ymap' if want else 'its own ymap'))
    for e in LODe:
        if e['level'] not in ('LOD', 'SLOD1'):
            kb.append('LOD ymap holds a %s entity %s' % (e['level'], e['archetype']))
    for e in HDe:
        if e['level'] not in ('HD', 'ORPHANHD'):
            kb.append('HD ymap holds a %s entity %s' % (e['level'], e['archetype']))
    res.append(check('ymap-kinds', not kb, kb[:8] or 'HD ymap 0/%d parent %s, LOD ymap %d/%d, flag 8 matches where each parent lives' % (hd['contentFlags'], hd['parent'], lo['flags'], lo['contentFlags'])))

    # 7 extents (+ a parent covers its children)
    xb = []
    for ym in (hd, lo):
        boxes = [entity_box(e, arch[e['archetype']]) for e in ym['entities']]
        smin, smax, emin, emax = mapkit.extents([{'corners': b, 'lod': e['lod']} for b, e in zip(boxes, ym['entities'])])
        for nm, a, b in (('streamingMin', ym['smin'], smin), ('streamingMax', ym['smax'], smax), ('entitiesMin', ym['emin'], emin), ('entitiesMax', ym['emax'], emax)):
            if np.abs(np.array(a) - b).max() > 0.05:
                xb.append('%s %s: file %s != computed %s' % (ym['name'], nm, np.round(a, 2).tolist(), np.round(b, 2).tolist()))
        ym['_boxes'] = boxes
    tol = ctx.get('cover_tol_m', 1.0)
    soft = []
    for tag, i, c, p, ttag, pi in links:
        cb = (hd if tag == 'hd' else lo)['_boxes'][i]
        pb = lo['_boxes'][pi]
        out = max(float((pb.min(0) - cb.min(0)).max()), float((cb.max(0) - pb.max(0)).max()))
        if out > tol:
            # an SLOD leaves out the small things (lamps), so a LOD child may reach past it: soft there, the silhouette check covers the footprint
            (soft if p['level'] == 'SLOD1' else xb).append('%s[%d] %s sticks %.1f m out of its parent %s' % (tag, i, c['archetype'], out, p['archetype']))
    res.append(check('extents', not xb, xb[:8] or 'extents of both ymaps equal the box+lodDist values, every HD parent box covers its children (%.1f m)' % tol))
    if soft:
        res.append(check('extents-slod', False, soft, hard=False))

    # 8 archetypes of LOD models
    ab = []
    for e in LODe:
        a = arch[e['archetype']]
        if a['flags'] != R.ARCH_FLAGS_LOD:
            ab.append('%s archetype flags %d, base game LOD models use %d' % (e['archetype'], a['flags'], R.ARCH_FLAGS_LOD))
        if abs(a['lod'] - e['lod']) > 0.01:
            ab.append('%s archetype lodDist %.0f != entity lodDist %.0f' % (e['archetype'], a['lod'], e['lod']))
    res.append(check('archetypes', not ab, ab or 'LOD archetypes: flags %d, lodDist = entity lodDist' % R.ARCH_FLAGS_LOD))

    # 9 triangle budgets
    tb, tinfo = [], []
    for i, e in enumerate(LODe):
        kids = [(tag, j) for (tag, j, c, p, ttag, pi) in links if ttag == 'lod' and pi == i]
        t_self = ydr[e['archetype']]['tris']['high']
        if e['level'] == 'LOD':
            base = sum(ydr[(hd if tag == 'hd' else lo)['entities'][j]['archetype']]['tris']['high'] for tag, j in kids)
            lim, cap, what = R.LOD_OVER_HD, R.LOD_MAX_TRIS, 'HD children'
        else:
            base = sum(ydr[(hd if tag == 'hd' else lo)['entities'][j]['archetype']]['tris']['high'] for tag, j in kids)
            lim, cap, what = R.SLOD_OVER_LOD, R.SLOD_MAX_TRIS, 'LOD children'
        allowed = min(cap, max(R.LOD_MIN_BUDGET, lim * base))
        tinfo.append('%s %d tris of %d (%s) = %.2f' % (e['archetype'], t_self, base, what, t_self / base if base else 0))
        if t_self > allowed:
            tb.append('%s has %d tris, allowed %d (%.2f of %d %s, cap %d)' % (e['archetype'], t_self, allowed, lim, base, what, cap))
        if t_self == 0:
            tb.append('%s has no triangles' % e['archetype'])
    res.append(check('tri-budget', not tb, tb or tinfo))

    # 10 drawable levels of the HD archetypes and of the LOD models
    lb, lw = [], []
    for a in sorted({e['archetype'] for e in HDe}):
        d = ydr[a]
        t = d['tris']
        lv = [(k, t[k], dd) for k, dd in zip(('high', 'medium', 'low', 'very_low'), d['dist']) if t[k] > 0]
        for (k0, t0, _), (k1, t1, _) in zip(lv, lv[1:]):
            if t1 >= t0:
                lb.append('%s: %s (%d tris) is not lighter than %s (%d)' % (a, k1, t1, k0, t0))
        shown = [dd for (_, _, dd) in lv[:-1]]   # switch distances of the levels that have a next one
        if any(b <= a_ for a_, b in zip(shown, shown[1:])):
            lb.append('%s: switch distances not rising %s' % (a, shown))
        ent_lod = max(e['lod'] for e in HDe if e['archetype'] == a)
        if shown and shown[-1] >= ent_lod:
            lb.append('%s: last switch at %.0f m is outside the entity lodDist %.0f' % (a, shown[-1], ent_lod))
        if t['high'] > 400 and t['medium'] == 0:
            lw.append('%s: %d tris and no Med level' % (a, t['high']))
    for a in sorted({e['archetype'] for e in LODe}):
        d = ydr[a]
        if any(d['tris'][k] for k in ('medium', 'low', 'very_low')) or any(abs(x - R.NO_LOD_DIST) > 1 for x in d['dist']):
            lb.append('%s: a LOD model must be one High model with distances %d, got tris %s dist %s' % (a, R.NO_LOD_DIST, d['tris'], d['dist']))
    res.append(check('drawable-levels', not lb, lb or 'drawable levels: lighter each step, distances rise, last switch inside the entity range; LOD models one level'))
    if lw:
        res.append(check('drawable-levels-soft', False, lw, hard=False))

    # 10b the drawable's own Med/Low models keep the shape of the High model (top, front and side silhouettes), measured at the
    # distance where the level takes over (ref: prop-pipeline's collapse at 0.13 tore holes in a thin-walled building)
    qb, qinfo = [], []
    q_iou = ctx.get('level_iou', R.LEVEL_IOU)
    for a in sorted({e['archetype'] for e in HDe}):
        for key, px, vals in level_ious(ydr[a]):
            qinfo.append('%s %s top/front/side %.2f/%.2f/%.2f' % (a, key, *vals))
            if min(vals) < q_iou:
                qb.append('%s %s level: silhouette IoU top %.2f front %.2f side %.2f (< %.2f) at %.2f m/px: the level is torn or too coarse' % (a, key, *vals, q_iou, px))
    res.append(check('drawable-level-shape', not qb, qb or qinfo))

    # 11 silhouette: LOD model against the union of what it replaces, top view, pixel size at the swap distance
    sb, sinfo = [], []
    for i, e in enumerate(LODe):
        kids = [(tag, j) for (tag, j, c, p, ttag, pi) in links if ttag == 'lod' and pi == i]
        kid_tris = []
        for tag, j in kids:
            ce = (hd if tag == 'hd' else lo)['entities'][j]
            kid_tris.append(world_tris(ydr[ce['archetype']]['tris_xyz'], ce))
        mine = [world_tris(ydr[e['archetype']]['tris_xyz'], e)]
        if not kid_tris:
            continue
        px = max(e['child_lod'] * R.PIXEL_RAD, 0.05)
        v = iou_top(mine, kid_tris, px)
        sinfo.append('%s IoU %.3f at %.2f m/px (%.0f m)' % (e['archetype'], v, px, e['child_lod']))
        if v < ctx.get('iou', R.SILHOUETTE_IOU):
            sb.append('%s top-view IoU %.3f < %.2f at %.2f m/px' % (e['archetype'], v, ctx.get('iou', R.SILHOUETTE_IOU), px))
    res.append(check('silhouette', not sb, sb or sinfo))
    info['silhouette'] = sinfo

    # 12 coverage: nothing large without a parent, a large area has LOD entities
    cb = []
    allboxes = np.concatenate([np.array(b) for b in hd['_boxes']]) if hd['_boxes'] else np.zeros((0, 3))
    diag = float(np.linalg.norm(allboxes.max(0)[:2] - allboxes.min(0)[:2])) if len(allboxes) else 0.0
    hd_tris = sum(ydr[e['archetype']]['tris']['high'] for e in HDe)
    large = diag >= R.LARGE_AREA_DIAG_M or hd_tris >= R.LARGE_AREA_TRIS
    for i, e in enumerate(HDe):
        a = arch[e['archetype']]
        dim = float(max((np.array(a['bbmax']) - np.array(a['bbmin'])) * [e['sxy'], e['sxy'], e['sz']]))
        tr = ydr[e['archetype']]['tris']['high']
        if e['level'] == 'ORPHANHD' and large and (dim >= R.ORPHAN_MAX_DIM_M or tr >= R.ORPHAN_MAX_TRIS):
            cb.append('hd[%d] %s is %.1f m / %d tris and has no LOD in a large area' % (i, e['archetype'], dim, tr))
    if large and not any(e['level'] == 'LOD' for e in LODe):
        cb.append('large area (%.0f m, %d triangles) has no LOD entity' % (diag, hd_tris))
    res.append(check('coverage', not cb, cb or ('area %.0f m, %d HD triangles (%s): every large piece has a LOD parent' % (diag, hd_tris, 'large' if large else 'small'))))

    # 13 SLOD where the area is big enough
    lod_ents = [(i, e) for i, e in enumerate(LODe) if e['level'] == 'LOD']
    need = len(lod_ents) >= R.SLOD_MIN_LOD_ENTITIES or diag >= R.SLOD_FOOTPRINT_M
    sl = []
    if need:
        for i, e in lod_ents:
            if e['parent'] < 0:
                sl.append('lod[%d] %s has no SLOD1 parent (%d LOD entities, footprint %.0f m)' % (i, e['archetype'], len(lod_ents), diag))
    res.append(check('slod', not sl, sl or ('SLOD1 over all %d LOD entities' % len(lod_ents) if need else 'area too small for an SLOD (%d LOD entities, %.0f m)' % (len(lod_ents), diag))))

    # 14 texture of every LOD model
    xb2 = []
    for a in sorted({e['archetype'] for e in LODe}):
        tx = ydr[a]['textures']
        if not tx or not any(t[4] > 1 for t in tx):
            xb2.append('%s: no embedded texture with mips (%s)' % (a, tx))
    res.append(check('texture', not xb2, xb2 or 'every LOD model carries an embedded diffuse DDS with mips'))

    passed = all(c['ok'] for c in res if c['hard'])
    info.update({'area_diag_m': round(diag, 1), 'hd_tris': hd_tris, 'large_area': large, 'links': len(links)})
    return {'pass': passed, 'checks': res, 'info': info}


def show(g):
    for c in g['checks']:
        d = c['detail'] if isinstance(c['detail'], str) else '; '.join(map(str, c['detail'][:6]))
        print('%-5s %-18s %s' % ('PASS' if c['ok'] else ('FAIL' if c['hard'] else 'WARN'), c['check'], d[:300]))


if __name__ == '__main__':
    rc = _fast(sys.argv[1:])
    if rc is not None:
        sys.exit(rc)
    ctx = json.load(open(sys.argv[1], encoding='utf-8'))
    g = run(ctx)
    json.dump(g, open(os.path.join(ctx['workdir'], 'gate.json'), 'w'), indent=1, default=str)
    show(g)
    sys.exit(0 if g['pass'] else 1)
