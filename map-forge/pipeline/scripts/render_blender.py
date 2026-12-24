"""Blender side of map_render.py and map_catalog.py (ref). Runs inside `blender -b --factory-startup --python
render_blender.py -- <manifest.json>`; never opens a window.

manifest: {"cache": <render cache>, "scenes": [{"instances": <instances.json>, "renders": [render, ...]}]}
instances.json: {"instances": [{"key", "pos": [x,y,z], "q": [x,y,z,w] world orientation, "s": [sx,sy,sz], "lod", "level",
                  "time", "tag", "id"}], "studio": false}
render: {"out": png, "time": "day"|"dusk"|"bluehour"|"night", "size": [w,h], "samples": 24, "camera": {"kind": "top"|"oblique"|"eye"|"thumb",
         "target": [x,y,z], "frame": m, "az": deg, "el": deg, "lens": mm, "dist": m}, "marks": [{"id", "pos"}], "info_out": json}

One mesh per model key (instances share it), one material per model geometry built from its GTA shader: diffuse
texture, alpha cut-out (trees, grass), alpha blend (decals, glass), terrain 4-layer blend by vertex colour 1 (Sollumz'
formula), emissive (night stronger), cpv_only (vertex colour), water. Night: drawable lights become point/spot lamps.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

T0 = time.time()
args = sys.argv[sys.argv.index('--') + 1:]
MAN = json.load(open(args[0], encoding='utf-8'))
CACHE = MAN['cache']
sc = bpy.context.scene
STATS = {'models': 0, 'instances': 0, 'materials': 0, 'images': 0, 'lights': 0}


def log(*a):
    print('[render]', '%.1f' % (time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------- images and materials

_IMG = {}


def image(rel, data=False):
    if not rel:
        return None
    k = (rel, data)
    if k in _IMG:
        return _IMG[k]
    p = CACHE + '/tex/' + rel + '.png'
    im = None
    if os.path.exists(p):
        try:
            im = bpy.data.images.load(p, check_existing=False)
            if data:
                im.colorspace_settings.name = 'Non-Color'
            im.alpha_mode = 'CHANNEL_PACKED'
            STATS['images'] += 1
        except Exception as ex:  # noqa: BLE001
            log('image failed', p, ex)
    _IMG[k] = im
    return im


NIGHT_NODES = []   # (kind, node, day value, night value): switched per render
SKIP_SHADERS = ('trees_shadow_proxy', 'shadowproxy')


def _joaat(t):
    h = 0
    for c in t.lower().encode():
        h = (h + c) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


# ref: the model cache of server/new .ydr files stores the shader as its joaat hash (e.g. '2401522793' = emissive),
# so classify() never saw 'emissive' and every custom glowing prop rendered unlit. Resolve known names back.
_SHADER_NAMES = {str(_joaat(n)): n for n in (
    'emissive', 'emissivenight', 'emissivestrong', 'emissive_alpha', 'emissivenight_alpha', 'emissivestrong_alpha',
    'emissive_additive_alpha', 'emissivenight_geomnightonly', 'emissive_speclum', 'emissive_clip', 'default',
    'normal', 'spec', 'normal_spec', 'normal_spec_detail', 'normal_alpha', 'normal_decal', 'decal', 'alpha',
    'cutout', 'normal_cutout', 'trees', 'glass', 'glass_pv', 'water_riverfoam', 'cpv_only',
    'emissive_tnt', 'emissive_tnt_alpha', 'emissive_additive_uv_alpha', 'decal_emissive_only', 'decal_emissivenight_only',
    'normal_spec_emissive', 'glass_emissive', 'glass_emissivenight', 'glass_emissive_alpha', 'glass_emissivenight_alpha',
    'trees_shadow_proxy', 'shadowproxy')}


def shader_name(sh):
    return _SHADER_NAMES.get(str(sh), sh)


def classify(sh, bucket):
    sh = shader_name(sh)
    s = sh.lower()
    if any(k in s for k in SKIP_SHADERS):
        return 'skip'
    if s.startswith('terrain_'):
        return 'terrain'
    if s.startswith('water') or s.endswith('_water'):
        return 'water'
    if s.startswith('glass') or 'glass' in s:
        return 'glass'
    if 'emissive' in s:
        return 'emissive'
    if s == 'cpv_only':
        return 'cpv'
    if s.startswith('trees') or s.startswith('grass') or 'cutout' in s or bucket == 3:
        return 'cutout'
    if 'decal' in s or 'alpha' in s or bucket in (1, 2):
        return 'decal'
    return 'opaque'


def pval(g, name, default):
    v = g.get('params', {}).get(name)
    return v[0] if v else default


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
    STATS['materials'] += 1
    return m, nt, b


def tex_node(nt, im, uv='UV0', x=-700, y=0):
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = im
    t.location = (x, y)
    t.interpolation = 'Linear'
    if uv != 'UV0':
        u = nt.nodes.new('ShaderNodeUVMap')
        u.uv_map = uv
        u.location = (x - 250, y)
        nt.links.new(u.outputs['UV'], t.inputs['Vector'])
    return t


def attr(nt, name, x=-900, y=-300):
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = name
    a.attribute_type = 'GEOMETRY'
    a.location = (x, y)
    return a


def mix(nt, fac, a, b):
    m = nt.nodes.new('ShaderNodeMix')
    m.data_type = 'RGBA'
    sock = {s.identifier: s for s in m.inputs}
    if isinstance(fac, (int, float)):
        sock['Factor_Float'].default_value = fac
    else:
        nt.links.new(fac, sock['Factor_Float'])
    nt.links.new(a, sock['A_Color'])
    nt.links.new(b, sock['B_Color'])
    return next(s for s in m.outputs if s.identifier == 'Result_Color')


def normal_map(nt, b, im, strength):
    if im is None or strength <= 0:
        return
    t = tex_node(nt, im, x=-900, y=-500)
    # GTA normal maps are DirectX style (green down): flip green
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    comb = nt.nodes.new('ShaderNodeCombineColor')
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(t.outputs['Color'], sep.inputs['Color'])
    nt.links.new(sep.outputs[0], comb.inputs[0])
    nt.links.new(sep.outputs[1], inv.inputs[1])
    nt.links.new(inv.outputs[0], comb.inputs[1])
    comb.inputs[2].default_value = 1.0
    n = nt.nodes.new('ShaderNodeNormalMap')
    n.inputs['Strength'].default_value = strength
    nt.links.new(comb.outputs[0], n.inputs['Color'])
    nt.links.new(n.outputs['Normal'], b.inputs['Normal'])


def add_snow(nt, b, kind):
    """Snow weather (--snow): surfaces that look up turn white, the way GTA's snow weather paints ground, hedges and roofs
    (ref). Approximate: no snow depth, no footprints, and floors under a roof get it too."""
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo.outputs['Normal'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    lo, hi = (0.15, 0.75) if kind == 'cutout' else (0.55, 0.85)
    for k, v in (('From Min', lo), ('From Max', hi), ('To Min', 0.0), ('To Max', 0.6 if kind == 'cutout' else 0.9)):
        mr.inputs[k].default_value = v
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    sock = b.inputs['Base Color']
    if sock.links:
        src = sock.links[0].from_socket
    else:
        c = nt.nodes.new('ShaderNodeRGB')
        c.outputs[0].default_value = sock.default_value
        src = c.outputs[0]
    white = nt.nodes.new('ShaderNodeRGB')
    white.outputs[0].default_value = (0.80, 0.84, 0.90, 1.0)
    nt.links.new(mix(nt, mr.outputs['Result'], src, white.outputs[0]), sock)


def build_material(name, g):
    m, kind = build_material_base(name, g)
    if MAN.get('snow') and kind in ('opaque', 'cutout', 'terrain', 'decal', 'cpv'):
        nt = m.node_tree
        b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b is not None:
            add_snow(nt, b, kind)
    return m, kind


def build_material_base(name, g):
    g = dict(g, shader=shader_name(g.get('shader', '')))
    kind = classify(g.get('shader', ''), g.get('bucket', 0))
    tx = g.get('tex', {})
    m, nt, b = new_mat(name)
    out = next(x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL')
    falloff = pval(g, 'specularfalloffmult', 20.0)
    inten = pval(g, 'specularintensitymult', 0.2)
    if 'spec' in g.get('shader', '') or tx.get('specsampler'):
        b.inputs['Roughness'].default_value = min(0.92, max(0.45, math.sqrt(2.0 / (falloff + 2.0)) * 1.6))
        b.inputs['Specular IOR Level'].default_value = min(0.4, max(0.04, inten * 0.5))
    else:  # GTA shaders without a spec term ('normal', 'default') are matte; Blender's default spec made roads look wet
        b.inputs['Roughness'].default_value = 0.9
        b.inputs['Specular IOR Level'].default_value = 0.03
    diff = image(tx.get('diffusesampler') or tx.get('platebgsampler') or tx.get('diffusesampler2'))
    base_col, alpha = None, None
    if kind == 'terrain':
        layers = [image(tx.get('texturesampler_layer%d' % i)) for i in range(4)]
        layers = [l for l in layers]
        c1 = attr(nt, 'c1')
        mask = c1.outputs['Color']
        if tx.get('lookupsampler') and image(tx['lookupsampler']):
            lk = tex_node(nt, image(tx['lookupsampler'], True), uv='UV1', x=-1100, y=-600)
            c0 = attr(nt, 'c0', y=-700)
            mask = mix(nt, c0.outputs['Alpha'], lk.outputs['Color'], c1.outputs['Color'])
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(mask, sep.inputs['Color'])
        outs = []
        for i, im in enumerate(layers):
            if im is None:
                im = next((l for l in layers if l is not None), None)
            outs.append(tex_node(nt, im, x=-700, y=300 - 250 * i).outputs['Color'] if im else None)
        if all(o is not None for o in outs):
            t12 = mix(nt, sep.outputs['Blue'], outs[0], outs[1])
            t34 = mix(nt, sep.outputs['Blue'], outs[2], outs[3])
            base_col = mix(nt, sep.outputs['Green'], t12, t34)
        b.inputs['Roughness'].default_value = 0.85
        b.inputs['Specular IOR Level'].default_value = 0.1
    elif kind == 'cpv':
        # cpv_only is mostly the inner canopy fill of trees and bushes; its colour 0 holds near-white ambient data, not
        # a colour (drawn raw it showed as yellow blobs, ref): shade it as dark foliage scaled by that data
        tint = nt.nodes.new('ShaderNodeMix')
        tint.data_type = 'RGBA'
        tint.blend_type = 'MULTIPLY'
        sk = {x.identifier: x for x in tint.inputs}
        sk['Factor_Float'].default_value = 1.0
        nt.links.new(attr(nt, 'c0').outputs['Color'], sk['A_Color'])
        sk['B_Color'].default_value = (0.05, 0.085, 0.03, 1)
        base_col = next(x for x in tint.outputs if x.identifier == 'Result_Color')
        b.inputs['Roughness'].default_value = 0.9
    elif diff is not None:
        t = tex_node(nt, diff)
        base_col, alpha = t.outputs['Color'], t.outputs['Alpha']
    if base_col is None and kind != 'terrain':
        c = g.get('params', {}).get('matdiffusecolor') or [0.55, 0.55, 0.55, 1]
        b.inputs['Base Color'].default_value = (c[0], c[1], c[2], 1)
    if base_col is not None:
        nt.links.new(base_col, b.inputs['Base Color'])
    if kind not in ('terrain', 'cpv', 'water', 'glass', 'emissive'):
        normal_map(nt, b, image(tx.get('bumpsampler'), True), 0.6 * pval(g, 'bumpiness', 1.0))
    if kind == 'terrain':
        nm = image(tx.get('bumpsampler_layer0'), True)
        normal_map(nt, b, nm, 0.4)
    m.surface_render_method = 'DITHERED'
    if kind == 'cutout' and alpha is not None:
        gt = nt.nodes.new('ShaderNodeMath')
        gt.operation = 'GREATER_THAN'
        gt.inputs[1].default_value = 0.35
        nt.links.new(alpha, gt.inputs[0])
        nt.links.new(gt.outputs[0], b.inputs['Alpha'])
        b.inputs['Roughness'].default_value = 0.8
    elif kind == 'decal' and alpha is not None:
        nt.links.new(alpha, b.inputs['Alpha'])
    elif kind == 'glass':
        # how strong a pane is = texture alpha x vertex alpha, as in the game (mansion glass: 1.0 x 63/255; ref)
        b.inputs['Roughness'].default_value = 0.05
        b.inputs['Specular IOR Level'].default_value = 0.5
        b.inputs['Alpha'].default_value = 0.25
        if alpha is not None:
            mm = nt.nodes.new('ShaderNodeMath')
            mm.operation = 'MULTIPLY'
            nt.links.new(alpha, mm.inputs[0])
            nt.links.new(attr(nt, 'c0').outputs['Alpha'], mm.inputs[1])
            nt.links.new(mm.outputs[0], b.inputs['Alpha'])
    elif kind == 'water':
        b.inputs['Base Color'].default_value = (0.02, 0.09, 0.11, 1)
        b.inputs['Roughness'].default_value = 0.04
        b.inputs['Specular IOR Level'].default_value = 0.6
        b.inputs['Alpha'].default_value = 0.85
    elif kind == 'emissive':
        mult = pval(g, 'emissivemultiplier', 1.0)
        if base_col is not None:
            nt.links.new(base_col, b.inputs['Emission Color'])
        else:
            b.inputs['Emission Color'].default_value = (1, 0.85, 0.6, 1)
        night_only = 'night' in g.get('shader', '')
        day_v = 0.0 if night_only else min(1.0, 0.25 * mult)
        NIGHT_NODES.append(('emit', b.inputs['Emission Strength'], day_v, min(12.0, 1.6 * mult + 1.0)))
        b.inputs['Emission Strength'].default_value = day_v
        if alpha is not None and (g.get('bucket', 0) in (1, 2, 3) or 'alpha' in g.get('shader', '') or 'decal' in g.get('shader', '')):
            nt.links.new(alpha, b.inputs['Alpha'])
        if 'geomnightonly' in g.get('shader', ''):
            # whole geometry exists only at night: transparent by day
            tr = nt.nodes.new('ShaderNodeBsdfTransparent')
            ms = nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(tr.outputs[0], ms.inputs[1])
            nt.links.new(b.outputs[0], ms.inputs[2])
            nt.links.new(ms.outputs[0], out.inputs['Surface'])
            ms.inputs[0].default_value = 0.0
            NIGHT_NODES.append(('mixfac', ms.inputs[0], 0.0, 1.0))
    return m, kind


# ---------------------------------------------------------------- models

_MODELS = {}
_MATS = {}


def material_key(g):
    """Geometries with the same shader kind, textures and the parameters build_material reads share one material
    (fewer Eevee shader compiles: v6 went from ~700 materials to the number of distinct texture sets)."""
    p = g.get('params', {})
    vals = tuple(round(pval(g, k, 0.0), 3) for k in ('specularfalloffmult', 'specularintensitymult', 'bumpiness', 'emissivemultiplier'))
    return (g.get('shader', ''), g.get('bucket', 0), tuple(sorted((k, v) for k, v in g.get('tex', {}).items())), vals,
            tuple(round(x, 3) for x in (p.get('matdiffusecolor') or [])))


def model_mesh(key):
    if key in _MODELS:
        return _MODELS[key]
    jp = CACHE + '/models/' + key + '.json'
    if not os.path.exists(jp):
        _MODELS[key] = None
        return None
    meta = json.load(open(jp, encoding='utf-8'))
    raw = np.fromfile(CACHE + '/models/' + key + '.bin', dtype=np.uint8)
    P, N, U0, U1, C0, C1, F, MI = [], [], [], [], [], [], [], []
    mats, base = [], 0
    for gi, g in enumerate(meta['geoms']):
        if classify(g.get('shader', ''), g.get('bucket', 0)) == 'skip':
            continue
        nv, ni, o = g['nv'], g['ni'], g['off']
        if nv == 0 or ni < 3:
            continue

        def take(dt, count, width):
            nonlocal o
            a = np.frombuffer(raw[o:o + count * width * np.dtype(dt).itemsize].tobytes(), dtype=dt).reshape(count, width)
            o += count * width * np.dtype(dt).itemsize
            return a
        P.append(np.nan_to_num(take(np.float32, nv, 3)))
        N.append(take(np.float32, nv, 3))
        U0.append(take(np.float32, nv, 2))
        U1.append(take(np.float32, nv, 2))
        C0.append(take(np.uint8, nv, 4))
        C1.append(take(np.uint8, nv, 4))
        idx = take(np.uint32, ni, 1).reshape(-1)
        idx = idx[:len(idx) // 3 * 3].reshape(-1, 3)
        idx = idx[(idx < nv).all(1)]
        # degenerate triangles (a repeated corner) crash mesh_set_custom_normals in Blender 5.1 (ref, casino run)
        idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])]
        if not len(idx):
            continue
        F.append(idx + base)
        mk = material_key(g)
        if mk not in _MATS:
            _MATS[mk] = build_material('%s#%d' % (key, gi), g)
        mat, kind = _MATS[mk]
        MI.append(np.full(len(idx), len(mats), np.int32))
        mats.append(mat)
        base += nv
    if not F:
        _MODELS[key] = None
        return None
    P, N, U0, U1 = np.concatenate(P), np.concatenate(N), np.concatenate(U0), np.concatenate(U1)
    C0, C1, F, MI = np.concatenate(C0), np.concatenate(C1), np.concatenate(F), np.concatenate(MI)
    nv, nt = len(P), len(F)
    me = bpy.data.meshes.new(key)
    me.vertices.add(nv)
    me.vertices.foreach_set('co', P.astype(np.float32).ravel())
    me.loops.add(nt * 3)
    me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
    me.polygons.add(nt)
    me.polygons.foreach_set('loop_start', np.arange(0, nt * 3, 3, dtype=np.int32))
    me.polygons.foreach_set('material_index', MI)
    me.update(calc_edges=True)
    li = F.ravel()
    for nm, U in (('UV0', U0), ('UV1', U1)):
        uv = me.uv_layers.new(name=nm)
        L = U[li].astype(np.float32).copy()
        L[:, 1] = 1.0 - L[:, 1]
        uv.data.foreach_set('uv', L.ravel())
    for nm, C in (('c0', C0), ('c1', C1)):
        ca = me.color_attributes.new(nm, 'FLOAT_COLOR', 'POINT')
        ca.data.foreach_set('color', (C.astype(np.float32) / 255.0).ravel())
    for m in mats:
        me.materials.append(m)
    try:
        me.shade_smooth()
        nn = np.nan_to_num(N, nan=0.0, posinf=0.0, neginf=0.0)
        ln = np.linalg.norm(nn, axis=1, keepdims=True)
        nn = np.where(ln > 1e-4, nn / np.maximum(ln, 1e-4), np.array([0.0, 0.0, 1.0]))
        if me.validate(verbose=False):
            log('mesh fixed by validate', key)
        if len(me.vertices) == nv and not os.environ.get('EZ_RENDER_NO_CUSTOM_NORMALS'):
            me.normals_split_custom_set_from_vertices(nn.astype(np.float32))
    except Exception as ex:  # noqa: BLE001
        log('normals', key, ex)
    STATS['models'] += 1
    _MODELS[key] = (me, meta)
    return _MODELS[key]


# ---------------------------------------------------------------- scene

def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.worlds, bpy.data.images):
        for d in list(coll):
            coll.remove(d)
    _MODELS.clear()
    _MATS.clear()
    _IMG.clear()
    NIGHT_NODES.clear()


def build_scene(inst_path):
    data = json.load(open(inst_path, encoding='utf-8'))
    objs, lights = [], []
    for it in data['instances']:
        mm = model_mesh(it['key'])
        if mm is None:
            continue
        me, meta = mm
        o = bpy.data.objects.new(it.get('id') or it['key'], me)
        q = it['q']
        M = Matrix.LocRotScale(Vector(it['pos']), Quaternion((q[3], q[0], q[1], q[2])), Vector(it.get('s', (1, 1, 1))))
        o.matrix_world = M
        sc.collection.objects.link(o)
        objs.append((o, it))
        for L in meta.get('lights', []):
            lights.append((M, L, it))
        STATS['instances'] += 1
    # studio floors under catalogue thumbnails (catch the shadow): one per model, shown with it
    floors = data.get('floors') or ([{'id': '', 'x': 0, 'y': 0, 'z': data['ground']}] if data.get('ground') is not None else [])
    if floors:
        m, nt, b = new_mat('floor')
        b.inputs['Base Color'].default_value = (0.42, 0.43, 0.45, 1)
        b.inputs['Roughness'].default_value = 0.85
    for fl in floors:
        me = bpy.data.meshes.new('floor')
        r, z, x, y = fl.get('r', 60.0), fl['z'] - 0.002, fl['x'], fl['y']
        me.from_pydata([(x - r, y - r, z), (x + r, y - r, z), (x + r, y + r, z), (x - r, y + r, z)], [], [(0, 1, 2, 3)])
        me.materials.append(m)
        fo = bpy.data.objects.new('floor_' + fl['id'], me)
        sc.collection.objects.link(fo)
    log('scene built', STATS)
    return data, objs, lights


def make_lights(lights):
    made = []
    for M, L, it in lights:
        tf = L.get('time', 0)
        if tf and not (tf & (1 << 23) or tf & (1 << 1)):
            continue
        typ = 'SPOT' if L['type'] == 'Spot' else 'POINT'
        ld = bpy.data.lights.new('l', typ)
        col = [c / 255.0 for c in L['color']]
        ld.color = col if sum(col) > 0 else (1, 0.85, 0.6)
        fo = max(1.0, min(40.0, L.get('falloff', 8.0)))
        ld.energy = max(10.0, min(5000.0, L.get('intensity', 1.0) * fo * fo * 2.5))
        try:
            ld.use_shadow = False
        except Exception:  # noqa: BLE001
            pass
        try:
            ld.use_custom_distance = True
            ld.cutoff_distance = fo * 1.6
        except Exception:  # noqa: BLE001
            pass
        ld.shadow_soft_size = 0.15
        if typ == 'SPOT':
            ld.spot_size = math.radians(max(10.0, min(170.0, 2 * L.get('cone_outer', 45.0))))
            ld.spot_blend = 0.6
        o = bpy.data.objects.new('light', ld)
        o.location = M @ Vector(L['pos'])
        if typ == 'SPOT':
            d = (M.to_3x3() @ Vector(L['dir'])).normalized()
            o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(o)
        made.append(o)
    STATS['lights'] = len(made)
    return made


def setup_world(time_of_day, studio=False):
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    sun_el, sun_az = math.radians(48.0), math.radians(215.0)   # afternoon sun from the south-west
    if time_of_day == 'dusk':   # ref: evening concept pictures; low warm sun, lamps on
        sun_el, sun_az = math.radians(5.0), math.radians(250.0)
    if time_of_day == 'bluehour':   # ref v5: GTA ~19:00-19:30, sun just set: blue sky light, no direct sun, lamps on
        sun_el, sun_az = math.radians(1.0), math.radians(250.0)
    if time_of_day in ('day', 'dusk') and not studio:
        sky = nt.nodes.new('ShaderNodeTexSky')
        for t in ('MULTIPLE_SCATTERING', 'SINGLE_SCATTERING', 'HOSEK_WILKIE'):
            try:
                sky.sky_type = t
                break
            except TypeError:
                pass
        try:
            sky.sun_elevation = sun_el
            sky.sun_rotation = math.pi / 2 - sun_az
            sky.sun_disc = False
            sky.air_density = 1.2
            sky.aerosol_density = 1.6
        except Exception:  # noqa: BLE001
            pass
        # the camera sees the blue sky; the lighting gets a less saturated version of it (Blender's sky made
        # asphalt and shadows read blue; GTA's ambient is closer to neutral)
        hsv = nt.nodes.new('ShaderNodeHueSaturation')
        hsv.inputs['Saturation'].default_value = 0.45
        hsv.inputs['Value'].default_value = 1.0
        nt.links.new(sky.outputs['Color'], hsv.inputs['Color'])
        lp = nt.nodes.new('ShaderNodeLightPath')
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        sk = {x.identifier: x for x in mx.inputs}
        nt.links.new(lp.outputs['Is Camera Ray'], sk['Factor_Float'])
        nt.links.new(hsv.outputs['Color'], sk['A_Color'])
        nt.links.new(sky.outputs['Color'], sk['B_Color'])
        nt.links.new(next(x for x in mx.outputs if x.identifier == 'Result_Color'), bg.inputs['Color'])
        bg.inputs['Strength'].default_value = 0.22 if time_of_day == 'day' else 0.16
    elif time_of_day == 'bluehour':   # twilight: even blue sky light (GTA 19:00-19:30 timecycle), sea/sky reads deep blue
        bg.inputs['Color'].default_value = (0.24, 0.27, 0.40, 1)
        bg.inputs['Strength'].default_value = 0.9
    elif studio:
        bg.inputs['Color'].default_value = (0.62, 0.66, 0.72, 1)
        bg.inputs['Strength'].default_value = 0.9
    else:
        bg.inputs['Color'].default_value = (0.07, 0.09, 0.16, 1)
        bg.inputs['Strength'].default_value = 1.0
    sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sc.collection.objects.link(sun)
    d = Vector((math.sin(sun_az) * math.cos(sun_el), math.cos(sun_az) * math.cos(sun_el), math.sin(sun_el)))
    sun.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    if time_of_day == 'day':
        sun.data.energy = 4.2 if not studio else 3.0
        sun.data.color = (1.0, 0.93, 0.82)
        sun.data.angle = math.radians(1.5)
    elif time_of_day == 'bluehour':   # afterglow only: weak, warm-pink, very soft
        sun.data.energy = 0.12
        sun.data.color = (1.0, 0.7, 0.6)
        sun.data.angle = math.radians(20.0)
    elif time_of_day == 'dusk':
        sun.data.energy = 1.7
        sun.data.color = (1.0, 0.62, 0.38)
        sun.data.angle = math.radians(2.0)
    else:  # moonlight
        sun.data.energy = 0.3
        sun.data.color = (0.55, 0.65, 1.0)
        sun.data.angle = math.radians(3.0)
    return sun


def setup_render(W, H, samples, out):
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    sc.render.filepath = out
    sc.render.image_settings.file_format = 'PNG'
    sc.eevee.taa_render_samples = samples
    for k, v in (('use_raytracing', False), ('use_shadows', True), ('shadow_resolution_scale', 1.0), ('use_fast_gi', True)):
        try:
            setattr(sc.eevee, k, v)
        except Exception:  # noqa: BLE001
            pass
    for vt, look in (('AgX', 'AgX - Punchy'), ('AgX', 'Punchy'), ('AgX', 'AgX - Medium High Contrast'), ('Filmic', 'Medium High Contrast')):
        try:
            sc.view_settings.view_transform = vt
            try:
                sc.view_settings.look = look
            except TypeError:
                continue
            break
        except TypeError:
            pass
    sc.view_settings.exposure = 0.0


def set_bloom(tod):
    """ref: dusk/night renders get a soft bloom on bright emissives (GTA draws coronas/bloom; Blender 5 EEVEE has none)."""
    try:
        if tod not in ('dusk', 'night', 'bluehour'):
            sc.compositing_node_group = None
            return
        ng = bpy.data.node_groups.get('ez_bloom')
        if ng is None:
            ng = bpy.data.node_groups.new('ez_bloom_building', 'CompositorNodeTree')
            ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
            rl = ng.nodes.new('CompositorNodeRLayers')
            gl = ng.nodes.new('CompositorNodeGlare')
            out = ng.nodes.new('NodeGroupOutput')
            for k, v in (('Type', 'Bloom'), ('Threshold', 1.6), ('Strength', 0.6), ('Size', 0.55), ('Quality', 'High')):
                try:
                    gl.inputs[k].default_value = v
                except Exception:  # noqa: BLE001
                    pass
            ng.links.new(rl.outputs['Image'], gl.inputs['Image'])
            ng.links.new(gl.outputs['Image'], out.inputs['Image'])
            ng.name = 'ez_bloom'  # named only once wired: a half-built group must not be reused by the next dark render
        sc.compositing_node_group = ng
    except Exception as ex:  # noqa: BLE001
        print('BLOOM_SKIP %r' % ex, flush=True)


def set_exposure(tod):
    # GTA's night timecycle keeps streets readable; Blender's physically dark night needs a push
    sc.view_settings.exposure = {'night': 0.9, 'dusk': 0.85, 'bluehour': 1.1}.get(tod, 0.0)


# ---------------------------------------------------------------- cameras

def ray_down(x, y, ztop, deps):
    hit, loc, nrm, idx, ob, mtx = sc.ray_cast(deps, Vector((x, y, ztop)), Vector((0, 0, -1)), distance=ztop + 500)
    return (loc.z, ob) if hit else (None, None)


def place_camera(c, W, H):
    cam_d = bpy.data.cameras.new('cam')
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam_d.clip_start = 0.1
    cam_d.clip_end = 3000.0
    tgt = Vector(c['target'])
    kind = c['kind']
    info = {'kind': kind}
    if kind == 'top':
        cam_d.type = 'ORTHO'
        cam_d.ortho_scale = 2 * c['frame'] * max(W, H) / min(W, H) if W >= H else 2 * c['frame']
        cam.location = tgt + Vector((0, 0, 300))
        cam.rotation_euler = (0, 0, 0)
        cam_d.clip_end = 1000
    elif kind in ('oblique', 'thumb'):
        az, el = math.radians(c.get('az', 202.5)), math.radians(c.get('el', 38.0))
        cam_d.lens = c.get('lens', 35.0)
        tan_v = (18.0 / cam_d.lens) * min(W, H) / max(W, H)
        dist = c.get('dist') or c['frame'] / tan_v
        off = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))) * dist
        cam.location = tgt + off
        cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    elif kind == 'eye' and c.get('eye'):   # a fixed camera (map_render --cams)
        cam_d.lens = c.get('lens', 24.0)
        cam.location = Vector(c['eye'])
        cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
        info.update({'eye': list(c['eye'])})
    elif kind == 'eye':
        deps = bpy.context.evaluated_depsgraph_get()
        cam_d.lens = c.get('lens', 24.0)
        d = c.get('dist', 14.0)
        base = tgt.z
        best = None
        az0 = c.get('az', 202.5)
        for k in range(12):
            for dd in (d, d * 0.7, d * 1.4):
                az = math.radians(az0 + (30 * ((k + 1) // 2) * (1 if k % 2 else -1)))
                x, y = tgt.x + math.sin(az) * dd, tgt.y + math.cos(az) * dd
                gz, ob = ray_down(x, y, base + 40.0, deps)
                if gz is None or abs(gz - base) > 2.5:
                    continue
                eye = Vector((x, y, gz + 1.7))
                look = Vector((tgt.x, tgt.y, base + 1.2))
                v = look - eye
                # the sight lines to the new entity must be clear (centre, both sides, low and high; hitting the new
                # entity itself is fine): a palm trunk in front of the kiosk counted as clear with one centre ray
                side = Vector((-v.y, v.x, 0)).normalized() * 0.45
                nblk = 0
                for off in (Vector((0, 0, 0)), side, -side, Vector((0, 0, -0.6)), Vector((0, 0, 0.6))):
                    p2 = look + off
                    w2 = p2 - eye
                    h2, l2, _n, _i, hob, _m = sc.ray_cast(deps, eye, w2.normalized(), distance=w2.length + 0.5)
                    nblk += bool(h2 and hob is not None and not hob.name.startswith('new_') and (l2 - p2).length > 0.6)
                hit = nblk > 0
                score = nblk * 10 + k * 0.1 + abs(dd - d) * 0.05
                if best is None or score < best[0]:
                    best = (score, eye, look, math.degrees(az), dd, bool(hit))
            if best is not None and best[0] < 5:
                break
        if best is None:
            az = math.radians(az0)
            eye = Vector((tgt.x + math.sin(az) * d, tgt.y + math.cos(az) * d, base + 1.7))
            best = (99, eye, Vector((tgt.x, tgt.y, base + 1.2)), az0, d, None)
        cam.location = best[1]
        cam.rotation_euler = (best[2] - best[1]).to_track_quat('-Z', 'Y').to_euler()
        info.update({'eye': list(best[1]), 'bearing': round(best[3], 1), 'dist': round(best[4], 1), 'blocked': best[5]})
    return cam, info


def project(cam, pts, W, H):
    from bpy_extras.object_utils import world_to_camera_view
    out = []
    for p in pts:
        v = world_to_camera_view(sc, cam, Vector(p))
        out.append([round(v.x * W, 1), round((1 - v.y) * H, 1), round(v.z, 2)])
    return out


def lod_cull(objs, ref):
    """Orphan-HD props further than their lodDist from `ref` are not drawn in game either. ref = the camera for eye
    level, the site for oblique and top (what a player standing at the site sees, not a camera hanging 70 m up)."""
    n = 0
    for o, it in objs:
        far = it.get('level') == 'LODTYPES_DEPTH_ORPHANHD' and it.get('lod') and (o.matrix_world.translation - ref).length > it['lod'] * 1.05
        o.hide_render = bool(far)
        n += bool(far)
    return n


# ---------------------------------------------------------------- main

def parallel_shader_compile():
    """Blender 4.2+: compile Eevee shaders in subprocesses (the first render of a scene is mostly shader compiles)."""
    ps = bpy.context.preferences.system
    for k, v in (('shader_compilation_method', 'SUBPROCESS'), ('max_shader_compilation_subprocesses', min(12, max(2, (os.cpu_count() or 4) // 2)))):
        try:
            setattr(ps, k, v)
        except Exception as ex:  # noqa: BLE001
            log('pref', k, ex)


def main():
    if os.environ.get("EZ_RENDER_SUBPROC"):
        parallel_shader_compile()
    for si, S in enumerate(MAN['scenes']):
        clear()
        t = time.time()
        try:
            data, objs, lights = build_scene(S['instances'])
        except Exception as ex:  # noqa: BLE001
            print('SCENE_FAIL %d %r' % (si, ex), flush=True)
            continue
        t_build = time.time() - t
        if os.environ.get('EZ_RENDER_EXTRA_PY'):  # ref: add concept massing to a real-map scene (exec'd once per scene, after build)
            exec(open(os.environ['EZ_RENDER_EXTRA_PY'], encoding='utf-8').read(), {'bpy': bpy, '__name__': 'extra'})
        night_lights = None
        for ri, R in enumerate(S['renders']):
            t = time.time()
            try:
                for o in list(bpy.data.objects):
                    if o.type in ('CAMERA',) or (o.type == 'LIGHT' and o.name.startswith('sun')):
                        bpy.data.objects.remove(o)
                for w in list(bpy.data.worlds):
                    bpy.data.worlds.remove(w)
                tod = R.get('time', 'day')
                W, H = R['size']
                setup_world(tod, data.get('studio', False))
                for kind, sock, dv, nv in NIGHT_NODES:
                    sock.default_value = nv if tod in ('night', 'dusk', 'bluehour') else dv
                if tod in ('night', 'dusk', 'bluehour') and night_lights is None:
                    night_lights = make_lights(lights)
                for o in night_lights or []:
                    o.hide_render = tod not in ('night', 'dusk', 'bluehour')
                setup_render(W, H, R.get('samples', 24), R['out'])
                set_exposure(tod)
                set_bloom(tod)
                cam, info = place_camera(R['camera'], W, H)
                bpy.context.view_layer.update()
                if 'only' in R:  # catalogue: many models in one scene (shaders compile once), one shown per render
                    for o in bpy.data.objects:
                        if o.type == 'MESH':
                            o.hide_render = not (o.name == R['only'] or o.name == 'floor_' + R['only'])
                ref = cam.location if R['camera']['kind'] == 'eye' else Vector(R['camera']['target'])
                info['lod_culled'] = lod_cull(objs, ref) if R['camera']['kind'] != 'thumb' else 0
                if R.get('probe'):  # debugging: which object and material sit under these pixels
                    deps = bpy.context.evaluated_depsgraph_get()
                    info['probe'] = []
                    for px, py in R['probe']:
                        fr = cam.data.view_frame(scene=sc)  # top-right, bottom-right, bottom-left, top-left (camera space)
                        u, v = px / W, 1 - py / H
                        bottom, top = fr[2] + (fr[1] - fr[2]) * u, fr[3] + (fr[0] - fr[3]) * u
                        pt = bottom + (top - bottom) * v
                        d = (cam.matrix_world.to_3x3() @ pt).normalized()
                        hit, loc, nrm, fi, ob, mx = sc.ray_cast(deps, cam.matrix_world.translation, d)
                        mat = None
                        if hit and ob and ob.type == 'MESH' and ob.data.polygons and fi < len(ob.data.polygons):
                            mi = ob.data.polygons[fi].material_index
                            mat = ob.data.materials[mi].name if mi < len(ob.data.materials) else None
                        info['probe'].append({'px': [px, py], 'object': ob.name if hit else None, 'mesh': ob.data.name if hit else None, 'material': mat,
                                              'at': list(loc) if hit else None})
                if R.get('marks'):
                    info['marks'] = {m['id']: project(cam, [m['pos']], W, H)[0] for m in R['marks']}
                bpy.ops.render.render(write_still=True)
                info['seconds'] = round(time.time() - t, 2)
                info['build_seconds'] = round(t_build, 2)
                info['stats'] = dict(STATS)
                if R.get('info_out'):
                    json.dump(info, open(R['info_out'], 'w'), indent=1)
                print('RENDER_OK %d %d %.2f' % (si, ri, time.time() - t), flush=True)
            except Exception as ex:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                print('RENDER_FAIL %d %d %r' % (si, ri, ex), flush=True)
        print('SCENE_OK %d build %.2f' % (si, t_build), flush=True)


main()
