"""light_render (ref): night and day renders of a lit map piece with the light values read back from the files.

    blender -b --factory-startup -P light_render.py -- <lights.json>

Needs map_lights.py steps lights, readback and place (and <out>/render/ground.json written by map_lights step render).
- Sollumz imports every lit .ydr (geometry, materials, its own read of the lights: a second, independent read-back that
  is compared with the spec and written to render/sollumz_lights.json). Its lights are then replaced by lights built
  from CodeWalker's read-back (readback.jsonl), so the render shows what the file holds.
- Falloff: Cycles light node tree reproduces CodeWalker's deferred-light formula (CodeWalker.Shaders LightPS.hlsli):
  d = dist / Falloff, atten = saturate((1 - d) / (1 + d*d*FalloffExponent)); inverse-square is cancelled through the
  Light Falloff node (Linear output = dist with strength 1). Spot cone: Blender spot_size = 2 * outer, blend =
  (outer - inner) / outer (Blender's blend is smooth, CodeWalker's ramp is linear).
- Scale: 1 game unit (Intensity * atten = 1) lights a white diffuse surface to its own albedo (radiance = albedo):
  P = 4 pi^2 * Intensity watts with constant falloff. Emissive faces: emission strength = emissiveMultiplier.
- A light is on in a render only when its TimeFlags hold that hour (night 22:00, day 13:00); emissivenight faces are
  dark by day.
EZ_LR_SAMPLES=<n> overrides the samples (quick look-dev runs). Writes <out>/render/night.png, night_close.png, night_top.png (orthographic: where the light pools fall), night_far.png (300-600 m LODLights glow points from the ymap read-back), day.png.
Cameras (ref, ref): wide, close (the sign, else a lamp), top and far (300-600 m) are placed from the real light positions, azimuth chosen by a ray-cast clear line.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lodlights  # noqa: E402

import addon_utils
import bpy
from mathutils import Matrix, Quaternion, Vector

K_WATT = 4 * math.pi ** 2


def setup_engine(sc, samples):
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    # the light tree ranks lights by their inverse-square power, which the falloff node tree replaces; with a handful of
    # lights plain sampling is cheap (precaution, not a measured fault: ref's "missing" canopy pool was a misread top
    # view, the dark square is the roof's shadow from the street lamp)
    if hasattr(sc.cycles, 'use_light_tree'):
        sc.cycles.use_light_tree = False
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.image_settings.file_format = 'PNG'
    vt = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties['view_transform'].enum_items]
    sc.view_settings.view_transform = 'AgX' if 'AgX' in vt else 'Filmic'


def cw_light(name, g, mw, hour, scale):
    typ = {'Point': 'POINT', 'Spot': 'SPOT', 'Capsule': 'POINT'}[g['Type']]
    L = bpy.data.lights.new(name, typ)
    L.color = (g['ColorR'] / 255.0, g['ColorG'] / 255.0, g['ColorB'] / 255.0)
    L.shadow_soft_size = 0.05
    on = bool(g['TimeFlags'] >> hour & 1)
    L.energy = K_WATT * g['Intensity'] * scale if on else 0.0
    if typ == 'SPOT':
        outer = math.radians(min(g['ConeOuterAngle'], 89.9))
        L.spot_size = 2 * outer
        L.spot_blend = max(0.0, min(1.0, (g['ConeOuterAngle'] - g['ConeInnerAngle']) / max(g['ConeOuterAngle'], 1e-3)))
    L.use_nodes = True
    nt = L.node_tree
    for n in list(nt.nodes):
        if n.type == 'EMISSION':
            em = n
    lf = nt.nodes.new('ShaderNodeLightFalloff')
    lf.inputs['Strength'].default_value = 1.0
    lf.inputs['Smooth'].default_value = 0.0
    M = lambda op, a=None, b=None: _math(nt, op, a, b)
    dist = lf.outputs['Linear']                         # strength 1: Linear = distance to the light
    d = M('DIVIDE', dist, float(g['Falloff']))
    num = M('SUBTRACT', 1.0, d)
    den = M('ADD', 1.0, M('MULTIPLY', M('MULTIPLY', d, d), float(g['FalloffExponent'])))
    att = M('DIVIDE', num, den)
    att.use_clamp = True
    s = M('MULTIPLY', att, lf.outputs['Constant'])     # Constant = dist^2: cancels Cycles' inverse square
    nt.links.new(s.outputs[0], em.inputs['Strength'])
    o = bpy.data.objects.new(name, L)
    bpy.context.scene.collection.objects.link(o)
    p = Vector(g['Position'])
    dvec = Vector(g['Direction']) if g['Type'] != 'Point' else Vector((0, 0, -1))
    wp = mw @ p
    wd = (mw.to_3x3() @ dvec).normalized()
    o.matrix_world = Matrix.Translation(wp) @ wd.to_track_quat('-Z', 'Y').to_matrix().to_4x4()
    return o, on


def _math(nt, op, a, b):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v if hasattr(v, 'links') and not hasattr(v, 'outputs') else v.outputs[0], n.inputs[i])
    return n


def corona(name, g, mw, on):
    """Stand-in for the game's corona: a small emissive ball that casts no light (the real look is game-only)."""
    if not on or g['CoronaSize'] <= 0:
        return
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03 * g['CoronaSize'], segments=12, ring_count=8, location=mw @ Vector(g['Position']))
    o = bpy.context.active_object
    o.name = name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (g['ColorR'] / 255.0, g['ColorG'] / 255.0, g['ColorB'] / 255.0, 1)
    e.inputs['Strength'].default_value = 25.0 * g['CoronaIntensity']
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(e.outputs[0], out.inputs[0])
    o.data.materials.append(m)
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_glossy = False


def lodlight_glow(name, loc, rgb, intensity_byte, corona_byte, cam_pos):
    """Camera-facing soft radial glow billboard for one LODLight read back from the distantlights/lodlights ymap pair."""
    intensity = max(0.5, lodlights.decode_intensity(intensity_byte))
    cboost = min(int(corona_byte), 15)
    radius = min(2.8, max(1.1, (1.0 + 0.045 * intensity) * (1.0 + 0.03 * cboost)))
    strength = min(18.0, max(3.5, (2.2 + 0.42 * intensity) * (1.0 + 0.06 * cboost)))
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-radius, -radius, 0.0), (radius, -radius, 0.0), (radius, radius, 0.0), (-radius, radius, 0.0)],
                   [], [(0, 1, 2, 3)])
    me.uv_layers.new(name='UVMap')
    uv = me.uv_layers.active.data
    for i, c in enumerate(((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        uv[i].uv = c
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    p = Vector(loc)
    to_cam = (Vector(cam_pos) - p).normalized()
    o.matrix_world = Matrix.Translation(p) @ to_cam.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['UV'], sep.inputs['Vector'])
    M = lambda op, a=None, b=None: _math(nt, op, a, b)
    dx = M('SUBTRACT', sep.outputs['X'], 0.5)
    dy = M('SUBTRACT', sep.outputs['Y'], 0.5)
    r2 = M('ADD', M('MULTIPLY', dx, dx), M('MULTIPLY', dy, dy))
    # Tight pinpoint core + soft amber halo, both zero at disc edge (r = 0.5 -> r2 = 0.25)
    core = M('POWER', 2.7182818, M('MULTIPLY', r2, -550.0))
    halo = M('MULTIPLY', M('POWER', 2.7182818, M('MULTIPLY', r2, -32.0)), 0.20)
    edge = M('SUBTRACT', 1.0, M('DIVIDE', r2, 0.25))
    edge.use_clamp = True
    glow = M('MULTIPLY', M('ADD', core, halo), edge)
    em = nt.nodes.new('ShaderNodeEmission')
    lin = tuple((max(0.0, c / 255.0)) ** 2.2 for c in rgb)
    em.inputs['Color'].default_value = (lin[0], lin[1], lin[2], 1.0)
    nt.links.new(M('MULTIPLY', glow, strength).outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    outn = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(add.outputs[0], outn.inputs[0])
    o.data.materials.append(m)
    o.visible_shadow = False
    o.visible_diffuse = False
    o.visible_glossy = False
    return o


def far_ground_disc(centre, bz, radius):
    """Subtle dark ground horizon disc used only in the far night view so distant glow points sit on a real ground plane."""
    bpy.ops.mesh.primitive_circle_add(vertices=32, radius=radius, fill_type='NGON', location=(centre.x, centre.y, bz - 0.12))
    o = bpy.context.active_object
    o.name = 'far_ground'
    m = bpy.data.materials.new('far_ground')
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.025, 0.028, 0.032, 1.0)
    b.inputs['Roughness'].default_value = 0.95
    o.data.materials.append(m)
    return o


def fix_emissive(night):
    """Sollumz emissive materials: emission = diffuse texture x emissiveMultiplier; emissivenight off by day."""
    for m in bpy.data.materials:
        sp = getattr(m, 'shader_properties', None)
        fn = sp.filename if sp else ''
        if 'emissive' not in fn or not m.node_tree:
            continue
        nt = m.node_tree
        mult = nt.nodes.get('emissiveMultiplier')
        mv = mult.get(0) if mult is not None and hasattr(mult, 'get') else 1.0
        try:
            mv = float(mult.get(0))
        except Exception:
            mv = float(getattr(mult, 'X', 8.0)) if mult is not None else 8.0
        em = next((n for n in nt.nodes if n.type == 'EMISSION'), None)
        tex = nt.nodes.get('DiffuseSampler')
        if em is None:
            continue
        if tex is not None:
            nt.links.new(tex.outputs['Color'], em.inputs['Color'])
            bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf is not None:                      # by day an emissivenight face shows its texture unlit
                nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        for l in list(em.inputs['Strength'].links):
            nt.links.remove(l)
        em.inputs['Strength'].default_value = 0.0 if (fn.startswith('emissivenight') and not night) else mv
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        mix = next((n for n in nt.nodes if n.type == 'MIX_SHADER'), None)
        outn = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if 'ez_mix_from' not in m and mix is not None:
            m['ez_mix_from'] = 1
        if outn is not None:                         # by day an emissivenight face is plain lit texture
            src = mix if (mix is not None and (night or not fn.startswith('emissivenight'))) else bsdf
            if src is not None:
                nt.links.new(src.outputs[0], outn.inputs['Surface'])
        m['ez_emissive'] = '%s x%.3g' % (fn, mv)
        print('EMISSIVE', m.name, fn, 'x%.3g' % mv, 'night' if night else 'day', 'strength', em.inputs['Strength'].default_value)


def ground_mesh(path, origin):
    tris = json.load(open(path))
    me = bpy.data.meshes.new('ground')
    verts, faces = [], []
    for t in tris:
        i = len(verts)
        verts += [(p[0] - origin[0], p[1] - origin[1], p[2]) for p in t]
        faces.append((i, i + 1, i + 2))
    me.from_pydata(verts, [], faces)
    me.validate()
    o = bpy.data.objects.new('ground', me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new('ground')
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.20, 0.20, 0.19, 1)    # asphalt / concrete albedo ~0.2
    b.inputs['Roughness'].default_value = 0.85
    me.materials.append(m)


def figure(loc):
    """1.78 m stand-in person for scale (albedo 0.35)."""
    bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=1.5, location=(loc[0], loc[1], loc[2] + 0.75))
    b = bpy.context.active_object
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(loc[0], loc[1], loc[2] + 1.64))
    h = bpy.context.active_object
    m = bpy.data.materials.new('fig')
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.35, 0.3, 0.27, 1)
    for o in (b, h):
        o.data.materials.append(m)


def pick_camera(sc, target, points, dist, height, start_az, require_ground=True):
    """Camera position that sees `target` and the lit `points` (ref). The fixed cameras of ref stood at one offset from
    the site origin and looked at one fixed spot: on any other layout (a car-dealer map: seven lamps over 30 m beside the
    showroom) they faced a wall or empty ground and the night views came out black. Here the camera stands `dist` m from
    the target (az 0 = south of it, looking north) and the azimuth nearest `start_az` with a clear line to most points wins
    (scene ray casts; a camera with no ground under it or inside geometry scores low)."""
    deps = bpy.context.evaluated_depsgraph_get()
    best = None
    for k in range(19):
        az = start_az + (-1 if k % 2 else 1) * 20.0 * ((k + 1) // 2)
        r = math.radians(az)
        cam = Vector((target.x + dist * math.sin(r), target.y - dist * math.cos(r), target.z + height))
        seen = 0
        for p in points:
            d = Vector(p) - cam
            n = d.length
            hit = sc.ray_cast(deps, cam, d.normalized(), distance=max(n - 0.4, 0.1))[0] if n > 0.5 else False
            seen += 0 if hit else 1
        score = seen / max(len(points), 1)
        under = sc.ray_cast(deps, cam, Vector((0, 0, -1)), distance=height + 6.0)[0] if require_ground else True
        walled = sum(sc.ray_cast(deps, cam, Vector(v), distance=0.8)[0] for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)))
        score = score - (0.5 if not under else 0.0) - 0.3 * walled
        if best is None or score > best[0] + 1e-9:
            best = (score, cam, az)
        if score >= 0.999:
            break
    return best


def frame_plan(sc, placed, rb, specm, bz, site_origin):
    """Camera presets from where the lights really are: wide view, close view of the sign (or a lamp), top view."""
    pts, ents = [], []
    for m, mw in placed:
        ents.append((m, mw.translation.copy()))
        for g in rb.get(m, []):
            pts.append(mw @ Vector(g['Position']))
    if not ents:
        return None
    allp = pts + [e[1] for e in ents]
    C = Vector((sum(p.x for p in allp) / len(allp), sum(p.y for p in allp) / len(allp), bz))
    R = max(math.hypot(p.x - C.x, p.y - C.y) for p in allp) + 3.0
    zmax = max(p.z for p in allp)
    sample = (pts + [e[1] + Vector((0, 0, 1.0)) for e in ents])[:40]
    wd = max(12.0, 1.5 * R + 4.0)
    tw = Vector((C.x, C.y, bz + 1.6))
    wide = pick_camera(sc, tw, sample, wd, max(2.6, 0.28 * wd), 22.0)
    sign = next((e for e in ents if specm.get(e[0], {}).get('kind') == 'sign'), None)
    if sign is not None:
        tc = Vector((sign[1].x, sign[1].y, max([p.z for p in pts if (p - sign[1]).length < 3.0] or [bz + 1.5])))
        csample = [p for p in pts if (p - sign[1]).length < 4.0] + [tc]
        cdist = 7.0
    else:
        e0 = ents[0][1]
        near = [p for p in pts if (p - e0).length < 4.0] or [e0]
        tc = Vector((e0.x, e0.y, bz + 0.55 * max(p.z - bz for p in near)))
        csample = near + [tc]
        cdist = max(7.0, 1.2 * (max(p.z for p in near) - bz))
    close = pick_camera(sc, tc, csample, cdist, 0.7, -20.0)
    return {'C': C, 'R': R, 'zmax': zmax, 'wide': (wide, tw), 'close': (close, tc)}


def sollumz_lights_from(objs):
    """Extract Sollumz light records from imported objects; read cone angles only on SPOT lights."""
    sl = []
    for o in objs:
        if o.type != 'LIGHT':
            continue
        lp = o.data.light_properties
        is_spot = o.data.type == 'SPOT'
        sl.append({
            'type': o.data.type,
            'pos': [round(x, 4) for x in o.matrix_basis.translation],
            'color': [round(c, 4) for c in o.data.color],
            'intensity': lp.intensity, 'falloff': lp.falloff, 'falloff_exponent': lp.falloff_exponent,
            'corona_size': lp.corona_size,
            'cone_inner': lp.cone_inner_angle if is_spot else 0.0,
            'cone_outer': lp.cone_outer_angle if is_spot else 0.0,
        })
    return sl


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    spec = json.load(open(a[0], encoding='utf-8'))
    out = spec['out']
    rd = os.path.join(out, 'render')
    plc = json.load(open(os.path.join(out, 'place', 'placements_all.json'), encoding='utf-8'))
    rb = {}
    for ln in open(os.path.join(out, 'readback.jsonl'), encoding='utf-8'):
        r = json.loads(ln)
        if r['kind'] == 'light':
            rb.setdefault(r['name'], []).append(r)
    site = spec['site']
    origin = (site['x'], site['y'])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("Sollumz", default_set=True, persistent=True)
    lit = os.path.join(out, 'lit') + os.sep
    sollumz = {}
    placed = []
    for e in plc['entities']:
        m = e['archetype']
        before = set(bpy.data.objects)
        bpy.ops.sollumz.import_ytyp_io(directory=lit, files=[{'name': m + '.ytyp'}])
        bpy.ops.sollumz.import_assets(directory=lit, files=[{'name': m + '.ydr'}])
        new = [o for o in bpy.data.objects if o not in before]
        root = next(o for o in new if o.parent is None and o.type == 'EMPTY')
        q = e['q']
        mw = Matrix.Translation((e['pos'][0] - origin[0], e['pos'][1] - origin[1], e['pos'][2])) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()
        root.matrix_world = mw
        sl = sollumz_lights_from(new)
        for o in new:
            if o.type == 'MESH' and (o.name.startswith('Bound') or (o.parent and o.parent.name.endswith('.col'))):
                o.hide_render = True
                o.hide_viewport = True     # collision meshes: never drawn, and ray casts for the camera pick skip them
        for o in [o for o in new if o.type == 'LIGHT']:
            bpy.data.objects.remove(o, do_unlink=True)
        sollumz[m] = sl
        placed.append((m, mw))
    # Import any unplaced spec models (e.g. interior-kind) solely for Sollumz read-back, then unlink them.
    for m in spec['models']:
        if m in sollumz or not os.path.isfile(os.path.join(lit, m + '.ydr')):
            continue
        before = set(bpy.data.objects)
        if os.path.isfile(os.path.join(lit, m + '.ytyp')):
            bpy.ops.sollumz.import_ytyp_io(directory=lit, files=[{'name': m + '.ytyp'}])
        bpy.ops.sollumz.import_assets(directory=lit, files=[{'name': m + '.ydr'}])
        new = [o for o in bpy.data.objects if o not in before]
        sollumz[m] = sollumz_lights_from(new)
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
    json.dump(sollumz, open(os.path.join(rd, 'sollumz_lights.json'), 'w'), indent=1)
    # second read-back verdict: Sollumz's reader against the spec
    verdict = {}
    for m, M in spec['models'].items():
        S = sollumz.get(m, [])
        exp = M['lights']
        bad = []
        if len(S) != len(exp):
            bad.append('count %d != %d' % (len(S), len(exp)))
        for i, (s, L) in enumerate(zip(S, exp)):
            for k_s, k_l in (('intensity', 'intensity'), ('falloff', 'range'), ('falloff_exponent', 'falloff_exp')):
                if abs(s[k_s] - float(L.get(k_l, 0))) > 1e-3:
                    bad.append('#%d %s %s != %s' % (i, k_s, s[k_s], L.get(k_l)))
            if max(abs(s['pos'][j] - L['pos'][j]) for j in range(3)) > 1e-3:
                bad.append('#%d pos %s != %s' % (i, s['pos'], L['pos']))
            if s['type'] == 'SPOT':                   # Sollumz keeps the half angles in radians (outer = spot_size / 2)
                for k_s, k_l in (('cone_inner', 'cone_inner'), ('cone_outer', 'cone_outer')):
                    if abs(math.degrees(s[k_s]) - float(L.get(k_l, 0))) > 0.01:
                        bad.append('#%d %s %.3f deg != %s' % (i, k_s, math.degrees(s[k_s]), L.get(k_l)))
            if (s['type'] == 'SPOT') != (L.get('type') == 'spot'):
                bad.append('#%d type %s != %s' % (i, s['type'], L.get('type')))
        verdict[m] = bad
        print('SOLLUMZ', m, len(S), 'lights', 'match' if not bad else bad[:4])
    json.dump(verdict, open(os.path.join(rd, 'sollumz_verdict.json'), 'w'), indent=1)
    ground_mesh(os.path.join(rd, 'ground.json'), origin)
    bpy.context.view_layer.update()
    plan = frame_plan(bpy.context.scene, placed, rb, spec['models'], plc['site']['base_z'], origin)
    sc = bpy.context.scene
    cam_d = bpy.data.cameras.new('cam')
    cam_d.lens = 24
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    bz = plc['site']['base_z']
    world = bpy.data.worlds.new('w')
    sc.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    if plan is not None:
        (wscore, wcam, waz), wt = plan['wide']
        (cscore, ccam, caz), ct = plan['close']
        top = Vector((plan['C'].x, plan['C'].y, bz + 30.0))
        topl = Vector((plan['C'].x, plan['C'].y + 1e-7, bz))
        ortho = max(16.0, 2 * plan['R'] + 4.0)
        figure((plan['C'].x - 2.0, plan['C'].y - 2.6, bz + 0.25))
        print('CAMERAS wide az %.0f clear %.2f dist %.1f | close az %.0f clear %.2f | top ortho %.1f centre (%.1f, %.1f)' % (
            waz, wscore, (wcam - wt).length, caz, cscore, ortho, plan['C'].x, plan['C'].y))
        views = [('night', 22, True, tuple(wcam), tuple(wt), 128),
                 ('night_close', 22, True, tuple(ccam), tuple(ct), 128),
                 ('night_top', 22, True, tuple(top), tuple(topl), 96),
                 ('day', 13, False, tuple(wcam), tuple(wt), 48)]
    else:
        ortho = 16.0
        figure((-2.0, -2.6, bz + 0.25))
        views = [('night', 22, True, (3.5, -12.5, bz + 4.2), (-2.2, 1.6, bz + 1.6), 128),
                 ('night_close', 22, True, (-0.8, -6.0, bz + 2.4), (-2.6, 2.4, bz + 2.0), 128),
                 ('night_top', 22, True, (-2.4, 1.6, bz + 30.0), (-2.4, 1.6000001, bz), 96),
                 ('day', 13, False, (3.5, -12.5, bz + 4.2), (-2.2, 1.6, bz + 1.6), 48)]
    lod_rb = lodlights.load_for_render(out, spec['name'])
    lod_entries = (lod_rb or {}).get('entries') or []
    far_meta = None
    if lod_entries:
        lod_pts = [Vector((e['position'][0] - origin[0], e['position'][1] - origin[1], e['position'][2]))
                   for e in lod_entries if (int(e['timeAndStateFlags']) >> 22) & 1]
        if lod_pts:
            fc = Vector((sum(p.x for p in lod_pts) / len(lod_pts), sum(p.y for p in lod_pts) / len(lod_pts),
                         sum(p.z for p in lod_pts) / len(lod_pts)))
            fr = max(math.hypot(p.x - fc.x, p.y - fc.y) for p in lod_pts) + 3.0
            fdist = lodlights.far_camera_distance(fr)
            fheight = max(35.0, 0.14 * fdist)
            fscore, fcam, faz = pick_camera(sc, fc, lod_pts[:40], fdist, fheight, 22.0, require_ground=False)
            far_meta = (fc, fdist, fscore, faz)
            views.append(('night_far', 22, True, tuple(fcam), tuple(fc), 64))
            print('LODLIGHTS_FAR n=%d dist=%.1f height=%.1f az=%.0f clear=%.2f centre=(%.1f, %.1f, %.1f)' % (
                len(lod_pts), fdist, fheight, faz, fscore, fc.x, fc.y, fc.z))
    for name, hour, night, cpos, look, samples in views:
        for o in [o for o in bpy.data.objects if o.type == 'LIGHT' or o.name.startswith(('corona', 'lodglow_', 'far_ground'))]:
            bpy.data.objects.remove(o, do_unlink=True)
        n_on = 0
        if name == 'night_far':
            for i, e in enumerate(lod_entries):
                if not ((int(e['timeAndStateFlags']) >> hour) & 1):
                    continue
                r, g_, b_, ib = lodlights.unpack_rgbi(e['RGBI'])
                loc = (e['position'][0] - origin[0], e['position'][1] - origin[1], e['position'][2])
                lodlight_glow('lodglow_%d' % i, loc, (r, g_, b_), ib, e['coronaIntensity'], cpos)
                n_on += 1
            if far_meta is not None:
                far_ground_disc(far_meta[0], bz, max(far_meta[1] + 250.0, 900.0))
        else:
            for m, mw in placed:
                for i, g in enumerate(rb.get(m, [])):
                    o, on = cw_light('%s_l%d' % (m, i), g, mw, hour, 1.0)
                    n_on += on
                    print('LIGHT', name, o.name, 'at', tuple(round(x, 2) for x in o.matrix_world.translation), 'aim', tuple(round(x, 2) for x in -o.matrix_world.to_3x3().col[2]), 'W %.0f' % o.data.energy)
                    corona('corona_%s_%d' % (m, i), g, mw, on and night)
        fix_emissive(night)
        if night:
            bg.inputs['Color'].default_value = (0.004, 0.007, 0.016, 1) if name == 'night_far' else (0.006, 0.009, 0.018, 1)
            bg.inputs['Strength'].default_value = 1.0
            moon = bpy.data.lights.new('moon', 'SUN')
            moon.energy = 0.08 if name == 'night_far' else 0.03
            moon.color = (0.6, 0.7, 1.0)
            mo = bpy.data.objects.new('moon', moon)
            sc.collection.objects.link(mo)
            mo.rotation_euler = (math.radians(50), 0, math.radians(30))
            sc.view_settings.exposure = 0.0
        else:
            bg.inputs['Color'].default_value = (0.45, 0.6, 0.85, 1)
            bg.inputs['Strength'].default_value = 1.0
            sun = bpy.data.lights.new('sun', 'SUN')
            sun.energy = 4.0
            sun.angle = math.radians(1.0)
            so = bpy.data.objects.new('sun', sun)
            sc.collection.objects.link(so)
            so.rotation_euler = (math.radians(40), 0, math.radians(-35))
            sc.view_settings.exposure = -0.4
        setup_engine(sc, int(os.environ.get('EZ_LR_SAMPLES', samples)))
        cam_d.type = 'ORTHO' if name.endswith('_top') else 'PERSP'
        cam_d.lens = 50 if name == 'night_far' else 24
        cam_d.ortho_scale = ortho
        cam_d.clip_start = 27.4 if name.endswith('_top') else (0.5 if name == 'night_far' else 0.1)
        cam_d.clip_end = 2500.0 if name == 'night_far' else 1000.0
        cam.location = cpos
        cam.rotation_euler = (Vector(look) - Vector(cpos)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(rd, name + '.png')
        bpy.ops.render.render(write_still=True)
        print('RENDER', name, 'hour', hour, 'lights on', n_on, '->', sc.render.filepath)


if __name__ == '__main__':
    main()
