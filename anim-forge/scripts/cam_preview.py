"""Camera shot preview on the real map: what a scripted camera (cutscene, intro, death cam) sees, rendered from
map files with posed ped stand-ins, before anyone tests it in game.

    python -I cam_preview.py spec.json

spec.json:
  {"name": "my-scene", "out": "<dir>", "world": ["<map snapshot world_live.csv>"] (optional),
   "centre": [x, y, z], "radius": 70,                    # map window around the scene (base game read by MapVanilla)
   "model_radius": 45,                                    # base-game props within this get their real model
   "size": [1280, 720], "fov_v": 42,                      # GTA SetCamFov is the vertical field of view (degrees)
   "keys": [{"label": "t=0 s", "pos": [x,y,z], "look": [x,y,z], "fov_v": 42?}, ...],
   "actors": [{"pos": [x, y, z_feet] | [x, y] (snap to ground), "heading": 180, "clip": ["<ycd.xml>", "<clip>", frame],
               "group": "win"|"lose"|..., "height": 0.0}],
   "skeleton": "<mp_m_freemode_01.yft.xml>", "mesh": ["<ydd.xml>", ...],
   "boxes": [{"name", "pos": [x,y] or [x,y,z], "size": [sx,sy,sz], "group"}],
   "lights": [{"pos": [x,y,z], "dir": [x,y,z], "color": [r,g,b], "energy": W, "angle": deg}],
   "ground_window": 6.0}                                  # like GetGroundZFor_3dCoord within 6 m of centre z, else centre z

Steps (seconds in report.json): map snapshot rows clipped to the window -> MapVanilla base game (collision +
entities) -> real models of nearby base-game props -> mapkit.World -> actors posed by FK on the real skeleton (game
clip, frame N) and dropped on the real ground -> ONE windowless Blender render per key (Eevee) -> top view with the
camera path -> sheet.jpg. Checks printed and saved in report.json: camera above ground at every key, nothing solid
between camera and look point (collision ray), every actor's feet within 0.3 m of ground, actors inside the frame.
A render of map files: no textures, approximate light, stand-in peds. Say so when you show it.
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# mapkit and MapVanilla come from the map pipeline installed beside this one
MAP = os.environ.get('MAP_SCRIPTS') or os.path.join(HERE, '..', '..', 'map-forge', 'pipeline', 'scripts')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(MAP))
import animkit as k  # noqa: E402
try:
    import mapkit  # noqa: E402
except ImportError:
    mapkit = None    # the helpers below work without it; main() says what is missing
from anim_preview import load_mesh, world_mats  # noqa: E402

from paths import BLENDER  # noqa: E402
GROUP_COL = {'win': (0.95, 0.62, 0.12), 'lose': (0.25, 0.55, 0.95), 'prop': (0.80, 0.80, 0.78), 'car': (0.85, 0.15, 0.15)}


def clip_world(csv_in, csv_out, region, pad=150):
    """Rows of a (big) world dump that can touch region: entities, ybn triangles and primitives inside, and the
    model triangles and archetypes of the entities kept. Two passes over the file, nothing loaded whole."""
    x0, y0, x1, y1 = region[0] - pad, region[1] - pad, region[2] + pad, region[3] + pad
    keep_hash = set()
    with open(csv_in, encoding='utf-8', errors='replace') as f:
        for ln in f:
            if ln.startswith('E,'):
                p = ln.split(',')
                if x0 <= float(p[3]) <= x1 and y0 <= float(p[4]) <= y1:
                    keep_hash.add(int(p[2]) & 0xffffffff)
    n = 0
    with open(csv_in, encoding='utf-8', errors='replace') as f, open(csv_out, 'w', encoding='utf-8') as o:
        for ln in f:
            kind = ln[:2]
            keep = False
            if kind in ('A,', 'M,', 'D,'):
                keep = True
            elif kind == 'E,':
                p = ln.split(',')
                keep = x0 <= float(p[3]) <= x1 and y0 <= float(p[4]) <= y1
            elif kind in ('T,', 'X,'):
                p = ln.split(',', 11)
                tag = p[1]
                if tag.startswith('ybn:'):
                    xs = [float(p[i]) for i in ((2, 5, 8) if kind == 'T,' else (2, 5))]
                    ys = [float(p[i]) for i in ((3, 6, 9) if kind == 'T,' else (3, 6))]
                    keep = max(xs) >= x0 and min(xs) <= x1 and max(ys) >= y0 and min(ys) <= y1
                else:
                    name = tag.split(':', 1)[1].split('@')[0]
                    keep = (mapkit.joaat(name) & 0xffffffff) in keep_hash
            if keep:
                o.write(ln)
                n += 1
    return n


def ground_z(tris, x, y, below, fallback):
    """Highest walkable surface under (x, y) that is not above `below`; fallback when none."""
    if not len(tris):
        return fallback
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    v0, v1 = b - a, c - a
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    ok = np.abs(den) > 1e-9
    px, py = x - a[:, 0], y - a[:, 1]
    with np.errstate(divide='ignore', invalid='ignore'):
        u = (px * v1[:, 1] - v1[:, 0] * py) / den
        v = (v0[:, 0] * py - px * v0[:, 1]) / den
    ins = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    z = a[:, 2] + u * v0[:, 2] + v * v1[:, 2]
    z = z[ins & (z <= below)]
    return float(z.max()) if len(z) else fallback


def segment_hits(tris, p, q):
    """Distance along p->q to the first collision triangle crossed (Moller-Trumbore), or None."""
    d = np.asarray(q, float) - np.asarray(p, float)
    L = np.linalg.norm(d)
    d = d / L
    e1, e2 = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
    h = np.cross(d, e2)
    a = np.einsum('ij,ij->i', e1, h)
    ok = np.abs(a) > 1e-9
    f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
    s = np.asarray(p, float) - tris[:, 0]
    u = f * np.einsum('ij,ij->i', s, h)
    qv = np.cross(s, e1)
    v = f * (qv @ d)
    t = f * np.einsum('ij,ij->i', e2, qv)
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0.05) & (t < L - 0.05)
    return float(t[hit].min()) if hit.any() else None


def posed_ped(bones, parts, ycd_xml, clip, frame, cache):
    """World-space triangles of the stand-in ped mesh in the clip's frame, ped origin at 0, facing +Y."""
    key = (ycd_xml, clip, frame)
    if key in cache:
        return cache[key]
    tags = {b['tag'] for b in bones}
    tracks = None
    if ycd_xml:
        y = k.read_ycd_xml(ycd_xml)
        c = k.find_clip(y, clip)
        if c is None:
            raise SystemExit('clip %s not in %s' % (clip, ycd_xml))
        v = k.clip_view(y, c, tags)
        tracks = v['tracks']
        frame = min(frame, v['frames'] - 1)
    if tracks is None or (0, 1) not in tracks:   # no root track: face +Y like game clips do
        tracks = dict(tracks or {})
        tracks[(0, 1)] = np.tile([0.0, 0, 0, 1], (frame + 1, 1))
    S = world_mats(bones, tracks, frame) @ np.linalg.inv(world_mats(bones, None, 0))
    out = []
    for p in parts:
        Ph = np.c_[p['P'], np.ones(len(p['P']))]
        V = np.zeros((len(p['P']), 3))
        for j in range(4):
            V += p['W'][:, j:j + 1] * np.einsum('nij,nj->ni', S[p['I'][:, j]], Ph)[:, :3]
        out.append(V[p['T']])
    tris = np.concatenate(out)
    cache[key] = tris
    return tris


BLENDER_SCRIPT = r'''
import bpy, json, math, sys
import numpy as np
from mathutils import Vector
job = json.load(open(sys.argv[sys.argv.index('--') + 1]))
data = np.load(job['npz'])
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'BLENDER_WORKBENCH'):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
try:
    sc.view_settings.view_transform = 'Standard'
except Exception:
    pass
W, H = job['size']
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100

def mesh_obj(name, tris, col=None, cols=None):
    n = len(tris)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * 3)
    me.vertices.foreach_set('co', tris.astype(np.float32).reshape(-1))
    me.loops.add(n * 3)
    me.loops.foreach_set('vertex_index', np.arange(n * 3, dtype=np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set('loop_start', np.arange(0, n * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = 0.85
    if cols is not None:
        a = me.color_attributes.new('col', 'FLOAT_COLOR', 'CORNER')
        c4 = np.ones((n, 3, 4), np.float32)
        c4[:, :, :3] = cols[:, None, :]
        a.data.foreach_set('color', c4.reshape(-1))
        at = m.node_tree.nodes.new('ShaderNodeAttribute')
        at.attribute_name = 'col'
        m.node_tree.links.new(at.outputs['Color'], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = (*col, 1)
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o

for name in job['layers']:
    t = data[name]
    if not len(t):
        continue
    if name + '_col' in data.files:
        mesh_obj(name, t, cols=data[name + '_col'])
    else:
        mesh_obj(name, t, col=job['colors'][name])
w = bpy.data.worlds.new('w')
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs['Color'].default_value = (0.55, 0.65, 0.80, 1)
bg.inputs['Strength'].default_value = 0.7
sc.world = w
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sc.collection.objects.link(sun)
sun.data.energy = 2.2
sun.rotation_euler = (-Vector((-0.5, -0.35, 0.8))).to_track_quat('-Z', 'Y').to_euler()
for i, L in enumerate(job['lights']):
    s = bpy.data.objects.new('spot%d' % i, bpy.data.lights.new('spot%d' % i, 'SPOT'))
    sc.collection.objects.link(s)
    s.location = L['pos']
    s.rotation_euler = Vector(L['dir']).to_track_quat('-Z', 'Y').to_euler()
    s.data.color = [c / 255.0 for c in L['color']]
    s.data.energy = L.get('energy', 3000)
    s.data.spot_size = math.radians(L.get('angle', 60))
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.sensor_fit = 'VERTICAL'
cam.data.clip_start, cam.data.clip_end = 0.1, 3000
for kk in job['keys']:
    cam.data.angle_y = math.radians(kk['fov_v'])
    cam.location = kk['pos']
    cam.rotation_euler = (Vector(kk['look']) - Vector(kk['pos'])).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = kk['out']
    bpy.ops.render.render(write_still=True)
    print('CAMKEY_OK', kk['out'], flush=True)
'''


def project(pt, key, size):
    """Pixel of a world point in a key's camera (pinhole, vertical fov) or None when behind."""
    pos, look = np.asarray(key['pos'], float), np.asarray(key['look'], float)
    fwd = look - pos
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    d = np.asarray(pt, float) - pos
    z = d @ fwd
    if z <= 0.1:
        return None
    f = (size[1] / 2) / math.tan(math.radians(key['fov_v']) / 2)
    return (size[0] / 2 + f * (d @ right) / z, size[1] / 2 - f * (d @ up) / z)


def top_view(coll, mesh, ents, keys, centre, half, path, size=720):
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (size, size), (24, 26, 30))
    d = ImageDraw.Draw(img)
    s = size / (2 * half)

    def px(x, y):
        return ((x - centre[0] + half) * s, (centre[1] + half - y) * s)
    for tris, base in ((coll, 70), (mesh, 120)):
        if not len(tris):
            continue
        zc = tris[:, :, 2].mean(1)
        order = np.argsort(zc)
        lo, hi = np.percentile(zc, 2), np.percentile(zc, 98) + 1e-6
        for i in order:
            t = tris[i]
            g = int(base + 90 * min(1, max(0, (zc[i] - lo) / (hi - lo))))
            d.polygon([px(*v[:2]) for v in t], fill=(g, g, g))
    for e in ents:
        x, y = e['pos'][:2]
        c = tuple(int(255 * v) for v in GROUP_COL.get(e['group'], (1, 1, 1)))
        d.ellipse([px(x, y)[0] - 3, px(x, y)[1] - 3, px(x, y)[0] + 3, px(x, y)[1] + 3], fill=c)
    pts = [px(*kk['pos'][:2]) for kk in keys]
    if len(pts) > 1:
        d.line(pts, fill=(255, 80, 80), width=3)
    for kk, p in zip(keys, pts):
        lk = px(*kk['look'][:2])
        d.line([p, lk], fill=(255, 160, 160), width=1)
        d.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], outline=(255, 80, 80), width=2)
    d.text((8, 6), 'top view, north up, %d m wide; red = camera path, dots = actors' % (2 * half), fill=(230, 230, 230))
    img.save(path)


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ('-h', '--help'):
        sys.exit(__doc__)
    if mapkit is None:
        sys.exit('map-forge scripts not found in %s; set MAP_SCRIPTS' % MAP)
    spec = json.load(open(sys.argv[1], encoding='utf-8'))
    out = spec['out']
    os.makedirs(out, exist_ok=True)
    T, checks = {}, []
    cx, cy, cz = spec['centre']
    r = spec.get('radius', 70)
    region = (cx - r, cy - r, cx + r, cy + r)
    tmp = tempfile.mkdtemp(prefix='cam_preview_')
    worlds = []

    t = time.time()
    served = set()
    for w in spec.get('world', []):
        cw = os.path.join(out, 'world_clip.csv')
        n = clip_world(w, cw, region)
        worlds.append(cw)
        with open(cw, encoding='utf-8') as f:
            for line in f:
                kk, tag = line.split(',', 2)[:2]
                if kk in ('T', 'X') and tag.startswith('ybn:'):
                    served.add(tag[4:].split('@')[0])
                elif kk == 'M':
                    served.add(tag)
        print('map snapshot %s -> %d rows near the scene' % (w, n))
    T['snapshot'] = round(time.time() - t, 1)

    t = time.time()
    vcsv = os.path.join(out, 'vanilla.csv')
    print('vanilla: ' + mapkit.vanilla([region], vcsv, served, []))
    worlds.append(vcsv)
    rows = mapkit.read_rows(worlds)
    names = {int(a[2]) & 0xffffffff: a[3] for a in rows.get('A', [])}
    have = {ln.split(',', 2)[1][4:] for w in worlds for ln in open(w, encoding='utf-8') if ln.startswith('T,ydr:')}
    mr = spec.get('model_radius', 45)
    near = set()
    for e in rows.get('E', []):
        n = names.get(int(e[2]) & 0xffffffff)
        if n and n.lower() not in have and math.hypot(float(e[3]) - cx, float(e[4]) - cy) < mr:
            near.add(n.lower())
    if near:
        mcsv = os.path.join(out, 'vanilla_models.csv')
        print('models: ' + mapkit.vanilla([(-30000, -30000, -29999, -29999)], mcsv, (), sorted(near), entities=False))
        worlds.append(mcsv)
    T['vanilla'] = round(time.time() - t, 1)

    t = time.time()
    world = mapkit.World(worlds, region=region)
    coll, mesh = world.coll, world.mesh
    win = lambda tr: tr[(np.abs(tr[:, :, 0].mean(1) - cx) < r) & (np.abs(tr[:, :, 1].mean(1) - cy) < r)] if len(tr) else tr  # noqa: E731
    coll, mesh = win(coll), win(mesh)
    T['world'] = round(time.time() - t, 1)
    print('world: %d collision, %d mesh triangles in the window' % (len(coll), len(mesh)))

    t = time.time()
    bones = k.read_skeleton_xml(spec['skeleton'])
    parts = [p for m in spec.get('mesh', []) for p in load_mesh(m, 'DrawableModelsMed') or load_mesh(m)]
    cache, layers, colors, arrays, ents = {}, [], {}, {}, []
    gw = spec.get('ground_window', 6.0)
    by_group = {}
    for a in spec.get('actors', []):
        x, y = a['pos'][:2]
        gz = ground_z(coll, x, y, cz + gw, cz)
        if abs(gz - cz) > gw:
            gz = cz
        zf = (a['pos'][2] if len(a['pos']) > 2 else gz) + a.get('height', 0.0)
        ycd, clip, frame = (a.get('clip') or [None, None, 0])
        tr = posed_ped(bones, parts, ycd, clip, int(frame), cache).copy()
        feet = tr[:, :, 2].min()
        h = math.radians(a.get('heading', 0.0))
        Rz = np.array([[math.cos(h), -math.sin(h), 0], [math.sin(h), math.cos(h), 0], [0, 0, 1]])
        tr = tr @ Rz.T + np.array([x, y, zf - feet])
        by_group.setdefault(a.get('group', 'win'), []).append(tr)
        ents.append({'pos': [x, y, zf], 'group': a.get('group', 'win'), 'ground': gz, 'top': zf - feet + tr[:, :, 2].max() - zf + feet})
    for b in spec.get('boxes', []):
        x, y = b['pos'][:2]
        gz = b['pos'][2] if len(b['pos']) > 2 else ground_z(coll, x, y, cz + gw, cz)
        sx, sy, sz = b['size']
        tr = np.array(mapkit.box_tris((x - sx / 2, y - sy / 2, gz), (x + sx / 2, y + sy / 2, gz + sz)), float)
        by_group.setdefault(b.get('group', 'prop'), []).append(tr)
    for g, lst in by_group.items():
        arrays['act_' + g] = np.concatenate(lst).astype(np.float32)
        layers.append('act_' + g)
        colors['act_' + g] = [c ** 2.2 for c in GROUP_COL.get(g, (1, 1, 1))]
    T['actors'] = round(time.time() - t, 1)

    def shade(tris, dim):
        if not len(tris):
            return np.zeros((0, 3), np.float32)
        z = tris[:, :, 2].mean(1)
        lo, hi = np.percentile(z, 2), np.percentile(z, 98) + 1e-6
        g = 0.45 + 0.4 * np.clip((z - lo) / (hi - lo), 0, 1)
        return (np.stack([g * 0.98, g * 0.95, g * 0.88], 1) ** 2.2 * dim).astype(np.float32)
    c2 = coll.copy()
    if len(c2):
        c2[:, :, 2] -= 0.03
    arrays.update({'coll': c2.astype(np.float32), 'coll_col': shade(coll, 0.75), 'mesh': mesh.astype(np.float32), 'mesh_col': shade(mesh, 1.0)})
    layers = ['coll', 'mesh'] + layers

    # checks
    size = spec.get('size', [1280, 720])
    keys = []
    for i, kk in enumerate(spec['keys']):
        kk = dict(kk)
        kk.setdefault('fov_v', spec.get('fov_v', 42))
        kk['out'] = os.path.join(out, 'key%d.png' % i).replace('\\', '/')
        keys.append(kk)
        gz = ground_z(np.concatenate([coll, mesh]) if len(mesh) else coll, kk['pos'][0], kk['pos'][1], 1e9, None)
        above = None if gz is None else kk['pos'][2] - gz
        checks.append({'check': '%s camera above the ground' % kk['label'], 'ok': above is None or above > 0.5,
                       'value': None if above is None else round(above, 2)})
        blk = segment_hits(np.concatenate([coll, mesh]) if len(mesh) else coll, kk['pos'], kk['look'])
        checks.append({'check': '%s nothing solid between camera and look point' % kk['label'], 'ok': blk is None,
                       'value': None if blk is None else round(blk, 2)})
        inside = 0
        for e in ents:
            p = project(e['pos'], kk, size)
            inside += bool(p and 0 <= p[0] <= size[0] and 0 <= p[1] <= size[1])
        checks.append({'check': '%s actors in frame' % kk['label'], 'ok': inside == len(ents), 'value': '%d/%d' % (inside, len(ents))})
    # each actor's body box (0.7 x 0.7 m, from 0.25 m above its feet to 1.8 m) must not cut map objects or walls
    clutter = []
    allw = np.concatenate([coll, mesh]) if len(mesh) else coll
    for i, e in enumerate(ents):
        c = np.array([e['pos'][0], e['pos'][1], e['pos'][2] + 1.025])
        n = int(mapkit.tri_obb_hits(allw, c, np.eye(3), (0.35, 0.35, 0.775)).sum()) if len(allw) else 0
        if n:
            clutter.append('%d (%s, %d tris)' % (i, e['group'], n))
    checks.append({'check': 'actors clear of map objects and walls', 'ok': not clutter,
                   'value': ('%d/%d blocked: ' % (len(clutter), len(ents)) + ', '.join(clutter[:6])) if clutter else None})
    if ents:
        gs = [e['ground'] for e in ents]
        checks.append({'check': 'ground under the group is level (spread <= 0.3 m)', 'ok': max(gs) - min(gs) <= 0.3,
                       'value': round(max(gs) - min(gs), 2)})
    off = [round(e['pos'][2] - e['ground'], 2) for e in ents if abs(e['pos'][2] - e['ground']) > 0.3 + 0.25]
    checks.append({'check': 'actors stand on the real ground (scene z vs ground under them)', 'ok': not off,
                   'value': 'scene centre z %.2f, ground under actors %.2f..%.2f' % (
                       cz, min(e['ground'] for e in ents), max(e['ground'] for e in ents)) if ents else 'no actors'})

    t = time.time()
    npz = os.path.join(tmp, 'geom.npz')
    np.savez(npz, **arrays)
    job = os.path.join(tmp, 'job.json')
    json.dump({'npz': npz, 'size': size, 'layers': layers, 'colors': colors, 'lights': spec.get('lights', []), 'keys': keys}, open(job, 'w'))
    sp = os.path.join(tmp, 'render.py')
    open(sp, 'w', encoding='utf-8').write(BLENDER_SCRIPT)
    p = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', sp, '--', job], capture_output=True, text=True, timeout=1200)
    okk = [ln for ln in p.stdout.splitlines() if ln.startswith('CAMKEY_OK')]
    if len(okk) != len(keys):
        print(p.stdout[-1500:], p.stderr[-1500:])
        raise SystemExit('Blender rendered %d of %d keys' % (len(okk), len(keys)))
    T['blender'] = round(time.time() - t, 1)

    t = time.time()
    half = spec.get('top_half', 35)
    top_view(coll, mesh, ents, keys, (cx, cy), half, os.path.join(out, 'top.png'))
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
        big = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 20)
    except OSError:
        font = big = ImageFont.load_default()
    tw = 520
    th = int(tw * size[1] / size[0])
    cols = max(1, len(keys))
    W = tw * cols + 380
    lines = ['%s %s%s' % ('PASS' if c['ok'] else 'WARN', c['check'], '' if c['value'] is None else ' (%s)' % c['value']) for c in checks]
    H = 70 + th + 22 * (len(lines) + 3)
    sheet = Image.new('RGB', (W, max(H, 70 + 360 + 40)), (22, 24, 28))
    d = ImageDraw.Draw(sheet)
    d.text((10, 8), spec.get('title', spec['name']), fill=(240, 240, 240), font=big)
    d.text((10, 36), 'Render of map files (collision + base-game models), stand-in peds, approximate light: not a game capture',
           fill=(240, 190, 110), font=font)
    for i, kk in enumerate(keys):
        im = Image.open(kk['out']).convert('RGB').resize((tw, th))
        sheet.paste(im, (i * tw, 70))
        d.text((i * tw + 8, 74), '%s  fov %.0f' % (kk['label'], kk['fov_v']), fill=(255, 255, 255), font=font)
    top = Image.open(os.path.join(out, 'top.png')).resize((360, 360))
    sheet.paste(top, (tw * cols + 10, 70))
    y = 70 + th + 10
    for ln in lines + ['seconds: ' + json.dumps(T)]:
        d.text((10, y), ln, fill=(150, 220, 150) if ln.startswith('PASS') else (240, 190, 110) if ln.startswith('WARN') else (200, 200, 200), font=font)
        y += 22
    sheet.save(os.path.join(out, 'sheet.jpg'), quality=90)
    T['sheet'] = round(time.time() - t, 1)
    rep = {'spec': os.path.abspath(sys.argv[1]), 'seconds': T, 'checks': checks, 'keys': keys, 'near_models': len(near)}
    json.dump(rep, open(os.path.join(out, 'report.json'), 'w'), indent=1)
    for ln in lines:
        print(ln)
    print('SHEET', os.path.join(out, 'sheet.jpg'), json.dumps(T))


if __name__ == '__main__':
    main()
