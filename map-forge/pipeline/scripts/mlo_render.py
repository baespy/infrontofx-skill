"""Renders of a built MLO a person can judge (ref): exterior day view, interior through the main door, an inside
view, and a top cut-away. Blender -b (Eevee) imports the built shell .ydrs back through Sollumz (textures come from
the files), places the base-game props as their real meshes (MapVanilla model rows, untextured, coloured by type),
the real terrain (base-game collision around the site) and a sea plane at z 0.

    python -I mlo_render.py <spec.json> <out dir> [--models DIR]...      (after map_mlo.run built <spec.out>)

<out dir> may be relative: it is resolved against the caller's working directory (ref). Our own interior entities (the
MLO's own archetypes that the base game does not have, e.g. ceiling lights) are drawn from their .ydr, imported through
Sollumz: looked up in --models DIR (repeatable), spec "model_dirs", <spec.out>/stream and the spec's folder; the newest
file of a name wins.

These are renders of the map files with render lights, never in-game captures: occlusion through portals, the timecycle
look and the light bake are game-only.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
COLORS = [('door', (0.55, 0.65, 0.68, 0.35)), ('plant', (0.18, 0.42, 0.16, 1)), ('sofa', (0.15, 0.15, 0.17, 1)), ('couch', (0.35, 0.22, 0.15, 1)),
          ('chair', (0.1, 0.1, 0.11, 1)), ('desk', (0.55, 0.42, 0.3, 1)), ('table', (0.5, 0.4, 0.3, 1)), ('laptop', (0.2, 0.2, 0.22, 1)),
          ('bean', (0.75, 0.2, 0.15, 1)), ('vend', (0.6, 0.1, 0.1, 1)), ('cooler', (0.8, 0.85, 0.9, 1)), ('cab', (0.45, 0.47, 0.5, 1))]


def color_of(name):
    return next((c for k, c in COLORS if k in name), (0.6, 0.6, 0.6, 1))


def render(spec_path, out, model_dirs=None):
    # resolve against the caller's cwd now: Blender and the job file must never see a relative path (ref)
    out = os.path.abspath(out).replace('\\', '/')
    spec_path = os.path.abspath(spec_path).replace('\\', '/')
    spec = json.load(open(spec_path, encoding='utf-8'))
    b = os.path.abspath(spec['out']).replace('\\', '/')
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, 'ydr')
    os.makedirs(tmp, exist_ok=True)
    rb = json.load(open(b + '/readback.json', encoding='utf-8'))
    gate = json.load(open(b + '/gate.json', encoding='utf-8'))
    at = spec['at']
    # parts: copy the built ydrs (Sollumz writes extracted textures beside what it imports)
    parts = []
    for p in spec['shell']['parts']:
        src = b + '/stream/%s.ydr' % p['name']
        shutil.copy(src, os.path.join(tmp, p['name'] + '.ydr'))
        parts.append({'name': p['name'], 'ydr': os.path.join(tmp, p['name'] + '.ydr').replace('\\', '/')})
    ytyp = next(f for f in rb['files'] if f['kind'] == 'ytyp')
    mlo = ytyp['mlos'][0]
    shifts = {}
    ents = []
    names = {mapkit.joaat(e['archetype']): e['archetype'] for e in spec.get('entities', []) + [x for s in spec.get('entity_sets', []) for x in s['entities']]}
    names.update({mapkit.joaat(p['name']): p['name'] for p in parts})   # CodeWalker prints a bare hash for names it does not know
    for e in mlo['entities'] + [x for s in mlo['entitySets'] for x in s.get('entities', [])]:
        n = names.get(e['hash'], e['name'])
        if any(n == p['name'] for p in parts):
            shifts[n] = e['pos']
            continue
        ents.append({'name': n, 'pos': e['pos'], 'rot': e['rot']})
    for p in parts:
        p['pos'] = shifts.get(p['name'], [0, 0, 0])
    # base-game prop meshes (model space) from the archetype lookup map_mlo made
    models = {}
    vcsv = b + '/vanilla_arch.csv'
    if os.path.exists(vcsv):
        for ln in open(vcsv, encoding='utf-8'):
            if ln.startswith('T,ydr:'):
                a = ln.rstrip().split(',')
                models.setdefault(a[1][4:], []).append([float(v) for v in a[2:11]])
    mdir = os.path.join(out, 'models')
    os.makedirs(mdir, exist_ok=True)
    mfiles = {}
    for n, t in models.items():
        np.save(os.path.join(mdir, n + '.npy'), np.array(t, np.float32).reshape(-1, 3, 3))
        mfiles[n] = os.path.join(mdir, n + '.npy').replace('\\', '/')
    # terrain around the site, local frame = world - (at.x, at.y, 0)
    world = spec.get('site', {}).get('world', [])
    terr = os.path.join(out, 'terrain.npy')
    if world:
        reg = (at['x'] - 45, at['y'] - 45, at['x'] + 45, at['y'] + 45)
        w = mapkit.World(world, region=reg)
        t = np.asarray(w.coll, float)
        keep = (np.abs(t[:, :, 0].mean(1) - at['x']) < 45) & (np.abs(t[:, :, 1].mean(1) - at['y']) < 45)
        t = t[keep] - np.array([at['x'], at['y'], 0.0])
        np.save(terr, t.astype(np.float32))
    # our own archetypes (not in the base game): their .ydr from --models / spec model_dirs / <build>/stream, newest file wins
    import render_assets as ra
    sdir = os.path.dirname(spec_path)
    dirs = [d if os.path.isabs(d) else os.path.join(sdir, d) for d in list(model_dirs or []) + list(spec.get('model_dirs') or [])]
    loose = ra.Loose([d.replace('\\', '/') for d in dirs] + [b + '/stream'])
    odir = os.path.join(out, 'own').replace('\\', '/')
    own = {}
    for n in sorted({e['name'] for e in ents}):
        if n in mfiles and not loose.model(n):
            continue
        src = loose.model(n)
        if src and src.endswith('.ydr'):
            os.makedirs(odir, exist_ok=True)
            dst = '%s/%s.ydr' % (odir, n)
            shutil.copy2(src, dst)   # Sollumz writes extracted textures beside what it imports
            for t in ('.ytd',):
                if loose.files.get(n + t):
                    shutil.copy2(loose.files[n + t], '%s/%s%s' % (odir, n, t))
            own[n] = dst
            print('own interior model %s -> %s (mtime %s)' % (n, src, time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(src)))), flush=True)
    job = {'parts': parts, 'ents': [dict(e, model=mfiles.get(e['name']), ydr=own.get(e['name']), color=color_of(e['name'])) for e in ents], 'terrain': terr if world else None,
           'at': at, 'out': out.replace('\\', '/'), 'rooms': [r for r in mlo['rooms'][1:]], 'glass': spec['shell'].get('glass', ['glass']), 'glass_tint': spec['shell'].get('glass_tint', 'fixed'),
           'views': views(spec)}
    jp = os.path.join(out, 'render_job.json')
    json.dump(job, open(jp, 'w'), indent=1)
    log = os.path.join(out, 'blender_render.log')
    with open(log, 'w', encoding='utf-8', errors='replace') as lf:
        r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1',  '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--', jp], stdout=lf, stderr=subprocess.STDOUT)
    imgs = [os.path.join(out, v['name'] + '.png') for v in job['views']]
    if r.returncode != 0 or not all(os.path.exists(i) for i in imgs):
        raise RuntimeError('render failed (exit %s), see %s' % (r.returncode, log))
    sheet = make_sheet(spec, job, imgs, gate, os.path.join(out, 'sheet.jpg'))
    stats = {}
    sp = out + '/render_stats.json'
    if os.path.exists(sp):
        stats = json.load(open(sp))
    return {'images': [i.replace('\\', '/') for i in imgs], 'sheet': sheet, 'log': log, 'entities': stats}


def views(spec):
    """Cameras in interior space (x across the facade, facade at -y, z up from the floor)."""
    lo = spec.get('view_box') or [[-7.5, -7.3, -2.3], [7.5, 5.5, 5.3]]
    return [
        {'name': 'exterior_day', 'loc': [-10.5, -14.5, 2.6], 'look': [0.8, -3.0, 2.2], 'lens': 24, 'label': 'Exterior, day: facade, sign band, plinth on the real beach ground'},
        {'name': 'interior_through_door', 'loc': [0.0, -9.2, 1.65], 'look': [0.0, 1.0, 1.25], 'lens': 22, 'label': 'Through the main door (glass doors drawn see-through): showroom, office glass behind'},
        {'name': 'interior_inside', 'loc': [6.1, -4.2, 1.7], 'look': [-3.0, 0.6, 1.1], 'lens': 18, 'label': 'Inside the showroom: turntable, lounge, desk, office window'},
        {'name': 'top_cutaway', 'loc': [0.0, -0.9, 40.0], 'look': [0.0, -0.9, 0.0], 'ortho': 17.0, 'clip_z': 2.7, 'label': 'Top cut-away at 2.7 m: rooms, walls, glass, props'},
    ]


def make_sheet(spec, job, imgs, gate, path):
    from PIL import Image, ImageDraw, ImageFont
    try:
        fb, fn = ImageFont.truetype('arialbd.ttf', 22), ImageFont.truetype('arial.ttf', 17)
    except OSError:
        fb = fn = ImageFont.load_default()
    ims = [Image.open(i).convert('RGB') for i in imgs]
    w, h = ims[0].size
    W, H = 2 * w + 30, 2 * h + 170
    sh = Image.new('RGB', (W, H), (245, 245, 242))
    d = ImageDraw.Draw(sh)
    hard = [c for c in gate['checks'] if c['level'] == 'hard']
    d.text((10, 10), '%s  MLO gate %s (%d/%d hard checks)  -  render of the map files (Blender Eevee, render lights), NOT an in-game capture' % (
        spec['name'], 'PASS' if gate['pass'] else 'FAIL', sum(c['ok'] for c in hard), len(hard)), font=fb, fill=(0, 120, 0) if gate['pass'] else (190, 0, 0))
    d.text((10, 40), 'at %.1f, %.1f, %.2f heading %.0f.  Game-only, not checked here: occlusion through portals, timecycle look, light bake, door physics, LOD.' % (
        spec['at']['x'], spec['at']['y'], spec['at']['z'], spec['at'].get('heading', 0)), font=fn, fill=(60, 60, 60))
    for k, (im, v) in enumerate(zip(ims, job['views'])):
        x, y = 10 + (k % 2) * (w + 10), 75 + (k // 2) * (h + 45)
        sh.paste(im, (x, y))
        d.text((x, y + h + 6), v['label'], font=fn, fill=(20, 20, 20))
    sh.save(path, quality=90)
    return path.replace('\\', '/')


# ---------------------------------------------------------------- Blender side

def _blender_main(jp):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
    from sollumz_bridge import SollumzBridge  # noqa: E402
    import bpy
    from mathutils import Matrix, Quaternion, Vector
    job = json.load(open(jp))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SollumzBridge.enable()
    sc = bpy.context.scene
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    try:
        sc.eevee.taa_render_samples = 48
        sc.eevee.use_shadows = True
    except AttributeError:
        pass
    sc.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
    at = job['at']
    hd = math.radians(at.get('heading', 0.0))
    B = Matrix.Translation((0, 0, at['z'])) @ Matrix.Rotation(hd, 4, 'Z')   # interior space -> local world (world - at.xy)
    root = bpy.data.objects.new('mlo', None)
    sc.collection.objects.link(root)
    root.matrix_world = B

    def mat(name, rgba, alpha=None, rough=0.6):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        bs.inputs['Base Color'].default_value = rgba[:3] + (1,) if len(rgba) == 4 else tuple(rgba) + (1,)
        bs.inputs['Roughness'].default_value = rough
        a = rgba[3] if alpha is None and len(rgba) == 4 else (alpha if alpha is not None else 1)
        if a < 1:
            bs.inputs['Alpha'].default_value = a
            for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
                try:
                    setattr(m, attr, val)
                except (AttributeError, TypeError):
                    pass
        m.use_backface_culling = True
        return m

    def mesh(name, tris, m, parent=None, mw=None):
        me = bpy.data.meshes.new(name)
        t = np.asarray(tris, float).reshape(-1, 3)
        me.from_pydata([tuple(v) for v in t], [], [(i, i + 1, i + 2) for i in range(0, len(t), 3)])
        me.validate()
        o = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o)
        o.data.materials.append(m)
        if parent:
            o.parent = parent
        if mw is not None:
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.matrix_basis = mw
        return o
    # shell parts read back through Sollumz
    imported = []
    for p in job['parts']:
        before = set(bpy.data.objects)
        d, f = os.path.split(p['ydr'])
        SollumzBridge.load(d, f)
        new = [o for o in bpy.data.objects if o not in before]
        tops = [o for o in new if o.parent is None]
        for o in tops:
            o.parent = root
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.location = Vector(p['pos'])
        for o in new:
            st = getattr(o, 'sollum_type', '')
            if st and str(st).startswith('sollumz_bound'):
                o.hide_render = True
        imported += new
    glass_mats = {}

    def glass_mat_for(m):   # spec shell "glass_tint": "texture" = mean texel of its diffuse (sRGB -> linear); default: neutral glass
        img = next((n.image for n in (m.node_tree.nodes if m.node_tree else []) if n.type == 'TEX_IMAGE' and n.image and n.image.size[0]), None)
        if job.get('glass_tint') != 'texture':
            img = None
        key = img.name if img else ''
        if key not in glass_mats:
            rgba = (0.55, 0.68, 0.72, 0.22)
            if img:
                px = np.empty(img.size[0] * img.size[1] * img.channels, np.float32)
                img.pixels.foreach_get(px)
                px = px.reshape(-1, img.channels)
                c = px[:, :3].mean(0)
                c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) if img.colorspace_settings.name == 'sRGB' else c
                rgba = tuple(float(v) for v in c) + (float(px[:, 3].mean()) if img.channels == 4 else 0.22,)
            glass_mats[key] = mat('render_glass' + ('_' + key if key else ''), rgba, rough=0.05)
        return glass_mats[key]
    nglass = 0
    for o in imported:
        if o.type != 'MESH':
            continue
        for i, m in enumerate(o.data.materials):
            if m is None:
                continue
            sp = getattr(m, 'shader_properties', None)
            fn = getattr(sp, 'filename', '') if sp else ''
            if fn.startswith('glass'):
                o.data.materials[i] = glass_mat_for(m)
                nglass += 1
            else:
                m.use_backface_culling = True
    # props
    stats = {'entities': len(job['ents']), 'vanilla_drawn': 0, 'own_drawn': 0, 'own_meshes': 0, 'own_lights': 0, 'not_drawn': []}
    templates = {}   # own archetype -> objects imported once through Sollumz; every entity gets a linked copy
    for e in job['ents']:
        q = e['rot']  # MLO entity rotation as stored (x, y, z, w), interior space
        mw = Matrix.Translation(Vector(e['pos'])) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()
        if e.get('ydr') and os.path.exists(e['ydr']):
            # our own archetype (ref): the real .ydr at the entity's room position
            if e['name'] not in templates:
                before = set(bpy.data.objects)
                d, f = os.path.split(e['ydr'])
                SollumzBridge.load(d, f)
                tpl = [o for o in bpy.data.objects if o not in before]
                for o in tpl:
                    o.hide_render = True
                    o.hide_viewport = True
                templates[e['name']] = tpl
            top = bpy.data.objects.new('own_' + e['name'], None)
            sc.collection.objects.link(top)
            top.parent = root
            top.matrix_parent_inverse = Matrix.Identity(4)
            top.matrix_basis = mw
            cp = {}
            for o in templates[e['name']]:
                c = o.copy()   # shares mesh / light data
                sc.collection.objects.link(c)
                c.hide_viewport = False
                c.hide_render = str(getattr(o, 'sollum_type', '')).startswith('sollumz_bound')
                cp[o] = c
            for o, c in cp.items():
                c.parent = cp.get(o.parent, top)
                c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
                stats['own_meshes'] += c.type == 'MESH' and not c.hide_render
                stats['own_lights'] += c.type == 'LIGHT'
            stats['own_drawn'] += 1
            continue
        if e.get('model') and os.path.exists(e['model']):
            t = np.load(e['model'])
        else:
            stats['not_drawn'].append(e['name'])
            continue
        mesh('prop_' + e['name'], t, mat('m_' + e['name'], tuple(e['color'])), root, mw)
        stats['vanilla_drawn'] += 1
    stats['not_drawn'] = sorted(set(stats['not_drawn']))
    json.dump(stats, open(os.path.join(job['out'], 'render_stats.json'), 'w'), indent=1)
    print('ENTITIES', json.dumps(stats))
    # terrain and sea
    if job.get('terrain'):
        t = np.load(job['terrain'])
        sand = mat('sand', (0.62, 0.52, 0.36, 1), rough=0.95)
        mesh('terrain', t, sand)
        sea = bpy.data.meshes.new('sea')
        sea.from_pydata([(-300, -300, 0), (300, -300, 0), (300, 300, 0), (-300, 300, 0)], [], [(0, 1, 2, 3)])
        so = bpy.data.objects.new('sea', sea)
        sc.collection.objects.link(so)
        so.data.materials.append(mat('sea', (0.08, 0.25, 0.32, 1), rough=0.15))
        so.location.z = -0.02
    # light: sun from the south-east, sky ambient, soft render lights in each room for the interior views
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sc.collection.objects.link(sun)
    sun.data.energy = 3.2
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    wd = bpy.data.worlds.new('w')
    sc.world = wd
    wd.use_nodes = True
    bg = next(n for n in wd.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.55, 0.72, 0.95, 1)
    bg.inputs['Strength'].default_value = 0.45
    for r in job['rooms']:
        lo, hi = Vector(r['bbMin']), Vector(r['bbMax'])
        L = bpy.data.lights.new('room_' + r['name'], 'AREA')
        L.shape = 'RECTANGLE'
        L.size, L.size_y = (hi.x - lo.x) * 0.8, (hi.y - lo.y) * 0.8
        L.energy = 18.0 * (hi.x - lo.x) * (hi.y - lo.y)
        L.color = (1.0, 0.95, 0.88)
        lo_ = bpy.data.objects.new('room_' + r['name'], L)
        sc.collection.objects.link(lo_)
        lo_.parent = root
        lo_.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z - 0.35)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    bpy.context.view_layer.update()
    for v in job['views']:
        loc = B @ Vector(v['loc'])
        look = B @ Vector(v['look'])
        cam.location = loc
        cam.rotation_euler = (look - loc).to_track_quat('-Z', 'Y').to_euler()
        cd = cam.data
        if v.get('ortho'):
            cd.type = 'ORTHO'
            cd.ortho_scale = 2 * v['ortho']
            cd.clip_start = max(0.1, v['loc'][2] - v.get('clip_z', 3.0))
            cd.clip_end = v['loc'][2] + 20
            sun.rotation_euler = (math.radians(20), 0, math.radians(30))
        else:
            cd.type = 'PERSP'
            cd.lens = v.get('lens', 35)
            cd.clip_start, cd.clip_end = 0.05, 600
            sun.rotation_euler = (math.radians(50), 0, math.radians(30))
        sc.render.filepath = os.path.join(job['out'], v['name'] + '.png')
        bpy.ops.render.render(write_still=True)
        print('RENDERED', v['name'])
    print('GLASS_SLOTS', nglass)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(job['out'], 'render_scene.blend'))


if __name__ == '__main__':
    if '--' in sys.argv and os.path.basename(sys.argv[0]).lower().startswith('blender'):
        _blender_main(sys.argv[sys.argv.index('--') + 1])
    elif len(sys.argv) >= 3:
        md, pos = [], []
        it = iter(sys.argv[1:])
        for x in it:
            if x == '--models':
                md.append(next(it))
            else:
                pos.append(x)
        print(json.dumps(render(pos[0], pos[1], md), indent=1))
    else:
        raise SystemExit(__doc__)
