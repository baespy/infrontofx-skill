"""Automatic gate for a built .ymap (ref). Called by map_build.py; can re-run alone:

    python -I map_gate.py <out>/build.json

Hard checks (any FAIL -> exit 1): readback (CodeWalker reads the ymap and every entity matches), archetypes (each one is
in a new ytyp, the live-map snapshot, or declared with a size), ground (bottom of each entity within tolerance of the
real ped/prop ground under it), overlap (oriented box vs live collision + visible meshes + the other new entities),
extents (file extents contain every entity box and its LOD distance and equal the recomputed values), names (prefix,
not an existing stream name, not reserved), borrowed (only when the spec names resources it modifies or removes).
Soft checks are warnings: LOD sanity, declared-only archetype sizes, footprint slope.
ref: visible-ground (the drawable ground mesh must not cover a ground piece: pad, road, floor, a thin slab or
"ground_piece": true; tolerance.visible_m, default 0.05; other pieces only get a warning), attach (an entity fixed
to a parent with attach_to sits on parent + offset; the pair is not an overlap).
ref: soft WARNs `foliage` (X and T collision rows tagged FOLIAGE anywhere in nested @ chains intersecting a
placement's oriented box), `unread-model` (live E rows inside the oriented footprint + 0.35 m and entity height
z window whose archetype has no triangles/box, separating "no model file" from "model file unreadable"), and
`txd-unverified` (unverified textureDictionary, e.g. external or old snapshot predating ytd listing); hard check
`txd` (new .ytyp inputs must exist, parse >=1 archetype, and find every build-owned or — when snapshot ytd_listed is
available — hash-only textureDictionary; embedded or same-as-drawable counts as present).
"""
from collections import Counter
import concurrent.futures
import multiprocessing
import threading
import json
import os
import pickle
import re
import sqlite3
import sys
import tempfile
import xml.etree.ElementTree as ET

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapkit  # noqa: E402


VISIBLE_CAP = 0.5   # m: the most a drawable may stand above the collision and still count as ground (snap "visible")


_PAIR = {}


def _vkey(p):
    """30 cm voxel of each point packed into one int64 (same cells as the tuple set it replaces; ref: the set lookups
    were 24.8 M Python steps for 62 entities and grow with the square of the entity count)"""
    k = np.floor(np.asarray(p, float).reshape(-1, 3) / 0.3).astype(np.int64) + (1 << 20)
    return (k[:, 0] << 42) | (k[:, 1] << 21) | k[:, 2]


def _die_with_parent():
    """Windows keeps pool workers when the parent is killed (24 of them once held 19.5 GB): wait for it, then leave."""
    parent = multiprocessing.parent_process()
    if parent is not None:
        threading.Thread(target=lambda: (parent.join(), os._exit(1)), daemon=True).start()


def _pair_init(ents, models):
    _die_with_parent()
    _PAIR.update(ents=ents, models=models)


def _pair_inside(ij):
    """surface points of one new entity inside the other's solid, for a pair that stands within 30 cm (ref: run in a pool)"""
    ents, models, clear = _PAIR['ents'], _PAIR['models'], ij[2]

    def solid(k):
        e = ents[k]
        return models[e['archetype'].lower()] * np.array([e['sxy'], e['sxy'], e['sz']]), mapkit.rot_matrix(e['q']), np.array(e['pos'])

    def inside(a, b):
        """points of b inside a; only b's triangles that reach a's box are sampled (a 100 m building is 78 M points at 5 cm)"""
        (ma, Ra, pa), (mb, Rb, pb) = a, b
        t = (mb.reshape(-1, 3) @ Rb.T + pb - pa) @ Ra
        t = t.reshape(-1, 3, 3)
        near = ((t.max(1) >= ma.reshape(-1, 3).min(0)) & (t.min(1) <= ma.reshape(-1, 3).max(0))).all(1)
        if not near.any():
            return 0
        return mapkit.points_inside_solid(ma, (mapkit.sample_points(mb[near], 0.05) @ Rb.T + pb - pa) @ Ra, clear)
    a, b = solid(ij[0]), solid(ij[1])
    return inside(a, b) + inside(b, a)


def _pairs_inside(pairs, ents, models):
    _pair_init(ents, models)
    n = [len(models.get(e['archetype'].lower()) if models.get(e['archetype'].lower()) is not None else ()) for e in ents]
    big = {p: _pair_inside(p) for p in pairs if len(pairs) < 200 or min(n[p[0]], n[p[1]]) > 2000 and max(n[p[0]], n[p[1]]) > 10000}   # two large pieces need GBs: one at a time
    rest = [p for p in pairs if p not in big]
    if not rest:
        return [big[p] for p in pairs]
    slim = [{k: e[k] for k in ('archetype', 'sxy', 'sz', 'q', 'pos')} for e in ents]
    used = {e['archetype'].lower() for e in ents}
    with concurrent.futures.ProcessPoolExecutor(min(8, os.cpu_count() or 1), initializer=_pair_init,
                                                initargs=(slim, {k: v for k, v in models.items() if k in used})) as ex:
        big.update(zip(rest, ex.map(_pair_inside, rest, chunksize=4)))
    return [big[p] for p in pairs]


def world_tris(e, models):
    """World-space triangles of an entity: its real model when known, else its bounding box (6 faces x 2)."""
    m = models.get(e['archetype'].lower())
    if m is not None and len(m):
        return (np.asarray(m, float).reshape(-1, 3, 3) * np.array([e['sxy'], e['sxy'], e['sz']])) @ mapkit.rot_matrix(e['q']).T + np.array(e['pos'], float), 'model'
    c = mapkit.box_corners(e['bbmin'], e['bbmax'], e['pos'], e['q'], e['sxy'], e['sz'])
    return np.array([c[list(f)] for f in mapkit.BOX_FACES], float), 'box'


def check(name, ok, detail, hard=True):
    return {'check': name, 'ok': bool(ok), 'hard': hard, 'detail': detail}


def _parse_foliage_tag(tag):
    """If any @-separated flag segment of `tag` holds FOLIAGE (split on '|'), return (kind, name); else None.
    Handles nested chains like ybn:a@b@FOLIAGE@c and GTA hi@ / v.hi@ filenames like ybn:hi@ch2_02_24@FOLIAGE."""
    kind, sep, rest = tag.partition(':')
    if not sep or kind not in ('ybn', 'ydrcol'):
        return None
    parts = rest.split('@')
    if len(parts) < 2 or not any('FOLIAGE' in seg.split('|') for seg in parts[1:]):
        return None
    if parts[0] in ('hi', 'v.hi') and len(parts) >= 3 and parts[1] and parts[1] == parts[1].lower() and 'FOLIAGE' not in parts[1].split('|'):
        return kind, parts[0] + '@' + parts[1]
    return kind, parts[0]


def _load_foliage(csv_paths, world):
    """Collect FOLIAGE collision boxes (X) and triangles (T) from world CSVs in one pass (ref 7b).
    Reuses existing fresh .cache.pkl beside big CSVs (no second text parse of 400 MB snapshots, no new caches);
    streams uncached CSVs once in binary chunks. ybn rows are world-space; ydrcol rows are placed via world.entities."""
    boxes, ydrcol_b, seen_b = [], {}, set()
    tri_parts, tri_owners, ydrcol_t = [], [], {}

    def add_box(kind, name, a, b):
        lo = (min(a[0], b[0]), min(a[1], b[1]), min(a[2], b[2]))
        hi = (max(a[0], b[0]), max(a[1], b[1]), max(a[2], b[2]))
        if kind == 'ydrcol':
            ydrcol_b.setdefault(mapkit.joaat(name), []).append((name, lo, hi))
        else:
            key = (name, round(lo[0], 3), round(lo[1], 3), round(lo[2], 3),
                   round(hi[0], 3), round(hi[1], 3), round(hi[2], 3))
            if key not in seen_b:
                seen_b.add(key)
                boxes.append((name, lo, hi))

    def parse_line_bytes(bln, raw_t):
        if b'FOLIAGE' not in bln or not (bln.startswith(b'X,') or bln.startswith(b'T,')):
            return
        p = bln.rstrip(b'\r\n').decode('utf-8', 'replace').split(',')
        parsed = _parse_foliage_tag(p[1]) if len(p) > 1 else None
        if not parsed:
            return
        if p[0] == 'X' and len(p) >= 8:
            try:
                add_box(parsed[0], parsed[1], (float(p[2]), float(p[3]), float(p[4])), (float(p[5]), float(p[6]), float(p[7])))
            except ValueError:
                return
        elif p[0] == 'T' and len(p) >= 11:
            try:
                raw_t.setdefault(parsed, []).append(list(map(float, p[2:11])))
            except ValueError:
                return

    for path in csv_paths:
        if not path or not os.path.exists(path):
            continue
        cache = path + '.cache.pkl'
        loaded = False
        if os.path.getsize(path) > 20e6 and os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(path):
            try:
                with open(cache, 'rb') as fh:
                    data = pickle.load(fh)
                if data.get('v') == mapkit.CACHE_VERSION:
                    c_boxes, c_ydrcol_b = [], {}
                    c_tri_parts, c_tri_owners, c_ydrcol_t = [], [], {}
                    for p in data['rows'].get('X', ()):
                        if len(p) < 8 or 'FOLIAGE' not in p[1]:
                            continue
                        parsed = _parse_foliage_tag(p[1])
                        if not parsed:
                            continue
                        try:
                            a = (float(p[2]), float(p[3]), float(p[4]))
                            b = (float(p[5]), float(p[6]), float(p[7]))
                        except ValueError:
                            continue
                        lo = (min(a[0], b[0]), min(a[1], b[1]), min(a[2], b[2]))
                        hi = (max(a[0], b[0]), max(a[1], b[1]), max(a[2], b[2]))
                        if parsed[0] == 'ydrcol':
                            c_ydrcol_b.setdefault(mapkit.joaat(parsed[1]), []).append((parsed[1], lo, hi))
                        else:
                            c_boxes.append((parsed[1], lo, hi))
                    tags, idx, xyz = data['T']
                    if len(idx):
                        ftags = {ti: v for ti, tg in enumerate(tags) if 'FOLIAGE' in tg for v in (_parse_foliage_tag(tg),) if v is not None}
                        for ti, (kind, name) in ftags.items():
                            sel = np.nonzero(idx == ti)[0]
                            if not len(sel):
                                continue
                            tri = xyz[sel].astype(float).reshape(-1, 3, 3)
                            if kind == 'ydrcol':
                                c_ydrcol_t.setdefault(mapkit.joaat(name), {}).setdefault(name, []).append(tri)
                            else:
                                keep = world._in_region(tri)
                                if keep.any():
                                    c_tri_parts.append(tri[keep])
                                    c_tri_owners += [name] * int(keep.sum())
                    del data
                    for name, lo, hi in c_boxes:
                        add_box('ybn', name, lo, hi)
                    for h, items in c_ydrcol_b.items():
                        ydrcol_b.setdefault(h, []).extend(items)
                    tri_parts.extend(c_tri_parts)
                    tri_owners.extend(c_tri_owners)
                    for h, d in c_ydrcol_t.items():
                        dst_d = ydrcol_t.setdefault(h, {})
                        for nm, ts in d.items():
                            dst_d.setdefault(nm, []).extend(ts)
                    loaded = True
            except Exception:  # noqa: BLE001 - corrupt cache falls back to direct CSV read
                loaded = False
        if not loaded:
            raw_t = {}
            with open(path, 'rb') as fh:
                tail = b''
                while True:
                    ch = fh.read(8 * 1024 * 1024)
                    if not ch:
                        break
                    if b'FOLIAGE' not in ch and b'FOLIAGE' not in tail and b'FOLIAGE' not in (tail[-8:] + ch[:8]):
                        nl = ch.rfind(b'\n')
                        tail = ch[nl + 1:] if nl >= 0 else tail + ch
                        continue
                    buf = tail + ch
                    nl = buf.rfind(b'\n')
                    body, tail = (buf[:nl], buf[nl + 1:]) if nl >= 0 else (b'', buf)
                    if b'FOLIAGE' in body:
                        pos = 0
                        while True:
                            i = body.find(b'FOLIAGE', pos)
                            if i < 0:
                                break
                            ls = body.rfind(b'\n', 0, i) + 1
                            le = body.find(b'\n', i)
                            if le < 0:
                                le = len(body)
                            parse_line_bytes(body[ls:le], raw_t)
                            pos = le + 1
                if tail:
                    parse_line_bytes(tail, raw_t)
            for (kind, name), rows_t in raw_t.items():
                tri = np.array(rows_t, float).reshape(-1, 3, 3)
                if kind == 'ydrcol':
                    ydrcol_t.setdefault(mapkit.joaat(name), {}).setdefault(name, []).append(tri)
                else:
                    keep = world._in_region(tri)
                    if keep.any():
                        tri_parts.append(tri[keep])
                        tri_owners += [name] * int(keep.sum())
    if ydrcol_b or ydrcol_t:
        ydrcol_t = {h: {nm: np.concatenate(ts) for nm, ts in d.items()} for h, d in ydrcol_t.items()}
        seen_t = set()
        for we in world.entities:
            h = we['hash']
            items_b, items_t = ydrcol_b.get(h), ydrcol_t.get(h)
            if not items_b and not items_t:
                continue
            q = mapkit.ymap_rot(we['rot'])
            if items_b:
                for name, lo, hi in items_b:
                    c = mapkit.box_corners(lo, hi, we['pos'], q, we['sxy'], we['sz'])
                    wlo, whi = tuple(c.min(0).tolist()), tuple(c.max(0).tolist())
                    key = (name, round(wlo[0], 3), round(wlo[1], 3), round(wlo[2], 3),
                           round(whi[0], 3), round(whi[1], 3), round(whi[2], 3))
                    if key not in seen_b:
                        seen_b.add(key)
                        boxes.append((name, wlo, whi))
            if items_t and world._pt_in(we['pos'][0], we['pos'][1], 150.0):
                R = mapkit.rot_matrix(q)
                sc = np.array([we['sxy'], we['sxy'], we['sz']], float)
                pos = np.array(we['pos'], float)
                for name, tri in items_t.items():
                    tk = (name, round(we['pos'][0], 1), round(we['pos'][1], 1), round(we['pos'][2], 1))
                    if tk in seen_t:
                        continue
                    seen_t.add(tk)
                    w = (tri * sc) @ R.T + pos
                    keep = world._in_region(w)
                    if keep.any():
                        tri_parts.append(w[keep])
                        tri_owners += [name] * int(keep.sum())
    fnames = [x[0] for x in boxes] if boxes else []
    flos = np.array([x[1] for x in boxes], float) if boxes else np.zeros((0, 3))
    fhis = np.array([x[2] for x in boxes], float) if boxes else np.zeros((0, 3))
    ftris = np.concatenate(tri_parts) if tri_parts else np.zeros((0, 3, 3))
    return fnames, flos, fhis, tri_owners, ftris


def _obb_aabb_depth(cA, R, hA, blo, bhi):
    """Exact 3D SAT overlap depth between entity OBB (cA, R, hA) and world AABB [blo, bhi]; 0.0 when disjoint."""
    cB, hB = (blo + bhi) * 0.5, (bhi - blo) * 0.5
    d, absR = cB - cA, np.abs(R)
    pen = (absR @ hA) + hB - np.abs(d)
    if (pen <= 1e-6).any():
        return 0.0
    depth = float(pen.min())
    penL = hA + (absR.T @ hB) - np.abs(R.T @ d)
    if (penL <= 1e-6).any():
        return 0.0
    depth = min(depth, float(penL.min()))
    I = np.eye(3)
    for k in range(3):
        ek = I[k]
        for j in range(3):
            a = np.cross(ek, R[:, j])
            an = float(np.linalg.norm(a))
            if an < 1e-9:
                continue
            u = a / an
            p = float((np.abs(R.T @ u) * hA).sum()) + float((np.abs(u) * hB).sum()) - abs(float(d @ u))
            if p <= 1e-6:
                return 0.0
            if p < depth:
                depth = p
    return depth


def _add_hash_stem(dst, stem, label, strip_hi=False):
    s = (stem or '').strip().lower()
    if not s:
        return
    dst.setdefault(mapkit.joaat(s), label)
    if strip_hi and s.endswith('_hi'):
        dst.setdefault(mapkit.joaat(s[:-3]), label)
    m = re.fullmatch(r'(?:(?:0x|hash_)([0-9a-f]{1,8})|([0-9a-f]{8}))', s)
    if m:
        dst.setdefault(int(m.group(1) or m.group(2), 16), label)
    m = re.fullmatch(r'#?([0-9]+)', s)
    if m:
        dst.setdefault(int(m.group(1)) & 0xffffffff, label)


def _norm_res(p):
    p = (p or '').replace('\\', '/').strip()
    while p.startswith('./'):
        p = p[2:]
    return p.rstrip('/')


def _owner_of(pn, dirs):
    cur = pn
    while '/' in cur:
        cur = cur.rsplit('/', 1)[0]
        if cur in dirs:
            return cur
    return None


def _snapshot_inventory(csv_paths):
    """Single pass over snapshot manifest.json, files/ and files.txt beside world CSVs.
    Returns (has_inventory, model_files {hash: label}, ytd_files {hash: stem}, has_ytd_inv, has_old_snap).
    Only live resources from manifest.json count as present for .ytd files listed in files.txt."""
    has_inv, has_ytd_inv, any_old_snap = False, False, False
    models, ytds, seen_dirs = {}, {}, set()
    for p in csv_paths:
        if not p:
            continue
        d = os.path.dirname(os.path.abspath(p))
        if d in seen_dirs:
            continue
        seen_dirs.add(d)
        man = os.path.join(d, 'manifest.json')
        has_man = os.path.exists(man)
        dir_ytd_listed = False
        live_res, live_names = None, set()
        if has_man:
            try:
                mj = json.load(open(man, encoding='utf-8'))
                if isinstance(mj, dict):
                    for why, info in (mj.get('unreadable') or {}).items():
                        for ex in (info.get('examples') or []):
                            fn = os.path.basename(ex)
                            stem, ext = os.path.splitext(fn.lower())
                            if ext in ('.ydr', '.yft', '.ydd'):
                                _add_hash_stem(models, stem, '%s (%s)' % (fn, why), strip_hi=True)
                    dir_ytd_listed = bool(mj.get('ytd_listed'))
                    if 'live_resources' in mj or 'live_ytd_resources' in mj:
                        live_res = set()
                        for r in (mj.get('live_resources') or ()):
                            if isinstance(r, dict):
                                if r.get('res'):
                                    live_res.add(_norm_res(r['res']))
                                elif r.get('name'):
                                    live_names.add(r['name'])
                            elif isinstance(r, str) and r.strip():
                                live_res.add(_norm_res(r))
                        for rp in (mj.get('live_ytd_resources') or ()):
                            if isinstance(rp, str) and rp.strip():
                                live_res.add(_norm_res(rp))
            except Exception:  # noqa: BLE001 - unreadable manifest should not break the gate
                pass
        fdir = os.path.join(d, 'files')
        has_fdir = os.path.isdir(fdir)
        if has_fdir:
            has_inv = True
            for root, _, fns in os.walk(fdir):
                for fn in fns:
                    stem, ext = os.path.splitext(fn.lower())
                    if ext in ('.ydr', '.yft', '.ydd'):
                        _add_hash_stem(models, stem, fn, strip_hi=True)
                    elif ext == '.ytd':
                        rel = _norm_res(os.path.relpath(os.path.join(root, fn), fdir))
                        if live_res is None or _owner_of(rel, live_res) is not None or any(seg in live_names for seg in rel.split('/')[:-1]):
                            _add_hash_stem(ytds, stem, stem)
        ftxt = os.path.join(d, 'files.txt')
        has_ftxt = os.path.exists(ftxt)
        if has_ftxt:
            has_inv = True
            man_dirs, ytd_paths = set(), []
            with open(ftxt, encoding='utf-8', errors='replace') as fh:
                for ln in fh:
                    if ln.startswith('M '):
                        mp = ln.rstrip('\r\n')[2:]
                        if '/' in mp:
                            man_dirs.add(_norm_res(mp.rsplit('/', 1)[0]))
                    elif ln.startswith('F '):
                        parts = ln.rstrip('\r\n').split(' ', 2)
                        if len(parts) == 3:
                            fn = os.path.basename(parts[2])
                            stem, ext = os.path.splitext(fn.lower())
                            if ext in ('.ydr', '.yft', '.ydd'):
                                _add_hash_stem(models, stem, fn, strip_hi=True)
                            elif ext == '.ytd':
                                ytd_paths.append((_norm_res(parts[2]), stem))
            for pn, stem in ytd_paths:
                if live_res is not None:
                    if man_dirs:
                        owner = _owner_of(pn, man_dirs)
                        is_live = (owner in live_res) or (owner is not None and owner.rsplit('/', 1)[-1] in live_names)
                    else:
                        is_live = (_owner_of(pn, live_res) is not None) or any(seg in live_names for seg in pn.split('/')[:-1])
                else:
                    is_live = False   # no manifest: cannot tell live from stopped resources, never count its .ytd rows
                if is_live:
                    _add_hash_stem(ytds, stem, stem)
        if dir_ytd_listed and has_ftxt:
            has_ytd_inv = True
        elif has_man or has_ftxt or has_fdir:
            any_old_snap = True
    return has_inv, models, ytds, has_ytd_inv, (not has_ytd_inv and any_old_snap)


def _fmt_counts(items, limit=5):
    cnt = Counter(items)
    parts = [('%s x%d' % (k, n) if n > 1 else k) for k, n in cnt.items()]
    s = ', '.join(parts[:limit])
    return s + (' (+%d more)' % (len(parts) - limit) if len(parts) > limit else '')


def _parse_meta_hash(raw):
    """Parse a CodeWalker XML MetaHash string into (uint32 hash, lowercase name or None). Empty/0 -> (0, None)."""
    s = (raw or '').strip()
    if not s:
        return 0, None
    m = re.fullmatch(r'(?:hash_|0x)([0-9a-fA-F]{1,8})', s, re.I)
    if m:
        return int(m.group(1), 16), None
    m = re.fullmatch(r'#?([0-9]+)', s)
    if m:
        return int(m.group(1)) & 0xffffffff, None
    return mapkit.joaat(s), s.lower()


_SERVER_DLC = (2023, 2)


def _newer_dlc(pack, limit=_SERVER_DLC):
    """True for a dlcpacks folder released after `limit` (build 3095 = mp2023_02); inlined to avoid importing PIL."""
    m = re.search(r'(\d{4})_(\d{2})', pack or '')
    return bool(m) and (int(m.group(1)), int(m.group(2))) > limit


def _vanilla_ytds():
    """Base-game textureDictionary hashes from the local maprender catalogue (build <= 3095, source='vanilla').
    Returns (found {hash: label}, checked_label_or_None, unavailable_note_or_None)."""
    local = os.environ.get('LOCALAPPDATA', os.path.expanduser('~')).replace('\\', '/')
    cache = os.environ.get('EZ_MAPRENDER_CACHE', local + '/infrontofx/maprender/cache').replace('\\', '/')
    found = {}
    db = cache + '/catalog.sqlite'
    csv = cache + '/catalog_vanilla.csv'
    unavail = []
    if os.path.exists(db):
        con = None
        try:
            con = sqlite3.connect(db)
            for (txd,) in con.execute("SELECT DISTINCT txd FROM arch WHERE source = 'vanilla' AND txd != ''"):
                _add_hash_stem(found, txd, txd.lower())
        except Exception as ex:  # noqa: BLE001
            unavail.append('catalog.sqlite unreadable (%s)' % type(ex).__name__)
        finally:
            if con is not None:
                con.close()
        if found:
            return found, 'catalog.sqlite (%d vanilla txds)' % len(set(found.values())), None
        if not unavail:
            unavail.append('catalog.sqlite empty (0 vanilla rows)')
    if os.path.exists(csv):
        try:
            with open(csv, encoding='utf-8', errors='replace') as fh:
                for ln in fh:
                    p = ln.rstrip('\r\n').split(',')
                    if p[0] == 'C' and len(p) >= 15 and p[14] and not (len(p) > 17 and p[17] and _newer_dlc(p[17])):
                        _add_hash_stem(found, p[14], p[14].lower())
        except Exception as ex:  # noqa: BLE001
            unavail.append('catalog_vanilla.csv unreadable (%s)' % type(ex).__name__)
        if found:
            return found, 'catalog_vanilla.csv (%d vanilla txds)' % len(set(found.values())), None
        if not any('catalog_vanilla.csv' in u for u in unavail):
            unavail.append('catalog_vanilla.csv empty (0 vanilla rows)')
    elif not unavail:
        unavail.append('catalog absent (no catalog.sqlite or catalog_vanilla.csv at %s)' % cache)
    else:
        unavail.append('catalog_vanilla.csv absent')
    return found, None, '; '.join(unavail)


def _check_txd(build, world, get_snap_inv):
    """Hard check `txd` + soft `txd-unverified` (ref): check every archetype in THIS build's new .ytyp files.
    Only spec archetypes + extra_stream + files this build wrote count as shipped (never stale files in out/stream).
    Hard FAIL: missing spec .ytyp input, unreadable .ytyp, .ytyp with 0 archetypes, or missing textureDictionary when
    it matches own_hashes, build prefix (when ytd inventory is available or no server snapshot exists), or is hash-only
    with snapshot ytd_listed=true. Old snapshots without ytd_listed downgrade prefix-only and unnamed hashes to soft
    `txd-unverified` ('snapshot predates ytd listing, take a new snapshot'); own_hashes stays hard."""
    spec, ents = build['spec'], build['entities']
    prefix = (spec.get('prefix', 'ez_') or '').lower()
    stream_dir = os.path.dirname(build['ymap']) if build.get('ymap') else ''
    ytyps = {}       # basename.lower() -> preferred binary path
    hint_xmls = []   # optional sibling .ytyp.xml paths for human-readable name lookup (hash-verified)
    build_ytds = {}
    own_hashes = {}  # uint32 hash -> name for build's own new archetype/ytd names
    name_map = {mapkit.joaat(e['archetype']): e['archetype'] for e in ents}
    for n in build.get('new_archetypes', ()):
        name_map.setdefault(mapkit.joaat(n), n)
        _add_hash_stem(own_hashes, n, n.lower())
    for h, a in world.archetypes.items():
        if a.get('name') and not a['name'].isdigit():
            name_map.setdefault(h, a['name'])

    def register_file(p, prefer=False):
        if not p or not os.path.isfile(p):
            return
        fn = os.path.basename(p).lower()
        stem, ext = os.path.splitext(fn)
        name_map.setdefault(mapkit.joaat(stem), stem)
        if ext in ('.ydr', '.yft', '.ydd', '.ytd'):
            _add_hash_stem(own_hashes, stem, stem)
        if ext == '.ytyp':
            if prefer or fn not in ytyps:
                ytyps[fn] = p
            xp = p + '.xml'
            if os.path.isfile(xp) and xp not in hint_xmls:
                hint_xmls.append(xp)
        elif ext == '.ytd' and os.path.getsize(p) > 0:
            _add_hash_stem(build_ytds, stem, stem)

    spec_inputs = list(spec.get('archetypes', ())) + list(spec.get('extra_stream', ()))
    for p in spec_inputs:
        register_file(p, prefer=False)
    for p in list(build.get('stream_files', ())):
        register_file(p, prefer=True)
    if stream_dir and 'stream_files' not in build:
        for p in spec_inputs:
            if p:
                register_file(os.path.join(stream_dir, os.path.basename(p)), prefer=True)
    missing_ytyps = [p for p in spec_inputs
                     if p and p.lower().endswith('.ytyp') and not os.path.isfile(p) and os.path.basename(p).lower() not in ytyps]
    if not ytyps and not missing_ytyps:
        return []

    for xp in hint_xmls:
        try:
            for it in ET.parse(xp).getroot().findall('./archetypes/Item'):
                for tag in ('name', 'textureDictionary', 'assetName'):
                    h, nm = _parse_meta_hash(it.findtext(tag))
                    if h and nm:
                        name_map.setdefault(h, nm)
        except Exception:  # noqa: BLE001 - name hint only; binary .ytyp is always read below
            pass

    snap_info = None   # (has_inv, snap_ytds, has_ytd_inv, has_old_snap)
    van_info = None    # (van_ytds, van_src, van_unavail)
    bad = ['archetype file missing: %s' % p for p in missing_ytyps]
    unverified, resolved, n_arch = [], set(), 0
    ytyp_items = sorted(ytyps.items())
    parsed_items = []  # (arch_h, arch_nm, txd_h, txd_nm, asset_h)
    if ytyp_items:
        with tempfile.TemporaryDirectory(prefix='mapgate_ytyp_') as td:
            xml_paths = [os.path.join(td, '%d_%s.xml' % (i, fn)) for i, (fn, _) in enumerate(ytyp_items)]
            errs = {}

            def _convert(item):
                i, (fn, yp) = item
                try:
                    mapkit.bin2xml(yp, xml_paths[i])
                except Exception as ex:  # noqa: BLE001
                    return i, ex
                return i, None

            if len(ytyp_items) > 1:
                mapkit.ensure_exe()
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(ytyp_items))) as ex:
                    for i, err in ex.map(_convert, enumerate(ytyp_items)):
                        if err is not None:
                            errs[i] = err
            else:
                _, err = _convert((0, ytyp_items[0]))
                if err is not None:
                    errs[0] = err

            for i, (fn, _) in enumerate(ytyp_items):
                if i in errs:
                    bad.append('%s: could not read .ytyp (%s)' % (fn, errs[i]))
                    continue
                try:
                    root = ET.parse(xml_paths[i]).getroot()
                except Exception as ex:  # noqa: BLE001
                    bad.append('%s: could not read .ytyp (%s)' % (fn, ex))
                    continue
                items = root.findall('./archetypes/Item')
                if not items:
                    bad.append('no archetypes read from %s' % fn)
                    continue
                for it in items:
                    n_arch += 1
                    arch_h, arch_nm = _parse_meta_hash(it.findtext('name'))
                    txd_h, txd_nm = _parse_meta_hash(it.findtext('textureDictionary'))
                    asset_h, _ = _parse_meta_hash(it.findtext('assetName'))
                    if arch_h:
                        own_hashes.setdefault(arch_h, arch_nm or name_map.get(arch_h) or ('hash_%08X' % arch_h))
                    if asset_h:
                        own_hashes.setdefault(asset_h, name_map.get(asset_h) or ('hash_%08X' % asset_h))
                    parsed_items.append((arch_h, arch_nm, txd_h, txd_nm, asset_h))

    for arch_h, arch_nm, txd_h, txd_nm, asset_h in parsed_items:
        arch_lbl = arch_nm or name_map.get(arch_h) or ('hash_%08X' % arch_h)
        if txd_h == 0 or txd_h in (asset_h, arch_h):
            continue
        if txd_h in build_ytds:
            resolved.add(build_ytds[txd_h])
            continue
        if snap_info is None:
            has_inv, _, s_ytds, has_ytd_inv, has_old_snap = get_snap_inv()
            snap_info = (has_inv, s_ytds, has_ytd_inv, has_old_snap)
        if txd_h in snap_info[1]:
            resolved.add(snap_info[1][txd_h])
            continue
        if van_info is None:
            van_info = _vanilla_ytds()
        if txd_h in van_info[0]:
            resolved.add(van_info[0][txd_h])
            continue
        has_inv, s_ytds, has_ytd_inv, has_old_snap = snap_info
        txd_name = (txd_nm or name_map.get(txd_h) or '').lower()
        txd_lbl = txd_name or ('hash_%08X' % txd_h)
        in_own = txd_h in own_hashes
        in_prefix = bool(prefix) and bool(txd_name) and txd_name.startswith(prefix)
        is_unnamed = not txd_nm   # only CodeWalker's own name counts: a .ytyp.xml hint must not soften a missing one
        if has_ytd_inv:
            is_hard = in_own or in_prefix or is_unnamed
        elif has_old_snap:
            is_hard = in_own
        else:
            # standalone world CSV with no snapshot metadata: no hidden live server resources; keep prefix hard, unnamed soft
            is_hard = in_own or in_prefix
        if is_hard:
            bad.append('textureDictionary %s of %s not found in build inputs, live snapshot or base-game catalog; ship the .ytd with the archetypes%s' % (
                txd_lbl, arch_lbl, '' if van_info[1] is not None else ' (base-game catalog not readable here: run map_catalog.py build, then re-run)'))
        else:
            _, van_src, van_unavail = van_info
            checked_srcs = ['build inputs (%d .ytd)' % len(set(build_ytds.values()))]
            unavail_srcs = []
            if has_ytd_inv:
                checked_srcs.append('live snapshot (%d .ytd)' % len(set(s_ytds.values())))
            else:
                if s_ytds:
                    checked_srcs.append('snapshot files (%d .ytd)' % len(set(s_ytds.values())))
                unavail_srcs.append('snapshot predates ytd listing, take a new snapshot (no .ytd inventory)')
            if van_src:
                checked_srcs.append(van_src)
            else:
                unavail_srcs.append(van_unavail or 'catalog unavailable')
            unverified.append('%s: textureDictionary %s not verified (checked: %s; unavailable: %s)' % (
                arch_lbl, txd_lbl, ', '.join(checked_srcs), ', '.join(unavail_srcs) or 'none (catalog only lists archetype-named vanilla txds)'))

    out_checks = []
    if bad:
        out_checks.append(check('txd', False, bad, hard=True))
    elif unverified:
        out_checks.append(check('txd', True, 'no hard textureDictionary error in %d new .ytyp file(s) (%d archetype(s), %d unverified; see txd-unverified)' % (
            len(ytyps), n_arch, len(unverified)), hard=True))
    else:
        extra = (' (%s)' % ', '.join(sorted(resolved)[:8])) if resolved else ' (embedded/same-as-drawable)'
        out_checks.append(check('txd', True, 'all %d archetype(s) in %d new .ytyp file(s) have their textureDictionary present%s' % (
            n_arch, len(ytyps), extra), hard=True))
    if unverified:
        out_checks.append(check('txd-unverified', False, unverified, hard=False))
    return out_checks


def run(build, world=None):
    spec, ents = build['spec'], build['entities']
    tol = spec.get('tolerance', {})
    gtol, clear = tol.get('ground_m', 0.10), tol.get('clear_m', 0.05)
    vtol = tol.get('visible_m', 0.05)
    atol = tol.get('attach_m', 0.05)
    if world is None:  # map_build passes the World it already loaded (ref: the gate loaded it a second time)
        world = mapkit.World(build['world'], region=build['region'])
    res, per = [], {e['id']: {'id': e['id'], 'archetype': e['archetype']} for e in ents}
    models = dict(world.models)  # real shapes: snapshot ydrs + base-game models MapVanilla dumped for these archetypes
    if build.get('archetypes_csv') and os.path.exists(build['archetypes_csv']):
        fresh = {}  # this build's own model files replace a same-name snapshot model (ref: world.models holds arrays)
        for p_ in mapkit.read_rows([build['archetypes_csv']]).get('T', []):
            k, n = p_[1].split(':', 1)
            if k == 'ydr':
                fresh.setdefault(n, []).append(list(map(float, p_[2:11])))
        models.update({n: np.array(t, float).reshape(-1, 3, 3) for n, t in fresh.items()})

    # 1 readback
    rows = mapkit.read_rows([build['readback_csv']])
    rb = mapkit.entities_from_rows(rows)
    m = rows.get('M', [])
    bad = []
    if not m:
        bad.append('no CMapData read back')
    if len(rb) != len(ents):
        bad.append('entities %d read back, %d built' % (len(rb), len(ents)))
    for e, r in zip(ents, rb):
        if r['hash'] != mapkit.joaat(e['archetype']):
            bad.append('%s: hash %d != joaat(%s)' % (e['id'], r['hash'], e['archetype']))
        dp = max(abs(a - b) for a, b in zip(r['pos'], e['pos']))
        dq = max(abs(a - b) for a, b in zip(r['rot'], e['rot_stored']))
        if dp > 0.005 or dq > 1e-3 or abs(r['lod'] - e['lod']) > 0.01:
            bad.append('%s: pos %.4f / rot %.4f / lod %s differ' % (e['id'], dp, dq, r['lod']))
    res.append(check('readback', not bad, bad or 'CodeWalker read %d entities, all match (pos < 5 mm)' % len(rb)))

    # 2 archetypes
    unknown, declared = [], []
    for e in ents:
        src = e['arch_src']
        per[e['id']]['arch_src'] = src
        if src is None:
            unknown.append(e['archetype'])
        elif src.startswith('declared'):
            declared.append(e['archetype'])
    res.append(check('archetypes', not unknown, ('unknown: ' + ', '.join(sorted(set(unknown)))) if unknown else
                     'all %d resolved (%s)' % (len(set(e['archetype'] for e in ents)), ', '.join(sorted(set(e['arch_src'].split(':')[0] for e in ents))))))
    if declared:
        res.append(check('archetype-sizes-declared', False, 'size from spec, not read from a file: ' + ', '.join(sorted(set(declared))), hard=False))

    # 3 ground + 4 overlap
    gbad, obad, oapprox, slope_warn = [], [], [], []
    vbad, vwarn, vground, vmeasured, attached_pairs = [], [], 0, 0, []
    abad, afree = [], []
    boxes = []
    for e in ents:
        R = mapkit.rot_matrix(e['q'])
        bbmin, bbmax = np.array(e['bbmin']) * [e['sxy'], e['sxy'], e['sz']], np.array(e['bbmax']) * [e['sxy'], e['sxy'], e['sz']]
        bottom = e['pos'][2] + bbmin[2]
        corners = mapkit.box_corners(e['bbmin'], e['bbmax'], e['pos'], e['q'], e['sxy'], e['sz'])
        boxes.append(corners)
        attached = bool(e.get('attach_to'))   # fixed to its parent, not to the ground (flag on a pole)
        g = None if attached else world.ground(e['pos'][0], e['pos'][1], bottom)
        p = per[e['id']]
        fp = mapkit.footprint_points(corners)
        vmax = e.get('visible_max_m', VISIBLE_CAP)
        if vmax > VISIBLE_CAP:
            vbad.append('%s: visible_max_m %.2f is above the %.2f m cap (a drawable that high over the collision is a prop or a wall, not ground)' % (e['id'], vmax, VISIBLE_CAP))
        vmax = min(vmax, VISIBLE_CAP)
        floor_g = g[0] if g else None   # the ground the floor band is measured from
        if attached:
            p.update(ground=None, bottom=round(bottom, 3), attached_to=e['attach_to'])
        elif g is None:
            p['ground'] = None
            if e.get('ground_policy') == 'unverified-ok':
                slope_warn.append('%s: no ground in snapshot (allowed by spec)' % e['id'])
            else:
                gbad.append('%s: no ped/prop ground under (%.2f, %.2f) in the snapshot (vanilla area?)' % (e['id'], e['pos'][0], e['pos'][1]))
        else:
            gz, gown, _ = g
            if e.get('snap') == 'visible':   # set on the drawable ground: it is the reference, the collision may sit under it
                # per footprint point against the collision at that same x, y; upward faces only; a prop standing on the
                # ground (bench, kerb) is left out (World.visible_rise)
                vr = world.visible_rise(fp, gz, vmax)
                if vr is not None and vr['rise'] > 0:
                    p['ground_collision'] = round(gz, 3)
                    gz, gown = gz + vr['rise'], str(vr['owner']) + ' (visible mesh)'
                    floor_g = gz   # the floor band of the overlap check stands on the resolved ground, not the collision under it
                if vr is not None and vr['outliers']:
                    vwarn.append('%s: footprint points with drawables far above the rest, left out of the visible-ground reference: %s' % (e['id'], vr['outliers'][:3]))
            d = bottom - gz
            p.update(ground=round(gz, 3), ground_on=gown, bottom=round(bottom, 3), delta=round(d, 3))
            if abs(d) > gtol + e.get('sink_m', 0) * (d < 0):
                gbad.append('%s: bottom %.2f vs ground %.2f (%s) -> %s %.2f m' % (e['id'], bottom, gz, gown, 'floats' if d > 0 else 'sunk', abs(d)))
            fz = []
            for c in corners[[0, 2, 4, 6]]:  # bottom corners (z = bbmin)
                gg = world.ground(c[0], c[1], bottom)
                if gg:
                    fz.append(gg[0])
            if fz and max(fz) - min(fz) > 0.3:
                slope_warn.append('%s: ground under the footprint varies %.2f m' % (e['id'], max(fz) - min(fz)))
        # visible ground (ref): the drawable ground mesh across the footprint against the piece's base and top
        if not attached:
            size = bbmax - bbmin
            is_ground = e['ground_piece'] if 'ground_piece' in e else bool(size[2] <= 0.5 and min(size[0], size[1]) >= 2.0)
            top = bottom + size[2]
            # window: a ground piece is looked at up to 0.5 m over its top (and at least as far as visible_max_m over its
            # base), so ground that buries it deeply cannot fall outside it (review: top + 0.25 missed 0.35 m), but
            # per footprint point no farther than visible_max_m over the collision there: an awning or table over a deck is
            # not ground. Base and top are the piece's own planes at that point: a slab tilted flush with its slope is not
            # buried (both review 2).
            nz = float(R[2, 2])
            vz = vown = None
            rise = cover = -1e9
            for fx, fy, b_ in mapkit.footprint_points(corners, with_z=True):
                t_ = b_ + size[2] / nz if nz > 0.5 else top
                b_ = b_ if nz > 0.5 else bottom
                hi_ = b_ + vmax
                if is_ground:
                    # the window ends visible_max_m over the highest UPWARD collision within 1.5 m over the base, whatever
                    # the piece's own height: a piece sunk or cornered under higher ground is seen, an awning over it is
                    # not (reviews 3 and 4). Without collision: 0.5 m over its top; deeper cannot be told from a prop
                    cz_ = [h[0] for tol_ in (0.0, 0.002) for h in world.heights_at(fx, fy, False, tol_, signed=True)
                           if (h[2] >= 0.6 or (h[2] <= -0.6 and h[0] <= t_)) and not h[1].endswith('#prim') and b_ - 6.0 <= h[0] <= b_ + 1.5]
                    hi_ = max(cz_) + vmax if cz_ else max(t_ + 0.5, hi_)
                v_ = world.visible_ground(fx, fy, b_ - 0.5, hi_)
                if v_ and v_[0] - t_ > cover:
                    vz, vown, rise, cover = v_[0], v_[1], v_[0] - b_, v_[0] - t_
            p['ground_piece'] = is_ground
            if is_ground:
                vground += 1
            if vz is not None:
                vmeasured += 1
                p.update(visible=round(vz, 3), visible_on=vown, visible_rise=round(rise, 3), visible_cover=round(cover, 3))
                if is_ground:
                    if cover > vtol:
                        vbad.append('%s: visible ground %s stands %.3f m above the top of this ground piece (%.3f m above its base; limit %.2f m): '
                                    'it looks buried; lift it onto the visible ground (snap "visible")' % (e['id'], vown, cover, rise, vtol))
                    elif rise > vtol:
                        vwarn.append('%s: visible ground %s is %.3f m above the base of this ground piece (top still clear by %.3f m)' % (e['id'], vown, rise, -cover))
                elif rise > vtol:
                    vwarn.append('%s: visible ground %s is %.3f m above its base: the base is buried (collision-snapped; snap "visible" lifts it)' % (e['id'], vown, rise))
            elif is_ground or e.get('snap') == 'visible':
                vwarn.append('%s: no visible ground mesh around it in the world CSVs: visible clearance not measured' % e['id'])
        half = (bbmax - bbmin) / 2
        centre_local = (bbmax + bbmin) / 2
        shrink = np.array([clear, clear, 0.0])
        h = np.maximum(half - shrink, 0.01)
        floor_top = (floor_g if floor_g is not None else bottom) + 0.15
        # raise the box bottom above the floor band so resting on the ground is not a hit
        # (an entity fixed to a parent has no ground band: nothing of it is floor; ref review)
        lo_z = -half[2] if attached else max(-half[2], floor_top - (e['pos'][2] + centre_local[2]))
        hz = (half[2] - lo_z) / 2
        cz = (half[2] + lo_z) / 2
        c_world = np.array(e['pos']) + R @ (centre_local + np.array([0, 0, cz]))
        model = models.get(e['archetype'].lower())
        if model is not None and len(model):
            hits = world.shape_hits(model, e['pos'], e['q'], e['sxy'], e['sz'], floor_z=None if attached else floor_top - 0.15)
            p['shape'] = 'model'
        else:
            hits = world.box_hits(c_world, R, np.array([h[0], h[1], max(hz, 0.01)]), ignore_floor_below=None if attached else floor_top + 0.15) if hz > 0 else []
            p['shape'] = 'bbox'
        owners = sorted(set(o for o, _, _ in hits))
        p['hits'] = owners
        if owners:
            # exact = a real triangle (collision or visible mesh) entered the entity's real model shape: a hard fail.
            # box:<archetype> (base-game prop bounding box), #prim (AABB of a collision primitive) or an entity known only
            # by its bounding box can overshoot: a warning that says "look at the preview", not a fail.
            exact = [o for o in owners if not (o.endswith('#prim') or o.startswith('box:'))] if p.get('shape') == 'model' else []
            if exact:
                obad.append('%s: inside %s' % (e['id'], ', '.join(exact[:5])))
            rest = [o for o in owners if o not in exact]
            if rest:
                oapprox.append('%s: near %s' % (e['id'], ', '.join(rest[:5])))
    # new entities against each other: real shapes when both models are known, else bounding boxes (warning)
    # (ref: pairs whose boxes cannot touch are skipped and model samples are cached; 435 pairs of far-apart kiosks
    # cost 200 s of the 30-point gate before)
    spread = [(b.mean(0), float(np.linalg.norm(b.max(0) - b.min(0))) / 2) for b in boxes]
    touching, close = [], []
    samp, voxset = {}, {}

    def samples(k):
        key = (ents[k]['archetype'].lower(), ents[k]['sxy'], ents[k]['sz'])
        if key not in samp:
            m_ = models.get(key[0])
            samp[key] = mapkit.sample_points(m_ * np.array([key[1], key[1], key[2]]), 0.15)
        return key, samp[key]

    parent_of = {e['id']: e.get('attach_to') for e in ents}

    def _ancestors(eid):
        out, cur = set(), parent_of.get(eid)
        while cur and cur not in out and cur != eid:
            out.add(cur)
            cur = parent_of.get(cur)
        return out

    anc_of = {e['id']: _ancestors(e['id']) for e in ents}

    for i in range(len(ents)):
        for j in range(i + 1, len(ents)):
            if np.linalg.norm(spread[i][0] - spread[j][0]) > spread[i][1] + spread[j][1] + 0.5:
                continue
            if ents[j]['id'] in anc_of[ents[i]['id']] or ents[i]['id'] in anc_of[ents[j]['id']]:
                attached_pairs.append('%s|%s' % (ents[i]['id'], ents[j]['id']))   # same attach_to ancestor chain by design: may touch or overlap
                continue
            mi, mj = models.get(ents[i]['archetype'].lower()), models.get(ents[j]['archetype'].lower())
            if mi is not None and mj is not None and len(mi) and len(mj):
                Ri = mapkit.rot_matrix(ents[i]['q'])
                ki, si = samples(i)
                if ki not in voxset:
                    voxset[ki] = np.unique(_vkey(si))
                occ = voxset[ki]
                Rj = mapkit.rot_matrix(ents[j]['q'])
                pj = (samples(j)[1] @ Rj.T + np.array(ents[j]['pos']) - np.array(ents[i]['pos'])) @ Ri
                if np.isin(_vkey(pj), occ).any():
                    # the voxels only say "within 30 cm": modular kit pieces are built to touch at their seams
                    # (ref), so a real overlap needs surface points of one inside the other's solid beyond clear
                    close.append((i, j, clear))
                continue
            Ri = mapkit.rot_matrix(ents[i]['q'])
            ci = boxes[i].mean(0)
            hi = (np.array(ents[i]['bbmax']) - np.array(ents[i]['bbmin'])) / 2 * [ents[i]['sxy'], ents[i]['sxy'], ents[i]['sz']] - clear
            tj = np.array([boxes[j][list(f)] for f in mapkit.BOX_FACES])
            if mapkit.tri_obb_hits(tj, ci, Ri, np.maximum(hi, 0.01)).any():
                oapprox.append('%s near new %s (bounding boxes)' % (ents[i]['id'], ents[j]['id']))
    for (i, j, _), nin in zip(close, _pairs_inside(close, ents, models)):
        if nin >= 3:
            obad.append('%s overlaps new %s (%d surface points inside)' % (ents[i]['id'], ents[j]['id'], nin))
        else:
            touching.append('%s|%s' % (ents[i]['id'], ents[j]['id']))
    allowed_msgs = []
    sunk_ok = {k: v for k, v in (spec.get('allow_sunk') or {}).items()}      # exact entity id -> reason: it sits in the ground on purpose
    support = spec.get('support_z') or {}                                        # exact entity id -> z it must rest on: "bottom touches within 5 cm" instead of the flat-ground rule
    keep_g = []
    for m_ in gbad:
        eid = m_.split(':', 1)[0].strip()
        mb = re.search(r'bottom (-?[0-9.]+)', m_)
        if eid in support and mb and abs(float(mb.group(1)) - float(support[eid])) <= 0.05:
            allowed_msgs.append('%s: bottom %s rests on z %s (within 5 cm)' % (eid, mb.group(1), support[eid]))
        elif eid in sunk_ok:
            allowed_msgs.append('%s: %s' % (eid, sunk_ok[eid]))
        else:
            keep_g.append(m_)
    gbad = keep_g
    res.append(check('ground', not gbad, gbad or 'all %d entities within %.2f m of real ground%s' % (len(ents), gtol, ('; allowed %d by exact id (%s)' % (len(allowed_msgs), '; '.join(sorted(set(x.split(': ', 1)[1].split(' (')[0][:60] for x in allowed_msgs))[:6])) if allowed_msgs else ''))))
    unchecked = [e['id'] for e in ents if per[e['id']].get('ground') is None and not e.get('attach_to')]
    okmsg = 'no entity box enters live collision, visible meshes or another new entity'
    if touching:
        okmsg += '; %d new pairs touch without overlapping (kit seams): %s' % (len(touching), ', '.join(touching[:8]))
    if attached_pairs:
        okmsg += '; %d attached ancestor-chain pairs skipped (same attach_to ancestor chain by design, still checked against siblings and everything else): %s' % (
            len(attached_pairs), ', '.join(attached_pairs[:8]))
    if unchecked:
        okmsg += ' (%d of %d had no snapshot geometry around them, so only checked against each other: %s)' % (
            len(unchecked), len(ents), ', '.join(unchecked[:8]) + (' ...' if len(unchecked) > 8 else ''))
    ov_ok = {k.lower(): v for k, v in (spec.get('allow_overlap') or {}).items()}   # exact collider/model name (or "idA|idB") -> reason
    keep_o, ov_allowed = [], 0
    for m_ in obad:
        if ': inside ' in m_:
            eid, rest = m_.split(': inside ', 1); names_ = [x.strip() for x in rest.split(',')]
            left = [x for x in names_ if x.lower() not in ov_ok]
            if not left: ov_allowed += 1; continue
            keep_o.append('%s: inside %s' % (eid, ', '.join(left)))
        else:
            mm = re.match(r'(\S+) overlaps new (\S+)', m_)
            if mm and ('%s|%s' % (mm.group(1), mm.group(2))).lower() in ov_ok: ov_allowed += 1; continue
            keep_o.append(m_)
    obad = keep_o
    if ov_allowed: okmsg += '; allowed %d overlap lines by exact name list (%d names)' % (ov_allowed, len(ov_ok))
    res.append(check('overlap', not obad, obad or okmsg))
    if oapprox:
        res.append(check('overlap-approx', False, oapprox, hard=False))
    if slope_warn:
        res.append(check('footprint', False, slope_warn, hard=False))
    res.append(check('visible-ground', not vbad, vbad or (
        'no ground piece is covered by the visible ground mesh (limit %.2f m); %d of %d entities had drawable ground under them, %d ground pieces' % (
            vtol, vmeasured, len(ents), vground) if vmeasured else
        'no drawable ground mesh around any entity in the world CSVs: visible clearance not measured (%d ground pieces)' % vground)))
    if vwarn:
        res.append(check('visible-ground-warn', False, vwarn, hard=False))
    att = [e for e in ents if e.get('attach_to')]
    if att:
        ids = {e['id']: e for e in ents}
        for e in att:
            seen, cur = [], e
            while cur.get('attach_to'):
                if cur['id'] in seen:
                    abad.append('%s: attach_to cycle %s' % (e['id'], ' -> '.join(seen + [cur['id']])))
                    break
                seen.append(cur['id'])
                if cur['attach_to'] not in ids:
                    abad.append('%s: parent "%s" is not an entity of this build' % (cur['id'], cur['attach_to']))
                    break
                cur = ids[cur['attach_to']]
            else:
                par = ids[e['attach_to']]
                want = np.array(par['pos'], float) + mapkit.rot_matrix(par['q']) @ np.array(e['attach_offset'], float)
                wq = np.array(mapkit.quat_mul(par['q'], e['attach_local_q']))
                dp = float(np.abs(want - np.array(e['pos'], float)).max())
                dq = float(min(np.abs(wq - np.array(e['q'], float)).max(), np.abs(wq + np.array(e['q'], float)).max()))
                if dp > 0.005 or dq > 1e-3:
                    abad.append('%s: not at parent %s + offset (pos %.4f m, rot %.4f off)' % (e['id'], e['attach_to'], dp, dq))
                    continue
                # contact: the child must touch (or come within attach_m of) its parent's shape, real model or box; a
                # position that is only parent + offset would let a flag float 4 m over a 1 m pole (review)
                ta, ka = world_tris(e, models)
                tb, kb = world_tris(par, models)
                gap = mapkit.shape_gap(ta, tb)
                per[e['id']]['attach_gap'] = round(gap, 3)
                if gap > atol:
                    if e.get('attach_free'):
                        afree.append('%s: attach_free, %.2f m from its parent %s (%s vs %s shape)' % (e['id'], gap, e['attach_to'], ka, kb))
                    else:
                        abad.append('%s: %.2f m from its parent %s (%s vs %s shape; limit %.2f m): it floats; fix the offset or set "attach_free": true' % (
                            e['id'], gap, e['attach_to'], ka, kb, atol))
        res.append(check('attach', not abad, abad or '%d attached entities sit on their parent + offset (pos < 5 mm, rot < 1e-3); contact gap <= %.2f m%s' % (
            len(att), atol, ('; %d attach_free' % len(afree)) if afree else '')))
        if afree:
            res.append(check('attach-free', False, afree, hard=False))

    # 5 extents
    xb = []
    if m:
        p = m[0]
        f = list(map(float, p[4:16]))
        fsmin, fsmax, femin, femax = np.array(f[0:3]), np.array(f[3:6]), np.array(f[6:9]), np.array(f[9:12])
        smin, smax, emin, emax = mapkit.extents([{'corners': b, 'lod': e['lod']} for b, e in zip(boxes, ents)])
        for nm, a, b in (('streamingMin', fsmin, smin), ('streamingMax', fsmax, smax), ('entitiesMin', femin, emin), ('entitiesMax', femax, emax)):
            if np.abs(a - b).max() > 0.05:
                xb.append('%s file %s != computed %s' % (nm, np.round(a, 2).tolist(), np.round(b, 2).tolist()))
        for b, e in zip(boxes, ents):
            if (b.min(0) < femin - 0.01).any() or (b.max(0) > femax + 0.01).any():
                xb.append('%s box outside entitiesExtents' % e['id'])
            if (b.min(0) - e['lod'] < fsmin - 0.01).any() or (b.max(0) + e['lod'] > fsmax + 0.01).any():
                xb.append('%s LOD range outside streamingExtents' % e['id'])
        if p[2] != '0' or p[3] != '1':
            xb.append('flags %s contentFlags %s (expected 0 / 1 for HD props)' % (p[2], p[3]))
    res.append(check('extents', m and not xb, xb or 'extents contain every box and LOD range, equal the computed values, flags 0/1'))

    # 6 names
    prefix = spec.get('prefix', 'ez_')
    nb = []
    new_names = [build['name']] + build.get('new_archetypes', [])
    allow = {k.lower(): v for k, v in (spec.get('allow_names') or {}).items()}   # name -> reason: a base-game override keeps its original name on purpose
    used_allow = []
    for n in new_names:
        if not n.lower().startswith(prefix):
            if n.lower() in allow:
                used_allow.append('%s (%s)' % (n, allow[n.lower()]))
            else:
                nb.append('%s lacks prefix %s' % (n, prefix))
        if n.lower() in world.stream_names:
            if n.lower() in {k.lower() for k in (spec.get('allow_override') or {})}:
                used_allow.append('%s (override: %s)' % (n, {k.lower(): v for k, v in spec['allow_override'].items()}[n.lower()]))
            else:
                nb.append('%s is already streamed by the live map (would override it)' % n)
        if n.lower() in [r.lower() for r in spec.get('reserved', [])]:
            nb.append('%s is reserved' % n)
    res.append(check('names', not nb, nb or ('names %s are prefixed and unused in the snapshot' % ', '.join(n for n in new_names if n.lower().startswith(prefix))) + ('; allowed without prefix: %d (%s)' % (len(used_allow), '; '.join(sorted(set(u.split(' (',1)[1].rstrip(')') for u in used_allow)))) if used_allow else '')))

    # 7 borrowed (only when the spec modifies or removes live resources)
    bc = spec.get('borrow_check')
    if bc:
        import map_borrow
        found = []
        for t in bc.get('targets', []):
            r = map_borrow.borrowed(bc['root'], t)
            for n, where in r['referenced_elsewhere'].items():
                found.append('%s used by %s' % (n, where[0]))
            for n, where in r['same_name_elsewhere'].items():
                found.append('%s also streamed by %s' % (n, where[0]))
        res.append(check('borrowed', not found, found[:20] or 'no other resource uses the modified resources\' assets'))

    snap_inv_box = []

    def get_snap_inv():
        if not snap_inv_box:
            snap_inv_box.append(_snapshot_inventory(build['world']))
        return snap_inv_box[0]

    # 7b texture dictionaries for new .ytyp archetypes (hard txd + soft txd-unverified, ref)
    try:
        res.extend(_check_txd(build, world, get_snap_inv))
    except Exception as ex:  # noqa: BLE001 - hard FAIL verdict must come back instead of losing gate.json
        res.append(check('txd', False, 'txd check crashed: %s: %s' % (type(ex).__name__, ex), hard=True))

    # 8 LOD sanity (soft)
    lw = [('%s lod %.0f' % (e['id'], e['lod'])) for e in ents if not 10 <= e['lod'] <= 500]
    lw += ['%s lodLevel %s parent %d' % (e['id'], r['lodLevel'], r['parent']) for e, r in zip(ents, rb) if r['lodLevel'] != 'LODTYPES_DEPTH_ORPHANHD' or r['parent'] != -1]
    if lw:
        res.append(check('lod', False, lw, hard=False))

    # shortcut: soft checks only; any error here becomes a WARN so the hard verdicts above always come back (ref review)
    try:
        # 9 foliage boxes/triangles & unread-model entities (soft, ref)
        fnames, flos, fhis, ftnames, ftris = _load_foliage(build['world'], world)
        ftlo = ftris.min(1) if len(ftris) else np.zeros((0, 3))
        fthi = ftris.max(1) if len(ftris) else np.zeros((0, 3))
        has_inv, srv_files, _, _, _ = get_snap_inv()
        tri_hashes = {mapkit.joaat(n) for n in world.placed} | {mapkit.joaat(n) for n in world.models}
        unread_ents = []
        for we in world.entities:
            if we['lodLevel'] not in ('LODTYPES_DEPTH_HD', 'LODTYPES_DEPTH_ORPHANHD'):
                continue
            h = we['hash']
            if h in tri_hashes or not world._pt_in(we['pos'][0], we['pos'][1], 150.0):
                continue
            a = world.archetypes.get(h)
            has_box = False
            if a and world._pt_in(we['pos'][0], we['pos'][1], 0.0):
                sz = np.array(a['bbmax'], float) - np.array(a['bbmin'], float)
                has_box = not ((sz > 40).any() or (sz <= 0).any())
            # phantom server-ytyp box (e.g. 666785528 in london_garageciasno): has A row on server, no model file at all
            phantom_box = (has_box and has_inv and not we['ymap'].startswith('v.')
                           and not (a['src'] or '').endswith(':vanilla') and h not in srv_files)
            if has_box and not phantom_box:
                continue
            unread_ents.append((we, srv_files.get(h), a['name'] if a else None))
        upos = np.array([we['pos'] for we, _, _ in unread_ents], float) if unread_ents else np.zeros((0, 3))

        fol_warn, unread_file, unread_nomodel = [], [], []
        for e, corners in zip(ents, boxes):
            R = mapkit.rot_matrix(e['q'])
            bbmin = np.array(e['bbmin'], float) * [e['sxy'], e['sxy'], e['sz']]
            bbmax = np.array(e['bbmax'], float) * [e['sxy'], e['sxy'], e['sz']]
            pos = np.array(e['pos'], float)
            emin, emax = corners.min(0), corners.max(0)
            fol_parts = []
            if len(flos) or len(ftris):
                c_obb = pos + R @ ((bbmax + bbmin) * 0.5)
                h_obb = (bbmax - bbmin) * 0.5
            if len(flos):
                cand = np.nonzero((fhis[:, 0] > emin[0] + 1e-6) & (flos[:, 0] < emax[0] - 1e-6)
                                  & (fhis[:, 1] > emin[1] + 1e-6) & (flos[:, 1] < emax[1] - 1e-6)
                                  & (fhis[:, 2] > emin[2] + 1e-6) & (flos[:, 2] < emax[2] - 1e-6))[0]
                fhits = []
                for idx in cand:
                    dep = _obb_aabb_depth(c_obb, R, h_obb, flos[idx], fhis[idx])
                    if dep > 0.0:
                        ctr = (flos[idx] + fhis[idx]) * 0.5
                        fhits.append((dep, fnames[idx], float(ctr[0]), float(ctr[1]), float(ctr[2])))
                if fhits:
                    fhits.sort(reverse=True)
                    s = ', '.join('%s@(%.1f,%.1f,%.1f) depth %.2f m' % (nm, cx, cy, cz, d) for d, nm, cx, cy, cz in fhits[:5])
                    if len(fhits) > 5:
                        s += ' (+%d more)' % (len(fhits) - 5)
                    fol_parts.append('%d foliage box(es): %s' % (len(fhits), s))
            if len(ftris):
                tcand = np.nonzero((fthi[:, 0] > emin[0] + 1e-6) & (ftlo[:, 0] < emax[0] - 1e-6)
                                   & (fthi[:, 1] > emin[1] + 1e-6) & (ftlo[:, 1] < emax[1] - 1e-6)
                                   & (fthi[:, 2] > emin[2] + 1e-6) & (ftlo[:, 2] < emax[2] - 1e-6))[0]
                if len(tcand):
                    hit_m = mapkit.tri_obb_hits(ftris[tcand], c_obb, R, h_obb)
                    if hit_m.any():
                        by_own = {}
                        for idx in tcand[hit_m]:
                            by_own.setdefault(ftnames[idx], []).append(ftris[idx])
                        thits = []
                        for nm, ts in by_own.items():
                            arr = np.array(ts, float)
                            ctr = arr.reshape(-1, 3).mean(0)
                            thits.append((len(ts), nm, float(ctr[0]), float(ctr[1]), float(ctr[2])))
                        thits.sort(reverse=True)
                        s = ', '.join('%s@(%.1f,%.1f,%.1f) (%d tri(s))' % (nm, cx, cy, cz, n) for n, nm, cx, cy, cz in thits[:5])
                        if len(thits) > 5:
                            s += ' (+%d more)' % (len(thits) - 5)
                        fol_parts.append('%d foliage tri(s): %s' % (sum(x[0] for x in thits), s))
            if fol_parts:
                fol_warn.append('%s: %s' % (e['id'], '; '.join(fol_parts)))
            if len(upos):
                base_z, top_z = float(emin[2]), float(emax[2])
                r_pad = float(np.maximum(np.abs(bbmin), np.abs(bbmax)).sum()) + 4.5
                cand = np.nonzero((upos[:, 2] >= base_z - 1.5) & (upos[:, 2] <= top_z + 1.5)
                                  & (np.abs(upos[:, 0] - pos[0]) <= r_pad) & (np.abs(upos[:, 1] - pos[1]) <= r_pad))[0]
                u_file, u_none, seen_e = [], [], set()
                for idx in cand:
                    loc = (upos[idx] - pos) @ R
                    if not (bbmin[0] - 0.35 <= loc[0] <= bbmax[0] + 0.35 and bbmin[1] - 0.35 <= loc[1] <= bbmax[1] + 0.35):
                        continue
                    we, lbl, aname = unread_ents[idx]
                    h = we['hash']
                    ek = (we['ymap'], h, round(we['pos'][0], 1), round(we['pos'][1], 1), round(we['pos'][2], 1))
                    if ek in seen_e:
                        continue
                    seen_e.add(ek)
                    if lbl:
                        u_file.append('%s (%d in %s)' % (lbl, h, we['ymap']))
                    elif aname and aname != str(h):
                        u_none.append('%s (%d in %s)' % (aname, h, we['ymap']))
                    else:
                        u_none.append('%d in %s' % (h, we['ymap']))
                if u_file:
                    unread_file.append('%s: model file unreadable: %s' % (e['id'], _fmt_counts(u_file)))
                if u_none:
                    unread_nomodel.append('%s: no model file: %s' % (e['id'], _fmt_counts(u_none)))
        if fol_warn:
            res.append(check('foliage', False, fol_warn, hard=False))
        if unread_file or unread_nomodel:
            res.append(check('unread-model', False, unread_file + unread_nomodel, hard=False))
    except Exception as ex:  # noqa: BLE001
        res.append(check('foliage', False, ['foliage/unread-model check failed: %s: %s' % (type(ex).__name__, ex)], hard=False))

    for e in ents:
        p = per[e['id']]
        p['status'] = 'fail' if (any(x.startswith(e['id'] + ':') for x in obad) or any(x.startswith(e['id'] + ':') for x in gbad) or any(x.startswith(e['id'] + ':') for x in vbad)
                                           or any(x.startswith(e['id'] + ':') for x in abad)) else 'ok'
    passed = all(c['ok'] for c in res if c['hard'])
    return {'pass': passed, 'checks': res, 'entities': list(per.values()), 'snapshot': build['world']}


if __name__ == '__main__':
    b = json.load(open(sys.argv[1], encoding='utf-8'))
    g = run(b)
    with open(os.path.join(os.path.dirname(sys.argv[1]), 'gate.json'), 'w', encoding='utf-8') as f:
        json.dump(g, f, indent=1, ensure_ascii=False)
    for c in g['checks']:
        print('%-5s %-26s %s' % ('PASS' if c['ok'] else ('FAIL' if c['hard'] else 'WARN'), c['check'], c['detail'] if isinstance(c['detail'], str) else '; '.join(c['detail'][:6])))
    sys.exit(0 if g['pass'] else 1)
