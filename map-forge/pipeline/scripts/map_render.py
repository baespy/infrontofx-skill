"""Game-look renders of a placement build (ref): every model near the site with its real GTA V textures, sky and sun,
a night variant with the models' own lamps, and camera presets (oblique, eye level 1.7 m, top).

    python -I map_render.py <build dir> [--cluster NAME] [--out DIR] [--views oblique,eye,night,top]
                            [--radius 90] [--frame 30] [--size 1600x1000] [--samples 24] [--az 202.5] [--snow] [--cams cams.json]

--snow: whiten every surface that looks up (snow weather, approximate; ref).
--cams: extra fixed cameras, [{"name", "eye": [x,y,z], "target": [x,y,z], "time": "day"|"dusk"|"night", "lens": 24, "caption"}],
        each to cam_<name>.png in the same run. --views none renders only these.

<build dir> is a map_build.py output (build.json, placements_*.json, stream/). Without --cluster every placements_*.json
is rendered. Per cluster in <out>/<cluster>/ (default <build>/render/<cluster>/): oblique_day.png, eye_day.png,
oblique_night.png, top_day.png, sheet.jpg (all views, labelled), render.json, plus <out>/report.json (seconds per step).

What is drawn: base-game HD and orphan-HD entities whose box touches the site +- radius (render_assets.exe over the
Steam GTA V files, read-only), the live-server entities of the snapshot in `<WORK_DIR>/map-snapshot/latest.json`
(server ymaps that replace base-game ones hide the base-game copy; a server .ydr/.yft of the same name replaces the
game's model), and the build's new entities. Models and textures are cached per name (render_assets.py CACHE), the
base-game entity list per region: the second render of an area runs no CodeWalker at all.

Approximate (say so with the picture): GTA's own shaders (specular maps, detail maps, tint palettes, parallax, wind),
decal sorting, vertex-colour ambient occlusion, wetness and puddles, the game's sky and weather (Blender sky), LOD
models at distance (HD models everywhere; orphan-HD props beyond their lodDist are hidden as in game), interiors (MLO)
and water quads (water.xml) are not drawn, light intensities are scaled by eye. It is a render, never an in-game capture.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import render_assets as ra  # noqa: E402

BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
FONT = 'C:/Windows/Fonts/leelawui.ttf'
FONT_B = 'C:/Windows/Fonts/leelauib.ttf'
LABEL = 'ภาพ render จากไฟล์แมพพร้อม texture จริงของเกม ไม่ใช่ภาพในเกม / textured render of map files, not an in-game capture'
APPROX = ('approximate: GTA shaders (spec/detail/tint/parallax), decals, vertex AO, wetness, sky/weather, LOD at distance; '
          'not drawn: MLO interiors, water.xml quads, peds, vehicles')
VIEW_NAMES = {'oblique': ('oblique_day.png', 'oblique', 'day'), 'eye': ('eye_day.png', 'eye', 'day'),
              'night': ('oblique_night.png', 'oblique', 'night'), 'top': ('top_day.png', 'top', 'day'),
              'eye_night': ('eye_night.png', 'eye', 'night')}
CAPTIONS = {'oblique': 'มุมเฉียง กลางวัน / oblique, day', 'eye': 'ระดับสายตา 1.7 ม. / eye level 1.7 m',
            'night': 'มุมเฉียง กลางคืน / oblique, night', 'top': 'มุมบน (ทิศเหนือขึ้น) / top, north up',
            'eye_night': 'ระดับสายตา กลางคืน / eye level, night'}


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def conj(q):
    return [-q[0], -q[1], -q[2], q[3]]


def parse_args(argv):
    o = {'build': None, 'cluster': None, 'out': None, 'views': ['oblique', 'eye', 'night', 'top'], 'radius': None, 'frame': None,
         'size': (1600, 1000), 'samples': 24, 'az': 202.5, 'snow': False, 'cams': []}
    it = iter(argv)
    for a in it:
        if a == '--cluster':
            o['cluster'] = next(it)
        elif a == '--out':
            o['out'] = next(it)
        elif a == '--views':
            o['views'] = [v for v in next(it).split(',') if v != 'none']
        elif a == '--cams':
            with open(next(it), encoding='utf-8') as fh:
                o['cams'] = json.load(fh)
        elif a == '--radius':
            o['radius'] = float(next(it))
        elif a == '--frame':
            o['frame'] = float(next(it))
        elif a == '--size':
            w, h = next(it).lower().split('x')
            o['size'] = (int(w), int(h))
        elif a == '--samples':
            o['samples'] = int(next(it))
        elif a == '--snow':
            o['snow'] = True
        elif a == '--az':
            o['az'] = float(next(it))
        elif not a.startswith('--') and o['build'] is None:
            o['build'] = a.replace('\\', '/').rstrip('/')
    return o


def clusters_of(build, only):
    files = sorted(glob.glob(build + '/placements_*.json'))
    out = []
    for f in files:
        tag = os.path.basename(f)[len('placements_'):-len('.json')]
        if only and tag != only:
            continue
        out.append((tag, f))
    return out


def gather(build, spec, bj, radius, loose, srv, t):
    """Base-game scene (cached per region), server entities and new entities of one cluster -> instance list."""
    site = spec['site']
    cx, cy = site['cx'], site['cy']
    region = [cx - radius, cy - radius, cx + radius, cy + radius]
    excl = build + '/vanilla_exclude.txt'
    if not os.path.exists(excl):
        excl = srv['snapshot'] + '/vanilla_exclude.txt'
    sid = ra.region_id(region, excl)
    scene_csv = ra.CACHE + '/scenes/' + sid + '.csv'
    os.makedirs(ra.CACHE + '/scenes', exist_ok=True)
    names = ra.load_names()
    names.update(srv['names'])
    names.update(loose.names())
    # live-server entities near the site
    srv_ents = [e for e in srv['entities'] if region[0] - 30 <= e[2][0] <= region[2] + 30 and region[1] - 30 <= e[2][1] <= region[3] + 30]
    hide_file = os.environ.get('EZ_RENDER_HIDE')   # json [[hash, x, y], ...]: live entities the build will hide with CreateModelHide, left out of the picture
    if hide_file:
        hide = [(h, x, y) for h, x, y in json.load(open(hide_file))]
        srv_ents = [e for e in srv_ents if not any(e[1] == h and abs(e[2][0] - x) < 0.5 and abs(e[2][1] - y) < 0.5 for h, x, y in hide)]
    # new entities of the build
    by_id = {e['id']: e for e in bj.get('entities', [])}
    new = []
    for e in spec.get('entities', []):
        b = by_id.get(e['id'], {})
        new.append({'id': e['id'], 'name': e['archetype'].lower(), 'pos': e['pos'], 'q': e['q'], 's': [b.get('sxy', 1.0), b.get('sxy', 1.0), b.get('sz', 1.0)],
                    'status': e.get('status', 'ok')})
    jobs = set()
    for e in srv_ents:
        n = names.get(e[1])
        if n is None:
            jobs.add('#%d' % e[1])
        elif not ra.have(loose.key(n)):
            jobs.add(n)
    for e in new:
        if not ra.have(loose.key(e['name'])):
            jobs.add(e['name'])
    scene = ra.read_scene(scene_csv) if os.path.exists(scene_csv) else None
    scene_cached = scene is not None
    if scene is not None:
        for s in scene:
            if not ra.have(loose.key(s['name'])):
                jobs.add(s['name'])
    known_bad = ra.load_missing()
    jobs = {j for j in jobs if j not in known_bad}
    exe_out, resolved = None, {}
    if scene is None or jobs:
        t0 = time.time()
        resolved, exe_out = ra.run_exe(region=region if scene is None else None, scene_out=scene_csv if scene is None else None,
                                       exclude=excl, dirs=loose.dirs, jobs=sorted(jobs), log=ra.CACHE + '/render_assets.log')
        t['codewalker'] = round(time.time() - t0, 1)
        if scene is None:
            scene = ra.read_scene(scene_csv)
        names = ra.load_names()
        names.update(srv['names'])
        names.update(loose.names())
    else:
        t['codewalker'] = 0.0
    inst, missing = [], set()

    def add(name, pos, q, s, tag, lod=None, level=None, tm=-1, iid=None):
        k = loose.key(name)
        if not ra.have(k):
            missing.add(name)
            return
        inst.append({'key': k, 'pos': list(pos), 'q': list(q), 's': list(s), 'tag': tag, 'lod': lod, 'level': level, 'time': tm, 'id': iid})
    # base props the build hides in game (map_road hide_props.json: [{"model", "pos"}] copied to <build>/hide.json): drawn
    # they would poke through the new surface (ref)
    hide = json.load(open(build + '/hide.json')) if os.path.exists(build + '/hide.json') else []

    rects = [[float(v) for v in r.split(',')] for r in os.environ.get('EZ_RENDER_HIDE_RECTS', '').split(';') if r]   # "x0,y0,x1,y1,zmax;...": every base/live entity inside is left out (the build hides them in game)

    def hidden(name, pos):
        if any(r[0] <= pos[0] <= r[2] and r[1] <= pos[1] <= r[3] and pos[2] <= r[4] for r in rects):
            return True
        return any(h['model'].lower() == name.lower() and np.hypot(h['pos'][0] - pos[0], h['pos'][1] - pos[1]) < 0.5 for h in hide)
    for s in scene:
        if (hide or rects) and hidden(s['name'], s['pos']):
            continue
        add(s['name'], s['pos'], conj(s['rot']), (s['sxy'], s['sxy'], s['sz']), 'vanilla', s['lod'], s['level'], s['time'])
    for e in srv_ents:
        n = names.get(e[1])
        # ref: a build that replaces live server entities lists them in hide.json too (model name or its hash)
        if (hide or rects) and (hidden(n or '', e[2]) or hidden(str(e[1]), e[2])):
            continue
        if n is None:
            missing.add('#%d' % e[1])
            continue
        add(n, e[2], conj(e[3]), (e[4], e[4], e[5]), 'server', e[6], e[7])
    for e in new:
        add(e['name'], e['pos'], e['q'], e['s'], 'new', None, None, -1, 'new_' + e['id'])
    return inst, new, sorted(missing), {'region': region, 'scene_cached': scene_cached, 'models_exported': len(jobs),
                                        'vanilla_entities': len(scene), 'server_entities': len(srv_ents), 'new_entities': len(new),
                                        'codewalker_log': exe_out}


def focus(new, site, frame_opt):
    if new:
        P = np.array([e['pos'] for e in new], float)
        c = (P.min(0) + P.max(0)) / 2
        ext = float(max(np.ptp(P[:, 0]), np.ptp(P[:, 1]))) / 2
    else:
        c, ext = np.array([site['cx'], site['cy'], site['base_z']]), 0.0
    frame = frame_opt or max(min(site.get('half', 30.0), 30.0), ext + 10.0)
    return [float(c[0]), float(c[1]), float(c[2]) if new else site['base_z']], frame


def run_blender(manifest, tmp):
    py = os.path.join(HERE, 'render_blender.py')
    man = os.path.join(tmp, 'manifest.json')
    with open(man, 'w', encoding='utf-8') as f:
        json.dump(manifest, f)
    log = os.path.join(tmp, 'blender.log')
    with open(log, 'w', encoding='utf-8') as lf:
        p = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', py, '--', man], stdout=lf, stderr=subprocess.STDOUT,
                           timeout=1800)
    with open(log, encoding='utf-8', errors='replace') as f:
        text = f.read()
    return p.returncode, text


def draw_marks(im, marks, scale):
    d = ImageDraw.Draw(im)
    f = font(max(14, int(18 * scale)), True)
    for mid, (x, y, z) in (marks or {}).items():
        if z <= 0:
            continue
        x, y = x * scale, y * scale
        if not (0 <= x < im.width and 0 <= y < im.height):
            continue
        r = max(5, int(7 * scale))
        top = y - 46 * scale
        d.line([x, y - r, x, top], fill=(255, 196, 40), width=max(2, int(3 * scale)))
        d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 196, 40), width=max(2, int(3 * scale)))
        d.text((x + 6, top), mid.replace('new_', ''), font=f, fill=(255, 220, 90), stroke_width=3, stroke_fill=(0, 0, 0), anchor='ls')


def build_sheet(name, panels, out_path, notes):
    """2 x 2 panels (or fewer): [(image path, caption, marks)], title, approximation note and the render label."""
    pw, ph, pad, head, foot = 1000, 625, 20, 70, 120
    cols = 2 if len(panels) > 1 else 1
    rows = (len(panels) + cols - 1) // cols
    W = pad + cols * (pw + pad)
    H = head + rows * (ph + 40 + pad) + foot
    im = Image.new('RGB', (W, H), (18, 21, 27))
    d = ImageDraw.Draw(im)
    d.text((pad, 16), '%s — textured preview' % name, font=font(36, True), fill=(255, 255, 255))
    for i, (path, cap, marks) in enumerate(panels):
        x = pad + (i % cols) * (pw + pad)
        y = head + (i // cols) * (ph + 40 + pad)
        d.text((x, y), cap, font=font(22, True), fill=(210, 218, 230))
        y += 34
        if path and os.path.exists(path):
            p = Image.open(path).convert('RGB')
            s = min(pw / p.width, ph / p.height)
            p = p.resize((int(p.width * s), int(p.height * s)), Image.LANCZOS)
            draw_marks(p, marks, s)
            im.paste(p, (x + (pw - p.width) // 2, y + (ph - p.height) // 2))
        else:
            d.rectangle([x, y, x + pw, y + ph], outline=(120, 120, 120))
            d.text((x + pw // 2, y + ph // 2), 'render failed / ไม่มีภาพ', font=font(24), fill=(235, 120, 120), anchor='mm')
    y = H - foot + 10
    d.text((pad, y), notes[:260], font=font(18), fill=(190, 198, 210))
    d.text((pad, y + 30), APPROX, font=font(18), fill=(190, 198, 210))
    d.text((pad, H - 44), LABEL, font=font(24, True), fill=(255, 214, 120))
    im.save(out_path, quality=90)


def render_build(o):
    T = {}
    t_all = time.time()
    build = o['build'] = os.path.abspath(o['build']).replace(os.sep, '/')
    with open(build + '/build.json', encoding='utf-8') as f:
        bj = json.load(f)
    clusters = clusters_of(build, o['cluster'])
    if not clusters:
        raise SystemExit('no placements_*.json in %s (cluster %s)' % (build, o['cluster']))
    out_root = (o['out'] or build + '/render').replace('\\', '/')
    t = time.time()
    srv = ra.server_index()
    snap_files = srv['snapshot'] + '/files'
    T['server_index'] = round(time.time() - t, 1)
    t = time.time()
    extra = sorted({os.path.dirname(e['ydr']).replace('\\', '/') for _, f in clusters for e in json.load(open(f, encoding='utf-8')).get('entities', [])
                    if e.get('ydr') and os.path.exists(e['ydr'])})
    loose = ra.Loose([build + '/stream'] + extra + [snap_files])
    # a model cached before its shared .ytd was there keeps its empty textures (the cache key is the .ydr alone): drop the
    # build's own models that are older in the cache than the newest .ytd beside them (ref)
    ytds = glob.glob(build + '/stream/*.ytd')
    if ytds:
        new_t = max(max(os.path.getmtime(f), os.path.getctime(f)) for f in ytds)
        for f in glob.glob(build + '/stream/*.ydr'):
            for c in glob.glob(ra.CACHE + '/models/' + glob.escape(os.path.splitext(os.path.basename(f))[0]) + '@*.json'):
                with open(c, encoding='utf-8') as fh:
                    white = '"diffusesampler":null' in fh.read()
                if white or os.path.getmtime(c) < new_t:
                    for x in (c, c[:-5] + '.bin'):
                        if os.path.exists(x):
                            os.remove(x)
        # textures are cached per <ytd name>/<texture name> and never re-read: a rebuilt .ytd kept its old colours (ref)
        for y in ytds:
            for c in glob.glob(ra.CACHE + '/tex/' + glob.escape(os.path.splitext(os.path.basename(y))[0]) + '/*.png'):
                if os.path.getmtime(c) < new_t:
                    os.remove(c)
    T['file_index'] = round(time.time() - t, 1)
    # which loose file is drawn for each new model (the newest of build/stream, its source folder and the snapshot, ref)
    used = {}
    for _, f in clusters:
        for e in json.load(open(f, encoding='utf-8')).get('entities', []):
            m = loose.model(e['archetype'].lower())
            if m and e['archetype'].lower() not in used:
                used[e['archetype'].lower()] = m
    for n, m in sorted(used.items()):
        print('model %s -> %s (mtime %s)' % (n, m, time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(m)))), flush=True)
    for o_ in loose.overrides:
        if o_['file'].rsplit('.', 1)[0] in used:
            print('  newer than stream/first copy: %s used instead of %s' % (o_['used'], o_['shadowed']), flush=True)
    tmp = tempfile.mkdtemp(prefix='map_render_')
    results = {}
    try:
        scenes, per = [], {}
        for tag, f in clusters:
            with open(f, encoding='utf-8') as fh:
                spec = json.load(fh)
            site = spec['site']
            radius = o['radius'] or max(90.0, site.get('half', 30.0) * 3)
            tc = {}
            t = time.time()
            inst, new, missing, info = gather(build, spec, bj, radius, loose, srv, tc)
            tc['gather'] = round(time.time() - t, 1)
            outd = out_root + '/' + tag
            os.makedirs(outd, exist_ok=True)
            ip = os.path.join(tmp, 'inst_%s.json' % tag)
            with open(ip, 'w', encoding='utf-8') as fh:
                json.dump({'instances': inst}, fh)
            tgt, frame = focus(new, site, o['frame'])
            marks = [{'id': 'new_' + e['id'], 'pos': [e['pos'][0], e['pos'][1], e['pos'][2] + 1.0]} for e in new]
            renders = []
            for v in o['views']:
                fn, kind, tod = VIEW_NAMES[v]
                W, H = o['size'] if kind != 'top' else (o['size'][1], o['size'][1])
                cam = {'kind': kind, 'target': tgt, 'frame': frame, 'az': o['az'], 'el': 38.0, 'lens': 35.0}
                if kind == 'eye':
                    cam.update({'lens': 24.0, 'dist': max(9.0, min(16.0, frame * 0.5))})
                renders.append({'out': outd + '/' + fn, 'time': tod, 'size': [W, H], 'samples': o['samples'], 'camera': cam, 'marks': marks,
                                'info_out': os.path.join(tmp, 'info_%s_%s.json' % (tag, v)), 'view': v})
            for c in o['cams']:
                renders.append({'out': outd + '/cam_%s.png' % c['name'], 'time': c.get('time', 'day'), 'size': list(o['size']), 'samples': o['samples'],
                                'camera': {'kind': 'eye', 'eye': c['eye'], 'target': c['target'], 'frame': frame, 'lens': c.get('lens', 24.0)},
                                'marks': marks, 'info_out': os.path.join(tmp, 'info_%s_cam_%s.json' % (tag, c['name'])), 'view': 'cam_' + c['name'],
                                'caption': c.get('caption', c['name']), 'probe': c.get('probe')})  # probe: [[px,py],..] -> views[].camera.probe
            scenes.append({'instances': ip, 'renders': renders})
            per[tag] = {'out': outd, 'spec': spec, 'renders': renders, 'missing': missing, 'info': info, 'seconds': tc, 'instances': len(inst),
                        'frame': frame, 'target': tgt}
        t = time.time()
        rc, text = run_blender({'cache': ra.CACHE, 'scenes': scenes, 'snow': o['snow']}, tmp)
        T['blender'] = round(time.time() - t, 1)
        if rc != 0:
            print(text[-3000:])
        for tag, p in per.items():
            t = time.time()
            panels, views = [], {}
            for R in p['renders']:
                info = {}
                if os.path.exists(R['info_out']):
                    with open(R['info_out']) as fh:
                        info = json.load(fh)
                ok = os.path.exists(R['out']) and 'seconds' in info
                views[R['view']] = {'png': R['out'] if ok else None, 'seconds': info.get('seconds'), 'camera': {k: v for k, v in info.items() if k != 'stats'},
                                    'stats': info.get('stats')}
                panels.append((R['out'] if ok else None, R.get('caption') or CAPTIONS[R['view']], info.get('marks')))
            notes = '%d models drawn (%d base-game, %d live server, %d new) within %.0f m; snapshot %s; missing models: %s' % (
                p['instances'], p['info']['vanilla_entities'], p['info']['server_entities'], p['info']['new_entities'],
                p['info']['region'][2] - p['spec']['site']['cx'], os.path.basename(ra.snapshot_dir()), ', '.join(p['missing'][:6]) or 'none')
            sheet = p['out'] + '/sheet.jpg'
            build_sheet(p['spec'].get('name', tag), panels, sheet, notes)
            p['seconds']['sheet'] = round(time.time() - t, 1)
            res = {'sheet': sheet, 'views': views, 'instances': p['instances'], 'missing_models': p['missing'], 'frame_m': p['frame'],
                   'target': p['target'], 'seconds': p['seconds'], 'counts': {k: v for k, v in p['info'].items() if k != 'codewalker_log'},
                   'codewalker': p['info']['codewalker_log'], 'label': LABEL, 'approximate': APPROX}
            with open(p['out'] + '/render.json', 'w', encoding='utf-8') as fh:
                json.dump(res, fh, indent=1, ensure_ascii=False)
            results[tag] = res
        if rc != 0 or 'RENDER_FAIL' in text or 'SCENE_FAIL' in text:
            with open(out_root + '/blender_error.log', 'w', encoding='utf-8') as fh:
                fh.write(text[-20000:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    T['total'] = round(time.time() - t_all, 1)
    rep = {'build': build, 'seconds': T, 'model_files': used, 'clusters': {k: {'sheet': v['sheet'], 'seconds': v['seconds'],
                                                         'views': {vn: vv['seconds'] for vn, vv in v['views'].items()}} for k, v in results.items()}}
    os.makedirs(out_root, exist_ok=True)
    with open(out_root + '/report.json', 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1)
    return rep


def main(argv):
    o = parse_args(argv)
    if not o['build']:
        print(__doc__)
        return 2
    rep = render_build(o)
    print(json.dumps(rep, indent=1))
    bad = [k for k, v in rep['clusters'].items() if any(s is None for s in v['views'].values())]
    return 1 if bad or not rep['clusters'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
