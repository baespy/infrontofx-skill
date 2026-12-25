"""LOD chain for new map pieces (ref): HD drawables -> drawable LOD levels, merged LOD and SLOD1 models with a baked diffuse,
an HD ymap and a LOD ymap with real parent links, then the gate. Nothing here touches a server.

    python -I map_lod.py spec.json [--from pieces|place|lodmesh|slod|build|ymaps|gate]

spec.json:
  name, out            ymap base name (ez_ prefix) and the work folder
  world                [world csv, vanilla csv] for the real ground (mapkit.World)
  region               [x0, y0, x1, y1] of the ground to load
  pieces               {archetype: {"source": "<.blend|.glb|.fbx|.obj>", "yaw_deg": 0, "height_m": null, "lods": [0.34, 0.13],
                         "lod_dists": [45, 100], "lod_dist": 180, "collision": "box"}}   built by prop-pipeline (build_prop.py), run in parallel
  placements           [{"id", "archetype", "x", "y", "heading", "z_hint": 2.0}]   z comes from the real ground under the point
  lod                  optional overrides: hd_lod_dist, lod_dist, slod_dist, orphan_lod_dist, cluster_m, lod_ratio, slod_over_lod, lod_tex,
                       slod_tex, lod_min_dim_m, slod_min_dim_m, slod ("auto" | true | false),
                       lod_method ("decimate" | "box": one smallest-rectangle prism per piece, for box-shaped compounds; ref)
Steps (seconds of each go to report.json): pieces -> place (ground + overlap with the real map) -> cluster -> lodmesh (Blender: merge, decimate,
bake) -> slod -> build (LOD models become .ydr/.ytyp through the same prop-pipeline) -> ymaps (HD + LOD, xml2bin) -> gate (lod_gate.py).
Exit 0 only when the gate passed.
"""
import concurrent.futures
import json
import math
import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import lod_gate  # noqa: E402
import lod_rules as R  # noqa: E402
import lod_ymap  # noqa: E402

PROP = os.path.join(HERE, '..', '..', '..', 'prop-forge', 'pipeline', 'scripts')
BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
STEPS = ['pieces', 'place', 'lodmesh', 'slod', 'build', 'ymaps', 'gate', 'preview']


def fw(p):
    return os.path.abspath(p).replace('\\', '/')


def sh(cmd, timeout=900):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def build_prop(spec, out):
    os.makedirs(out, exist_ok=True)
    sp = os.path.join(out, 'spec.json')
    json.dump(spec, open(sp, 'w'), indent=1)
    code, txt = sh([sys.executable, '-I', os.path.join(PROP, 'build_prop.py'), sp])
    if code != 0:   # several Blender runs enabling the Sollumz add-on at once sometimes lose the race (ref): one retry
        code, txt = sh([sys.executable, '-I', os.path.join(PROP, 'build_prop.py'), sp])
    return code, txt


def piece_spec(name, p, out, lod_dist):
    s = {'name': name, 'out': fw(out), 'source': {'type': 'file', 'path': fw(p['source']), 'yaw_deg': p.get('yaw_deg', 0)},
         'max_tris': p.get('max_tris', 10000), 'texture_max': p.get('texture_max', 1024), 'collision': p.get('collision', 'box'),
         'lod_dist': p.get('lod_dist', lod_dist), 'flags': 32}
    if p.get('height_m'):
        s['height_m'] = p['height_m']
    if p.get('lods'):
        s['lods'] = list(p['lods'])
        s['lod_dists'] = p.get('lod_dists', R.DRAWABLE_DISTS)
    return s


def cluster(items, link_m):
    """single linkage on (x, y): entities closer than link_m end up in one group"""
    n = len(items)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            if math.hypot(items[i]['x'] - items[j]['x'], items[i]['y'] - items[j]['y']) <= link_m:
                parent[find(i)] = find(j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(items[i])
    return sorted(groups.values(), key=lambda g: (min(e['x'] for e in g), min(e['y'] for e in g)))


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    spec = json.load(open(a[0], encoding='utf-8'))
    out = fw(spec['out'])
    os.makedirs(out, exist_ok=True)
    start = a[a.index('--from') + 1] if '--from' in a else 'pieces'
    P = dict(hd_lod_dist=R.HD_LOD_DIST, lod_dist=R.LOD_DIST, slod_dist=R.SLOD1_DIST, orphan_lod_dist=R.ORPHAN_LOD_DIST, cluster_m=30.0, lod_ratio=0.12,
             slod_over_lod=0.10, lod_tex=256, slod_tex=128, slod_method='prism', lod_method='decimate', lod_min_dim_m=1.5, slod_min_dim_m=8.0, slod='auto')
    P.update(spec.get('lod', {}))
    name = spec['name']
    stream = os.path.join(out, 'stream')
    os.makedirs(stream, exist_ok=True)
    state_f = os.path.join(out, 'state.json')
    state = json.load(open(state_f)) if os.path.exists(state_f) and start != 'pieces' else {}
    rep_f = os.path.join(out, 'report.json')
    report = json.load(open(rep_f)) if os.path.exists(rep_f) and start != 'pieces' else {'name': name, 'steps': []}
    report['steps'] = [s for s in report['steps'] if STEPS.index(s['step']) < STEPS.index(start)]

    def done(step, t0, **kw):
        report['steps'].append(dict({'step': step, 'seconds': round(time.time() - t0, 1)}, **kw))
        print('[%s] %.1f s %s' % (step, time.time() - t0, json.dumps(kw)[:300]))
        json.dump(state, open(state_f, 'w'), indent=1, default=str)
        json.dump(report, open(rep_f, 'w'), indent=1, default=str)

    # ---- pieces: HD drawables with their own LOD levels, built in parallel
    if STEPS.index(start) <= 0:
        t0 = time.time()
        jobs = {n: piece_spec(n, p, os.path.join(out, 'pieces', n), p.get('lod_dist', P['hd_lod_dist'])) for n, p in spec['pieces'].items()}
        cache = os.path.join(out, 'readback_cache')

        def build_tuned(n, s):
            """build, read the drawable's own levels back, and raise the ratio of a level that tore (silhouette gate) until it holds"""
            tries = []
            for attempt in range(5):
                code, txt = build_prop(s, s['out'])
                if code != 0:
                    return code, txt, tries
                if not s.get('lods'):
                    return 0, txt, tries
                d = lod_gate.read_ydr(os.path.join(s['out'], 'stream', n + '.ydr'), cache)
                bad = [(i, key) for i, (key, px, v) in enumerate(lod_gate.level_ious(d)) if min(v) < R.LEVEL_IOU + 0.02]
                tries.append({'lods': list(s['lods']), 'failing': [k for _, k in bad]})
                if not bad:
                    return 0, txt, tries
                for i, _ in bad:
                    s['lods'][i] = round(min(0.8, s['lods'][i] * 1.35), 3)
                for i in range(1, len(s['lods'])):   # keep each level lighter than the one before
                    s['lods'][i] = min(s['lods'][i], s['lods'][i - 1] * 0.8)
            return 0, txt, tries
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            futs = {n: ex.submit(build_tuned, n, s) for n, s in jobs.items()}
            results = {n: f.result() for n, f in futs.items()}
        bad = {n: r[1][-600:] for n, r in results.items() if r[0] != 0}
        if bad:
            raise SystemExit('prop-pipeline failed for %s' % json.dumps(bad, indent=1))
        state['level_tuning'] = {n: r[2] for n, r in results.items()}
        state['pieces'] = {n: {'ydr': fw(os.path.join(s['out'], 'stream', n + '.ydr')), 'ytyp': fw(os.path.join(s['out'], 'stream', n + '.ytyp'))} for n, s in jobs.items()}
        done('pieces', t0, built=len(jobs), final_lods={n: s.get('lods') for n, s in jobs.items()}, attempts={n: len(v) for n, v in state['level_tuning'].items()})

    # ---- place: ground from the real map, overlap with it, the orphan rule, clusters
    if STEPS.index(start) <= 1:
        t0 = time.time()
        cache = os.path.join(out, 'readback_cache')
        pinfo = {}
        for n, f in state['pieces'].items():
            d = lod_gate.read_ydr(f['ydr'], cache)
            at = lod_gate.read_ytyp(f['ytyp'], out, [n])[n]
            pinfo[n] = {'tris': d['tris']['high'], 'bbmin': at['bbmin'], 'bbmax': at['bbmax'], 'dim': float(max(np.array(at['bbmax']) - np.array(at['bbmin'])))}
        world = mapkit.World(spec['world'], region=spec['region'])
        ents, site = [], []
        for pl in spec['placements']:
            pi = pinfo[pl['archetype']]
            g = world.ground(pl['x'], pl['y'], pl.get('z_hint'), up=3.0, down=6.0)
            if g is None:
                raise SystemExit('no real ground under %s (%.1f, %.1f)' % (pl['id'], pl['x'], pl['y']))
            q = mapkit.quat_heading(pl.get('heading', 0.0))
            fnd = float(spec['pieces'][pl['archetype']].get('foundation_m', 0.0))
            # footprint ground: a grid of points under the box, rotated by the heading
            lo_, hi_ = np.array(pi['bbmin']), np.array(pi['bbmax'])
            Rm = mapkit.rot_matrix(q)
            grid = [Rm @ np.array([lo_[0] + (hi_[0] - lo_[0]) * u, lo_[1] + (hi_[1] - lo_[1]) * v, 0.0]) + np.array([pl['x'], pl['y'], 0.0])
                    for u in (0, 0.25, 0.5, 0.75, 1) for v in (0, 0.25, 0.5, 0.75, 1)]
            gz = [world.ground(p_[0], p_[1], g[0], up=1.5, down=1.5) for p_ in grid]
            gz = [v[0] for v in gz if v]
            gmax, gmin = (max(gz), min(gz)) if gz else (g[0], g[0])
            if fnd:
                # a building with a skirt of fnd metres under its floor: the floor sits just over the highest ground, the skirt buries the slope
                z = gmax + 0.08 - fnd - pi['bbmin'][2]
                if gmax - gmin > fnd - 0.12:
                    raise SystemExit('%s: ground varies %.2f m under the footprint, the %.1f m foundation cannot hide it' % (pl['id'], gmax - gmin, fnd))
                floor_z = gmax
            else:
                z = g[0] - pi['bbmin'][2]
                floor_z = g[0]
            model = lod_gate.read_ydr(state['pieces'][pl['archetype']]['ydr'], cache)['tris_xyz']
            hits = world.shape_hits(model, (pl['x'], pl['y'], z), q, floor_z=floor_z)
            e = dict(pl, z=round(z, 3), ground=round(g[0], 3), ground_on=g[1], dim=pi['dim'], tris=pi['tris'], q=list(q),
                     orphan=bool(pi['dim'] < R.ORPHAN_MAX_DIM_M and pi['tris'] < R.ORPHAN_MAX_TRIS), footprint_spread=round(gmax - gmin, 3), foundation_m=fnd)
            ents.append(e)
            site.append({'id': pl['id'], 'ground': e['ground'], 'ground_on': g[1], 'footprint_spread_m': e['footprint_spread'], 'hits': [h[0] for h in hits]})
        bad = [s for s in site if s['hits']]
        state['entities'] = ents
        state['site'] = site
        state['pinfo'] = pinfo
        done('place', t0, entities=len(ents), clashes=bad)
        if bad:
            raise SystemExit('placement clashes with the real map: %s' % bad)
        # clusters of the pieces that need a LOD parent
        kids = [e for e in ents if not e['orphan']]
        diag = 0.0
        if kids:
            xs, ys = [e['x'] for e in kids], [e['y'] for e in kids]
            diag = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        large = diag >= R.LARGE_AREA_DIAG_M or sum(e['tris'] for e in kids) >= R.LARGE_AREA_TRIS
        groups = cluster(kids, P['cluster_m']) if large else []
        state['groups'] = [[e['id'] for e in g] for g in groups]
        state['large'] = large
        state['slod'] = (len(groups) >= R.SLOD_MIN_LOD_ENTITIES or diag >= R.SLOD_FOOTPRINT_M) if P['slod'] == 'auto' else bool(P['slod'])
        print('clusters', state['groups'], 'large', large, 'slod', state['slod'])

    ents = {e['id']: e for e in state['entities']}
    mesh_pieces = {n: {'source': fw(p['source']), 'yaw_deg': p.get('yaw_deg', 0), 'height_m': p.get('height_m')} for n, p in spec['pieces'].items()}
    mesh_ents = [{'id': e['id'], 'archetype': e['archetype'], 'pos': [e['x'], e['y'], e['z']], 'heading': e.get('heading', 0.0)} for e in state['entities']]

    def blender_models(models, sub):
        d = os.path.join(out, sub)
        os.makedirs(d, exist_ok=True)
        cfg = {'out': fw(d), 'pieces': mesh_pieces, 'entities': mesh_ents, 'models': models}
        json.dump(cfg, open(os.path.join(d, 'cfg.json'), 'w'), indent=1)
        code, txt = sh([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'lod_mesh.py'), '--', os.path.join(d, 'cfg.json')])
        open(os.path.join(d, 'blender.log'), 'w', encoding='utf-8').write(txt)
        if code != 0 or not os.path.exists(os.path.join(d, 'lod_mesh.json')):
            raise SystemExit('lod_mesh.py failed, see %s/blender.log' % d + '\n' + txt[-800:])
        return json.load(open(os.path.join(d, 'lod_mesh.json')))['models']

    # ---- lodmesh: one LOD model per cluster
    if STEPS.index(start) <= 2 and state['groups']:
        t0 = time.time()
        models = [{'name': '%s_lod_%d' % (name, k + 1), 'members': g, 'ratio': P['lod_ratio'], 'tex': P['lod_tex'], 'min_dim_m': P['lod_min_dim_m'], 'method': P['lod_method'], 'max_ratio': round(R.LOD_OVER_HD * 0.96, 3)} for k, g in enumerate(state['groups'])]
        state['lod_models'] = blender_models(models, 'lodmesh')
        for m, g in zip(state['lod_models'], state['groups']):
            m['members'] = g
        done('lodmesh', t0, models=[(m['name'], m['hd_tris'], m['tris']) for m in state['lod_models']])

    # ---- slod: one model over all clusters, from the HD pieces large enough to read at 1 km
    if STEPS.index(start) <= 3 and state.get('slod'):
        t0 = time.time()
        members = [i for g in state['groups'] for i in g]
        lod_tris = sum(m['tris'] for m in state['lod_models'])
        merged = 0
        for i in members:
            if state['pinfo'][ents[i]['archetype']]['dim'] >= P['slod_min_dim_m']:
                merged += ents[i]['tris']
        ratio = max(0.002, P['slod_over_lod'] * lod_tris / max(1, merged))
        state['slod_model'] = blender_models([{'name': '%s_slod_1' % name, 'members': members, 'ratio': ratio, 'tex': P['slod_tex'], 'min_dim_m': P['slod_min_dim_m'], 'min_tris': 12, 'method': P['slod_method'], 'ray_m': 3.0}], 'slodmesh')[0]
        state['slod_model']['members'] = members
        done('slod', t0, model=(state['slod_model']['name'], state['slod_model']['hd_tris'], state['slod_model']['tris']), ratio=round(ratio, 4))

    # ---- build: the LOD models go through prop-pipeline like any prop (no collision, base-game LOD archetype flags)
    if STEPS.index(start) <= 4:
        t0 = time.time()
        mods = list(state.get('lod_models', [])) + ([state['slod_model']] if state.get('slod_model') else [])
        jobs = []
        for m in mods:
            sub = 'slodmesh' if m['name'].endswith('_slod_1') else 'lodmesh'
            dist = P['slod_dist'] if m['name'].endswith('_slod_1') else P['lod_dist']
            s = {'name': m['name'], 'out': fw(os.path.join(out, 'lodmodels', m['name'])), 'source': {'type': 'file', 'path': fw(os.path.join(out, sub, m['name'] + '.blend'))},
                 'max_tris': 10000, 'texture_max': m['tex'], 'collision': 'none', 'lod_dist': dist, 'flags': R.ARCH_FLAGS_LOD}
            jobs.append(s)
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            futs = {s['name']: ex.submit(build_prop, s, s['out']) for s in jobs}
            results = {n: f.result() for n, f in futs.items()}
        bad = {n: t[-600:] for n, (c, t) in results.items() if c != 0}
        if bad:
            raise SystemExit('prop-pipeline failed for LOD models: %s' % json.dumps(bad, indent=1))
        state['lod_files'] = {s['name']: {'ydr': fw(os.path.join(s['out'], 'stream', s['name'] + '.ydr')), 'ytyp': fw(os.path.join(s['out'], 'stream', s['name'] + '.ytyp'))} for s in jobs}
        done('build', t0, built=len(jobs))

    # ---- ymaps
    if STEPS.index(start) <= 5:
        t0 = time.time()
        for n, f in list(state['pieces'].items()) + list(state.get('lod_files', {}).items()):
            for k in ('ydr', 'ytyp'):
                dst = os.path.join(stream, os.path.basename(f[k]))
                open(dst, 'wb').write(open(f[k], 'rb').read())
        cache = os.path.join(out, 'readback_cache')
        arch = {}
        all_names = list(state['pieces']) + list(state.get('lod_files', {}))
        for f in list(state['pieces'].values()) + list(state.get('lod_files', {}).values()):
            arch.update(lod_gate.read_ytyp(f['ytyp'], out, all_names))
        lod_name = name + '_lod'
        lod_ents = []   # LOD ymap order: SLOD1 first, then its LOD entities. A parent after its child stays unlinked in the game and is drawn over the near model
        n_lod = len(state['groups'])
        slod_idx = 0 if state.get('slod_model') else -1
        first = slod_idx + 1
        for k, m in enumerate(state.get('lod_models', [])):
            lod_ents.append({'archetype': m['name'], 'pos': m['origin'], 'rot': (0, 0, 0, 1), 'sxy': 1.0, 'sz': 1.0, 'lod': P['lod_dist'], 'child_lod': P['hd_lod_dist'],
                             'level': 'LOD', 'parent': slod_idx, 'num_children': len(m['members_used']) + len(m['members_left_out']) - 0, 'flags': R.FLAG_LOD_ENTITY})
        if state.get('slod_model'):
            lod_ents.append({'archetype': state['slod_model']['name'], 'pos': state['slod_model']['origin'], 'rot': (0, 0, 0, 1), 'sxy': 1.0, 'sz': 1.0, 'lod': P['slod_dist'],
                             'child_lod': P['lod_dist'], 'level': 'SLOD1', 'parent': -1, 'num_children': n_lod, 'flags': R.FLAG_LOD_ENTITY})
        lod_ents = lod_ents[n_lod:] + lod_ents[:n_lod]
        group_of = {i: first + k for k, g in enumerate(state['groups']) for i in g}
        hd_ents = []
        for e in state['entities']:
            q = mapkit.ymap_rot(tuple(e['q']))
            if e['id'] in group_of:
                hd_ents.append({'archetype': e['archetype'], 'pos': (e['x'], e['y'], e['z']), 'rot': q, 'lod': P['hd_lod_dist'], 'child_lod': 0, 'level': 'HD',
                                'parent': group_of[e['id']], 'num_children': 0, 'flags': R.FLAG_STATIC | R.FLAG_PARENT_IN_PARENT_YMAP})
            else:
                hd_ents.append({'archetype': e['archetype'], 'pos': (e['x'], e['y'], e['z']), 'rot': q, 'lod': P['orphan_lod_dist'], 'child_lod': 0, 'level': 'ORPHANHD',
                                'parent': -1, 'num_children': 0, 'flags': R.FLAG_STATIC})
        # numChildren of a LOD entity = the HD entities that point at it (members left out of the mesh still point at it when they are children)
        for k, le in enumerate(lod_ents[first:]):
            le['num_children'] = sum(1 for h in hd_ents if h['parent'] == first + k and h['level'] == 'HD')

        # box_corners wants the real orientation; ymap entities store the conjugate, so undo it for the extents
        def ext2(ents_):
            boxes = [{'corners': mapkit.box_corners(arch[e['archetype']]['bbmin'], arch[e['archetype']]['bbmax'], e['pos'], mapkit.ymap_rot(e['rot']), e.get('sxy', 1), e.get('sz', 1)),
                      'lod': e['lod']} for e in ents_]
            return mapkit.extents(boxes)
        has_slod = bool(state.get('slod_model'))
        files = {}
        for nm, parent, flags, cf, es in ((name, lod_name, R.HD_YMAP['flags'], R.HD_YMAP['contentFlags'], hd_ents),
                                          (lod_name, '', R.LOD_YMAP['flags'], R.LOD_YMAP['contentFlags_with_slod1'] if has_slod else R.LOD_YMAP['contentFlags_lod'], lod_ents)):
            if not es:
                continue
            xml = os.path.join(out, nm + '.ymap.xml')
            open(xml, 'w', encoding='utf-8').write(lod_ymap.ymap_xml(nm, parent, flags, cf, es, ext2(es)))
            mapkit.xml2bin(xml, os.path.join(stream, nm + '.ymap'))
            files[nm] = fw(os.path.join(stream, nm + '.ymap'))
        state['ymaps'] = files
        state['hd_entities'], state['lod_entities'] = hd_ents, lod_ents
        done('ymaps', t0, hd=len(hd_ents), lod=len(lod_ents))
        if not lod_ents:   # small area: no chain, everything orphaned
            print('area too small for a LOD chain: HD ymap holds orphans only')

    # ---- gate
    if STEPS.index(start) <= 6:
        t0 = time.time()
        if not state.get('lod_entities'):
            done('gate', t0, skipped='no LOD chain was needed')
            return 0
        ydrs = {n: f['ydr'] for n, f in list(state['pieces'].items()) + list(state['lod_files'].items())}
        ytyps = [f['ytyp'] for f in list(state['pieces'].values()) + list(state['lod_files'].values())]
        ctx = {'workdir': fw(os.path.join(out, 'gate')), 'hd_ymap': state['ymaps'][name], 'lod_ymap': state['ymaps'][name + '_lod'], 'ytyps': ytyps, 'ydrs': ydrs}
        json.dump(ctx, open(os.path.join(out, 'build.json'), 'w'), indent=1)
        g = lod_gate.run(ctx)
        json.dump(g, open(os.path.join(out, 'gate.json'), 'w'), indent=1, default=str)
        lod_gate.show(g)
        report['passed'] = g['pass']
        done('gate', t0, passed=g['pass'])
        state['gate_pass'] = g['pass']
    elif state.get('gate_pass') is None:
        state['gate_pass'] = True

    # ---- preview: three distances with the model the game draws there, rendered from the final binaries
    if STEPS.index(start) <= 7 and state.get('lod_entities') and not a_has('--no-preview'):
        t0 = time.time()
        shots_info = preview(spec, state, out, P)
        done('preview', t0, images=shots_info)
    report['seconds_total'] = round(sum(s['seconds'] for s in report['steps']), 1)
    json.dump(report, open(rep_f, 'w'), indent=1, default=str)
    print('LOD BUILD', 'PASS' if state.get('gate_pass') else 'FAIL', 'in %.1f s' % report['seconds_total'])
    return 0 if state.get('gate_pass') else 1


def a_has(flag):
    return flag in sys.argv


def preview(spec, state, out, P):
    from PIL import Image, ImageDraw
    cache = os.path.join(out, 'readback_cache')
    pdir = os.path.join(out, 'preview')
    os.makedirs(pdir, exist_ok=True)
    levels = {}
    for n, f in list(state['pieces'].items()) + list(state['lod_files'].items()):
        d = lod_gate.read_ydr(f['ydr'], cache)
        levels[n] = {'dist': d['dist'], 'has': [d['tris'][k] > 0 for k in ('high', 'medium', 'low', 'very_low')]}
    hd = []
    ents_by_id = {e['id']: e for e in state['entities']}
    for e, h in zip(state['entities'], state['hd_entities']):
        hd.append({'id': e['id'], 'archetype': e['archetype'], 'pos': [e['x'], e['y'], e['z']], 'q': e['q'], 'level': h['level'], 'parent': h['parent'], 'lod': h['lod']})
    lod = [{'archetype': l['archetype'], 'pos': l['pos'], 'level': l['level'], 'parent': l['parent'], 'lod': l['lod'], 'child_lod': l['child_lod']} for l in state['lod_entities']]
    # ground triangles of the site
    world = mapkit.World(spec['world'], region=spec['region'])
    t = world.coll
    nz = np.abs(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2]) / np.maximum(np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1), 1e-9)
    t = t[(nz > 0.6) & (t[:, :, 2].max(1) < 30)]
    np.save(os.path.join(pdir, 'ground.npy'), t)
    pos = np.array([l['pos'] for l in lod if l['level'] == 'LOD'])
    C = pos.mean(0)
    direction = np.array([-0.55, -0.83])
    direction /= np.linalg.norm(direction)
    zg = float(np.median(t[:, :, 2]))

    def far_enough(cam, ents, need):
        return min(np.linalg.norm(np.array(cam) - np.array(e['pos'])) for e in ents) >= need

    # the near shot frames the biggest HD piece (ref: this looked for the ref test piece '*block' by name
    # and stopped every other site with StopIteration; a name rule would also frame a small 'curb_block', review)
    b1 = max(hd, key=lambda e: state['pinfo'].get(e['archetype'], {}).get('dim', 0.0))
    gnear = world.ground(b1['pos'][0] + 38 * direction[0], b1['pos'][1] + 38 * direction[1], b1['pos'][2], up=6, down=8)
    near = [b1['pos'][0] + 38 * direction[0], b1['pos'][1] + 38 * direction[1], (gnear[0] if gnear else b1['pos'][2]) + 4.5]
    sl = [l for l in lod if l['level'] == 'SLOD1']
    lods_ = [l for l in lod if l['level'] == 'LOD']
    dm = 200.0
    while not far_enough([C[0] + dm * direction[0], C[1] + dm * direction[1], 0], [dict(pos=[l['pos'][0], l['pos'][1], 0]) for l in lods_], P['hd_lod_dist'] + 25):
        dm += 10
    mid = [C[0] + dm * direction[0], C[1] + dm * direction[1], zg + 14]
    df = 420.0
    while not far_enough([C[0] + df * direction[0], C[1] + df * direction[1], 0], [dict(pos=[s['pos'][0], s['pos'][1], 0]) for s in sl] + [dict(pos=[l['pos'][0], l['pos'][1], 0]) for l in lods_], P['lod_dist'] + 25):
        df += 10
    far = [C[0] + df * direction[0], C[1] + df * direction[1], zg + 30]
    diag = max(np.linalg.norm(pos[i, :2] - pos[j, :2]) for i in range(len(pos)) for j in range(len(pos))) + 40
    fov = lambda dd, width: float(np.degrees(2 * np.arctan(width * 0.5 / dd)))
    tgt = [C[0], C[1], C[2] + 4]
    b1c = [b1['pos'][0], b1['pos'][1], b1['pos'][2] + 4]
    shots = [{'name': 'near_game', 'mode': 'game', 'cam': near, 'target': b1c, 'fov': 52, 'size': [1280, 720]},
             {'name': 'mid_game', 'mode': 'game', 'cam': mid, 'target': tgt, 'fov': fov(dm, diag * 1.15), 'size': [1280, 720]},
             {'name': 'mid_ref_hd', 'mode': 'hd', 'cam': mid, 'target': tgt, 'fov': fov(dm, diag * 1.15), 'size': [1280, 720]},
             {'name': 'far_game', 'mode': 'game', 'cam': far, 'target': tgt, 'fov': fov(df, diag * 1.15), 'size': [1280, 720]},
             {'name': 'far_ref_lod', 'mode': 'lod', 'cam': far, 'target': tgt, 'fov': fov(df, diag * 1.15), 'size': [1280, 720]}]
    cfg = {'out': fw(pdir), 'stream': fw(os.path.join(out, 'stream')), 'levels': levels, 'hd': hd, 'lod': lod, 'ground': fw(os.path.join(pdir, 'ground.npy')), 'shots': shots}
    json.dump(cfg, open(os.path.join(pdir, 'cfg.json'), 'w'), indent=1, default=str)
    code, txt = sh([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'lod_preview.py'), '--', os.path.join(pdir, 'cfg.json')])
    open(os.path.join(pdir, 'blender.log'), 'w', encoding='utf-8').write(txt)
    if code != 0 or not os.path.exists(os.path.join(pdir, 'preview.json')):
        raise SystemExit('lod_preview.py failed, see %s/blender.log\n%s' % (pdir, txt[-800:]))
    info = json.load(open(os.path.join(pdir, 'preview.json')))
    # sheet: near on top, then game | reference at the LOD swap, then game | reference at the SLOD swap
    def im(n):
        return Image.open(os.path.join(pdir, n + '.png')).convert('RGB')
    W, H = 640, 360
    rows = [('near: HD at %.0f m (High/Med drawable levels)' % math.dist(near[:2], b1['pos'][:2]), [im('near_game')], ['game draws']),
            ('mid: %.0f m, LOD models (left) against the HD drawables at their Low level (right)' % dm, [im('mid_game'), im('mid_ref_hd')], ['game draws: LOD', 'what it drew before the swap: HD']),
            ('far: %.0f m, SLOD1 (left) against the LOD models (right)' % df, [im('far_game'), im('far_ref_lod')], ['game draws: SLOD1', 'what it drew before the swap: LOD'])]
    sheet = Image.new('RGB', (2 * W + 30, 3 * (H + 52) + 40), (24, 26, 30))
    d = ImageDraw.Draw(sheet)
    d.text((15, 8), 'render of the exported files (Sollumz read-back, EEVEE), not an in-game capture', fill=(230, 230, 120))
    y = 34
    for title, ims, caps in rows:
        d.text((15, y), title, fill=(235, 235, 235))
        for k, (img, cap) in enumerate(zip(ims, caps)):
            sheet.paste(img.resize((W, H)), (15 + k * (W + 0), y + 18))
            d.text((20 + k * W, y + 22), cap, fill=(255, 255, 255))
        y += H + 52
    sheet.save(os.path.join(pdir, 'lod_compare.jpg'), quality=90)
    pop = {}
    for a_, b_ in (('mid_game', 'mid_ref_hd'), ('far_game', 'far_ref_lod')):
        A, B = np.array(im(a_), float), np.array(im(b_), float)
        D = np.abs(A - B).sum(2)
        ys, xs = np.nonzero(D > 24)
        if len(xs):
            y0, y1, x0, x1 = max(0, ys.min() - 10), ys.max() + 10, max(0, xs.min() - 10), xs.max() + 10
            reg = np.abs(A - B)[y0:y1, x0:x1]
            pop[a_ + ' vs ' + b_] = {'changed_region_px': [int(x1 - x0), int(y1 - y0)], 'mean_abs_diff_0_255': round(float(reg.mean()), 2),
                                     'share_pixels_diff_over_60': round(float((reg.sum(2) > 60).mean()), 3)}
    json.dump(pop, open(os.path.join(pdir, 'popin.json'), 'w'), indent=1)
    return {'shots': [{'name': r['name'], 'drawn': len(r['drawn']), 'tris_drawn': r['tris_drawn']} for r in info], 'popin': pop}


if __name__ == '__main__':
    sys.exit(main())
