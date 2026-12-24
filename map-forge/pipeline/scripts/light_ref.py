"""light_ref (ref): value ranges of real GTA V lights, from a LightDump scan of base-game drawables.

    python -I light_ref.py <wide.jsonl> <out light_ranges.json> [--examples examples.json]

Groups: street (prop_*street*/wall/snow lights: exterior lamps), sign (neon/sign), interior (v_* interior props, ceilings),
all. Per numeric field: n, min, p5, p50, p95, max; per enum/bit field: shares. Also lights per model and the emissive
shaders' emissiveMultiplier found in the same drawables. map_lights.py's gate reads the result.
"""
import json
import re
import sys
from collections import Counter, defaultdict

import numpy as np

LIGHT_FLAGS = ['interior_only', 'exterior_only', 'dont_use_in_cutscene', 'vehicle', 'ignore_light_state', 'texture_projection',
               'cast_shadows', 'static_shadows', 'dynamic_shadows', 'calc_from_sun', 'enable_buzzing', 'force_buzzing',
               'draw_volume', 'no_specular', 'both_int_and_ext', 'corona_only', 'not_in_reflection', 'only_in_reflection',
               'enable_culling_plane', 'enable_vol_outer_color', 'higher_res_shadows', 'only_low_res_shadows', 'far_lod_light',
               'dont_light_alpha', 'cast_shadows_if_possible', 'cutscene', 'moving_light_source', 'use_vehicle_twin',
               'force_medium_lod_light', 'corona_only_lod_light']   # bit order = Sollumz ydr/properties.py LightFlags
NUM = ['Intensity', 'Falloff', 'FalloffExponent', 'ConeInnerAngle', 'ConeOuterAngle', 'CoronaSize', 'CoronaIntensity',
       'CoronaZBias', 'Flashiness', 'VolumeIntensity', 'VolumeSizeScale', 'VolumeOuterIntensity', 'VolumeOuterExponent',
       'ShadowNearClip', 'ShadowBlur', 'LightFadeDistance', 'ShadowFadeDistance', 'SpecularFadeDistance', 'VolumetricFadeDistance']


def group_of(name):
    if re.search(r'neon|sign', name):
        return 'sign'
    if re.search(r'street|strtlight|wall_light|snow_streetlight|prop_.*lamp|floodlight|spotlight', name) and name.startswith('prop_'):
        return 'street'
    if name.startswith('v_') or 'ceil' in name:
        return 'interior'
    return 'other'


def hours(tf):
    return [h for h in range(24) if tf >> h & 1]


def stats(vals):
    a = np.asarray([v for v in vals if v is not None], dtype=float)
    if not len(a):
        return None
    q = np.percentile(a, [5, 50, 95])
    return {'n': int(len(a)), 'min': round(float(a.min()), 4), 'p5': round(float(q[0]), 4), 'p50': round(float(q[1]), 4),
            'p95': round(float(q[2]), 4), 'max': round(float(a.max()), 4)}


def main():
    a = sys.argv[1:]
    rows = [json.loads(ln) for ln in open(a[0], encoding='utf-8')]
    models = {r['name']: r for r in rows if r['kind'] == 'model'}
    lights = [r for r in rows if r['kind'] == 'light']
    by = defaultdict(list)
    for r in lights:
        g = group_of(r['name'])
        by[g].append(r)
        by['all'].append(r)
    out = {'source': a[0], 'models_scanned': len(models), 'models_with_lights': sum(1 for m in models.values() if m['lights']),
           'lights': len(lights), 'flag_bits': LIGHT_FLAGS, 'groups': {}}
    for g, L in sorted(by.items()):
        d = {'lights': len(L), 'models': len({r['name'] for r in L})}
        d['type'] = dict(Counter(r['Type'] for r in L).most_common())
        for t in ('Point', 'Spot', 'Capsule'):
            sub = [r for r in L if r['Type'] == t]
            if not sub:
                continue
            d[t] = {k: stats([r.get(k) for r in sub]) for k in NUM}
            d[t]['colour_kelvin_like'] = None
        tf = Counter(r['TimeFlags'] for r in L)
        d['time_flags_top'] = [{'value': v, 'share': round(c / len(L), 3), 'hours_on': hours(v)} for v, c in tf.most_common(6)]
        d['on_at_22h_share'] = round(sum(1 for r in L if r['TimeFlags'] >> 22 & 1) / len(L), 3)
        d['on_at_13h_share'] = round(sum(1 for r in L if r['TimeFlags'] >> 13 & 1) / len(L), 3)
        d['time_flags_high_bits_share'] = round(sum(1 for r in L if r['TimeFlags'] >> 24) / len(L), 3)
        d['flag_share'] = {LIGHT_FLAGS[b] if b < len(LIGHT_FLAGS) else 'bit%d' % b: round(sum(1 for r in L if r['Flags'] >> b & 1) / len(L), 3)
                           for b in range(32) if any(r['Flags'] >> b & 1 for r in L)}
        d['flashiness'] = dict(Counter(r['Flashiness'] for r in L).most_common())
        d['projected_texture_share'] = round(sum(1 for r in L if r['ProjectedTextureHash']) / len(L), 3)
        d['extent_nonunit_share'] = round(sum(1 for r in L if r['Type'] != 'Capsule' and r['Extent'] not in ([1, 1, 1], [0, 0, 0])) / len(L), 3)
        cap = [r for r in L if r['Type'] == 'Capsule']
        if cap:
            d['capsule_extent_x'] = stats([r['Extent'][0] for r in cap])
        per = Counter(r['name'] for r in L)
        d['lights_per_model'] = stats(list(per.values()))
        # light position against the drawable box (bone 0 lights only: bone lights are in bone space)
        outside = []
        for r in L:
            m = models.get(r['name'])
            if not m or r['BoneId'] or not m.get('bbmin'):
                continue
            lo, hi, p = m['bbmin'], m['bbmax'], r['Position']
            outside.append(max(max(lo[i] - p[i], p[i] - hi[i], 0) for i in range(3)))
        d['pos_outside_bbox_m'] = stats(outside)
        d['bone_light_share'] = round(sum(1 for r in L if r['BoneId']) / len(L), 3)
        lum = [0.2126 * r['ColorR'] + 0.7152 * r['ColorG'] + 0.0722 * r['ColorB'] for r in L]
        d['colour_luma_0_255'] = stats(lum)
        d['colour_top'] = [{'rgb': list(map(int, k.split(','))), 'share': round(c / len(L), 3)}
                           for k, c in Counter('%d,%d,%d' % (r['ColorR'], r['ColorG'], r['ColorB']) for r in L).most_common(6)]
        out['groups'][g] = d
    # emissive shaders in drawables that carry lights
    em = defaultdict(list)
    for m in models.values():
        if not m['lights']:
            continue
        for s in m['shaders']:
            if 'emissive' in s['shader']:
                v = s['params'].get('emissiveMultiplier', s['params'].get('hash_5EEBED48'))   # joaat('emissivemultiplier')
                em[s['shader']].append(v[0] if isinstance(v, list) else None)
    out['emissive'] = {k: {'uses': len(v), 'emissiveMultiplier': stats(v)} for k, v in sorted(em.items(), key=lambda kv: -len(kv[1]))}
    out['models_with_lights_and_emissive_share'] = round(
        sum(1 for m in models.values() if m['lights'] and any('emissive' in s['shader'] for s in m['shaders'])) /
        max(1, out['models_with_lights']), 3)
    json.dump(out, open(a[1], 'w'), indent=1)
    if '--examples' in a:
        names = ['prop_streetlight_01', 'prop_streetlight_11a', 'prop_wall_light_01a', 'prop_wall_light_02a', 'v_ret_neon_baracho',
                 'v_ret_neon_logger', 'prop_sign_airp_01a', 'v_serv_ct_lamp', 'v_9_lobby_ceilinglight', 'v_2_tplt_mesh_ceiling']
        ex = []
        for n in names:
            m = models.get(n)
            if not m:
                continue
            ex.append({'model': m, 'lights': [r for r in lights if r['name'] == n]})
        json.dump(ex, open(a[a.index('--examples') + 1], 'w'), indent=1)
    print('REF models=%d with_lights=%d lights=%d -> %s' % (out['models_scanned'], out['models_with_lights'], out['lights'], a[1]))


def _fast():
    """studio-fast.exe light-ref (optional accelerator, not included): main() in Rust, same files and stdout
    STUDIO_FAST=off forces Python; STUDIO_FAST=<path> picks another exe; any failure
    (exit 4 = an input it cannot match byte for byte; it writes nothing then): False, and main() runs."""
    import os
    import subprocess
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return False
    try:
        r = subprocess.run([exe, 'light-ref'] + sys.argv[1:], capture_output=True)
        if r.returncode != 0:
            sys.stderr.write('studio-fast failed (%s), using Python: %s\n' % (r.returncode, r.stderr[:300].decode('utf-8', 'replace').strip()))
            return False
        sys.stdout.write(r.stdout.decode('utf-8'))
        return True
    except Exception as e:  # noqa: BLE001 - locked/missing exe: the Python below still gives the right answer
        sys.stderr.write('studio-fast failed (%s), using Python\n' % e)
        return False


if __name__ == '__main__':
    _fast() or main()
