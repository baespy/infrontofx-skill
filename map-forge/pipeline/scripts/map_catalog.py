"""Prop catalogue for set dressing (ref): every base-game archetype plus the live server's own models, searchable by
keyword, category and size, with textured thumbnails rendered on demand and contact sheets.

    python -I map_catalog.py build [--refresh]                 index -> <cache>/catalog.sqlite (base game ~70 s, server from the snapshot)
    python -I map_catalog.py search "bench" [--max-size 3] [--min-size 0.3] [--cat bench] [--source vanilla|server]
                                 [--props] [--limit 40] [--json]
    python -I map_catalog.py thumb <name> [<name> ...]         textured thumbnails -> <cache>/thumbs/<key>.png (cached)
    python -I map_catalog.py sheet "bench" [search options] [--limit 24] --out <sheet.jpg>
    python -I map_catalog.py stats                             counts per category and source

Search: every word must appear in the name (or the category); `--max-size` limits the largest box side in metres;
`--props` keeps only prop-like names (prop_*, v_*, hei_prop_*, ...) and drops map pieces (buildings, terrain, LOD). Results
are sorted by name match then size. Categories come from the name only (coarse): bench, seat, table, lamp, planter, tree,
plant, fence, barrier, sign, bin, umbrella, vehicle-prop, building, terrain, lod, interior, other. Server models are rows
with source "server" (their name, box and file in the snapshot). Base-game rows from DLC packs newer than the server's
game build (3095 = mp2023_02) have source "newdlc:<pack>" and are hidden unless `--source newdlc` (ref): clients do
not have those models.

Thumbnails are renders of the model files with their real textures in a neutral studio light, not game captures.
"""
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import render_assets as ra  # noqa: E402

DB = ra.CACHE + '/catalog.sqlite'
THUMBS = ra.CACHE + '/thumbs'
BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
FONT = 'C:/Windows/Fonts/leelawui.ttf'
FONT_B = 'C:/Windows/Fonts/leelauib.ttf'

# first match wins: order matters ("streetlight" is a lamp, not a street piece; "planter" before "plant")
CATEGORIES = [
    ('lod', r'(^|_)(s?lod\d*|lod_|slod)|_lod$|_slod|lodlight|_proxy$'),
    ('interior', r'^v_ilev|^v_int|_int_|^int_|interior|_shell$'),
    ('bench', r'(?<!muscle_)(?<!tool_)bench(?!_grinder|_vice|_press|_piano)'),
    ('seat', r'chair|seat|stool|sofa|couch|lounger|deckchair|_pew'),
    ('table', r'table|desk|counter'),
    ('lamp', r'streetlight|street_light|lamp|light|lantern|_bulb|spotlight|floodlight'),
    ('planter', r'planter|plant_pot|pot_plant|plantpot|flowerpot|flower_pot|potted|h4_pot_|garden_pot|_pot_fl|plant_box|flowerbox'),
    ('tree', r'tree|palm|_pine|_oak|cypress|_cedar|_birch|_willow|_ficus'),
    ('plant', r'bush|shrub|hedge|plant|flower|ivy|grass|weed|fern|cactus|vine|reed|leaf|leaves'),
    ('fence', r'fence|railing|rail_|_rail|gate|wall_|_wall|hedgewall|picket|chainlink'),
    ('barrier', r'barrier|bollard|_cone|cone_|roadblock|barricade|jersey|_post|post_'),
    ('sign', r'sign|billboard|banner|poster|_ad_|advert|flag|noticeboard|menu_board'),
    ('bin', r'(^|_)bin|dumpster|trash|rubbish|litter|recycle|skip_|_skip|garbage|_rub_'),
    ('umbrella', r'parasol|umbrella|canopy|awning|gazebo|tent'),
    ('vehicle-prop', r'tyre|tire|wheel|car_|_car|veh_|_veh|truck|trailer|boat|bike|engine|gaspump|petrol|fuel'),
    ('terrain', r'ground|terrain|_road|road_|rdsect|_rd_|pave|path|_grnd|_land|_beach|_sand|_dirt|_decal|_ovl|_ov\d'),
    ('building', r'_bld|bld_|build|house|_hse|_shop|tower|_roof|_dtl|_det|_stairs|_win_|hotel|office|garage|warehouse'),
]
CAT_RE = [(c, re.compile(p)) for c, p in CATEGORIES]
PROP_RE = re.compile(r'^(prop_|v_|hei_prop|hei_heist|ba_prop|bkr_prop|ex_prop|gr_prop|h4_prop|imp_prop|sm_prop|sf_prop|tr_prop|vw_prop|'
                     r'xm_prop|ch_prop|apa_prop|lr_prop|xs_prop|stt_prop|reh_prop|m23_|m24_|ind_prop|p_|w_|des_|ex_|ez_|sx_|gs_)')
AREA_RE = re.compile(r'^(hei_|v_)?[a-z]{2}\d_\d{2}|^[a-z]{2,3}\d{1,2}_')  # map area pieces like bh1_44_*, cs3_06_*


def category(name, size_max):
    n = name.lower()
    for c, rx in CAT_RE:
        if rx.search(n):
            if c in ('lamp', 'sign', 'tree', 'plant', 'bench', 'bin') and AREA_RE.match(n) and size_max > 25:
                continue  # an area piece named "..._lights" is a building chunk, not a lamp
            return c
    if AREA_RE.match(n) and not PROP_RE.match(n):
        return 'building' if size_max > 6 else 'other'
    return 'other'


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


# ---------------------------------------------------------------- build

# ref: the server runs sv_enforceGameBuild 3095 = dlcpack mp2023_02; archetypes from later packs do not exist on clients
SERVER_DLC = (2023, 2)


def newer_dlc(pack, limit=SERVER_DLC):
    """True for a dlcpacks folder released after `limit` (names like mp2025_02, patch2024_01); older names have no year."""
    m = re.search(r'(\d{4})_(\d{2})', pack or '')
    return bool(m) and (int(m.group(1)), int(m.group(2))) > limit


def _has_dlc_column(csv):
    with open(csv, encoding='utf-8') as f:
        for ln in f:
            if ln.startswith('C,'):
                return ln.count(',') >= 17
    return False


def build(refresh=False):
    T = {}
    os.makedirs(ra.CACHE, exist_ok=True)
    csv = ra.CACHE + '/catalog_vanilla.csv'
    t = time.time()
    if refresh or not os.path.exists(csv) or not _has_dlc_column(csv):
        ra.ensure_exe()
        import subprocess
        r = subprocess.run([ra.EXE, mapkit.CW_DIR, mapkit.GTA_DIR, ra.CACHE, 'catalog', csv], capture_output=True, text=True)
        if r.returncode != 0 or 'ok catalog' not in r.stdout:
            raise RuntimeError('catalog export failed: ' + r.stdout[-1500:])
    T['codewalker_catalog'] = round(time.time() - t, 1)
    t = time.time()
    rows = []
    with open(csv, encoding='utf-8') as f:
        for ln in f:
            p = ln.rstrip('\n').split(',')
            if p[0] != 'C' or len(p) < 17:
                continue
            lo, hi = list(map(float, p[5:8])), list(map(float, p[8:11]))
            sz = [round(hi[i] - lo[i], 3) for i in range(3)]
            dlc = p[17] if len(p) > 17 else ''
            rows.append((p[1], int(p[2]), p[3], p[4], p[13], sz[0], sz[1], sz[2], max(sz), float(p[11]), int(p[12]), p[14], p[15], int(p[16]),
                         category(p[1], max(sz)), 'newdlc:' + dlc if newer_dlc(dlc) else 'vanilla', ''))
    # live server models: their model files and archetypes from the snapshot (box from the ydr when the ytyp has none)
    srv = ra.server_index()
    loose = ra.Loose([srv['snapshot'] + '/files'])
    snap_rows = {}
    pk = srv['snapshot'] + '/world_live.csv.cache.pkl'
    import pickle
    with open(pk, 'rb') as f:
        R = pickle.load(f)['rows']
    boxes = {}
    for p in R.get('D', []):
        lo, hi = list(map(float, p[2:5])), list(map(float, p[5:8]))
        boxes[p[1].lower()] = ([hi[i] - lo[i] for i in range(3)], None, '')
    for p in R.get('A', []):
        lo, hi = list(map(float, p[4:7])), list(map(float, p[7:10]))
        boxes.setdefault('#' + p[2], ([hi[i] - lo[i] for i in range(3)], float(p[14]), p[1]))
    vnames = {r[0] for r in rows}
    for fn, path in loose.files.items():
        if not fn.endswith(ra.MODEL_EXT):
            continue
        name = fn.rsplit('.', 1)[0]
        h = mapkit.joaat(name)
        sz, lod, ytyp = boxes.get(name) or boxes.get('#%d' % h) or ([0, 0, 0], None, '')
        sz = [round(v, 3) for v in sz]
        snap_rows[name] = (name, h, ytyp, 'Server', 'ASSET_TYPE_' + ('FRAGMENT' if fn.endswith('.yft') else 'DRAWABLE'), sz[0], sz[1], sz[2], max(sz),
                           lod or 0.0, 0, '', '', -1, category(name, max(sz)), 'server' if name not in vnames else 'server-override',
                           path.replace(srv['snapshot'] + '/', ''))
    rows += list(snap_rows.values())
    T['parse'] = round(time.time() - t, 1)
    t = time.time()
    tmp = DB + '.tmp'
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.execute('''CREATE TABLE arch (name TEXT, hash INTEGER, ytyp TEXT, type TEXT, asset TEXT, sx REAL, sy REAL, sz REAL, smax REAL,
                   lod REAL, flags INTEGER, txd TEXT, ddict TEXT, timeflags INTEGER, cat TEXT, source TEXT, file TEXT)''')
    con.executemany('INSERT INTO arch VALUES (%s)' % ','.join('?' * 17), rows)
    con.execute('CREATE INDEX i_name ON arch(name)')
    con.execute('CREATE INDEX i_cat ON arch(cat, smax)')
    con.execute("CREATE TABLE meta (k TEXT, v TEXT)")
    con.executemany('INSERT INTO meta VALUES (?, ?)', [('built', time.strftime('%Y-%m-%dT%H:%M:%S')), ('snapshot', srv['snapshot']), ('gta', mapkit.GTA_DIR)])
    con.commit()
    con.close()
    os.replace(tmp, DB)
    T['sqlite'] = round(time.time() - t, 1)
    return {'rows': len(rows), 'vanilla': len(rows) - len(snap_rows), 'server': len(snap_rows), 'db': DB, 'seconds': T}


# ---------------------------------------------------------------- search

def search(words, max_size=None, min_size=None, cat=None, source=None, props=False, limit=40, mlo=False):
    if not os.path.exists(DB):
        build()
    con = sqlite3.connect(DB)
    q, a = ['1=1'], []
    for w in (words or '').lower().split():
        q.append('(name LIKE ? OR cat = ?)')
        a += ['%' + w + '%', w]
    if max_size is not None:
        q.append('smax <= ? AND smax > 0')
        a.append(max_size)
    if min_size is not None:
        q.append('smax >= ?')
        a.append(min_size)
    if cat:
        q.append('cat = ?')
        a.append(cat)
    if source:
        q.append('source LIKE ?')
        a.append(source + '%')
    else:
        q.append("source NOT LIKE 'newdlc:%'")  # ref: hidden unless asked for with --source newdlc
    if not mlo:
        q.append("type != 'MloArchetype'")
    q.append("cat NOT IN ('lod')")
    sql = 'SELECT name, cat, sx, sy, sz, smax, lod, ytyp, asset, source, file, type FROM arch WHERE %s' % ' AND '.join(q)
    rows = con.execute(sql, a).fetchall()
    con.close()
    seen, out = set(), []
    for r in rows:
        if r[0] in seen:
            continue
        if props and not (PROP_RE.match(r[0]) or r[9].startswith('server')):
            continue
        seen.add(r[0])
        out.append({'name': r[0], 'cat': r[1], 'size': [r[2], r[3], r[4]], 'smax': r[5], 'lod': r[6], 'ytyp': r[7], 'asset': r[8], 'source': r[9],
                    'file': r[10], 'type': r[11]})
    first = (words or '').lower().split()[:1]

    def rank(x):
        n = x['name']
        exact = 0 if first and (n.startswith('prop_' + first[0]) or n.startswith(first[0])) else 1 if first and first[0] in n else 2
        return (exact, 0 if PROP_RE.match(n) else 1, x['smax'], n)
    out.sort(key=rank)
    return out[:limit] if limit else out


# ---------------------------------------------------------------- thumbnails

def thumb_path(key):
    return THUMBS + '/' + key + '.png'


def thumbs(names, size=(512, 512), samples=16):
    """Textured thumbnails for archetype names (cached per model key); returns {name: png or None} and seconds."""
    T = {}
    srv = ra.server_index()
    loose = ra.Loose([srv['snapshot'] + '/files'])
    os.makedirs(THUMBS, exist_ok=True)
    keys = {n: loose.key(n) for n in names}
    need = [n for n in names if not ra.have(keys[n])]
    bad = ra.load_missing()
    need = [n for n in need if n not in bad]
    t = time.time()
    if need:
        ra.run_exe(dirs=loose.dirs, jobs=need, log=ra.CACHE + '/render_assets.log')
    T['models'] = round(time.time() - t, 1)
    todo = [n for n in names if ra.have(keys[n]) and not os.path.exists(thumb_path(keys[n]))]
    t = time.time()
    if todo:
        tmp = tempfile.mkdtemp(prefix='map_thumb_')
        try:
            inst, floors, renders = [], [], []
            for i, n in enumerate(todo):
                lo, hi = ra.model_bounds(keys[n])
                ox, oy = (i % 16) * 400.0, (i // 16) * 400.0   # far apart: no shadows or reflections from neighbours
                c = [(lo[0] + hi[0]) / 2 + ox, (lo[1] + hi[1]) / 2 + oy, (lo[2] + hi[2]) / 2]
                rad = 0.5 * sum((hi[k] - lo[k]) ** 2 for k in range(3)) ** 0.5
                inst.append({'key': keys[n], 'pos': [ox, oy, 0], 'q': [0, 0, 0, 1], 's': [1, 1, 1], 'id': n})
                floors.append({'id': n, 'x': ox, 'y': oy, 'z': lo[2], 'r': max(30.0, rad * 6)})
                renders.append({'out': thumb_path(keys[n]), 'time': 'day', 'size': list(size), 'samples': samples, 'only': n,
                                'camera': {'kind': 'thumb', 'target': c, 'frame': max(0.25, rad * 1.08), 'az': 215.0, 'el': 24.0, 'lens': 50.0}})
            ip = os.path.join(tmp, 'thumbs.json')
            with open(ip, 'w') as f:
                json.dump({'studio': True, 'floors': floors, 'instances': inst}, f)
            scenes = [{'instances': ip, 'renders': renders}]
            man = os.path.join(tmp, 'manifest.json')
            with open(man, 'w') as f:
                json.dump({'cache': ra.CACHE, 'scenes': scenes}, f)
            import subprocess
            log = os.path.join(tmp, 'blender.log')
            with open(log, 'w', encoding='utf-8') as lf:
                subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', os.path.join(HERE, 'render_blender.py'), '--', man],
                               stdout=lf, stderr=subprocess.STDOUT, timeout=600 + 30 * len(todo))
            with open(log, encoding='utf-8', errors='replace') as f:
                text = f.read()
            if 'RENDER_FAIL' in text or 'SCENE_FAIL' in text:
                print('\n'.join(ln for ln in text.splitlines() if 'FAIL' in ln or 'Error' in ln)[-1500:])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    T['blender'] = round(time.time() - t, 1)
    return {n: (thumb_path(keys[n]) if os.path.exists(thumb_path(keys[n])) else None) for n in names}, T


def contact_sheet(results, pngs, out, title):
    cols = 6
    cw, ch, cap = 300, 300, 58
    rows = (len(results) + cols - 1) // cols
    W, H = cols * cw, 70 + rows * (ch + cap) + 50
    im = Image.new('RGB', (W, H), (24, 27, 33))
    d = ImageDraw.Draw(im)
    d.text((16, 14), title, font=font(30, True), fill=(255, 255, 255))
    for i, r in enumerate(results):
        x, y = (i % cols) * cw, 70 + (i // cols) * (ch + cap)
        p = pngs.get(r['name'])
        if p:
            t = Image.open(p).convert('RGB').resize((cw - 8, ch - 8), Image.LANCZOS)
            im.paste(t, (x + 4, y + 4))
        else:
            d.rectangle([x + 4, y + 4, x + cw - 4, y + ch - 4], outline=(110, 110, 110))
            d.text((x + cw // 2, y + ch // 2), 'no model', font=font(18), fill=(220, 120, 120), anchor='mm')
        s = r['size']
        d.text((x + 6, y + ch), r['name'][:34], font=font(17, True), fill=(240, 240, 240))
        d.text((x + 6, y + ch + 24), '%.1f x %.1f x %.1f m  %s  %s' % (s[0], s[1], s[2], r['cat'], '' if r['source'] == 'vanilla' else '[%s]' % r['source']),
               font=font(15), fill=(185, 192, 205))
    d.text((16, H - 38), 'render ของไฟล์โมเดลพร้อม texture จริง ไม่ใช่ภาพในเกม / textured render of the model files, not an in-game capture',
           font=font(18, True), fill=(255, 214, 120))
    im.save(out, quality=90)


# ---------------------------------------------------------------- cli

def opts(argv):
    o = {'max_size': None, 'min_size': None, 'cat': None, 'source': None, 'props': False, 'limit': None, 'json': False, 'out': None, 'words': [],
         'refresh': False}
    it = iter(argv)
    for a in it:
        if a == '--max-size':
            o['max_size'] = float(next(it))
        elif a == '--min-size':
            o['min_size'] = float(next(it))
        elif a == '--cat':
            o['cat'] = next(it)
        elif a == '--source':
            o['source'] = next(it)
        elif a == '--props':
            o['props'] = True
        elif a == '--limit':
            o['limit'] = int(next(it))
        elif a == '--json':
            o['json'] = True
        elif a == '--out':
            o['out'] = next(it)
        elif a == '--refresh':
            o['refresh'] = True
        else:
            o['words'].append(a)
    return o


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd, o = argv[0], opts(argv[1:])
    t0 = time.time()
    if cmd == 'build':
        print(json.dumps(build(o['refresh']), indent=1))
    elif cmd == 'stats':
        con = sqlite3.connect(DB)
        for r in con.execute('SELECT source, cat, count(*) FROM arch GROUP BY source, cat ORDER BY source, count(*) DESC'):
            print('%-16s %-14s %7d' % r)
    elif cmd == 'search':
        res = search(' '.join(o['words']), o['max_size'], o['min_size'], o['cat'], o['source'], o['props'], o['limit'] or 40)
        if o['json']:
            print(json.dumps(res, indent=1))
        else:
            for r in res:
                s = r['size']
                print('%-40s %-12s %5.1f x %5.1f x %5.1f m  lod %5.0f  %-8s %s' % (r['name'], r['cat'], s[0], s[1], s[2], r['lod'] or 0, r['source'], r['ytyp']))
            print('%d results (%.2f s)' % (len(res), time.time() - t0))
    elif cmd == 'thumb':
        res, T = thumbs(o['words'])
        print(json.dumps({'thumbs': res, 'seconds': T}, indent=1))
    elif cmd == 'sheet':
        q = ' '.join(o['words'])
        res = search(q, o['max_size'], o['min_size'], o['cat'], o['source'], o['props'], o['limit'] or 24)
        pngs, T = thumbs([r['name'] for r in res])
        out = o['out'] or ra.CACHE + '/sheets/%s.jpg' % re.sub(r'[^a-z0-9]+', '_', q.lower() or 'all')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        t = time.time()
        title = 'catalogue: "%s"%s — %d props' % (q, (' max %.1f m' % o['max_size']) if o['max_size'] else '', len(res))
        contact_sheet(res, pngs, out, title)
        T['sheet'] = round(time.time() - t, 1)
        T['total'] = round(time.time() - t0, 1)
        print(json.dumps({'sheet': out, 'results': len(res), 'missing_thumbs': [n for n, p in pngs.items() if not p], 'seconds': T}, indent=1))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
