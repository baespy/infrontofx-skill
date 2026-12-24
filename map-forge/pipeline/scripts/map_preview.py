"""Map preview renders (ref): top view + Blender oblique view + one sheet, built from map files only.

    python -I map_preview.py <placements.json> <out_dir>
    python -I map_preview.py --out-root <dir> <placements_a.json> <placements_b.json> ... [--sheets N]
    python -I map_preview.py --batch <batch.json> [--sheets N]     batch.json: {"items": [{"spec": "<placements.json>", "out": "<dir>"}, ...]}

Batch mode (also `run_batch(items, world=None, limit=None)` for map_build): the World CSVs are read once per distinct
(world, region), the top views of every cluster are drawn in a process pool while ONE Blender run (`-b --factory-startup`)
renders every cluster's oblique.png, clearing the scene between clusters. A cluster that fails does not stop the others.

placements.json (written by map_build.py):
    {"name": "ez_x", "world": ["<world.csv>"], "region": [x0, y0, x1, y1],
     "site": {"cx": -330, "cy": -930, "half": 30, "base_z": 29.2},
     "entities": [{"id", "archetype", "pos": [x,y,z], "q": [x,y,z,w] (world orientation), "bbmin", "bbmax",
                   "ydr": "<path or null>", "status": "ok" | "fail", "note": "text"}]}

Writes top_before.png, top.png (orthographic, north up, height- and light-shaded, entities as oriented footprints),
oblique.png (real Blender render: `blender -b`, Eevee, sun; entities as their ydr mesh, or bbox when there is no ydr),
sheet.jpg (before | after | oblique, title, legend, fixed "render, not an in-game capture" label) and preview.json.
These are renders of the map files, never in-game captures. Blender: env BLENDER or the default install path.
If Blender fails, the top views and sheet are still written (oblique panel says so) and preview.json has "oblique": null.
"""
import json
import math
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

BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
FONT = 'C:/Windows/Fonts/leelawui.ttf'
FONT_B = 'C:/Windows/Fonts/leelauib.ttf'
OK_COL = (255, 140, 20)
FAIL_COL = (235, 40, 40)
BG = (12, 16, 22)
LIGHT = np.array([-0.45, 0.35, 0.82])
LIGHT /= np.linalg.norm(LIGHT)
OBLIQUE_SIZE = (1400, 900)
LABEL = 'ภาพ render จากไฟล์แมพ ไม่ใช่ภาพในเกม / render of map files, not an in-game capture'


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


# ---------------------------------------------------------------- geometry helpers

def normals(t):
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def window_filter(t, cx, cy, half, zlo, zhi):
    lo, hi = t.min(1), t.max(1)
    k = (hi[:, 0] >= cx - half) & (lo[:, 0] <= cx + half) & (hi[:, 1] >= cy - half) & (lo[:, 1] <= cy + half)
    k &= (lo[:, 2] <= zhi) & (hi[:, 2] >= zlo)
    return t[k]


def tri_colors(t, base):
    """Per-triangle RGB (0-255 float): height relative to base_z and a simple light term."""
    lit = np.abs(normals(t) @ LIGHT)
    rel = np.clip(t[:, :, 2].max(1) - base, -2.0, 12.0)
    k = np.clip(rel / 7.0, 0, 1)[:, None]
    ground = np.array([76.0, 86.0, 102.0])
    high = np.array([232.0, 232.0, 214.0])
    mid = np.array([122.0, 130.0, 142.0])
    col = np.where((rel < 0.35)[:, None], ground, mid + (high - mid) * k)
    return np.clip(col * (0.42 + 0.62 * lit)[:, None], 0, 255)


def hull(pts):
    pts = sorted(set(map(tuple, np.round(pts, 4))))
    if len(pts) < 3:
        return pts

    def half_hull(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    lo, up = half_hull(pts), half_hull(pts[::-1])
    return lo[:-1] + up[:-1]


# ---------------------------------------------------------------- entities

def load_entities(spec, tmp, cache=None):
    """Each entity gets world triangles (n,3,3) and its oriented footprint polygon. `cache` can be shared by a batch."""
    cache = {} if cache is None else cache
    out = []
    for e in spec.get('entities', []):
        R = mapkit.rot_matrix(e['q'])
        pos = np.asarray(e['pos'], float)
        bbmin, bbmax = e.get('bbmin'), e.get('bbmax')
        tris, src = None, 'bbox'
        ydr = e.get('ydr')
        if ydr and os.path.exists(ydr):
            try:
                if ydr not in cache:
                    csv = os.path.join(tmp, 'ydr%d.csv' % len(cache))  # tmp is shared, len(cache) only grows
                    mapkit.dump([ydr], csv)
                    rows = mapkit.read_rows([csv])
                    t = np.array([list(map(float, p[2:11])) for p in rows.get('T', [])], float).reshape(-1, 3, 3)
                    d = rows.get('D', [])
                    cache[ydr] = (t, (tuple(map(float, d[0][2:5])), tuple(map(float, d[0][5:8]))) if d else None)
                t, dbb = cache[ydr]
                if len(t):
                    tris, src = t @ R.T + pos, 'ydr'
                if dbb and not bbmin:
                    bbmin, bbmax = dbb
            except Exception as ex:  # noqa: BLE001 - a bad ydr must not stop the preview
                print('ydr dump failed for', e.get('id'), ex)
        mc = e.get('model_csv')  # model rows "T,ydr:<archetype>,..." in a dump (MapVanilla writes base-game models there)
        if tris is None and mc and os.path.exists(mc):
            key = 'T,ydr:' + e['archetype'].lower() + ','
            if (mc, key) not in cache:
                with open(mc, encoding='utf-8') as f:
                    rows = [list(map(float, ln.rstrip().split(',')[2:11])) for ln in f if ln.startswith(key)]
                cache[(mc, key)] = np.array(rows, float).reshape(-1, 3, 3)
            t = cache[(mc, key)]
            if len(t):
                tris, src = t @ R.T + pos, 'model'
        if not bbmin:
            bbmin, bbmax = (-0.5, -0.5, 0), (0.5, 0.5, 1.0)
        corners = mapkit.box_corners(bbmin, bbmax, pos, e['q'])
        if tris is None:
            lo, hi = np.asarray(bbmin, float), np.asarray(bbmax, float)
            boxes = np.array(mapkit.box_tris(lo, hi), float)  # model space box, rotated with the entity
            tris = boxes @ R.T + pos
        out.append({'id': e['id'], 'status': e.get('status', 'ok'), 'note': e.get('note', ''), 'tris': tris, 'src': src,
                    'footprint': hull(corners[:, :2]), 'pos': pos, 'q': list(e['q']), 'ydr': ydr, 'archetype': e.get('archetype', '')})
    return out


# ---------------------------------------------------------------- top view

def render_top(coll, mesh, site, ents, size=1000, ss=2):
    cx, cy, half, base = site['cx'], site['cy'], site['half'], site['base_z']
    S = size * ss
    s = S / (2 * half)
    im = Image.new('RGB', (S, S), BG)
    d = ImageDraw.Draw(im)

    def to(x, y):
        return (x - (cx - half)) * s, ((cy + half) - y) * s

    for tris, faint in ((coll, True), (mesh, False)):
        t = window_filter(tris, cx, cy, half, base - 12, base + 25)
        if not len(t):
            continue
        col = tri_colors(t, base)
        if faint:
            col = col * 0.45 + np.array(BG) * 0.55
        order = np.argsort(t[:, :, 2].max(1))
        for i in order:
            d.polygon([to(p[0], p[1]) for p in t[i]], fill=tuple(int(c) for c in col[i]))
    if ents:
        ov = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        f = font(20 * ss, True)
        for e in ents:
            c = FAIL_COL if e['status'] == 'fail' else OK_COL
            poly = [to(x, y) for x, y in e['footprint']]
            od.polygon(poly, fill=c + (205,), outline=c + (255,))
            px, py = to(e['pos'][0], e['pos'][1])
            r = 1.8 * s
            od.ellipse([px - r, py - r, px + r, py + r], outline=c + (255,), width=3 * ss)
            od.text((px + r + 4 * ss, py - r - 2 * ss), e['id'] + (' (fail)' if e['status'] == 'fail' else ''), font=f, fill=c + (255,),
                    stroke_width=2 * ss, stroke_fill=(0, 0, 0, 255), anchor='lb')
        im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
        d = ImageDraw.Draw(im)
    # 10 m scale bar and north mark
    x0, y0 = 24 * ss, S - 28 * ss
    d.rectangle([x0 - 4 * ss, y0 - 24 * ss, x0 + 10 * s + 4 * ss, y0 + 10 * ss], fill=(0, 0, 0))
    d.line([x0, y0, x0 + 10 * s, y0], fill=(255, 255, 255), width=3 * ss)
    for xx in (x0, x0 + 10 * s):
        d.line([xx, y0 - 5 * ss, xx, y0 + 5 * ss], fill=(255, 255, 255), width=2 * ss)
    d.text((x0 + 5 * s, y0 - 7 * ss), '10 m', font=font(15 * ss, True), fill=(255, 255, 255), anchor='mb')
    nx, ny = S - 40 * ss, 62 * ss
    d.polygon([(nx, ny - 34 * ss), (nx - 10 * ss, ny), (nx + 10 * ss, ny)], fill=(255, 255, 255))
    d.text((nx, ny + 4 * ss), 'N', font=font(18 * ss, True), fill=(255, 255, 255), anchor='mt')
    return im.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- Blender oblique

# One Blender process renders every cluster: argv after `--` is a manifest json [{"npz", "meta", "out"}, ...].
BLENDER_SRC = r"""
import json, math, sys, time
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

args = sys.argv[sys.argv.index('--') + 1:]
jobs = json.load(open(args[0]))
sc = bpy.context.scene

def mesh_obj(name, tris, cols):
    n = len(tris)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * 3)
    me.vertices.foreach_set('co', tris.astype(np.float32).reshape(-1))
    me.loops.add(n * 3)
    me.loops.foreach_set('vertex_index', np.arange(n * 3, dtype=np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set('loop_start', np.arange(0, n * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    if cols is not None:
        a = me.color_attributes.new('col', 'FLOAT_COLOR', 'CORNER')
        c4 = np.ones((n, 3, 4), np.float32)
        c4[:, :, :3] = cols[:, None, :]
        a.data.foreach_set('color', c4.reshape(-1))
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o

def material(name, color=None, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Roughness'].default_value = 0.9
    if color is None:
        at = m.node_tree.nodes.new('ShaderNodeAttribute')
        at.attribute_name = 'col'
        at.attribute_type = 'GEOMETRY'
        m.node_tree.links.new(at.outputs['Color'], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = (*color, 1)
        if emit:
            b.inputs['Emission Color'].default_value = (*color, 1)
            b.inputs['Emission Strength'].default_value = emit
    return m

def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.worlds):
        for d in list(coll):
            coll.remove(d)

# engine, colour handling: set once
for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'BLENDER_WORKBENCH'):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
try:
    sc.eevee.taa_render_samples = __SAMPLES__
except Exception:
    pass
try:
    sc.view_settings.view_transform = 'Standard'
except Exception:
    pass
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'

def render_one(job):
    data = np.load(job['npz'], allow_pickle=True)
    meta = json.load(open(job['meta']))
    W, H = meta['size']
    clear()
    # cutaway (ref): world triangles that stand above the ground band and are nearer the camera than the new
    # entities hide them (the casino forecourt view was half a grey zone wall and palm trunks): drop them
    fx_, fy_, fz_ = meta['focus']
    az_, el_ = math.radians(meta.get('azimuth', 202.5)), math.radians(meta.get('elevation', 45.0))
    tv_ = (18.0 / meta.get('lens', 40.0)) * H / max(W, H)
    cam_p = np.array([fx_, fy_, fz_]) + np.array([math.sin(az_) * math.cos(el_), math.cos(az_) * math.cos(el_), math.sin(el_)]) * (meta['frame'] / tv_)
    near = float(np.linalg.norm(cam_p - np.array([fx_, fy_, fz_]))) - meta['frame']

    def cut(t, col):
        if not len(t):
            return t, col
        c = t.mean(1)
        keep = (np.linalg.norm(c - cam_p, axis=1) > near) | (t[:, :, 2].max(1) < fz_ + 0.5)
        return t[keep], (col[keep] if col is not None and len(col) else col)
    coll_t, coll_c = cut(data['coll'], data['coll_col'])
    mesh_t, mesh_c = cut(data['mesh'], data['mesh_col'])
    g = mesh_obj('ground_coll', coll_t, coll_c)
    g.data.materials.append(material('ground_coll'))
    if len(mesh_t):
        m = mesh_obj('world_mesh', mesh_t, mesh_c)
        m.data.materials.append(material('world_mesh'))
    libs = {}
    for i, e in enumerate(meta['entities']):
        if e.get('blend'):
            try:
                key = (e['blend'], e['obj'])
                if key not in libs:
                    with bpy.data.libraries.load(e['blend'], link=False) as (src, dst):
                        dst.objects = [n for n in src.objects if n == e['obj']]
                    libs[key] = dst.objects[0]
                    for img in bpy.data.images:   # textures saved next to the build: make paths absolute
                        img.filepath = bpy.path.abspath(img.filepath, library=img.library)
                base_o = libs[key]
                o = base_o.copy()
                sc.collection.objects.link(o)
                x, y, z, w_ = e['q']
                o.matrix_world = Matrix.Translation(e['pos']) @ Quaternion((w_, x, y, z)).to_matrix().to_4x4()
                continue
            except Exception as ex:  # noqa: BLE001 - fall back to the plain shape
                print('textured model failed', e['id'], repr(ex)[:200], flush=True)
        o = mesh_obj('ent_' + e['id'], data['ent%d' % i], None)
        col = (0.95, 0.38, 0.03) if e['status'] != 'fail' else (0.9, 0.04, 0.04)
        o.data.materials.append(material('ent%d' % i, col, 0.35))
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.filepath = job['out']
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.42, 0.50, 0.62, 1)
    bg.inputs['Strength'].default_value = 0.6
    sc.world = w
    # sun from the south-west, camera from the south-south-west looking down
    fx, fy, fz = meta['focus']
    F = meta['frame']
    az = math.radians(meta.get('azimuth', 202.5))          # compass bearing the camera sits at (180 = due south)
    el = math.radians(meta.get('elevation', 45.0))
    tan_v = (18.0 / meta.get('lens', 40.0)) * H / max(W, H)
    dist = F / tan_v
    cam_off = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))) * dist
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = meta.get('lens', 40.0)
    cam.data.clip_start = 1.0
    cam.data.clip_end = 2000.0
    tgt = Vector((fx, fy, fz))
    cam.location = tgt + cam_off
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sc.collection.objects.link(sun)
    sun.data.energy = 3.0
    sun.data.angle = math.radians(2.0)
    sdir = Vector((-0.55, -0.35, 0.75))   # direction towards the sun
    sun.rotation_euler = (-sdir).to_track_quat('-Z', 'Y').to_euler()
    bpy.ops.render.render(write_still=True)

for i, job in enumerate(jobs):
    t = time.time()
    try:
        render_one(job)
        print('CLUSTER_OK %d %.2f' % (i, time.time() - t), flush=True)
    except Exception as ex:
        print('CLUSTER_FAIL %d %s' % (i, repr(ex)[:400]), flush=True)
"""
SAMPLES = 32


def prepare_geom(coll, mesh, site, base):
    """Window the world triangles once for a cluster; the top views and Blender both use these small arrays."""
    cx, cy, half = site['cx'], site['cy'], site['half']
    zr = (base - 12, base + 25)
    c = window_filter(coll, cx, cy, half + 45, *zr)
    me = window_filter(mesh, cx, cy, half + 15, *zr)
    return c, me


def write_oblique_inputs(c, me, site, ents, base, dirpath):
    """geom.npz + meta.json for one cluster (what the single Blender run reads)."""
    half = site['half']
    c = c.copy()
    c[:, :, 2] -= 0.04  # keep collision under co-planar visible mesh

    def cols(t, dim):
        col = tri_colors(t, base) / 255.0 if len(t) else np.zeros((0, 3))
        if len(t):  # neutral grey with a height tint
            g = col.mean(1, keepdims=True)
            col = 0.72 * g + 0.28 * col
        return ((col ** 2.2) * dim).astype(np.float32)  # sRGB -> linear for Blender

    arrays = {'coll': c.astype(np.float32), 'coll_col': cols(c, 0.62), 'mesh': me.astype(np.float32), 'mesh_col': cols(me, 1.0)}
    meta = {'size': list(OBLIQUE_SIZE), 'entities': []}
    for i, e in enumerate(ents):
        arrays['ent%d' % i] = e['tris'].astype(np.float32)
        me_ = {'id': e['id'], 'status': e['status']}
        # ref: a prop built by prop-pipeline keeps its textured Blender model beside the stream folder
        # (<build>/stream/x.ydr -> <build>/prep.blend): the oblique view shows the real look, not an orange shape
        ydr = e.get('ydr')
        blend = os.path.join(os.path.dirname(os.path.dirname(ydr)), 'prep.blend') if ydr else None
        if blend and os.path.exists(blend) and e['status'] != 'fail':
            me_.update({'blend': blend.replace(chr(92), '/'), 'obj': e['archetype'], 'pos': [float(x) for x in e['pos']], 'q': e['q']})
        meta['entities'].append(me_)
    if ents:
        allp = np.concatenate([np.asarray(e['footprint']) for e in ents])
        lo, hi = allp.min(0), allp.max(0)
        fx, fy = float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2)
        frame = max(float(max(hi - lo)) / 2 + 9.0, 12.0)
    else:
        fx, fy, frame = site['cx'], site['cy'], half
    frame = min(frame, half)
    meta['focus'] = [fx, fy, base + 1.0]
    meta['frame'] = frame
    os.makedirs(dirpath, exist_ok=True)
    np.savez(os.path.join(dirpath, 'geom.npz'), **arrays)
    with open(os.path.join(dirpath, 'meta.json'), 'w') as f:
        json.dump(meta, f)
    return len(me), len(c)


def start_blender(jobs, tmp, tag='blender'):
    """One Blender process for all jobs [{"npz","meta","out"}]; returns (Popen, log_path, log_file)."""
    py = os.path.join(tmp, tag + '.py')
    with open(py, 'w', encoding='utf-8') as f:
        f.write(BLENDER_SRC.replace('__SAMPLES__', str(SAMPLES)))
    man = os.path.join(tmp, tag + '_jobs.json')
    with open(man, 'w') as f:
        json.dump(jobs, f)
    for j in jobs:
        if os.path.exists(j['out']):
            os.remove(j['out'])
    log = os.path.join(tmp, tag + '.log')
    lf = open(log, 'w', encoding='utf-8')
    p = subprocess.Popen([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', py, '--', man], stdout=lf, stderr=subprocess.STDOUT, text=True)
    return p, log, lf


def finish_blender(proc, log, lf, n):
    """Wait for the Blender run; returns ({index: seconds}, {index: error}, run_error)."""
    run_err = None
    try:
        proc.wait(timeout=180 + 60 * n)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        run_err = 'blender timed out'
    lf.close()
    with open(log, encoding='utf-8', errors='replace') as f:
        text = f.read()
    ok, bad = {}, {}
    for ln in text.splitlines():
        p = ln.split(' ', 3)
        if p[0] == 'CLUSTER_OK':
            ok[int(p[1])] = float(p[2])
        elif p[0] == 'CLUSTER_FAIL':
            bad[int(p[1])] = ln[len('CLUSTER_FAIL %s ' % p[1]):]
    if proc.returncode not in (0, None) and run_err is None and len(ok) + len(bad) < n:
        run_err = 'blender exited %s: %s' % (proc.returncode, text[-800:])
    return ok, bad, run_err


# ---------------------------------------------------------------- sheet

def build_sheet(name, before, after, oblique, out_path, ents):
    ph = 700
    pw_top = ph
    ob_w = int(OBLIQUE_SIZE[0] * ph / OBLIQUE_SIZE[1])
    pad, head, foot = 24, 78, 150
    W = pad * 4 + pw_top * 2 + ob_w
    H = head + 34 + ph + foot
    im = Image.new('RGB', (W, H), (22, 26, 34))
    d = ImageDraw.Draw(im)
    d.text((pad, 18), '%s — preview' % name, font=font(40, True), fill=(255, 255, 255))
    x = pad
    y = head + 34
    panels = [(before, pw_top, ph, 'before / ก่อน'), (after, pw_top, ph, 'after / หลัง (top view, north up)'),
              (oblique, ob_w, ph, 'oblique / มุมเฉียง (Blender render)')]
    for img, w, h, cap in panels:
        d.text((x, head + 4), cap, font=font(22, True), fill=(210, 218, 230))
        if img is not None:
            im.paste(img.convert('RGB').resize((w, h), Image.LANCZOS), (x, y))
        else:
            d.rectangle([x, y, x + w, y + h], outline=(120, 120, 120))
            d.text((x + w // 2, y + h // 2), 'oblique render failed / ไม่มีภาพมุมเฉียง', font=font(24), fill=(235, 120, 120), anchor='mm')
        x += w + pad
    ly = y + ph + 16
    # legend
    lx = pad
    for col, txt in ((OK_COL, 'placed ok'), (FAIL_COL, 'failed check')):
        d.rectangle([lx, ly + 4, lx + 22, ly + 24], fill=col)
        d.text((lx + 30, ly), txt, font=font(22), fill=(235, 240, 245))
        lx += 30 + int(d.textlength(txt, font=font(22))) + 36
    for col, txt in (((76, 86, 102), 'at base level'), ((232, 232, 214), 'higher (up to +7 m)'), ((60, 64, 72), 'collision only (faint)')):
        d.rectangle([lx, ly + 4, lx + 22, ly + 24], fill=col)
        d.text((lx + 30, ly), txt, font=font(22), fill=(235, 240, 245))
        lx += 30 + int(d.textlength(txt, font=font(22))) + 36
    lines = ['%s: %s%s' % (e['id'], e['status'], (' — ' + e['note']) if e['note'] else '') for e in ents]
    if lines:
        d.text((pad, ly + 36), '   |   '.join(lines)[:230], font=font(20), fill=(200, 208, 220))
    d.text((pad, H - 52), LABEL, font=font(26, True), fill=(255, 214, 120))
    im.save(out_path, quality=88)


# ---------------------------------------------------------------- top views in a process pool

def _top_pair(args):
    """Worker: before and after top view of one cluster from its windowed triangles; saves the two pngs."""
    coll, mesh, site, ents, p_before, p_top = args
    t = time.time()
    render_top(coll, mesh, site, []).save(p_before)
    render_top(coll, mesh, site, ents).save(p_top)
    return round(time.time() - t, 1)


# ---------------------------------------------------------------- main

def _key(spec):
    site = spec['site']
    region = spec.get('region') or [site['cx'] - site['half'] - 60, site['cy'] - site['half'] - 60, site['cx'] + site['half'] + 60, site['cy'] + site['half'] + 60]
    return tuple(spec['world']), json.dumps(region)  # region: one box or a list of boxes (map_build, ref)


def _tops(top_args, job_idx, results, workers):
    """Top views of every cluster, in a process pool when there are several; returns {index: seconds}."""
    tsec = {}
    nw = workers or max(1, min(len(top_args), (os.cpu_count() or 2) - 1, 6))
    if nw > 1 and len(top_args) > 1:
        from concurrent.futures import ProcessPoolExecutor
        try:
            with ProcessPoolExecutor(max_workers=nw) as ex:
                futs = [ex.submit(_top_pair, a) for a in top_args]
                for i, f in zip(job_idx, futs):
                    try:
                        tsec[i] = f.result()
                    except Exception as e2:  # noqa: BLE001 - redone serially below
                        print('top view in pool failed, redoing here:', repr(e2)[-200:])
        except Exception as e3:  # noqa: BLE001 - no pool (spawn problem)
            print('top view pool failed, serial:', repr(e3)[-200:])
    for i, a in zip(job_idx, top_args):
        if i not in tsec and results[i] is None:
            try:
                tsec[i] = _top_pair(a)
            except Exception as e2:  # noqa: BLE001
                results[i] = {'error': 'top view failed: ' + repr(e2)[-600:]}
    return tsec


def run_batch(items, world=None, limit=None, workers=None):
    """items: [{"spec": <path or dict>, "out": <dir>}]; world: an already loaded mapkit.World matching the first item's
    (world, region). Returns one result dict per item (the preview.json content, or {"error": ...})."""
    items = list(items)[:limit] if limit else list(items)
    specs = []
    for it in items:
        sp = it['spec']
        if not isinstance(sp, dict):
            with open(sp, encoding='utf-8') as f:
                sp = json.load(f)
        specs.append(sp)
    results = [None] * len(items)
    tmp = tempfile.mkdtemp(prefix='map_preview_')
    ent_cache = {}
    groups = {}
    for i, sp in enumerate(specs):
        groups.setdefault(_key(sp), []).append(i)
    first_key = _key(specs[0]) if specs else None
    try:
        for gi, (key, idxs) in enumerate(groups.items()):
            t0 = time.time()
            w = world if (world is not None and key == first_key) else mapkit.World(list(key[0]), region=json.loads(key[1]))
            t_world = round(time.time() - t0, 1)
            prep, jobs, job_idx = {}, [], []
            for i in idxs:
                sp, out = specs[i], os.path.abspath(items[i]['out']).replace(chr(92), '/')
                try:
                    t = time.time()
                    os.makedirs(out, exist_ok=True)
                    ents = load_entities(sp, tmp, ent_cache)
                    t_ent = round(time.time() - t, 1)
                    site = sp['site']
                    c, me = prepare_geom(w.coll, w.mesh, site, site['base_z'])
                    d = os.path.join(tmp, 'c%d' % i)
                    nm, nc = write_oblique_inputs(c, me, site, ents, site['base_z'], d)
                    prep[i] = {'out': out, 'ents': ents, 'site': site, 'c': c, 'me': me, 'sec': {'world': t_world, 'entities': t_ent},
                               'ntri': {'oblique_mesh': nm, 'oblique_collision': nc}, 'tris': int(len(w.coll) + len(w.mesh))}
                    jobs.append({'npz': os.path.join(d, 'geom.npz'), 'meta': os.path.join(d, 'meta.json'), 'out': os.path.join(out, 'oblique.png')})
                    job_idx.append(i)
                except Exception as ex:  # noqa: BLE001 - one bad cluster must not stop the others
                    results[i] = {'error': 'prepare failed: ' + repr(ex)[-600:]}
                    print('PREPARE FAILED (%s): %r' % (sp.get('name'), ex))
            if not prep:
                continue
            # Blender starts now and renders every cluster while the top views are drawn
            proc, log, lf = start_blender(jobs, tmp, 'blender%d' % gi)
            t = time.time()
            top_args = [(prep[i]['c'], prep[i]['me'], prep[i]['site'], prep[i]['ents'], os.path.join(prep[i]['out'], 'top_before.png'),
                         os.path.join(prep[i]['out'], 'top.png')) for i in job_idx]
            tsec = _tops(top_args, job_idx, results, workers)
            t_top = round(time.time() - t, 1)
            ok, bad, run_err = finish_blender(proc, log, lf, len(jobs))
            for k, i in enumerate(job_idx):
                if results[i] is not None:
                    continue
                p, out = prep[i], prep[i]['out']
                try:
                    obl, err = None, None
                    png = os.path.join(out, 'oblique.png')
                    if k in ok and os.path.exists(png):
                        obl = Image.open(png)
                        obl.load()
                    else:
                        err = bad.get(k) or run_err or 'blender produced no image'
                        print('OBLIQUE FAILED (%s): %s' % (specs[i].get('name'), err[-300:]))
                    t = time.time()
                    paths = {'before': os.path.join(out, 'top_before.png'), 'top': os.path.join(out, 'top.png'), 'oblique': png,
                             'sheet': os.path.join(out, 'sheet.jpg')}
                    build_sheet(specs[i].get('name', 'map'), Image.open(paths['before']), Image.open(paths['top']), obl, paths['sheet'], p['ents'])
                    sec = dict(p['sec'])
                    sec.update({'top': tsec.get(i), 'oblique': ok.get(k), 'sheet': round(time.time() - t, 1)})
                    paths = {k2: v.replace(chr(92), '/') for k2, v in paths.items()}
                    res = {'top': paths['top'], 'top_before': paths['before'], 'oblique': paths['oblique'] if obl is not None else None,
                           'sheet': paths['sheet'], 'seconds': sec, 'triangles': p['tris'], 'triangles_detail': p['ntri'],
                           'entities': [{'id': e['id'], 'status': e['status'], 'shape': e['src']} for e in p['ents']]}
                    if err:
                        res['oblique_error'] = err[-1500:]
                    with open(os.path.join(out, 'preview.json'), 'w', encoding='utf-8') as f:
                        json.dump(res, f, indent=1)
                    results[i] = res
                except Exception as ex:  # noqa: BLE001
                    results[i] = {'error': 'sheet failed: ' + repr(ex)[-600:]}
                    print('SHEET FAILED (%s): %r' % (specs[i].get('name'), ex))
            print('batch group: %d clusters, world %.1f s, top views %.1f s, group total %.1f s' % (len(idxs), t_world, t_top, time.time() - t0))
            prep.clear()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return results


def main(argv):
    argv = list(argv)
    limit = None
    if '--sheets' in argv:
        k = argv.index('--sheets')
        limit = int(argv[k + 1])
        del argv[k:k + 2]
    items = None
    if len(argv) == 2 and argv[0] == '--batch':
        with open(argv[1], encoding='utf-8') as f:
            b = json.load(f)
        items = b['items'] if isinstance(b, dict) else b
    elif len(argv) >= 3 and argv[0] == '--out-root':
        root = os.path.abspath(argv[1]).replace(chr(92), '/')
        items = []
        for p in argv[2:]:
            tag = os.path.splitext(os.path.basename(p))[0]
            tag = tag[len('placements_'):] if tag.startswith('placements_') else tag
            items.append({'spec': p, 'out': root + '/' + tag})
    elif len(argv) == 2 and not argv[0].startswith('--'):
        items = [{'spec': argv[0], 'out': argv[1]}]
    if not items:
        print(__doc__)
        return 2
    if limit:
        items = items[:limit]
    res = run_batch(items)
    bad = 0
    for it, r in zip(items, res):
        if r is None or 'error' in r:
            bad += 1
        print(json.dumps(r, ensure_ascii=False) if len(items) == 1 else '%s -> %s' % (it['out'], (r or {}).get('sheet') or (r or {}).get('error')))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
