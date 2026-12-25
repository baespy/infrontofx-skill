"""map_lights: lights inside map pieces. A light spec -> lights and emissive materials written into the .ydr,
read back through CodeWalker and compared field by field, gated against the value ranges real GTA V lights use, placed
on the real map, and rendered at night and by day in Blender with the same values.

    python -I map_lights.py <lights.json> [--from models|props|lights|readback|gate|place|lodlights|render] [--only step]
    python -I map_lights.py --mutations <lights.json>     gate self-test: broken specs must fail the named check
    python -I map_lights.py --ref <out.json> [--max N]    rescan base-game lights (LightDump + light_ref, ~40 s)

Spec (JSON):
  name, out                       job name, build folder
  models: {<model name>: {
      kind        street | sign | interior (picks the reference group and the light budget)
      source      optional .blend/.glb (prop pipeline file route); default: the built-in test fixture of that name
      emissive    {<source material name>: {"shader": "emissive.sps|emissivenight.sps|emissivestrong.sps|...",
                                            "multiplier": 1..16}}
      lights: [{
        type      point | spot | capsule
        pos       [x, y, z] model space (m)        dir   [x, y, z] (spot/capsule axis; default down)
        color     [r, g, b] 0-255  or  "kelvin": 3500
        intensity game units (base game: 0.2-64, p50 4-11)
        range     m (= Falloff; base game street spot 2-25 m, sign 0.5-15, interior 0.1-21)
        falloff_exp  FalloffExponent (base game 1-256; p50 8-64)
        cone_inner, cone_outer   degrees, half angles, inner <= outer <= 90 (spot)
        extent    capsule length (m)
        hours     "night" (20:00-06:00, the street-lamp value 15728703), "all", or a list of hours 0-23
        flicker   Flashiness (0 = steady; base game also uses 3, 11, 15, 19, ...)
        corona    [size, intensity]   shadows  true|false   volume  [intensity, size_scale]   flags  raw override
      }]}}
  site: {"x", "y", "z", "world": [world.csv], "placements": [{"model", "dx", "dy", "heading"}]}
Outputs in out: models/, props/<model>/ (prop pipeline build), lit/<model>.ydr + .ytyp (the files to stream),
readback.json, gate.json, place/ (map_build + <name>_lodlights.ymap + <name>_distantlights.ymap), lodlights_readback.json,
render/{night,night_close,night_top,night_far,day}.png + sheet.jpg, report.json (seconds per step).
Nothing here installs anything on a server.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import lodlights  # noqa: E402

SKILLS = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PROP = os.path.join(SKILLS, 'prop-forge', 'pipeline', 'scripts')
BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
CWPS = os.path.join(PROP, 'cw.ps1')
RANGES = os.path.join(HERE, 'light_ranges.json')
LD_EXE = os.path.dirname(mapkit.EXE) + '/LightDump.exe'
STEPS = ['models', 'props', 'lights', 'readback', 'gate', 'place', 'lodlights', 'render']
NIGHT = list(range(0, 6)) + list(range(20, 24))          # 15728703: the base-game street-lamp hours
FLAG = {n: i for i, n in enumerate(['interior_only', 'exterior_only', 'dont_use_in_cutscene', 'vehicle', 'ignore_light_state',
        'texture_projection', 'cast_shadows', 'static_shadows', 'dynamic_shadows', 'calc_from_sun', 'enable_buzzing',
        'force_buzzing', 'draw_volume', 'no_specular', 'both_int_and_ext', 'corona_only', 'not_in_reflection',
        'only_in_reflection', 'enable_culling_plane', 'enable_vol_outer_color', 'higher_res_shadows', 'only_low_res_shadows',
        'far_lod_light', 'dont_light_alpha', 'cast_shadows_if_possible', 'cutscene', 'moving_light_source',
        'use_vehicle_twin', 'force_medium_lod_light', 'corona_only_lod_light'])}
EMISSIVE_SHADERS = ('emissive.sps', 'emissivenight.sps', 'emissivestrong.sps', 'emissive_alpha.sps', 'emissivenight_alpha.sps',
                    'emissivestrong_alpha.sps', 'emissive_speclum.sps')
# light budget per model (base game lights_per_model p95: street 4, sign 13; a single interior fixture 1-3, whole
# interior ceilings carry up to 78)
BUDGET = {'street': 4, 'sign': 14, 'interior': 8}


# ------------------------------------------------------------------------------------------------ spec -> game values

def kelvin_rgb(k):
    """Blackbody-ish RGB 0-255 (Tanner Helland fit)."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return [int(max(0, min(255, round(v)))) for v in (r, g, b)]


def hours_mask(h):
    hrs = NIGHT if h in (None, 'night') else list(range(24)) if h == 'all' else list(h)
    m = 0
    for x in hrs:
        m |= 1 << int(x)
    return m


def norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v] if n > 1e-9 else [0.0, 0.0, 0.0]


def tangent_of(d):
    up = [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0]
    t = [up[1] * d[2] - up[2] * d[1], up[2] * d[0] - up[0] * d[2], up[0] * d[1] - up[1] * d[0]]
    return norm(t)


def game_light(L, i):
    """One spec light -> the LightAttributes field values (names as CodeWalker reads them back)."""
    typ = {'point': 'Point', 'spot': 'Spot', 'capsule': 'Capsule'}[L.get('type', 'point')]
    col = kelvin_rgb(L['kelvin']) if 'kelvin' in L else [int(c) for c in L['color']]
    d = norm(L.get('dir', [0, 0, -1]))
    flags = 0
    if L.get('shadows'):
        flags |= 1 << FLAG['static_shadows'] | 1 << FLAG['dynamic_shadows']
    for f in L.get('flag_names', []):
        flags |= 1 << FLAG[f]
    if 'flags' in L:
        flags = int(L['flags'])
    cor = L.get('corona', [0.0, 1.0])
    vol = L.get('volume', [1.0, 1.0])
    rng = float(L.get('range', 5.0))
    ext = float(L.get('extent', 1.0))
    return {
        'Position': [float(x) for x in L['pos']], 'ColorR': col[0], 'ColorG': col[1], 'ColorB': col[2],
        'Flashiness': int(L.get('flicker', 0)), 'Intensity': float(L.get('intensity', 4.0)), 'Flags': flags, 'BoneId': 0,
        'Type': typ, 'GroupId': 0, 'TimeFlags': hours_mask(L.get('hours')), 'Falloff': rng,
        'FalloffExponent': float(L.get('falloff_exp', 32.0)), 'CullingPlaneNormal': [-x for x in d], 'CullingPlaneOffset': rng,
        'VolumeIntensity': float(vol[0]), 'VolumeSizeScale': float(vol[1]), 'LightHash': (mapkit.joaat('ezl%d' % i) & 0xFF),
        'VolumeOuterIntensity': 1.0, 'CoronaSize': float(cor[0]), 'VolumeOuterExponent': 1.0,
        'ShadowFadeDistance': float(L.get('shadow_fade', 40.0 if L.get('shadows') else 0.0)),
        'SpecularFadeDistance': float(L.get('specular_fade', 40.0)), 'LightFadeDistance': float(L.get('light_fade', 0.0)),
        'ShadowNearClip': 0.01, 'CoronaIntensity': float(cor[1]), 'CoronaZBias': 0.1, 'Direction': d, 'Tangent': tangent_of(d),
        'ConeInnerAngle': float(L.get('cone_inner', 10.0)), 'ConeOuterAngle': float(L.get('cone_outer', 90.0 if typ != 'Spot' else 60.0)),
        'Extent': [ext, ext, ext] if typ == 'Capsule' else [1.0, 1.0, 1.0], 'ProjectedTextureHash': 0,
    }


def light_xml(g):
    """CodeWalker <Lights><Item> layout (taken from a base-game ydr dumped by cw.ps1 toxml)."""
    f = lambda v: ('%.6f' % v).rstrip('0').rstrip('.') if isinstance(v, float) else str(v)
    v3 = lambda n, v: '<%s x="%s" y="%s" z="%s" />' % (n, f(float(v[0])), f(float(v[1])), f(float(v[2])))
    val = lambda n, v: '<%s value="%s" />' % (n, f(v))
    parts = [v3('Position', g['Position']), '<Colour r="%d" g="%d" b="%d" />' % (g['ColorR'], g['ColorG'], g['ColorB']),
             val('Flashiness', g['Flashiness']), val('Intensity', g['Intensity']), val('Flags', g['Flags']), val('BoneId', g['BoneId']),
             '<Type>%s</Type>' % g['Type'], val('GroupId', g['GroupId']), val('TimeFlags', g['TimeFlags']), val('Falloff', g['Falloff']),
             val('FalloffExponent', g['FalloffExponent']), v3('CullingPlaneNormal', g['CullingPlaneNormal']),
             val('CullingPlaneOffset', g['CullingPlaneOffset']), val('Unknown45', 0), val('Unknown46', 0),
             val('VolumeIntensity', g['VolumeIntensity']), val('VolumeSizeScale', g['VolumeSizeScale']),
             '<VolumeOuterColour r="255" g="255" b="255" />', val('LightHash', g['LightHash']),
             val('VolumeOuterIntensity', g['VolumeOuterIntensity']), val('CoronaSize', g['CoronaSize']),
             val('VolumeOuterExponent', g['VolumeOuterExponent']), val('LightFadeDistance', g['LightFadeDistance']),
             val('ShadowBlur', 0), val('ShadowFadeDistance', g['ShadowFadeDistance']),
             val('SpecularFadeDistance', g['SpecularFadeDistance']), val('VolumetricFadeDistance', 0.0),
             val('ShadowNearClip', g['ShadowNearClip']), val('CoronaIntensity', g['CoronaIntensity']), val('CoronaZBias', g['CoronaZBias']),
             v3('Direction', g['Direction']), v3('Tangent', g['Tangent']), val('ConeInnerAngle', g['ConeInnerAngle']),
             val('ConeOuterAngle', g['ConeOuterAngle']), v3('Extent', g['Extent']), '<ProjectedTextureHash />']
    return '  <Item>\n' + '\n'.join('   ' + p for p in parts) + '\n  </Item>\n'


# ------------------------------------------------------------------------------------------------ steps

def run(cmd, log, **kw):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding='utf-8', errors='replace', **kw)
    log.write('$ %s\n%s%s\n' % (' '.join(map(str, cmd))[:400], p.stdout, p.stderr))
    log.flush()
    if p.returncode != 0:
        raise RuntimeError('%s failed (exit %d): %s' % (os.path.basename(str(cmd[0])), p.returncode, (p.stdout + p.stderr)[-1500:]))
    return p.stdout


def sign_texture(path, text='PALETO MOTORS'):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    W, H = 1652, 256                      # 4.0 m x 0.62 m face; resized to 1024 x 256 (power of two)
    bg = Image.new('RGB', (W, H), (10, 16, 34))
    glow = Image.new('RGB', (W, H), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    font = None
    for f in ('C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/segoeuib.ttf'):
        if os.path.exists(f):
            font = ImageFont.truetype(f, 150)
            break
    font = font or ImageFont.load_default()
    bb = d.textbbox((0, 0), text, font=font)
    x, y = (W - (bb[2] - bb[0])) // 2 - bb[0], (H - (bb[3] - bb[1])) // 2 - bb[1]
    d.text((x, y), text, font=font, fill=(255, 226, 170))
    d.rectangle([14, 14, W - 15, H - 15], outline=(40, 170, 230), width=6)
    halo = glow.filter(ImageFilter.GaussianBlur(14))
    img = Image.blend(bg, halo, 0.0)
    from PIL import ImageChops
    img = ImageChops.add(ImageChops.add(bg, ImageChops.multiply(halo, Image.new('RGB', (W, H), (150, 150, 150)))), glow)
    img.resize((1024, 256), Image.LANCZOS).save(path)


def step_models(spec, out, log):
    md = os.path.join(out, 'models')
    os.makedirs(md, exist_ok=True)
    tex = os.path.join(md, 'sign_face.png')
    sign_texture(tex, spec.get('sign_text', 'PALETO MOTORS'))
    need = [m for m, M in spec['models'].items() if not M.get('source')]
    if need:
        txt = run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'light_models.py'), '--', md, tex], log)
        for ln in txt.splitlines():
            if ln.startswith('MODEL'):
                print('   ', ln)


def step_props(spec, out, log):
    for m, M in spec['models'].items():
        src = M.get('source') or os.path.join(out, 'models', m + '.blend')
        ps = {'name': m, 'out': os.path.join(out, 'props', m).replace('\\', '/'), 'source': {'type': 'file', 'path': src},
              'max_tris': int(M.get('max_tris', 4000)), 'texture_max': 1024, 'collision': M.get('collision', 'boxes'),
              'collision_slabs': 12, 'lod_dist': float(M.get('lod_dist', 150)), 'flags': 32,
              'emissive': max([e.get('multiplier', 8.0) for e in M.get('emissive', {}).values()] or [8.0])}
        os.makedirs(ps['out'], exist_ok=True)
        sp = os.path.join(ps['out'], 'prop_spec.json')
        json.dump(ps, open(sp, 'w'), indent=1)
        p = subprocess.run([sys.executable, '-I', os.path.join(PROP, 'build_prop.py'), sp], capture_output=True, text=True, encoding='utf-8', errors='replace')
        log.write(p.stdout + p.stderr)
        last = [ln for ln in p.stdout.splitlines() if ln.startswith('BUILD')]
        print('    %s: %s' % (m, last[-1] if last else 'no result'))
        if p.returncode != 0:
            raise RuntimeError('prop pipeline failed for %s: %s' % (m, p.stdout[-1500:]))


def shader_items(root):
    sg = root.find('ShaderGroup')
    return list(sg.find('Shaders')) if sg is not None else []


def step_lights(spec, out, log):
    lit = os.path.join(out, 'lit')
    os.makedirs(lit, exist_ok=True)
    expect = {}
    for m, M in spec['models'].items():
        pdir = os.path.join(out, 'props', m)
        prep = json.load(open(os.path.join(pdir, 'prep.json'), encoding='utf-8'))
        src_xml = os.path.join(pdir, 'cwxml', m + '.ydr.xml')
        work = os.path.join(lit, m + '_xml')
        if os.path.isdir(work):
            shutil.rmtree(work)
        shutil.copytree(os.path.join(pdir, 'cwxml'), work)
        # Sollumz's CWXML folder can miss textures it embedded in the binary (only 1 of 4 DDS): copy all of
        # prop pipeline's DDS beside the XML and into the per-model texture folder CodeWalker reads
        for d in (work, os.path.join(work, m)):
            os.makedirs(d, exist_ok=True)
            for f in os.listdir(os.path.join(pdir, 'tex')):
                if f.endswith('.dds'):
                    shutil.copy(os.path.join(pdir, 'tex', f), os.path.join(d, f))
        xml_path = os.path.join(work, m + '.ydr.xml')
        text = open(xml_path, encoding='utf-8').read()
        # emissive materials: shader variant + multiplier, matched by the diffuse texture prep gave that material
        tex_of = {mm['source']: mm['texture'] for mm in prep['materials']}
        root = ET.fromstring(text)
        changed = []
        for src_name, E in M.get('emissive', {}).items():
            tex = tex_of.get(src_name)
            hit = False
            for it in shader_items(root):
                names = [p.findtext('Name') for p in it.iter('Item') if p.get('type') == 'Texture']
                if tex not in names:
                    continue
                hit = True
                sh = E.get('shader', 'emissive.sps')
                it.find('FileName').text = sh
                it.find('Name').text = sh[:-4]
                for p in it.iter('Item'):
                    if p.get('name', '').lower() == 'emissivemultiplier':
                        p.set('x', str(float(E.get('multiplier', 8.0))))
                changed.append((src_name, sh, E.get('multiplier')))
            if not hit:
                raise RuntimeError('%s: no shader uses the texture of material %s (%s)' % (m, src_name, tex))
        lights = [game_light(L, i) for i, L in enumerate(M.get('lights', []))]
        lx = ET.fromstring('<Lights>\n' + ''.join(light_xml(g) for g in lights) + '</Lights>') if lights else None
        old = root.find('Lights')
        if old is not None:
            root.remove(old)
        if lx is not None:
            root.append(lx)
        ET.ElementTree(root).write(xml_path, encoding='utf-8', xml_declaration=True)
        dst = os.path.join(lit, m + '.ydr')
        run([shutil.which('powershell') or shutil.which('pwsh') or 'powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', CWPS, 'frombin', xml_path, dst], log)
        shutil.copy(os.path.join(pdir, 'stream', m + '.ytyp'), os.path.join(lit, m + '.ytyp'))
        expect[m] = {'lights': lights, 'emissive': changed}
        print('    %s: %d lights, emissive %s -> %s' % (m, len(lights), changed, dst))
    json.dump(expect, open(os.path.join(out, 'expected.json'), 'w'), indent=1)


def ensure_lightdump():
    src = os.path.join(HERE, 'light_dump.cs')
    if os.path.exists(LD_EXE) and os.path.getmtime(LD_EXE) >= os.path.getmtime(src):
        return LD_EXE
    fw = os.path.dirname(mapkit.CSC)
    refs = ['-r:' + mapkit.CW_DIR + '/' + d for d in ('CodeWalker.Core.dll', 'SharpDX.dll', 'SharpDX.Mathematics.dll')]
    r = subprocess.run([mapkit.CSC, '-nologo', '-optimize', '-nowarn:1701,1702'] + refs + ['-r:' + fw + '/netstandard.dll', '-out:' + LD_EXE, src],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('LightDump compile failed: ' + r.stdout[-2000:])
    return LD_EXE


def read_lights(files, out_jsonl):
    r = subprocess.run([ensure_lightdump(), mapkit.CW_DIR, 'files', out_jsonl] + list(files), capture_output=True, text=True)
    if r.returncode != 0 or 'FAIL' in r.stdout:
        raise RuntimeError('LightDump failed: ' + r.stdout[-1500:])
    rows = [json.loads(ln) for ln in open(out_jsonl, encoding='utf-8')]
    res = {}
    for row in rows:
        d = res.setdefault(row['name'], {'model': None, 'lights': []})
        if row['kind'] == 'model':
            d['model'] = row
        else:
            d['lights'].append(row)
    return res


def compare(exp, got):
    """Every spec field against the CodeWalker read-back. Floats are stored as float32: 1e-4 relative tolerance."""
    diffs = []
    for k, v in exp.items():
        g = got.get(k)
        if isinstance(v, list):
            bad = g is None or len(g) != len(v) or any(abs(float(a) - float(b)) > 1e-4 * max(1, abs(float(a))) for a, b in zip(v, g))
        elif isinstance(v, float):
            bad = g is None or abs(v - float(g)) > 1e-4 * max(1, abs(v))
        else:
            bad = g != v
        if bad:
            diffs.append({'field': k, 'spec': v, 'file': g})
    return diffs


def step_readback(spec, out, log):
    expect = json.load(open(os.path.join(out, 'expected.json'), encoding='utf-8'))
    files = [os.path.join(out, 'lit', m + '.ydr') for m in spec['models']]
    rb = read_lights(files, os.path.join(out, 'readback.jsonl'))
    res = {}
    for m, E in expect.items():
        got = rb.get(m, {'model': None, 'lights': []})
        per = []
        for i, g in enumerate(E['lights']):
            have = got['lights'][i] if i < len(got['lights']) else {}
            per.append({'i': i, 'fields': len(g), 'diffs': compare(g, have)})
        shaders = [s['shader'] for s in (got['model'] or {}).get('shaders', [])]
        res[m] = {'count_spec': len(E['lights']), 'count_file': len(got['lights']), 'lights': per, 'shaders': shaders,
                  'bbmin': (got['model'] or {}).get('bbmin'), 'bbmax': (got['model'] or {}).get('bbmax'),
                  'embedded': (got['model'] or {}).get('embedded', []), 'model_row': got['model']}
        nd = sum(len(p['diffs']) for p in per)
        print('    %s: %d/%d lights read back, %d fields compared, %d differ; shaders %s' % (
            m, len(got['lights']), len(E['lights']), sum(p['fields'] for p in per), nd, shaders))
    json.dump(res, open(os.path.join(out, 'readback.json'), 'w'), indent=1)
    return res


# ------------------------------------------------------------------------------------------------ gate

def gate(spec, rb, ranges):
    """Hard checks per model. rb = readback.json content (what CodeWalker reads from the built file)."""
    out = []
    G = ranges['groups']
    allg = G['all']
    flash_ok = {int(k) for k in allg['flashiness']}

    def ck(model, name, ok, detail=''):
        out.append({'model': model, 'check': name, 'ok': bool(ok), 'detail': detail})

    for m, M in spec['models'].items():
        R = rb.get(m) or {}
        kind = M.get('kind', 'street')
        grp = G.get(kind, allg)
        lights = [game_light(L, i) for i, L in enumerate(M.get('lights', []))]
        ck(m, 'readback: every light, every field', R.get('count_file') == len(lights) and all(not p['diffs'] for p in R.get('lights', [])),
           '%s/%d lights, diffs %s' % (R.get('count_file'), len(lights), [d for p in R.get('lights', []) for d in p['diffs']][:3]))
        ck(m, 'light budget', 0 < len(lights) <= BUDGET.get(kind, 8), '%d lights (budget %d for %s)' % (len(lights), BUDGET.get(kind, 8), kind))
        lo, hi = R.get('bbmin'), R.get('bbmax')
        for i, g in enumerate(lights):
            tag = '#%d %s' % (i, g['Type'])
            ref = allg.get(g['Type']) or {}
            imax = ref.get('Intensity', {}).get('max', 64)
            ck(m, tag + ' intensity in game range', 0 < g['Intensity'] <= imax, '%.3g (game %s..%s)' % (g['Intensity'], ref.get('Intensity', {}).get('min'), imax))
            fmax = (grp.get(g['Type']) or ref).get('Falloff', {}).get('max', 25)
            ck(m, tag + ' range (falloff) sane', 0.1 <= g['Falloff'] <= max(fmax, 1.0) * 1.2,
               '%.3g m (%s max %.3g)' % (g['Falloff'], kind, fmax))
            ck(m, tag + ' falloff exponent 1..256', 1 <= g['FalloffExponent'] <= 256, '%.3g' % g['FalloffExponent'])
            if g['Type'] == 'Spot':
                ck(m, tag + ' cone 0 <= inner <= outer <= 90', 0 <= g['ConeInnerAngle'] <= g['ConeOuterAngle'] <= 90,
                   'inner %.3g outer %.3g' % (g['ConeInnerAngle'], g['ConeOuterAngle']))
            if g['Type'] in ('Spot', 'Capsule'):
                ck(m, tag + ' direction is a unit vector', abs(math.sqrt(sum(c * c for c in g['Direction'])) - 1) < 1e-3, str(g['Direction']))
            ck(m, tag + ' on at night (22:00 and 02:00)', g['TimeFlags'] >> 22 & 1 and g['TimeFlags'] >> 2 & 1,
               'hours on %s' % [h for h in range(24) if g['TimeFlags'] >> h & 1])
            luma = 0.2126 * g['ColorR'] + 0.7152 * g['ColorG'] + 0.0722 * g['ColorB']
            ck(m, tag + ' colour visible', luma >= max(20, grp.get('colour_luma_0_255', {}).get('min', 20)), 'rgb %d,%d,%d luma %.0f' % (g['ColorR'], g['ColorG'], g['ColorB'], luma))
            ck(m, tag + ' flicker is a game value', g['Flashiness'] in flash_ok, str(g['Flashiness']))
            ck(m, tag + ' corona sane', 0 <= g['CoronaSize'] <= 5 and 0 <= g['CoronaIntensity'] <= 10, 'size %.3g intensity %.3g' % (g['CoronaSize'], g['CoronaIntensity']))
            if lo and hi:
                p = g['Position']
                o = max(max(lo[k] - p[k], p[k] - hi[k], 0) for k in range(3))
                ck(m, tag + ' position in or on the model box (<= 0.35 m out)', o <= 0.35, '%.3f m outside %s..%s' % (o, lo, hi))
        # emissive: the right shader, a sane multiplier, its texture embedded
        sh = R.get('model_row', {}) or {}
        emb = {e['name'].lower() for e in sh.get('embedded', [])}
        em = [s for s in sh.get('shaders', []) if 'emissive' in s['shader']]
        ck(m, 'emissive material present', bool(em) or not M.get('emissive'), '%d emissive shaders' % len(em))
        for s in em:
            prm = {k.lower(): v for k, v in s['params'].items()}       # CodeWalker names known hashes, else hash_<joaat>
            mult = prm.get('emissivemultiplier', prm.get('hash_5eebed48'))
            mult = mult[0] if isinstance(mult, list) else None
            ck(m, 'emissive %s multiplier 0.5..16' % s['shader'], mult is not None and 0.5 <= mult <= 16, str(mult))
            texs = [v for v in s['params'].values() if isinstance(v, str)]
            ck(m, 'emissive %s texture embedded' % s['shader'], bool(texs) and all(t.lower() in emb for t in texs), '%s in %s' % (texs, sorted(emb)))
        for src, E in M.get('emissive', {}).items():
            ck(m, 'emissive shader %s is a known emissive variant' % src, E.get('shader', 'emissive.sps') in EMISSIVE_SHADERS, E.get('shader'))
        night_only = lights and all(not (g['TimeFlags'] >> 13 & 1) for g in lights)
        if night_only and M.get('emissive'):
            day_glow = [s for s, E in M['emissive'].items() if not E.get('shader', '').startswith('emissivenight')]
            out.append({'model': m, 'check': 'night-only lights use emissivenight glow (WARN)', 'ok': True, 'warn': bool(day_glow),
                        'detail': ('glows by day: %s' % day_glow) if day_glow else 'ok'})
    return out


def step_gate(spec, out, log):
    rb = json.load(open(os.path.join(out, 'readback.json'), encoding='utf-8'))
    res = gate(spec, rb, json.load(open(RANGES, encoding='utf-8')))
    bad = [c for c in res if not c['ok']]
    json.dump({'passed': not bad, 'checks': res}, open(os.path.join(out, 'gate.json'), 'w'), indent=1)
    for c in res:
        if not c['ok'] or c.get('warn'):
            print('    %s %s: %s %s' % ('FAIL' if not c['ok'] else 'WARN', c['model'], c['check'], c['detail']))
    print('    gate: %d checks, %d failed' % (len(res), len(bad)))
    if bad:
        raise RuntimeError('light gate failed (%d)' % len(bad))


# ------------------------------------------------------------------------------------------------ place + render

def step_place(spec, out, log):
    S = spec['site']
    pdir = os.path.join(out, 'place')
    arch = []
    for m in spec['models']:
        arch += [os.path.join(out, 'lit', m + '.ytyp'), os.path.join(out, 'lit', m + '.ydr')]
    pl = []
    for i, P in enumerate(S['placements']):
        h = math.radians(S.get('heading', 0))
        dx, dy = P['dx'] * math.cos(h) - P['dy'] * math.sin(h), P['dx'] * math.sin(h) + P['dy'] * math.cos(h)
        pl.append({'id': 'l%d_%s' % (i, P['model'].replace('inf_lt_', '')), 'archetype': P['model'], 'x': round(S['x'] + dx, 3),
                   'y': round(S['y'] + dy, 3), 'z': S['z'], 'heading': (S.get('heading', 0) + P.get('heading', 0)) % 360, 'snap': 'ground'})
    ms = {'name': spec['name'], 'out': pdir.replace('\\', '/'), 'world': S['world'], 'archetypes': [a.replace('\\', '/') for a in arch],
          'placements': pl, 'tolerance': {'ground_m': 0.10, 'clear_m': 0.05}, 'borrow_check': None}
    os.makedirs(pdir, exist_ok=True)
    sp = os.path.join(out, 'place_spec.json')
    json.dump(ms, open(sp, 'w'), indent=1)
    p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'map_build.py'), sp], capture_output=True, text=True, encoding='utf-8', errors='replace')
    log.write(p.stdout + p.stderr)
    tail = [ln for ln in p.stdout.splitlines() if ln.strip()][-12:]
    for ln in tail:
        print('    ' + ln[:200])
    if p.returncode != 0:
        raise RuntimeError('map_build gate failed, see %s/gate.json' % pdir)


def step_lodlights(spec, out, log):
    """Build <name>_distantlights.ymap + <name>_lodlights.ymap from placed lights, read back via CodeWalker and gate."""
    pdir = os.path.join(out, 'place')
    plc = json.load(open(os.path.join(pdir, 'placements_all.json'), encoding='utf-8'))
    build_p = os.path.join(pdir, 'build.json')
    scales = {}
    if os.path.isfile(build_p):
        for be in json.load(open(build_p, encoding='utf-8')).get('entities', []):
            scales[be['id']] = (float(be.get('sxy', 1.0)), float(be.get('sz', 1.0)))
    entities = []
    for e in plc.get('entities', []):
        sxy, sz = scales.get(e['id'], (1.0, 1.0))
        entities.append(dict(e, sxy=sxy, sz=sz))
    model_lights = {}
    rb_jl = os.path.join(out, 'readback.jsonl')
    if os.path.isfile(rb_jl):
        for ln in open(rb_jl, encoding='utf-8'):
            row = json.loads(ln)
            if row.get('kind') == 'light':
                model_lights.setdefault(row['name'], []).append(row)
    else:
        exp = json.load(open(os.path.join(out, 'expected.json'), encoding='utf-8'))
        for m, E in exp.items():
            model_lights[m] = E.get('lights', [])
    model_kinds = {m: M.get('kind', 'street') for m, M in spec['models'].items()}
    cat = int(spec.get('lodlights_category', 1))
    built = lodlights.build_lodlights(spec['name'], entities, model_lights, model_kinds, category=cat)
    if not built['entries']:
        print('    lodlights: 0 exterior placed lights, skipped')
        return
    stream_dir = os.path.join(pdir, 'stream')
    xml_dir = os.path.join(out, 'lodlights')
    paths = lodlights.write_lodlights_pair(built, stream_dir, xml_dir)
    rb = lodlights.read_lodlights_pair(paths['lod_ymap'], paths['dist_ymap'], os.path.join(xml_dir, 'readback'),
                                       names=[built['lod_name'], built['dist_name']])
    diffs = lodlights.compare_lodlights(built, rb)
    checks = lodlights.gate_lodlights(built, rb)
    bad = [c for c in checks if not c['ok']]
    payload = {'expected': built, 'readback': rb, 'paths': paths, 'diffs': diffs, 'checks': checks, 'passed': not bad}
    json.dump(payload, open(os.path.join(out, 'lodlights_readback.json'), 'w', encoding='utf-8'), indent=1)
    gp = os.path.join(out, 'gate.json')
    gdata = json.load(open(gp, encoding='utf-8')) if os.path.isfile(gp) else {'passed': True, 'checks': []}
    kept = [c for c in gdata.get('checks', []) if c.get('model') != 'lodlights']
    merged = kept + checks
    gdata = {'passed': all(c['ok'] for c in merged), 'checks': merged}
    json.dump(gdata, open(gp, 'w', encoding='utf-8'), indent=1)
    for c in checks:
        if not c['ok']:
            print('    FAIL lodlights: %s %s' % (c['check'], c['detail']))
    print('    lodlights: %d entries (%d street), %d diffs -> %s + %s' % (
        len(built['entries']), built['numStreetLights'], len(diffs),
        os.path.basename(paths['lod_ymap']), os.path.basename(paths['dist_ymap'])))
    if bad:
        raise RuntimeError('lodlights gate failed (%d): %s' % (len(bad), bad[0]['detail']))


def write_ground(spec, out, radius=28.0):
    """Real collision triangles (live snapshot + base game from the place step) around the site for the renders."""
    import numpy as np
    S = spec['site']
    plc = json.load(open(os.path.join(out, 'place', 'placements_all.json'), encoding='utf-8'))
    box = (S['x'] - radius, S['y'] - radius, S['x'] + radius, S['y'] + radius)
    w = mapkit.World(plc['world'], region=box)
    T = np.asarray(w.coll)
    if len(T):
        c = T.mean(axis=1)
        keep = (np.abs(c[:, 0] - S['x']) < radius) & (np.abs(c[:, 1] - S['y']) < radius)
        T = T[keep]
    json.dump([[[round(float(v), 3) for v in p] for p in t] for t in T], open(os.path.join(out, 'render', 'ground.json'), 'w'))
    return len(T)


def atten_cw(dist, falloff, exp):
    d = dist / falloff
    return max(0.0, min(1.0, (1 - d) / (1 + d * d * exp)))


def falloff_plot(spec, path, ranges):
    """Light reach per model light (CodeWalker's falloff formula x intensity) against the base-game street lamp."""
    from PIL import Image, ImageDraw
    W, H, X0, Y0, X1, Y1 = 900, 380, 60, 20, 880, 340
    im = Image.new('RGB', (W, H), (250, 250, 248))
    d = ImageDraw.Draw(im)
    xmax = 20.0
    ymax = max([32.0] + [float(L.get('intensity', 4)) for M in spec['models'].values() for L in M['lights']]) * 1.05
    for x in range(0, 21, 2):
        px = X0 + (X1 - X0) * x / xmax
        d.line([px, Y0, px, Y1], fill=(225, 225, 225))
        d.text((px - 6, Y1 + 4), '%dm' % x, fill=(80, 80, 80))
    for y in range(0, int(ymax) + 1, 4):
        py = Y1 - (Y1 - Y0) * y / ymax
        d.line([X0, py, X1, py], fill=(225, 225, 225))
        d.text((X0 - 30, py - 6), '%.0f' % y, fill=(80, 80, 80))
    curves = [('base game prop_streetlight_01 (I32 r18 e96)', (32, 18, 96), (120, 120, 120))]
    pal = [(220, 110, 20), (30, 120, 200), (40, 160, 70), (180, 40, 140)]
    for k, (m, M) in enumerate(spec['models'].items()):
        L = M['lights'][0]
        curves.append(('%s #0 (I%g r%g e%g)' % (m, L.get('intensity'), L.get('range'), L.get('falloff_exp')),
                       (float(L.get('intensity')), float(L.get('range')), float(L.get('falloff_exp'))), pal[k % 4]))
    for j, (lab, (I, r, e), col) in enumerate(curves):
        pts = [(X0 + (X1 - X0) * x / xmax, Y1 - (Y1 - Y0) * min(ymax, I * atten_cw(x, r, e)) / ymax) for x in [i * 0.05 for i in range(1, 401)]]
        d.line(pts, fill=col, width=3)
        d.text((X0 + 330, Y0 + 6 + 16 * j), lab, fill=col)
    d.text((X0 + 4, Y0 + 2), 'Intensity x atten (CodeWalker formula) vs distance', fill=(20, 20, 20))
    im.save(path)


def sheet(spec, out):
    from PIL import Image, ImageDraw
    rd = os.path.join(out, 'render')
    has_far = os.path.exists(os.path.join(rd, 'night_far.png'))
    tiles = [('night 22:00 (Blender, CodeWalker falloff)', 'night.png'), ('day 13:00', 'day.png'),
             ('night close-up', 'night_close.png'), ('night top view cut at 2.6 m, 16 m across (light pools)', 'night_top.png')]
    if has_far:
        tiles.append(('night far 350-600 m (LODLights glow from ymap readback)', 'night_far.png'))
    W = 1280
    H = 720 * 3 if has_far else 720 * 2 + 420
    im = Image.new('RGB', (W * 2, H), (24, 24, 26))
    d = ImageDraw.Draw(im)
    for k, (lab, f) in enumerate(tiles):
        p = os.path.join(rd, f)
        if not os.path.exists(p):
            continue
        t = Image.open(p).convert('RGB')
        t.thumbnail((W, 720))
        x, y = (k % 2) * W, (k // 2) * 720
        im.paste(t, (x, y))
        d.rectangle([x, y, x + 560, y + 26], fill=(0, 0, 0))
        d.text((x + 8, y + 6), lab, fill=(255, 255, 255))
    fp = os.path.join(rd, 'falloff.png')
    fx, fy = (W + 20, 1440 + 16) if has_far else (0, 1440 + 20)
    if os.path.exists(fp):
        im.paste(Image.open(fp), (fx, fy))
    g = json.load(open(os.path.join(out, 'gate.json')))
    sv = json.load(open(os.path.join(rd, 'sollumz_verdict.json')))
    lines = ['RENDER, NOT IN-GAME. Light gate: %s (%d checks)' % ('PASS' if g['passed'] else 'FAIL', len(g['checks'])),
             'Sollumz re-read: ' + ', '.join('%s %s' % (m.replace('inf_lt_', ''), 'ok' if not v else 'DIFF') for m, v in sv.items())]
    llp = os.path.join(out, 'lodlights_readback.json')
    if os.path.exists(llp):
        ll = json.load(open(llp, encoding='utf-8'))
        ex = ll.get('expected') or {}
        lines.append('LODLights ymap: %s (%d entries, %d street, %d diffs)' % (
            'PASS' if ll.get('passed') else 'FAIL', len(ex.get('entries', [])), ex.get('numStreetLights', 0), len(ll.get('diffs', []))))
    for m, M in spec['models'].items():
        lines.append('%s: %d light(s) %s, emissive %s' % (m, len(M['lights']), ', '.join(sorted({L.get('type') for L in M['lights']})),
                     ', '.join('%s x%g' % (E['shader'], E['multiplier']) for E in M.get('emissive', {}).values())))
    lines += ['Game-only: real falloff/tonemap, volumetrics, corona sprite, shadows, in-game LODLight streaming.']
    tx, ty = (W + 20, 1440 + 412) if has_far else (940, 1460)
    for i, ln in enumerate(lines):
        d.text((tx, ty + 22 * i), ln, fill=(235, 235, 235))
    im.save(os.path.join(rd, 'sheet.jpg'), quality=88)


def step_render(spec, out, log):
    os.makedirs(os.path.join(out, 'render'), exist_ok=True)
    print('    ground triangles', write_ground(spec, out))
    txt = run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'light_render.py'), '--', os.path.abspath(SPEC_PATH)], log)
    for ln in txt.splitlines():
        if ln.startswith(('RENDER', 'SOLLUMZ', 'CAL', 'CAMERAS', 'LODLIGHTS')):
            print('    ' + ln[:220])
    falloff_plot(spec, os.path.join(out, 'render', 'falloff.png'), None)
    sheet(spec, out)
    print('    sheet', os.path.join(out, 'render', 'sheet.jpg'))


# ------------------------------------------------------------------------------------------------ mutations

MUTATIONS = [
    ('intensity 1e6', lambda L: L.update(intensity=1e6), 'intensity in game range'),
    ('cone 120 deg', lambda L: L.update(type='spot', cone_outer=120.0), 'cone 0 <= inner <= outer <= 90'),
    ('cone inner > outer', lambda L: L.update(type='spot', cone_inner=70.0, cone_outer=40.0), 'cone 0 <= inner <= outer <= 90'),
    ('falloff 0', lambda L: L.update(range=0.0), 'range (falloff) sane'),
    ('falloff 500 m', lambda L: L.update(range=500.0), 'range (falloff) sane'),
    ('falloff exponent 1000', lambda L: L.update(falloff_exp=1000.0), 'falloff exponent 1..256'),
    ('day only (08-17)', lambda L: L.update(hours=list(range(8, 18))), 'on at night'),
    ('off at 22h', lambda L: L.update(hours=[0, 1, 2, 3, 4, 5, 20, 21, 23]), 'on at night'),
    ('light 5 m outside', lambda L: L.update(pos=[L['pos'][0] + 5, L['pos'][1], L['pos'][2]]), 'position in or on the model box'),
    ('black colour', lambda L: (L.pop('kelvin', None), L.update(color=[0, 0, 0])), 'colour visible'),
    ('zero direction', lambda L: L.update(type='spot', dir=[0, 0, 0]), 'direction is a unit vector'),
    ('odd flicker 7', lambda L: L.update(flicker=7), 'flicker is a game value'),
    ('corona 50', lambda L: L.update(corona=[50.0, 1.0]), 'corona sane'),
]


def mutations(spec_path):
    """Each broken spec must fail its named check (and only spec values change; the read-back is the good build's)."""
    import copy
    spec = json.load(open(spec_path, encoding='utf-8'))
    out = spec['out']
    rb = json.load(open(os.path.join(out, 'readback.json'), encoding='utf-8'))
    ranges = json.load(open(RANGES, encoding='utf-8'))
    base_bad = [c for c in gate(spec, rb, ranges) if not c['ok']]
    results = [{'case': 'unchanged spec', 'expect': 'all pass', 'ok': not base_bad, 'failed': [c['check'] for c in base_bad]}]
    m0 = next(iter(spec['models']))
    for name, fn, want in MUTATIONS:
        s = copy.deepcopy(spec)
        fn(s['models'][m0]['lights'][0])
        try:
            res = gate(s, rb, ranges)
            fails = [c['check'] for c in res if not c['ok'] and c['model'] == m0]
        except Exception as e:      # a spec the gate cannot even evaluate counts as caught only if it names the check
            fails = ['EXC ' + str(e)]
        hit = any(want in f for f in fails)
        results.append({'case': name, 'expect': want, 'ok': hit, 'failed': fails})
    # structural mutations: too many lights, emissive multiplier 100, emissive texture missing, wrong shader name
    s = copy.deepcopy(spec)
    s['models'][m0]['lights'] = s['models'][m0]['lights'] * 10
    fails = [c['check'] for c in gate(s, rb, ranges) if not c['ok'] and c['model'] == m0]
    results.append({'case': '10x lights', 'expect': 'light budget', 'ok': 'light budget' in fails, 'failed': fails[:4]})
    for case, edit, want in [
        ('emissive multiplier 100', lambda sh: [sh['params'].__setitem__(k, [100, 0, 0, 0]) for k in list(sh['params']) if k.lower() in ('emissivemultiplier', 'hash_5eebed48')], 'multiplier 0.5..16'),
        ('emissive texture not embedded', lambda sh: [sh['params'].__setitem__(k, 'missing_tex') for k, v in list(sh['params'].items()) if isinstance(v, str)], 'texture embedded'),
    ]:
        r2 = copy.deepcopy(rb)
        row = r2[m0]['model_row']
        em = [x for x in row['shaders'] if 'emissive' in x['shader']]
        for x in em:
            edit(x)
        fails = [c['check'] for c in gate(spec, r2, ranges) if not c['ok'] and c['model'] == m0]
        results.append({'case': case, 'expect': want, 'ok': any(want in f for f in fails), 'failed': fails[:4]})
    r2 = copy.deepcopy(rb)
    r2[m0]['model_row']['shaders'] = [x for x in r2[m0]['model_row']['shaders'] if 'emissive' not in x['shader']]
    fails = [c['check'] for c in gate(spec, r2, ranges) if not c['ok'] and c['model'] == m0]
    results.append({'case': 'emissive shader lost in export', 'expect': 'emissive material present', 'ok': 'emissive material present' in fails, 'failed': fails[:4]})
    s = copy.deepcopy(spec)
    k = next(iter(s['models'][m0]['emissive']))
    s['models'][m0]['emissive'][k]['shader'] = 'emisive.sps'
    fails = [c['check'] for c in gate(s, rb, ranges) if not c['ok'] and c['model'] == m0]
    results.append({'case': 'misspelt emissive shader', 'expect': 'known emissive variant', 'ok': any('known emissive variant' in f for f in fails), 'failed': fails[:4]})
    r2 = copy.deepcopy(rb)
    r2[m0]['lights'][0]['diffs'] = [{'field': 'Intensity', 'spec': 24.0, 'file': 2.4}]
    fails = [c['check'] for c in gate(spec, r2, ranges) if not c['ok'] and c['model'] == m0]
    results.append({'case': 'file differs from spec', 'expect': 'readback', 'ok': any('readback' in f for f in fails), 'failed': fails[:4]})
    # LODLights mutations: wrong position, wrong colour/intensity (RGBI), missing entry, wrong parent, broken street prefix
    llp = os.path.join(out, 'lodlights_readback.json')
    if os.path.isfile(llp):
        ll = json.load(open(llp, encoding='utf-8'))
        ll_exp, ll_rb = ll['expected'], ll['readback']
        ll_base_bad = [c['check'] for c in lodlights.gate_lodlights(ll_exp, ll_rb) if not c['ok']]
        if ll_base_bad:
            results[0]['ok'] = False
            results[0]['failed'] = results[0]['failed'] + ll_base_bad
        ll_muts = [
            ('lodlights wrong position', lambda g: g['entries'][0]['position'].__setitem__(0, g['entries'][0]['position'][0] + 0.5), 'readback'),
            ('lodlights wrong colour/intensity', lambda g: g['entries'][0].__setitem__('RGBI', (g['entries'][0]['RGBI'] ^ 0x0500FF00) & 0xFFFFFFFF), 'readback'),
            ('lodlights missing entry', lambda g: (g['entries'].pop(), g.__setitem__('lod_count', len(g['entries']))), 'count'),
            ('lodlights wrong parent link', lambda g: g['lod_header'].__setitem__('parent', ''), 'header'),
            ('lodlights broken street prefix', lambda g: g.__setitem__('numStreetLights', (g['numStreetLights'] - 1) if g['numStreetLights'] > 0 else 1), 'street'),
        ]
        for cname, edit, want in ll_muts:
            g2 = copy.deepcopy(ll_rb)
            edit(g2)
            fails = [c['check'] for c in lodlights.gate_lodlights(ll_exp, g2) if not c['ok']]
            results.append({'case': cname, 'expect': want, 'ok': any(want in f.lower() for f in fails), 'failed': fails[:4]})
    json.dump(results, open(os.path.join(out, 'mutations.json'), 'w'), indent=1)
    for r in results:
        print('%-4s %-32s expect %-40s got %s' % ('ok' if r['ok'] else 'MISS', r['case'], r['expect'], r['failed'][:3]))
    n = sum(1 for r in results if r['ok'])
    print('MUTATIONS %d/%d caught' % (n, len(results)))
    return n == len(results)


SPEC_PATH = None


def main():
    global SPEC_PATH
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == '--ref':
        o = a[1]
        mx = ['--max', a[a.index('--max') + 1]] if '--max' in a else []
        jl = os.path.splitext(o)[0] + '.jsonl'
        r = subprocess.run([ensure_lightdump(), mapkit.CW_DIR, 'game', jl, mapkit.GTA_DIR,
                            '(light|lamp|neon|sign|lit|bulb|spot|ceil|lght|chandel|lantern)'] + mx, capture_output=True, text=True)
        print(r.stdout[-300:])
        subprocess.run([sys.executable, '-I', os.path.join(HERE, 'light_ref.py'), jl, o], check=True)
        return
    if a[0] == '--mutations':
        sys.exit(0 if mutations(os.path.abspath(a[1])) else 1)
    SPEC_PATH = os.path.abspath(a[0])
    spec = json.load(open(SPEC_PATH, encoding='utf-8'))
    out = spec['out']
    os.makedirs(out, exist_ok=True)
    start = a[a.index('--from') + 1] if '--from' in a else 'models'
    only = a[a.index('--only') + 1] if '--only' in a else None
    rp = os.path.join(out, 'report.json')
    report = json.load(open(rp)) if os.path.exists(rp) and (start != 'models' or only) else {'steps': {}}
    report.update({'spec': SPEC_PATH, 'name': spec['name']})
    log = open(os.path.join(out, 'build.log'), 'a', encoding='utf-8')
    fns = {'models': step_models, 'props': step_props, 'lights': step_lights, 'readback': step_readback, 'gate': step_gate,
           'place': step_place, 'lodlights': step_lodlights, 'render': step_render}
    ok = True
    todo = [only] if only else STEPS[STEPS.index(start):]
    for st in todo:
        t0 = time.time()
        print('[%s]' % st)
        try:
            fns[st](spec, out, log)
            report['steps'][st] = {'seconds': round(time.time() - t0, 1), 'ok': True}
        except Exception as e:
            report['steps'][st] = {'seconds': round(time.time() - t0, 1), 'ok': False, 'error': str(e)[:600]}
            print('STOPPED at %s: %s' % (st, str(e)[:1200]))
            ok = False
            break
        print('[%s] %.1fs' % (st, report['steps'][st]['seconds']))
    report['seconds_total'] = round(sum(s['seconds'] for s in report['steps'].values()), 1)
    report['passed'] = ok and all(s['ok'] for s in report['steps'].values())
    json.dump(report, open(rp, 'w'), indent=1)
    print('LIGHTS', 'PASS' if report['passed'] else 'FAIL', 'in %.1fs' % report['seconds_total'])
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
