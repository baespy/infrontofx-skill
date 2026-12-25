"""Self-test for LODLights ymap writer/reader, gate, mutations and far-night render wiring.

    python -I lodlights_selftest.py [work dir]

No game files and no Blender needed: exercises real CodeWalker RSC7 binary round-trips via MapKit.exe
(xml2bin -> bin2xml), verifies every CDistantLODLight + CLODLight SOA field against the real GTA V
bit-packing measured from 525 base-game ymap pairs, checks mutation detection, and checks map_lights.py
and light_render.py integration.
"""
import copy
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import map_lights  # noqa: E402


def make_synthetic_fixture(work):
    """Build a minimal map_lights output directory (readback + placed entities) with no Blender or GTA files."""
    out = os.path.join(work, 'synth_out')
    os.makedirs(os.path.join(out, 'place', 'stream'), exist_ok=True)
    spec = {
        'name': 'inf_lltest',
        'out': out.replace('\\', '/'),
        'models': {
            'inf_lltest_lamp': {
                'kind': 'street',
                'emissive': {'lamp_lens': {'shader': 'emissivenight.sps', 'multiplier': 10}},
                'lights': [
                    {'type': 'spot', 'pos': [0.0, 1.25, 6.3], 'dir': [0.0, 0.17, -1.0],
                     'kelvin': 3400, 'intensity': 20.0, 'range': 16.0, 'falloff_exp': 96.0,
                     'cone_inner': 20.0, 'cone_outer': 60.0, 'hours': 'night', 'corona': [2.0, 1.0], 'shadows': True},
                    {'type': 'spot', 'pos': [0.0, -1.25, 6.3], 'dir': [0.0, -0.17, -1.0],
                     'kelvin': 3400, 'intensity': 20.0, 'range': 16.0, 'falloff_exp': 96.0,
                     'cone_inner': 20.0, 'cone_outer': 60.0, 'hours': 'night', 'corona': [2.0, 1.0], 'shadows': True},
                ],
            },
            'inf_lltest_sign': {
                'kind': 'sign',
                'emissive': {'sign_face': {'shader': 'emissivenight.sps', 'multiplier': 6}},
                'lights': [
                    {'type': 'point', 'pos': [-1.0, 0.4, 3.0], 'color': [255, 214, 160],
                     'intensity': 8.0, 'range': 5.0, 'falloff_exp': 8.0, 'hours': 'night'},
                    {'type': 'capsule', 'pos': [1.0, 0.4, 3.0], 'dir': [1.0, 0.0, 0.0], 'extent': 1.5,
                     'color': [120, 220, 255], 'intensity': 10.0, 'range': 6.0, 'falloff_exp': 16.0, 'hours': 'all'},
                ],
            },
            'inf_lltest_int': {
                'kind': 'interior',
                'lights': [
                    {'type': 'spot', 'pos': [0.0, 0.0, 2.5], 'dir': [0.0, 0.0, -1.0],
                     'kelvin': 4000, 'intensity': 10.0, 'range': 6.0, 'falloff_exp': 30.0,
                     'cone_inner': 30.0, 'cone_outer': 60.0, 'hours': 'all', 'flag_names': ['interior_only']},
                ],
            },
        },
        'site': {
            'x': -440.0, 'y': 6478.0, 'z': 2.5, 'heading': 0, 'world': [],
            'placements': [
                {'model': 'inf_lltest_lamp', 'dx': 0.0, 'dy': 0.0, 'heading': 45.0},
                {'model': 'inf_lltest_lamp', 'dx': 12.0, 'dy': 8.0, 'heading': 315.0},
                {'model': 'inf_lltest_sign', 'dx': 5.0, 'dy': -4.0, 'heading': 180.0},
                {'model': 'inf_lltest_int', 'dx': 2.0, 'dy': 2.0, 'heading': 0.0},
            ],
        },
    }
    q45 = list(mapkit.quat_heading(45.0))
    q315 = list(mapkit.quat_heading(315.0))
    q180 = list(mapkit.quat_heading(180.0))
    q0 = list(mapkit.quat_heading(0.0))
    placements_all = {
        'name': 'inf_lltest',
        'world': [],
        'site': {'cx': -434.0, 'cy': 6480.0, 'half': 25.0, 'base_z': 2.5},
        'entities': [
            {'id': 'l0_lamp', 'archetype': 'inf_lltest_lamp', 'pos': [-440.0, 6478.0, 2.5], 'q': q45, 'bbmin': [-0.2, -1.6, 0.0], 'bbmax': [0.2, 1.6, 6.5]},
            {'id': 'l1_lamp', 'archetype': 'inf_lltest_lamp', 'pos': [-428.0, 6486.0, 2.6], 'q': q315, 'bbmin': [-0.2, -1.6, 0.0], 'bbmax': [0.2, 1.6, 6.5]},
            {'id': 'l2_sign', 'archetype': 'inf_lltest_sign', 'pos': [-435.0, 6474.0, 2.55], 'q': q180, 'bbmin': [-2.0, -0.3, 0.0], 'bbmax': [2.0, 0.3, 3.4]},
            {'id': 'l3_int', 'archetype': 'inf_lltest_int', 'pos': [-438.0, 6480.0, 2.5], 'q': q0, 'bbmin': [-0.5, -0.5, 0.0], 'bbmax': [0.5, 0.5, 3.0]},
        ],
    }
    expected = {}
    rb_json = {}
    rb_lines = []
    for m, M in spec['models'].items():
        lights = [map_lights.game_light(L, i) for i, L in enumerate(M['lights'])]
        expected[m] = {'lights': lights, 'emissive': [(k, v['shader'], v['multiplier']) for k, v in M.get('emissive', {}).items()]}
        shaders = [{'shader': v['shader'], 'name': v['shader'][:-4],
                    'params': {'DiffuseSampler': k + '_d', 'emissiveMultiplier': [float(v['multiplier']), 0, 0, 0]}}
                   for k, v in M.get('emissive', {}).items()]
        emb = [{'name': k + '_d', 'w': 64, 'h': 64, 'mips': 5, 'fmt': 'D3DFMT_DXT1'} for k in M.get('emissive', {})]
        model_row = {'kind': 'model', 'src': m + '.ydr', 'name': m, 'bbmin': [-2.0, -1.6, 0.0], 'bbmax': [2.0, 1.6, 6.5],
                     'lights': len(lights), 'shaders': shaders, 'textures': [e['name'] for e in emb], 'embedded': emb}
        rb_lines.append(model_row)
        for i, g in enumerate(lights):
            row = dict(g, kind='light', src=m + '.ydr', name=m, i=i)
            rb_lines.append(row)
        rb_json[m] = {
            'count_spec': len(lights), 'count_file': len(lights),
            'lights': [{'i': i, 'fields': len(g), 'diffs': []} for i, g in enumerate(lights)],
            'shaders': [s['shader'] for s in shaders],
            'bbmin': model_row['bbmin'], 'bbmax': model_row['bbmax'],
            'embedded': emb, 'model_row': model_row,
        }
    spec_path = os.path.join(work, 'lights.json')
    with open(spec_path, 'w', encoding='utf-8') as fh:
        json.dump(spec, fh, indent=1)
    with open(os.path.join(out, 'expected.json'), 'w', encoding='utf-8') as fh:
        json.dump(expected, fh, indent=1)
    with open(os.path.join(out, 'readback.json'), 'w', encoding='utf-8') as fh:
        json.dump(rb_json, fh, indent=1)
    with open(os.path.join(out, 'readback.jsonl'), 'w', encoding='utf-8') as fh:
        for row in rb_lines:
            fh.write(json.dumps(row) + '\n')
    with open(os.path.join(out, 'place', 'placements_all.json'), 'w', encoding='utf-8') as fh:
        json.dump(placements_all, fh, indent=1)
    return spec_path, spec, out, placements_all, rb_lines


def run_tests(work):
    os.makedirs(work, exist_ok=True)
    mapkit.ensure_exe()
    results = []

    def rec(name, ok, detail=''):
        results.append((name, bool(ok), str(detail)))
        print('%-4s %-28s %s' % ('ok' if ok else 'FAIL', name, detail))

    spec_path, spec, out, placements_all, rb_lines = make_synthetic_fixture(work)

    # 1. lodlights helper module must exist
    try:
        import lodlights  # noqa: E402
        need = ('build_lodlights', 'write_lodlights_pair', 'read_lodlights_pair', 'compare_lodlights', 'gate_lodlights')
        missing = [n for n in need if not hasattr(lodlights, n)]
        rec('module_api', not missing, 'ok' if not missing else 'missing: ' + ', '.join(missing))
    except Exception as ex:
        lodlights = None
        rec('module_api', False, 'import lodlights failed: %s' % ex)

    # 2. CodeWalker binary round-trip: write both ymaps, read both back via bin2xml, compare every field
    if lodlights is not None:
        try:
            model_lights = {}
            for row in rb_lines:
                if row['kind'] == 'light':
                    model_lights.setdefault(row['name'], []).append(row)
            model_kinds = {m: M.get('kind', 'street') for m, M in spec['models'].items()}
            built = lodlights.build_lodlights('inf_lltest', placements_all['entities'], model_lights, model_kinds)
            # 2 lamps * 2 spots = 4 street lights, 1 sign * (1 point + 1 capsule) = 2 non-street lights; interior_only skipped -> 6 total
            cnt_ok = len(built['entries']) == 6 and built['numStreetLights'] == 4 and built['category'] == 1
            rec('build_counts_and_filter', cnt_ok, 'entries=%d numStreetLights=%d category=%d' % (
                len(built['entries']), built['numStreetLights'], built['category']))

            stream_dir = os.path.join(work, 'rt_stream')
            xml_dir = os.path.join(work, 'rt_xml')
            paths = lodlights.write_lodlights_pair(built, stream_dir, xml_dir)
            files_ok = os.path.isfile(paths['lod_ymap']) and os.path.isfile(paths['dist_ymap'])
            rec('write_pair_binaries', files_ok, '%s + %s' % (os.path.basename(paths['lod_ymap']), os.path.basename(paths['dist_ymap'])))

            rb = lodlights.read_lodlights_pair(paths['lod_ymap'], paths['dist_ymap'], os.path.join(work, 'rt_readback'),
                                               names=[built['lod_name'], built['dist_name']])
            diffs = lodlights.compare_lodlights(built, rb)
            rec('codewalker_roundtrip_0diff', len(diffs) == 0, '0 diffs across %d lights' % len(built['entries']) if not diffs else str(diffs[:3]))

            # Verify real GTA V bit layouts on the read-back values themselves
            rb_entries = rb['entries']
            # Street lights prefix: first 4 have sf1 == 1, remaining 2 have sf1 != 1
            sf1s = [(e['timeAndStateFlags'] >> 24) & 3 for e in rb_entries]
            prefix_ok = sf1s[:4] == [1, 1, 1, 1] and all(x != 1 for x in sf1s[4:])
            # Light types in bits 26..28: 4 spots (2), 1 point (1), 1 capsule (4)
            ltypes = sorted((e['timeAndStateFlags'] >> 26) & 7 for e in rb_entries)
            types_ok = ltypes == [1, 2, 2, 2, 2, 4]
            # RGBI intensity encoding: 20 -> floor(20*255/48)=106, 8 -> 42, 10 -> 53
            ibytes = sorted((e['RGBI'] >> 24) & 0xFF for e in rb_entries)
            rgbi_ok = ibytes == [42, 53, 106, 106, 106, 106]
            # Cone outer for spots (60 deg -> 85), coronaIntensity (size 2 int 1.0 -> 7; size 0 -> 0)
            spot_co = sorted(e['coneOuterAngleOrCapExt'] for e in rb_entries if ((e['timeAndStateFlags'] >> 26) & 7) == 2)
            spot_cor = sorted(e['coronaIntensity'] for e in rb_entries if ((e['timeAndStateFlags'] >> 26) & 7) == 2)
            # Capsule extent 1.5 m -> 15
            cap_co = [e['coneOuterAngleOrCapExt'] for e in rb_entries if ((e['timeAndStateFlags'] >> 26) & 7) == 4]
            # Headers: lod flags=0 cf=128 parent=dist_name; dist flags=2 cf=256 parent=''
            hdr_ok = (rb['lod_header']['flags'] == 0 and rb['lod_header']['contentFlags'] == 128
                      and rb['lod_header']['parent'] == built['dist_name']
                      and rb['dist_header']['flags'] == 2 and rb['dist_header']['contentFlags'] == 256
                      and rb['dist_header']['parent'] == '')
            enc_ok = prefix_ok and types_ok and rgbi_ok and spot_co == [85, 85, 85, 85] and spot_cor == [7, 7, 7, 7] and cap_co == [15] and hdr_ok
            rec('gta_bit_layout_verified', enc_ok,
                'prefix=%s types=%s ibytes=%s spot_co=%s spot_cor=%s cap_co=%s hdr=%s' % (
                    prefix_ok, ltypes, ibytes, spot_co, spot_cor, cap_co, hdr_ok))

            # Verify world position transform for l0_lamp rotated by heading 45 deg
            # local [0, 1.25, 6.3] rotated +45 deg around Z -> [-1.25*sin45, 1.25*cos45, 6.3] = [-0.88388, 0.88388, 6.3]
            exp_p = (-440.0 - 1.25 * math.sin(math.radians(45.0)), 6478.0 + 1.25 * math.cos(math.radians(45.0)), 2.5 + 6.3)
            min_d = min(math.dist(e['position'], exp_p) for e in rb_entries)
            rec('world_transform_position', min_d < 1e-3, 'nearest=%.5f m' % min_d)

            # 3. Gate passes clean readback and catches every required mutation
            g_ok = lodlights.gate_lodlights(built, rb)
            rec('gate_clean_pass', all(c['ok'] for c in g_ok), '%d checks' % len(g_ok))

            mut_cases = []
            # wrong position
            r_pos = copy.deepcopy(rb)
            r_pos['entries'][0]['position'] = [r_pos['entries'][0]['position'][0] + 0.5, r_pos['entries'][0]['position'][1], r_pos['entries'][0]['position'][2]]
            mut_cases.append(('mut_wrong_position', r_pos, 'readback'))
            # wrong colour / intensity
            r_col = copy.deepcopy(rb)
            r_col['entries'][0]['RGBI'] = (r_col['entries'][0]['RGBI'] ^ 0x0500FF00) & 0xFFFFFFFF
            mut_cases.append(('mut_wrong_rgbi', r_col, 'readback'))
            # missing entry
            r_miss = copy.deepcopy(rb)
            r_miss['entries'] = r_miss['entries'][:-1]
            mut_cases.append(('mut_missing_entry', r_miss, 'count'))
            # wrong direction (un-normalized / flipped)
            r_dir = copy.deepcopy(rb)
            r_dir['entries'][0]['direction'] = [0.0, 0.0, 1.0]
            mut_cases.append(('mut_wrong_direction', r_dir, 'readback'))
            # wrong parent link
            r_par = copy.deepcopy(rb)
            r_par['lod_header']['parent'] = ''
            mut_cases.append(('mut_wrong_parent', r_par, 'header'))
            # broken street-light prefix
            r_sl = copy.deepcopy(rb)
            r_sl['numStreetLights'] = 1
            mut_cases.append(('mut_street_prefix', r_sl, 'street'))

            for cname, mrb, want in mut_cases:
                fails = [c['check'] for c in lodlights.gate_lodlights(built, mrb) if not c['ok']]
                hit = any(want in f.lower() for f in fails)
                rec(cname, hit, 'fails=%s' % fails[:3])
        except Exception as ex:
            rec('roundtrip_and_gate', False, 'EXC: %s' % ex)
    else:
        for nm in ('build_counts_and_filter', 'write_pair_binaries', 'codewalker_roundtrip_0diff',
                   'gta_bit_layout_verified', 'world_transform_position', 'gate_clean_pass',
                   'mut_wrong_position', 'mut_wrong_rgbi', 'mut_missing_entry',
                   'mut_wrong_direction', 'mut_wrong_parent', 'mut_street_prefix'):
            rec(nm, False, 'skipped: lodlights module missing')

    # 4. map_lights.py integration: step_lodlights writes ymap pair, readback, gate, and --mutations catches lodlights mutations
    has_step = 'lodlights' in getattr(map_lights, 'STEPS', []) and hasattr(map_lights, 'step_lodlights')
    rec('map_lights_step_wired', has_step, 'STEPS=%s' % getattr(map_lights, 'STEPS', None))
    if has_step:
        try:
            with open(os.path.join(out, 'test.log'), 'w', encoding='utf-8') as lg:
                map_lights.step_gate(spec, out, lg)
                map_lights.step_lodlights(spec, out, lg)
            lod_f = os.path.join(out, 'place', 'stream', 'inf_lltest_lodlights.ymap')
            dist_f = os.path.join(out, 'place', 'stream', 'inf_lltest_distantlights.ymap')
            rb_f = os.path.join(out, 'lodlights_readback.json')
            g_f = json.load(open(os.path.join(out, 'gate.json'), encoding='utf-8'))
            has_ll_checks = any('lodlights' in c['check'].lower() for c in g_f['checks'])
            ok_step = os.path.isfile(lod_f) and os.path.isfile(dist_f) and os.path.isfile(rb_f) and g_f['passed'] and has_ll_checks
            rec('map_lights_step_runs', ok_step, 'lod=%s dist=%s gate_pass=%s ll_checks=%s' % (
                os.path.isfile(lod_f), os.path.isfile(dist_f), g_f['passed'], has_ll_checks))

            # map_lights --mutations must catch both existing 20 and new lodlights mutations
            mut_ok = map_lights.mutations(spec_path)
            mj = json.load(open(os.path.join(out, 'mutations.json'), encoding='utf-8'))
            ll_muts = [r for r in mj if 'lodlight' in r['case'].lower()]
            rec('map_lights_mutations', mut_ok and len(ll_muts) >= 3 and len(mj) >= 23,
                'total=%d/%d lodlight_muts=%d' % (sum(r['ok'] for r in mj), len(mj), len(ll_muts)))
        except Exception as ex:
            rec('map_lights_step_runs', False, 'EXC: %s' % ex)
            rec('map_lights_mutations', False, 'skipped after step_runs error')
    else:
        rec('map_lights_step_runs', False, 'step_lodlights not present in map_lights.py')
        rec('map_lights_mutations', False, 'step_lodlights not present in map_lights.py')

    # 5. light_render.py far night view + far camera distance planning (300-600 m)
    lr_src = open(os.path.join(HERE, 'light_render.py'), encoding='utf-8').read()
    has_far_view = 'night_far' in lr_src and ('lodlights_readback' in lr_src or 'lodlights' in lr_src)
    rec('light_render_far_view', has_far_view, 'night_far + lodlights reader in light_render.py')
    if lodlights is not None and hasattr(lodlights, 'far_camera_distance'):
        d_small = lodlights.far_camera_distance(5.0)
        d_carshop = lodlights.far_camera_distance(22.0)
        d_huge = lodlights.far_camera_distance(120.0)
        ok_d = all(300.0 <= d <= 600.0 for d in (d_small, d_carshop, d_huge))
        rec('far_camera_range_300_600', ok_d, 'small=%.1f carshop=%.1f huge=%.1f' % (d_small, d_carshop, d_huge))
    else:
        rec('far_camera_range_300_600', False, 'far_camera_distance missing in lodlights')

    # 6. light_render.py Sollumz readback: unplaced interior models + SPOT-only cone angles
    def run_light_render_verdict(tag, models_spec, placed_models):
        import importlib
        import types

        class _StopAfterVerdict(Exception):
            pass

        class _Mat:
            def __matmul__(self, other):
                return self

            def to_4x4(self):
                return self

        class _Quat:
            def __init__(self, q):
                self.q = q

            def to_matrix(self):
                return _Mat()

        class _FakeObjects(list):
            def remove(self, obj, do_unlink=False):
                list.remove(self, obj)

        cone_reads_non_spot = []

        class _FakeLP:
            def __init__(self, ltype, L):
                self._ltype = ltype
                self.intensity = float(L['intensity'])
                self.falloff = float(L['range'])
                self.falloff_exponent = float(L['falloff_exp'])
                self.corona_size = float((L.get('corona') or [0.0, 0.0])[0])
                self._ci = math.radians(float(L.get('cone_inner', 0.0)))
                self._co = math.radians(float(L.get('cone_outer', 0.0)))

            @property
            def cone_inner_angle(self):
                if self._ltype != 'SPOT':
                    cone_reads_non_spot.append(('cone_inner_angle', self._ltype))
                    raise AttributeError("'PointLight' object has no attribute 'spot_blend'")
                return self._ci

            @property
            def cone_outer_angle(self):
                if self._ltype != 'SPOT':
                    cone_reads_non_spot.append(('cone_outer_angle', self._ltype))
                    raise AttributeError("'PointLight' object has no attribute 'spot_size'")
                return self._co

        class _FakeObj:
            def __init__(self, name, otype, model_name, parent=None, ldata=None, pos=(0.0, 0.0, 0.0)):
                self.name = name
                self.type = otype
                self._model = model_name
                self.parent = parent
                self.data = ldata
                self.matrix_basis = types.SimpleNamespace(translation=list(pos))
                self.matrix_world = None
                self.hide_render = False
                self.hide_viewport = False

        case_dir = os.path.join(work, 'lr_' + tag)
        lit_dir = os.path.join(case_dir, 'lit')
        rd_dir = os.path.join(case_dir, 'render')
        pl_dir = os.path.join(case_dir, 'place')
        for d in (lit_dir, rd_dir, pl_dir):
            os.makedirs(d, exist_ok=True)
        for m in models_spec:
            open(os.path.join(lit_dir, m + '.ydr'), 'wb').close()
            open(os.path.join(lit_dir, m + '.ytyp'), 'wb').close()
        lr_spec = {
            'name': 'inf_lr_' + tag,
            'out': case_dir.replace('\\', '/'),
            'models': models_spec,
            'site': {'x': 0.0, 'y': 0.0, 'z': 0.0, 'heading': 0, 'world': [], 'placements': []},
        }
        lr_spec_p = os.path.join(case_dir, 'lights.json')
        with open(lr_spec_p, 'w', encoding='utf-8') as fh:
            json.dump(lr_spec, fh, indent=1)
        plc_ents = [{'id': 'e%d_%s' % (i, m), 'archetype': m, 'pos': [float(i * 5), 0.0, 0.0], 'q': [0.0, 0.0, 0.0, 1.0]}
                    for i, m in enumerate(placed_models)]
        with open(os.path.join(pl_dir, 'placements_all.json'), 'w', encoding='utf-8') as fh:
            json.dump({'entities': plc_ents, 'site': {'base_z': 0.0}}, fh, indent=1)
        open(os.path.join(case_dir, 'readback.jsonl'), 'w', encoding='utf-8').close()

        objs = _FakeObjects()
        imported_ydrs = []

        def _import_assets(directory='', files=()):
            for f in files:
                fn = f['name']
                imported_ydrs.append(fn)
                m = fn[:-4] if fn.endswith('.ydr') else fn
                root = _FakeObj(m, 'EMPTY', m)
                mesh = _FakeObj(m + '_mesh', 'MESH', m, parent=root)
                objs.extend([root, mesh])
                for i, L in enumerate(models_spec[m]['lights']):
                    ltype = 'SPOT' if L.get('type') == 'spot' else 'POINT'
                    ldata = types.SimpleNamespace(
                        type=ltype,
                        color=(1.0, 0.85, 0.65),
                        light_properties=_FakeLP(ltype, L),
                    )
                    objs.append(_FakeObj('%s_l%d' % (m, i), 'LIGHT', m, parent=root, ldata=ldata, pos=L['pos']))

        fake_bpy = types.ModuleType('bpy')
        fake_bpy.data = types.SimpleNamespace(objects=objs)
        fake_bpy.ops = types.SimpleNamespace(
            wm=types.SimpleNamespace(read_factory_settings=lambda use_empty=True: objs.clear()),
            sollumz=types.SimpleNamespace(
                import_ytyp_io=lambda directory='', files=(): None,
                import_assets=_import_assets,
            ),
        )
        fake_bridge = types.ModuleType('sollumz_bridge')
        fake_bridge.SollumzBridge = types.SimpleNamespace(
            enable=lambda: 'Sollumz',
            load=lambda folder, name: _import_assets(folder, [{'name': name}]) if name.endswith('.ydr') else None,
        )
        fake_mu = types.ModuleType('mathutils')
        fake_mu.Matrix = types.SimpleNamespace(Translation=lambda v: _Mat())
        fake_mu.Quaternion = _Quat
        fake_mu.Vector = lambda v: list(v)

        saved_mods = {k: sys.modules.get(k) for k in ('bpy', 'sollumz_bridge', 'mathutils', 'light_render')}
        saved_argv = sys.argv[:]
        try:
            sys.modules['bpy'] = fake_bpy
            sys.modules['sollumz_bridge'] = fake_bridge
            sys.modules['mathutils'] = fake_mu
            sys.modules.pop('light_render', None)
            lr = importlib.import_module('light_render')
            lr.ground_mesh = lambda *a, **k: (_ for _ in ()).throw(_StopAfterVerdict())
            sys.argv = ['blender', '-b', '-P', 'light_render.py', '--', lr_spec_p]
            try:
                lr.main()
            except _StopAfterVerdict:
                pass
        finally:
            sys.argv = saved_argv
            for k, v in saved_mods.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v

        sl_data = json.load(open(os.path.join(rd_dir, 'sollumz_lights.json'), encoding='utf-8'))
        sv_data = json.load(open(os.path.join(rd_dir, 'sollumz_verdict.json'), encoding='utf-8'))
        return sl_data, sv_data, imported_ydrs, list(objs), cone_reads_non_spot

    # 6a. Unplaced interior model (like inf_pm_ceil) must be imported for Sollumz verdict then unlinked from scene
    try:
        m_unplaced = {
            'inf_t_lamp': {
                'kind': 'street',
                'lights': [{'type': 'spot', 'pos': [0.0, 1.0, 6.0], 'intensity': 20.0, 'range': 16.0,
                            'falloff_exp': 96.0, 'cone_inner': 20.0, 'cone_outer': 60.0, 'corona': [2.0, 1.0]}],
            },
            'inf_t_ceil': {
                'kind': 'interior',
                'lights': [{'type': 'spot', 'pos': [0.0, 0.0, -0.03], 'intensity': 10.0, 'range': 6.0,
                            'falloff_exp': 30.0, 'cone_inner': 45.0, 'cone_outer': 75.0}],
            },
        }
        sl_a, sv_a, imp_a, rem_a, _ = run_light_render_verdict('unplaced', m_unplaced, ['inf_t_lamp'])
        ceil_unlinked = all(o._model != 'inf_t_ceil' for o in rem_a)
        lamp_kept = any(o._model == 'inf_t_lamp' and o.type == 'MESH' for o in rem_a)
        ok_a = (
            'inf_t_ceil.ydr' in imp_a
            and len(sl_a.get('inf_t_ceil', [])) == 1
            and sv_a.get('inf_t_lamp') == []
            and sv_a.get('inf_t_ceil') == []
            and ceil_unlinked
            and lamp_kept
        )
        rec('light_render_unplaced_model', ok_a,
            'imported=%s verdict=%s ceil_unlinked=%s' % (imp_a, sv_a, ceil_unlinked))
    except Exception as ex:
        rec('light_render_unplaced_model', False, 'EXC: %s' % ex)

    # 6b. POINT light must not read lp.cone_inner_angle / lp.cone_outer_angle (Sollumz AttributeError on PointLight)
    try:
        m_point = {
            'inf_t_sign': {
                'kind': 'sign',
                'lights': [{'type': 'point', 'pos': [0.0, 0.4, 2.93], 'intensity': 8.0, 'range': 5.0, 'falloff_exp': 8.0}],
            },
            'inf_t_lamp': {
                'kind': 'street',
                'lights': [{'type': 'spot', 'pos': [0.0, 1.0, 6.0], 'intensity': 20.0, 'range': 16.0,
                            'falloff_exp': 96.0, 'cone_inner': 20.0, 'cone_outer': 60.0}],
            },
        }
        sl_b, sv_b, _, _, bad_reads = run_light_render_verdict('point_cone', m_point, ['inf_t_sign', 'inf_t_lamp'])
        ok_b = (
            not bad_reads
            and sv_b.get('inf_t_sign') == []
            and sv_b.get('inf_t_lamp') == []
            and len(sl_b.get('inf_t_sign', [])) == 1
            and abs(math.degrees(sl_b['inf_t_lamp'][0]['cone_outer']) - 60.0) < 1e-3
        )
        rec('light_render_point_no_cone_read', ok_b,
            'bad_reads=%s verdict=%s' % (bad_reads, sv_b))
    except Exception as ex:
        rec('light_render_point_no_cone_read', False, 'EXC: %s' % ex)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print('LODLIGHTS_SELFTEST %d/%d passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    wd = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='lodlights_selftest_')
    sys.exit(run_tests(wd))
