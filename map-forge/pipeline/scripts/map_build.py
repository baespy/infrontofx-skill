"""Spec -> .ymap (+ the new archetypes' ytyp/ydr/ybn beside it) -> CodeWalker read-back -> gate -> preview (ref).

    python -I map_build.py spec.json [--no-preview] [--sheets N]

--sheets N renders only the first N cluster sheets (every placements_*.json is still written); default all.

spec.json keys:
  name         ymap name (prefix ez_ by default), also the stream folder's file name
  out          output folder (stream/ holds what a resource would stream)
  world        list of world CSVs from `python -I mapkit.py dump <out.csv> <live map files...>` (the live-map snapshot);
               world_files: raw .ybn/.ydr/.ymap/.ytyp files to dump into <out>/world.csv instead
  archetypes   new .ytyp/.ydr/.ybn files to ship (prop-pipeline output or area route); their sizes come from the ytyp;
               a kit's shared .ytd (kit_txd.py) goes here too and is copied to stream/ unread
  declared     {"<archetype>": {"bbmin": [..], "bbmax": [..], "lod": 100, "note": "where the size came from"}} for
               base-game props without a file on this PC (gate warns: declared, not proven)
  placements   [{"id", "archetype", "x", "y", "z" (optional with snap), "heading" (deg) or "q" [x,y,z,w],
                 "snap": "ground" (default) | "visible" | "none", "z_offset", "lod", "sxy", "sz", "sink_m" (allowed sinking,
                 e.g. tree roots), "ground": "unverified-ok" (only when the z was measured in game),
                 "ground_piece": true|false (pad, road, floor: the gate FAILS when visible ground covers it; default:
                 auto = thin slab, height <= 0.5 m and footprint >= 2 m), "visible_max_m": 0.5 (how far above the
                 collision at the same point a drawable counts as the visible ground for snap "visible"; the gate FAILS a
                 value above 0.5 m)
                 "attach_to": "<placement id>" with "offset": [dx, dy, dz] (parent's local frame, rotated by the parent's
                 orientation, not scaled) and optional "heading_offset" (deg): the entity is fixed to its parent, e.g. a
                 flag on its pole. x, y, z, snap are ignored; heading / q / heading_offset are relative to the parent.
                 The gate FAILS a child that is more than tolerance.attach_m (0.05) from its parent's shape unless the
                 placement says "attach_free": true (then a warning).}]
               snap "visible" (alias "lift_to_visible": true) sets the base on the highest VISIBLE ground mesh across the
               footprint instead of the collision (needs the drawable ground in a `world` CSV: map_snapshot / MapVanilla
               --names); only upward faces count, each footprint point is compared with the collision at its own x, y,
               and a point standing far above the others (a bench, a kerb) is left out of the lift; falls back to the
               collision with a gate warning when no visible mesh is found.
  tolerance    {"ground_m": 0.10, "clear_m": 0.05, "visible_m": 0.05, "attach_m": 0.05}; prefix "ez_"; reserved [names]
  borrow_check {"root": "<resources folder>", "targets": ["map_x"]} when the job modifies or removes live resources
  site         {"cx", "cy", "half", "base_z"} preview framing (default: around the placements)
Writes <out>/build.json, readback.csv, gate.json, report.json (seconds per step), preview/ (top, oblique, sheet).
Exit 0 only when every hard gate check passed.
"""
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import map_gate  # noqa: E402


VISIBLE_MAX_M = 0.5   # how far above the collision a drawable still counts as ground; the gate FAILS a larger spec value


def local_q(p):
    """Orientation of a placement: its own heading / q; for an attached one it is relative to the parent and
    heading_offset (deg) turns it further about +Z."""
    q = tuple(p['q']) if 'q' in p else mapkit.quat_heading(p.get('heading', 0.0))
    if p.get('attach_to') and p.get('heading_offset'):
        q = mapkit.quat_mul(q, mapkit.quat_heading(p['heading_offset']))
    return q


def attach_order(pl):
    """Placements that are fixed to another entity (attach_to) must resolve after their parent: returns the placements
    parents first (original order otherwise). SystemExit when a parent id is missing, ambiguous or the chain loops."""
    by_id = {}
    for p in pl:
        by_id.setdefault(p['id'], []).append(p)
    dup = sorted(k for k, v in by_id.items() if len(v) > 1)
    if dup:   # the gate, the preview and attach_to all key on the id
        raise SystemExit('duplicate placement id(s): ' + ', '.join(map(str, dup)))
    out, state = [], {}

    def visit(p, chain):
        if state.get(p['id']) == 2:
            return
        if state.get(p['id']) == 1:
            raise SystemExit('attach_to cycle: ' + ' -> '.join(chain + [p['id']]))
        state[p['id']] = 1
        par = p.get('attach_to')
        if par:
            if par not in by_id:
                raise SystemExit('%s: attach_to "%s" is not a placement id' % (p['id'], par))
            if not isinstance(p.get('offset'), (list, tuple)) or len(p['offset']) != 3:
                raise SystemExit('%s: attach_to needs "offset": [dx, dy, dz]' % p['id'])
            visit(by_id[par][0], chain + [p['id']])
        state[p['id']] = 2
        out.append(p)
    for p in pl:
        visit(p, [])
    return out


def visible_lift(world, x, y, q, bbmin, bbmax, sxy, sz, ref, vmax):
    """How far the drawable ground stands above the collision over the footprint of a box whose base is at z = ref:
    World.visible_rise result (rise, owner, n, outliers) or None when there is no drawable ground under it."""
    corners = mapkit.box_corners(bbmin, bbmax, (x, y, ref - bbmin[2] * sz), q, sxy, sz)
    return world.visible_rise(mapkit.footprint_points(corners), ref, vmax)


def attached_pose(par_pos, par_q, p):
    """World position and orientation of an attached placement from its parent's final pose."""
    R = mapkit.rot_matrix(par_q)
    pos = np.asarray(par_pos, float) + R @ np.asarray(p['offset'], float)
    return pos, mapkit.quat_mul(par_q, local_q(p))


def main(spec_path, preview=True, sheets_limit=None):
    T = {}
    t0 = time.time()
    spec = json.load(open(spec_path, encoding='utf-8'))
    out = spec['out']
    stream = os.path.join(out, 'stream')
    os.makedirs(stream, exist_ok=True)
    name = spec['name']

    # world snapshot
    worlds = list(spec.get('world', []))
    if spec.get('world_files'):
        wcsv = os.path.join(out, 'world.csv')
        mapkit.dump(spec['world_files'], wcsv)
        worlds.append(wcsv)
    pl = spec['placements']
    order = attach_order(pl)   # before any dump: a missing parent or a cycle stops here
    # x, y of every placement; an attached one follows its parent + rotated offset (ground does not change x, y)
    xyq = {}
    for p in order:
        if p.get('attach_to'):
            ppos, pq = xyq[p['attach_to']]
            pos, q_ = attached_pose((ppos[0], ppos[1], 0.0), pq, p)
            xyq[p['id']] = ((float(pos[0]), float(pos[1])), q_)
        else:
            xyq[p['id']] = ((p['x'], p['y']), local_q(p))
    xy_of = {k: v[0] for k, v in xyq.items()}
    # one box per placement (ref): a job spread over the map loads only the ground around its points
    region = [[xy_of[p['id']][0] - 60, xy_of[p['id']][1] - 60, xy_of[p['id']][0] + 60, xy_of[p['id']][1] + 60] for p in pl]

    # new archetypes (prop-pipeline / area route output) are read first: they need no world
    t = time.time()
    new, new_names, stream_files, has_acsv = {}, [], [], False
    if spec.get('archetypes'):
        acsv = os.path.join(out, 'archetypes.csv')
        # a shared texture dictionary (.ytd, prop-pipeline kit_txd.py) is shipped, not dumped: MapKit has no .ytd reader (ref)
        dump_files = [f for f in spec['archetypes'] if not f.lower().endswith('.ytd')]
        if dump_files:
            mapkit.dump(dump_files, acsv)
            has_acsv = True
            new = mapkit.archetypes_from_rows(mapkit.read_rows([acsv]), 'new')
            # CodeWalker prints a bare hash when the name is not in its string table: name it from the placements/files
            known = {mapkit.joaat(n): n for n in [p['archetype'] for p in pl] + [os.path.splitext(os.path.basename(f))[0] for f in spec['archetypes']]}
            for h, v in new.items():
                if v['name'].isdigit() and h in known:
                    v['name'] = known[h]
        ytd_stems = [os.path.splitext(os.path.basename(f))[0] for f in spec['archetypes'] if f.lower().endswith('.ytd')]
        new_names = sorted(set(v['name'] for v in new.values()) | set(ytd_stems))
        for f in spec['archetypes']:
            dst = os.path.join(stream, os.path.basename(f))
            shutil.copy2(f, dst)
            stream_files.append(dst)
    for f in spec.get('extra_stream', []):  # e.g. the area route's world-space collision .ybn
        dst = os.path.join(stream, os.path.basename(f))
        shutil.copy2(f, dst)
        stream_files.append(dst)
        new_names.append(os.path.splitext(os.path.basename(f))[0])
    T['archetypes'] = time.time() - t

    # base game around every placement, minus what the server streams itself (vanilla: false to skip)
    if spec.get('vanilla', True) and os.path.isdir(mapkit.GTA_DIR):
        t = time.time()
        wrows, wblocks = mapkit.read_rows_fast(worlds)  # parsed once (cached beside a big snapshot CSV)
        served = {tg[4:].split('@')[0] for tags, _, _ in wblocks for tg in tags if tg.startswith('ybn:')}
        served |= {x[1][4:].split('@')[0] for x in wrows.get('X', []) if x[1].startswith('ybn:')}
        served |= {m_[1] for m_ in wrows.get('M', [])}
        r = spec.get('vanilla_radius', 40)
        regions = [(xy_of[p['id']][0] - r, xy_of[p['id']][1] - r, xy_of[p['id']][0] + r, xy_of[p['id']][1] + r) for p in pl]
        want = [p['archetype'] for p in pl if mapkit.joaat(p['archetype']) not in new]
        vcsv = os.path.join(out, 'vanilla.csv')
        print('vanilla: ' + mapkit.vanilla(regions, vcsv, served, want))
        worlds.append(vcsv)
        # real models of the base-game props standing near each placement (server ymaps and base game): without them
        # such props are only boxes and a hit is a warning (ref real-session: kiosk inside prop_parking_hut_2)
        near_r = spec.get('near_model_radius', 12)
        vrows, vblocks = mapkit.read_rows_fast([vcsv])
        rows = {k: wrows.get(k, []) + vrows.get(k, []) for k in ('A', 'E')}
        names = {int(a[2]) & 0xffffffff: a[3] for a in rows.get('A', [])}
        have = {tg[4:] for tags, _, _ in wblocks + vblocks for tg in tags if tg.startswith('ydr:')}
        near = set()
        for e in rows.get('E', []):
            n = names.get(int(e[2]) & 0xffffffff)
            if n and n.lower() not in have and any(np.hypot(float(e[3]) - xy_of[p['id']][0], float(e[4]) - xy_of[p['id']][1]) < near_r for p in pl):
                near.add(n.lower())
        if near:
            mcsv = os.path.join(out, 'vanilla_models.csv')
            # a region off the map: only the --names models are wanted, not a second copy of the collision
            print('near-prop models: ' + mapkit.vanilla([(-30000, -30000, -29999, -29999)], mcsv, (), sorted(near), entities=False))
            worlds.append(mcsv)
        T['vanilla'] = time.time() - t
    t = time.time()
    world = mapkit.World(worlds, region=region)
    T['world'] = time.time() - t
    arch = dict(world.archetypes)
    arch.update(new)
    for n, d in spec.get('declared', {}).items():
        h = mapkit.joaat(n)
        if h not in arch:
            arch[h] = {'name': n, 'bbmin': tuple(d['bbmin']), 'bbmax': tuple(d['bbmax']), 'lod': d.get('lod'), 'src': 'declared:' + d.get('note', '')}

    # placements -> entities (snap to ped/prop ground, or to the visible ground; attached ones follow their parent)
    t = time.time()
    done, ents, ent_of = {}, [], {}
    for p in order:
        a = arch.get(mapkit.joaat(p['archetype']))
        bbmin, bbmax = (a['bbmin'], a['bbmax']) if a else ((-0.5, -0.5, 0), (0.5, 0.5, 1))
        sxy, sz = p.get('sxy', 1.0), p.get('sz', 1.0)
        ground, note = None, None
        snap = 'visible' if p.get('lift_to_visible') else p.get('snap', 'ground')
        if p.get('attach_to'):
            par = done[p['attach_to']]
            pos_, q = attached_pose(par['pos'], par['q'], p)
            x, y, z = float(pos_[0]), float(pos_[1]), float(pos_[2])
            snap = 'attached'
        else:
            q = local_q(p)
            x, y, z = p['x'], p['y'], p.get('z')
            if snap in ('ground', 'visible'):
                hint = z if z is not None else None
                ground = world.ground(x, y, hint, up=1.5 if hint is not None else 500, down=6.0 if hint is not None else 500)
                if ground:
                    z = ground[0] - bbmin[2] * sz + p.get('z_offset', 0.0)
                if snap == 'visible':
                    # base height: the collision ground, or (none under it) the given z, which is the ORIGIN: base = z + bbmin z
                    ref = ground[0] if ground else (z + bbmin[2] * sz if z is not None else None)
                    if ref is not None:
                        vr = visible_lift(world, x, y, q, bbmin, bbmax, sxy, sz, ref, p.get('visible_max_m', VISIBLE_MAX_M))
                        if vr is None:
                            note = 'no visible ground mesh under the footprint: set on the collision'
                        else:
                            if vr['rise'] > 0:
                                z += vr['rise']
                                note = 'visible ground %.3f m above the collision (%s)' % (vr['rise'], vr['owner'])
                            if vr['outliers']:
                                note = (note + '; ' if note else '') + 'left out of the lift (stand far above the rest, bench or kerb?): %s' % vr['outliers'][:3]
        if z is None:
            raise SystemExit('%s: no z and no ground under it in the snapshot; give z measured in game' % p['id'])
        lod = p.get('lod') or (a and a.get('lod')) or 100.0
        e = {'id': p['id'], 'archetype': p['archetype'], 'pos': (x, y, round(float(z), 4)), 'q': q,
             'rot_stored': mapkit.ymap_rot(q), 'sxy': sxy, 'sz': sz, 'lod': float(lod), 'bbmin': list(bbmin), 'bbmax': list(bbmax),
             'arch_src': a['src'] if a else None, 'snapped': bool(ground), 'sink_m': p.get('sink_m', 0.0),
             'ground_policy': p.get('ground'), 'flags': p.get('flags', 32), 'snap': snap}
        if p.get('ground_piece') is not None:
            e['ground_piece'] = bool(p['ground_piece'])
        if p.get('visible_max_m') is not None:
            e['visible_max_m'] = float(p['visible_max_m'])
        if note:
            e['snap_note'] = note
        if p.get('attach_to'):
            e['attach_to'] = p['attach_to']
            e['attach_offset'] = [float(v) for v in p['offset']]
            e['attach_local_q'] = list(local_q(p))
            if p.get('attach_free'):
                e['attach_free'] = True
        done[p['id']] = {'pos': e['pos'], 'q': q}
        ent_of[id(p)] = e
    ents = [ent_of[id(p)] for p in pl]   # the ymap keeps the spec's order
    for e in ents:
        if e.get('snap_note'):
            print('snap visible %s: %s' % (e['id'], e['snap_note']))
    T['place'] = time.time() - t

    # ymap XML -> binary -> read-back
    t = time.time()
    boxes = [{'corners': mapkit.box_corners(e['bbmin'], e['bbmax'], e['pos'], e['q'], e['sxy'], e['sz']), 'lod': e['lod']} for e in ents]
    smin, smax, emin, emax = mapkit.extents(boxes)
    xml = mapkit.ymap_xml(name, [{'archetype': e['archetype'], 'pos': e['pos'], 'rot': e['rot_stored'], 'lod': e['lod'], 'sxy': e['sxy'],
                                  'sz': e['sz'], 'flags': e['flags']} for e in ents], smin, smax, emin, emax)
    xml_path = os.path.join(out, name + '.ymap.xml')
    with open(xml_path, 'w', encoding='utf-8') as f:
        f.write(xml)
    ymap = os.path.join(stream, name + '.ymap')
    mapkit.xml2bin(xml_path, ymap)
    rb = os.path.join(out, 'readback.csv')
    mapkit.dump([ymap], rb)
    mapkit.bin2xml(ymap, os.path.join(out, 'readback.ymap.xml'))
    T['ymap'] = time.time() - t

    stream_files.append(ymap)
    build = {'name': name, 'spec': spec, 'world': worlds, 'region': region, 'entities': ents, 'readback_csv': rb,
             'new_archetypes': new_names, 'ymap': ymap, 'stream_files': stream_files,
             'archetypes_csv': os.path.join(out, 'archetypes.csv') if has_acsv else None}
    with open(os.path.join(out, 'build.json'), 'w', encoding='utf-8') as f:
        json.dump(build, f, indent=1, default=float)

    t = time.time()
    gate = map_gate.run(build, world=world)
    with open(os.path.join(out, 'gate.json'), 'w', encoding='utf-8') as f:
        json.dump(gate, f, indent=1, ensure_ascii=False, default=float)
    T['gate'] = time.time() - t

    # preview: one sheet per cluster of placements (sites far apart get their own framing)
    status = {e['id']: e for e in gate['entities']}
    ydrs = {os.path.splitext(os.path.basename(f))[0].lower(): f for f in spec.get('archetypes', []) if f.lower().endswith('.ydr')}
    ydrs.update({k.lower(): v for k, v in spec.get('preview_ydr', {}).items()})
    vcsv = next((w for w in worlds if w.endswith('vanilla.csv')), None)
    clusters = []
    for e in ents:  # single-link clustering, 80 m
        near = [c for c in clusters if any(np.hypot(e['pos'][0] - o['pos'][0], e['pos'][1] - o['pos'][1]) < 80 for o in c)]
        merged = [o for c in near for o in c] + [e]
        clusters = [c for c in clusters if all(c is not n for n in near)] + [merged]
    sheets = []
    items = []
    t = time.time()
    for cl in clusters:
        cx_, cy_ = [e['pos'][0] for e in cl], [e['pos'][1] for e in cl]
        site = spec.get('site') if len(clusters) == 1 and spec.get('site') else {
            'cx': float(np.mean(cx_)), 'cy': float(np.mean(cy_)),
            'half': float(max(25, (max(max(cx_) - min(cx_), max(cy_) - min(cy_)) / 2) + 15)),
            'base_z': float(min(e['pos'][2] + e['bbmin'][2] * e['sz'] for e in cl))}
        tag = cl[0]['id'] if len(clusters) > 1 else 'all'
        pj = {'name': name + ('' if len(clusters) == 1 else ' / ' + tag), 'world': worlds, 'region': list(region), 'site': site,
              'entities': [{'id': e['id'], 'archetype': e['archetype'], 'pos': list(e['pos']), 'q': list(e['q']), 'bbmin': e['bbmin'],
                            'bbmax': e['bbmax'], 'ydr': ydrs.get(e['archetype'].lower()), 'model_csv': vcsv, 'status': status[e['id']]['status'],
                            'note': ('ground %s' % status[e['id']].get('ground')) if status[e['id']].get('ground') is not None else 'no ground'}
                           for e in cl]}
        pjp = os.path.join(out, 'placements_%s.json' % tag)
        with open(pjp, 'w', encoding='utf-8') as f:
            json.dump(pj, f, indent=1, default=float)
        items.append({'spec': pj, 'out': os.path.join(out, 'preview', tag)})
    if preview and items:
        # one batch: the world loaded above is reused, one Blender process renders every oblique view
        import map_preview  # noqa: E402
        todo = items[:sheets_limit] if sheets_limit else items
        for it, r in zip(todo, map_preview.run_batch(todo, world=world)):
            if r is None or 'error' in r:
                print('preview failed (%s): %s' % (os.path.basename(it['out']), (r or {}).get('error')))
            else:
                sheets.append(os.path.join(it['out'], 'sheet.jpg').replace(os.sep, '/'))
    if preview:
        T['preview'] = time.time() - t
    gate['sheets'] = sheets
    with open(os.path.join(out, 'gate.json'), 'w', encoding='utf-8') as f:
        json.dump(gate, f, indent=1, ensure_ascii=False, default=float)
    T['total'] = time.time() - t0
    with open(os.path.join(out, 'report.json'), 'w', encoding='utf-8') as f:
        json.dump({'seconds': {k: round(v, 2) for k, v in T.items()}, 'pass': gate['pass'], 'entities': len(ents)}, f, indent=1)

    for c in gate['checks']:
        d = c['detail'] if isinstance(c['detail'], str) else '; '.join(c['detail'][:8])
        print('%-5s %-26s %s' % ('PASS' if c['ok'] else ('FAIL' if c['hard'] else 'WARN'), c['check'], d))
    for e in gate['entities']:
        print('  %-14s %-34s ground=%s bottom=%s delta=%s hits=%s' % (e['id'], e['archetype'], e.get('ground'), e.get('bottom'), e.get('delta'), ','.join(e.get('hits') or []) or '-'))
    for sh in sheets:
        print('sheet ' + sh)
    print('%s  %d entities  %.1f s  -> %s' % ('GATE PASS' if gate['pass'] else 'GATE FAIL', len(ents), T['total'], ymap))
    return 0 if gate['pass'] else 1


if __name__ == '__main__':
    argv = sys.argv[1:]
    limit = None
    if '--sheets' in argv:
        k = argv.index('--sheets')
        limit = int(argv[k + 1])
        del argv[k:k + 2]
    sys.exit(main(argv[0], preview='--no-preview' not in argv, sheets_limit=limit))
