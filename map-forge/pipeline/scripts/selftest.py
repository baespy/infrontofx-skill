"""map pipeline self-test for lab/smoke.sh, about 10 s, no game files and no Blender needed:
1. MapKit.exe builds (or is current) and MapVanilla.exe builds;
2. a synthetic world (20 x 20 m floor at z 10 + a 2 m wall, house collision layout via make_ybn) round-trips through
   CodeWalker (xml2bin -> dump);
3. map_build + gate on three placements: one good (PASS), one floating 1 m over the floor with snap none (ground FAIL),
   one inside the wall (overlap FAIL), one inside a box-only prop (WARN), one wholly inside a closed block with no
   inner parts (overlap FAIL by ray parity). The gate must give exactly those verdicts.

    python -I selftest.py [work dir]
More tests (each prints one ok / FAIL line): visible_* (gate fails a pad that drawable ground buries, warns
for a prop, snap "visible" lifts onto upward ground only, not onto a bench or a ceiling, cap 0.5 m, 0.31 m deep, floor
band), snap_visible_no_collision, road_visible (map_road's lift and check), attach_* (a placement fixed to its parent:
position, contact, floor band, status), duplicate_ids. Exit 0 and one "ok" line when everything passed.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

MAKE_YBN = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/mapcol/make_ybn.py'


def box(v, f, x0, y0, z0, x1, y1, z1):
    b = len(v)
    v += [[x, y, z] for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        f += [[b + q[0], b + q[1], b + q[2]], [b + q[0], b + q[2], b + q[3]]]


SUMMARY = []   # printed last, and only when every case passed: lab/smoke.sh reads the last line


def main(work):
    os.makedirs(work, exist_ok=True)
    mapkit.ensure_exe()
    mapkit.ensure_vanilla_exe()
    v, f = [], []
    box(v, f, -10, -10, 9.5, 10, 10, 10.0)   # floor top at z 10
    box(v, f, 3, -5, 10.0, 3.4, 5, 12.0)     # wall x 3..3.4
    box(v, f, 6, -9, 10.0, 9.5, -5.5, 13.0)  # closed solid block, no inner parts (containment case)
    # open flat plate 0.22 m over the floor (a kerb top whose sides are outside the footprint): not ground, must hit.
    # regression: a 35 % grade allowance passed a build with a real 0.22 m kerb 0.6 m from the kiosk
    kb = len(v)
    v += [[0, 5.3, 10.22], [2, 5.3, 10.22], [2, 5.6, 10.22], [0, 5.6, 10.22]]
    f += [[kb, kb + 1, kb + 2], [kb, kb + 2, kb + 3]]
    mj = os.path.join(work, 'st_col.mesh.json')
    json.dump({'verts': v, 'tris': f, 'thin_band': 0}, open(mj, 'w'))
    xml = os.path.join(work, 'st_col.ybn.xml')
    r = subprocess.run([sys.executable, '-I', MAKE_YBN, mj, xml], capture_output=True, text=True)
    if r.returncode:
        return fail('make_ybn: ' + (r.stdout + r.stderr)[-300:])
    ybn = os.path.join(work, 'world', 'st_col.ybn')
    os.makedirs(os.path.dirname(ybn), exist_ok=True)
    mapkit.xml2bin(xml, ybn)
    wcsv = os.path.join(work, 'world.csv')
    mapkit.dump([ybn], wcsv)
    tris = [p for p in mapkit.read_rows([wcsv]).get('T', [])]
    if len(tris) != len(f) or 'MAP_DYNAMIC' not in tris[0][1]:
        return fail('round trip: %d of %d triangles, tag %s' % (len(tris), len(f), tris[0][1] if tris else '-'))
    # the archetype's real shape as model rows (the form MapVanilla writes base-game models in), so overlap is exact
    mv, mf = [], []
    box(mv, mf, -0.5, -0.5, 0, 0.5, 0.5, 1.0)
    with open(wcsv, 'a', encoding='utf-8') as fh:
        for t in mf:
            fh.write('T,ydr:inf_selftest_box,' + ','.join('%g' % c for i in t for c in mv[i]) + '\n')
        # a base-game prop known only by its box (no model here), standing at (-4, -6): a new object wholly inside it
        # touches none of its faces (real-session: kiosk inside prop_parking_hut_2 passed); must be a warning
        fh.write('A,vanilla,304890764,prop_parking_hut_2,-1.892,-1.341,0.0004,1.8942,1.3409,3.1795,0.0011,-0.0001,1.5899,2.8122,100,671219712,ASSET_TYPE_FRAGMENT' + chr(10))
        fh.write('E,v.selftest,304890764,-4,-6,10,0,0,0,1,1,1,100,1572872,0,LODTYPES_DEPTH_HD,0' + chr(10))
        # the same closed 2 x 2 x 2 m mesh placed by a SLOD2 entity (drawn only far away: must not count) and by
        # an HD entity (must still fail); the prison kiosk sat "inside cs6_lod_slod2_07"
        sv, sf = [], []
        box(sv, sf, -1, -1, 0, 1, 1, 2.0)
        for t in sf:
            fh.write('T,ydr:inf_selftest_lodblock,' + ','.join('%g' % c for i in t for c in sv[i]) + chr(10))
        lh = mapkit.joaat('inf_selftest_lodblock')
        fh.write('E,v.selftest_lod,%d,0,-8,9.9,0,0,0,1,1,1,1000,1572864,3,LODTYPES_DEPTH_SLOD2,1000' % lh + chr(10))
        fh.write('E,v.selftest_lod,%d,7,3,9.9,0,0,0,1,1,1,100,1572872,0,LODTYPES_DEPTH_HD,0' % lh + chr(10))
        # an SLOD row listed BEFORE an HD row of the same model at the same spot must not hide it (dedupe), and a plain
        # LOD entity still counts (no child count in the dump: a childless LOD draws up close)
        fh.write('E,v.selftest_lod,%d,-8,-8,9.9,0,0,0,1,1,1,1000,1572864,3,LODTYPES_DEPTH_SLOD1,1000' % lh + chr(10))
        fh.write('E,v.selftest_lod,%d,-8,-8,9.9,0,0,0,1,1,1,100,1572872,0,LODTYPES_DEPTH_HD,0' % lh + chr(10))
        fh.write('E,v.selftest_lod,%d,0,8,9.9,0,0,0,1,1,1,300,1572864,0,LODTYPES_DEPTH_LOD,100' % lh + chr(10))
    size = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0]}
    spec = {'name': 'inf_selftest', 'out': os.path.join(work, 'build').replace('\\', '/'), 'world': [wcsv], 'vanilla': False,
            'declared': {'inf_selftest_box': dict(size, note='selftest')},
            'placements': [{'id': 'good', 'archetype': 'inf_selftest_box', 'x': -4, 'y': 0, 'z': 10.3},
                           {'id': 'float', 'archetype': 'inf_selftest_box', 'x': -4, 'y': 4, 'z': 11.0, 'snap': 'none'},
                           {'id': 'wall', 'archetype': 'inf_selftest_box', 'x': 3.2, 'y': 0, 'z': 10.0},
                           {'id': 'inhut', 'archetype': 'inf_selftest_box', 'x': -4.2, 'y': -6.1, 'z': 10.0},
                           {'id': 'inblock', 'archetype': 'inf_selftest_box', 'x': 7.7, 'y': -7.2, 'z': 10.0, 'snap': 'none'},
                           {'id': 'kerb', 'archetype': 'inf_selftest_box', 'x': 1, 'y': 5.0, 'z': 10.0},
                           # kit pieces touch at seams (shared face) and must pass; 0.6 m interpenetration must fail
                           {'id': 'seam_a', 'archetype': 'inf_selftest_box', 'x': -7, 'y': -2, 'z': 10.0},
                           {'id': 'seam_b', 'archetype': 'inf_selftest_box', 'x': -6, 'y': -2, 'z': 10.0},
                           {'id': 'lap_a', 'archetype': 'inf_selftest_box', 'x': -7, 'y': 6, 'z': 10.0},
                           {'id': 'lap_b', 'archetype': 'inf_selftest_box', 'x': -6.4, 'y': 6, 'z': 10.0},
                           {'id': 'inslod', 'archetype': 'inf_selftest_box', 'x': 0, 'y': -8, 'z': 10.0},
                           {'id': 'inhdmesh', 'archetype': 'inf_selftest_box', 'x': 7, 'y': 3, 'z': 10.0},
                           {'id': 'inslodhd', 'archetype': 'inf_selftest_box', 'x': -8, 'y': -8, 'z': 10.0},
                           {'id': 'inlod', 'archetype': 'inf_selftest_box', 'x': 0, 'y': 8, 'z': 10.0}]}
    sp = os.path.join(work, 'spec.json')
    json.dump(spec, open(sp, 'w'))
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'map_build.py'), sp, '--no-preview'], capture_output=True, text=True)
    gp = os.path.join(work, 'build', 'gate.json')
    if not os.path.exists(gp):
        return fail('map_build wrote no gate.json: ' + (r.stdout + r.stderr)[-500:])
    g = json.load(open(gp, encoding='utf-8'))
    st = {e['id']: e['status'] for e in g['entities']}
    chk = {c['check']: c for c in g['checks']}
    want = {'good': 'ok', 'float': 'fail', 'wall': 'fail', 'inhut': 'ok', 'inblock': 'fail', 'kerb': 'fail',
            'seam_a': 'ok', 'seam_b': 'ok', 'lap_a': 'ok', 'lap_b': 'ok', 'inslod': 'ok', 'inhdmesh': 'fail', 'inslodhd': 'fail', 'inlod': 'fail'}   # pair clashes live in the overlap detail
    problems = []
    if st != want:
        problems.append('statuses %s, want %s' % (st, want))
    for name in ('readback', 'archetypes', 'extents'):
        if not chk.get(name, {}).get('ok'):
            problems.append('%s failed: %s' % (name, chk.get(name, {}).get('detail')))
    gd, od = json.dumps(chk.get('ground', {}).get('detail')), json.dumps(chk.get('overlap', {}).get('detail'))
    if 'float' not in gd or 'good' in gd:
        problems.append('ground detail %s' % gd[:200])
    if 'wall' not in od:
        problems.append('overlap detail %s' % od[:200])
    if 'seam_a overlaps' in od or 'lap_a overlaps new lap_b' not in od:
        problems.append('kit seam pair must pass and the overlapping pair fail: %s' % od[:300])
    if 'kerb' not in od:
        problems.append('flat kerb top 0.22 m over the floor not caught: %s' % od[:200])
    if 'inblock' not in od:
        problems.append('object inside a closed mesh not caught: %s' % od[:200])
    if 'inhdmesh: inside inf_selftest_lodblock' not in od or 'inslod:' in od:
        problems.append('HD mesh must fail and the same mesh as a SLOD entity must not count: %s' % od[:300])
    ad = json.dumps(chk.get('overlap-approx', {}).get('detail'))
    if 'inhut' not in ad or 'prop_parking_hut_2' not in ad:
        problems.append('containment in a box-only prop not reported: %s' % ad[:200])
    if r.returncode == 0:
        problems.append('map_build exit 0 with failing entities')
    if problems:
        return fail('; '.join(problems))
    SUMMARY.append('map pipeline selftest ok: exes built, ybn round trip %d tris, gate verdicts good/float/wall = ok/fail/fail, inside a box-only prop = warning, inside a closed mesh = fail, kerb top = fail, inside an HD mesh = fail, inside a SLOD mesh = ok, SLOD+HD same spot = fail, plain LOD = fail, touching kit seam = ok, overlapping pair = fail' % len(tris))
    return 0


# ---------------------------------------------------------------- visible ground, fixed-to-parent placements

_CACHE = {}


def _run_build(work, name, spec):
    """map_build on a spec dict in <work>/<name>/: (exit code, output, gate.json or None, build.json or None)."""
    d = os.path.join(work, name)
    os.makedirs(d, exist_ok=True)
    spec = dict(spec, out=os.path.join(d, 'build').replace('\\', '/'))
    sp = os.path.join(d, 'spec.json')
    json.dump(spec, open(sp, 'w'))
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'map_build.py'), sp, '--no-preview'], capture_output=True, text=True)
    out = r.stdout + r.stderr
    gp, bp = os.path.join(d, 'build', 'gate.json'), os.path.join(d, 'build', 'build.json')
    g = json.load(open(gp, encoding='utf-8')) if os.path.exists(gp) else None
    b = json.load(open(bp, encoding='utf-8')) if os.path.exists(bp) else None
    return r.returncode, out, g, b


def _plate(name, half, z_down=False, slope=0.0):
    """Model rows of a flat square plate (side 2 * half) at model z 0, facing up (or down)."""
    k = half * slope   # z rises along +x
    a, b, c, d = [-half, -half, -k], [half, -half, k], [half, half, k], [-half, half, -k]
    tris = [[a, b, c], [a, c, d]]
    if z_down:
        tris = [t[::-1] for t in tris]
    return ''.join('T,ydr:%s,' % name + ','.join('%g' % v for p in t for v in p) + '\n' for t in tris)


def _sand_world(work):
    """A second synthetic world: collision floor at z 10 (x 11..60, y 11..60) and drawable plates over it, the way
    Paleto beach is (sand mesh +0.12 m over its collision): sand 16 x 16 at +0.12 (20, 22); a 1 m bench top at
    +0.40 (26.5, 28); a 6 m ceiling facing DOWN at +0.45 (16, 40); sand 6 x 6 at +0.35 (34, 38), +0.20 (34, 25), +0.12
    (50, 20), and one at z 20.12 (70, 20) with no collision under it."""
    v, f = [], []
    box(v, f, 11, 11, 9.5, 60, 60, 10.0)
    box(v, f, 56, 20, 9.5, 60, 24, 10.6)   # a terrace 0.6 m up (review 3)
    box(v, f, 20, 54, 9.5, 24, 58, 10.6)   # another, for a thin pad (review 4)
    box(v, f, 31.2, 51.2, 11.4, 32.2, 52.2, 11.9)   # a roof 1.4 m over a corner of deck_awning
    mj = os.path.join(work, 'st_col2.mesh.json')
    json.dump({'verts': v, 'tris': f, 'thin_band': 0}, open(mj, 'w'))
    xml = os.path.join(work, 'st_col2.ybn.xml')
    r = subprocess.run([sys.executable, '-I', MAKE_YBN, mj, xml], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError('make_ybn: ' + (r.stdout + r.stderr)[-300:])
    ybn = os.path.join(work, 'world2', 'st_col2.ybn')
    os.makedirs(os.path.dirname(ybn), exist_ok=True)
    mapkit.xml2bin(xml, ybn)
    wcsv = os.path.join(work, 'world2.csv')
    mapkit.dump([ybn], wcsv)
    mv, mf = [], []
    box(mv, mf, -0.5, -0.5, 0, 0.5, 0.5, 1.0)
    with open(wcsv, 'a', encoding='utf-8') as fh:
        for t in mf:   # the unit box model, for a placement with a real shape
            fh.write('T,ydr:inf_selftest_box,' + ','.join('%g' % c for i in t for c in mv[i]) + '\n')
        fh.write(_plate('st_sand', 8) + _plate('st_sand_s', 3) + _plate('st_bench', 0.5) + _plate('st_ceil', 3, z_down=True) + _plate('st_slope', 3, slope=0.1))
        for nm, x, y, z in (('st_sand', 20, 22, 10.12), ('st_bench', 26.5, 28, 10.40), ('st_ceil', 16, 40, 10.45), ('st_sand_s', 34, 38, 10.35),
                            ('st_sand_s', 34, 25, 10.20), ('st_sand_s', 50, 20, 10.12), ('st_sand_s', 70, 20, 20.12),
                            ('st_bench', 45.5, 51.5, 10.40), ('st_bench', 30, 50, 10.85), ('st_slope', 50, 35, 10.0),
                            ('st_sand_s', 56, 45, 10.12), ('st_sand_s', 86, 20, 20.60), ('st_bench', 56.3, 20.3, 10.60),
                            ('st_bench', 20.3, 54.3, 10.60), ('st_sand_s', 40, 30, 10.12), ('st_sand_s', 14, 50, 10.35), ('st_bench', 14, 50, 10.80),
                            ('st_bench', 31.5, 51.5, 10.85)):
            fh.write('E,v.selftest2,%d,%g,%g,%g,0,0,0,1,1,1,100,1572872,0,LODTYPES_DEPTH_HD,0\n' % (mapkit.joaat(nm), x, y, z))
    return wcsv


def _vis(work):
    """One build with every visible-ground placement; returns the parsed results (cached per work dir)."""
    if ('vis', work) in _CACHE:
        return _CACHE[('vis', work)]
    wcsv = _sand_world(work)
    pad = {'bbmin': [-2, -2, 0], 'bbmax': [2, 2, 0.04]}
    pl = [{'id': 'pad_buried', 'archetype': 'inf_selftest_pad', 'x': 16, 'y': 20},                                  # on the collision: buried 0.12
          {'id': 'pad_lifted', 'archetype': 'inf_selftest_pad', 'x': 24, 'y': 20, 'snap': 'visible'},
          {'id': 'prop_sand', 'archetype': 'inf_selftest_box', 'x': 20, 'y': 27},                                   # prop: warning only
          {'id': 'pad_optout', 'archetype': 'inf_selftest_pad', 'x': 16, 'y': 27, 'ground_piece': False},
          {'id': 'pad_clean', 'archetype': 'inf_selftest_pad', 'x': 37, 'y': 14},                                   # no drawable ground there
          {'id': 'pad_bench', 'archetype': 'inf_selftest_pad', 'x': 25, 'y': 26.5, 'snap': 'visible'},             # a bench top at one corner
          {'id': 'pad_ceil', 'archetype': 'inf_selftest_pad', 'x': 16, 'y': 40, 'snap': 'visible'},                # a downward-facing ceiling over it
          {'id': 'pad_cap', 'archetype': 'inf_selftest_pad', 'x': 50, 'y': 20, 'snap': 'visible', 'visible_max_m': 0.9},
          {'id': 'pad_deep', 'archetype': 'inf_selftest_pad', 'x': 34, 'y': 38},                                    # buried 0.31 m
          {'id': 'box_hi', 'archetype': 'inf_selftest_box', 'x': 34, 'y': 25, 'snap': 'visible'},                  # real shape, lifted 0.20 m
          {'id': 'pad_nocol', 'archetype': 'inf_selftest_pad_low', 'x': 70, 'y': 20, 'z': 20.30, 'snap': 'visible', 'ground': 'unverified-ok'},
          {'id': 'pad_edge', 'archetype': 'inf_selftest_pad_low', 'x': 74.5, 'y': 20, 'z': 20.30, 'snap': 'visible', 'ground': 'unverified-ok'},  # nothing under its centre
          {'id': 'pad_onebench', 'archetype': 'inf_selftest_pad', 'x': 44, 'y': 50, 'snap': 'visible'},            # bare collision, one bench at a corner
          {'id': 'deck_awning', 'archetype': 'inf_selftest_deck', 'x': 30, 'y': 50},                               # an awning 0.45 m over its top
          {'id': 'pad_tilt', 'archetype': 'inf_selftest_pad', 'x': 50, 'y': 35,                                    # tilted flush with its slope
           'q': [0, -math.sin(math.atan(0.1) / 2), 0, math.cos(math.atan(0.1) / 2)]},
          {'id': 'deck_sunk', 'archetype': 'inf_selftest_deck', 'x': 56, 'y': 45, 'z': 9.45, 'snap': 'none', 'sink_m': 0.55},   # top 0.27 m under the sand
          {'id': 'deck_mound', 'archetype': 'inf_selftest_deck', 'x': 54.5, 'y': 19},                              # a corner under the terrace
          {'id': 'pad_terrace', 'archetype': 'inf_selftest_pad', 'x': 18.5, 'y': 53},                              # thin, a corner 0.56 m under a terrace
          {'id': 'pad_sunk', 'archetype': 'inf_selftest_pad', 'x': 40, 'y': 30, 'z': 9.45, 'snap': 'none', 'sink_m': 0.55},  # thin, 0.63 m under the sand
          {'id': 'pad_liftawn', 'archetype': 'inf_selftest_pad', 'x': 14, 'y': 50, 'snap': 'visible'},             # on the sand, an awning over it
          {'id': 'deck_edge', 'archetype': 'inf_selftest_deck', 'x': 90, 'y': 20, 'z': 20.0, 'snap': 'none', 'ground': 'unverified-ok'}]  # edge under sand, no collision
    spec = {'name': 'inf_selftest_vis', 'world': [wcsv], 'vanilla': False,
            'declared': {'inf_selftest_pad': dict(pad, note='selftest'), 'inf_selftest_box': {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'},
                         'inf_selftest_deck': {'bbmin': [-2, -2, 0], 'bbmax': [2, 2, 0.40], 'note': 'selftest'},
                         'inf_selftest_pad_low': {'bbmin': [-2, -2, -0.30], 'bbmax': [2, 2, 0.04], 'note': 'selftest: origin 0.30 m above the base'}},
            'placements': pl}
    rc, out, g, b = _run_build(work, 'vis', spec)
    res = {'rc': rc, 'out': out, 'g': g, 'b': b}
    if g is not None:
        res['st'] = {e['id']: e['status'] for e in g['entities']}
        res['chk'] = {c['check']: c for c in g['checks']}
        res['z'] = {e['id']: e['pos'][2] for e in b['entities']}
        res['vd'] = json.dumps(res['chk'].get('visible-ground', {}).get('detail'))
        res['vw'] = json.dumps(res['chk'].get('visible-ground-warn', {}).get('detail'))
    _CACHE[('vis', work)] = res
    return res


def _need(r, ids):
    if r['g'] is None:
        return 'map_build wrote no gate.json: ' + r['out'][-300:]
    if any(i not in r['st'] for i in ids):
        return 'entities missing: %s' % [i for i in ids if i not in r['st']]
    return ''


def test_visible_ground(work):
    """Item 2: a pad set on the collision is buried by drawable ground 0.12 m above it: FAIL; a prop in the same place
    only warns; snap "visible" lifts the pad onto the drawable ground and it passes."""
    r = _vis(work)
    p = _need(r, ('pad_buried', 'pad_lifted', 'prop_sand', 'pad_optout', 'pad_clean'))
    if p:
        return p
    problems = []
    want = {'pad_buried': 'fail', 'pad_lifted': 'ok', 'prop_sand': 'ok', 'pad_optout': 'ok', 'pad_clean': 'ok'}
    if {k: r['st'][k] for k in want} != want:
        problems.append('statuses %s, want %s' % ({k: r['st'][k] for k in want}, want))
    if 'pad_buried' not in r['vd'] or any(k in r['vd'] for k in ('pad_lifted', 'prop_sand', 'pad_optout', 'pad_clean')):
        problems.append('visible-ground must name pad_buried and not pad_lifted/prop_sand/pad_optout/pad_clean: %s' % r['vd'][:300])
    if not all(k in r['vw'] for k in ('prop_sand', 'pad_optout')) or 'pad_buried' in r['vw'] or 'pad_lifted' in r['vw']:
        problems.append('visible-ground-warn must name prop_sand and pad_optout only: %s' % r['vw'][:300])
    if abs(r['z']['pad_lifted'] - 10.12) > 0.005 or abs(r['z']['pad_buried'] - 10.0) > 0.005:
        problems.append('z pad_lifted %s (want 10.12), pad_buried %s (want 10.0)' % (r['z']['pad_lifted'], r['z']['pad_buried']))
    return '; '.join(problems)


def test_visible_upward_only(work):
    """P0: a face that looks DOWN (ceiling, overhang) is not ground: snap "visible" must not lift a pad onto the
    ceiling 0.45 m above it, and the gate must not take it as covering ground (map_build and the road lift)."""
    r = _vis(work)
    p = _need(r, ('pad_ceil',))
    if p:
        return p
    problems = []
    if abs(r['z']['pad_ceil'] - 10.0) > 0.005:
        problems.append('pad_ceil lifted to z %.3f onto a downward-facing ceiling (want 10.0)' % r['z']['pad_ceil'])
    if r['st']['pad_ceil'] != 'ok' or 'st_ceil' in r['vd'] or 'pad_ceil' in r['vd']:
        problems.append('pad_ceil status %s, visible-ground %s' % (r['st']['pad_ceil'], r['vd'][:200]))
    import numpy as np
    import map_road
    world = mapkit.World([os.path.join(work, 'world2.csv')], region=(-50, -50, 90, 90))

    class Flat:
        def sample(self, x, y, z, up, down, walk=0.0):
            return (10.0, 0)
    s = np.arange(0.0, 5.0, 1.0)
    vt = map_road.visible_terrain(world, Flat(), np.c_[14.0 + s, np.full(5, 40.0)], np.c_[np.zeros(5), np.ones(5)], s, np.full(5, 10.0), 2.0, 0.5)
    if vt.max() > -1e8:
        problems.append('map_road lift took the downward ceiling as ground: %.3f' % vt.max())
    return '; '.join(problems)


def test_visible_outlier(work):
    """P0: a bench top 0.40 m up at one corner of a pad's footprint (sand +0.12 everywhere else) must not lift the
    pad onto the bench; the pad is set on the sand and the gate then fails it for the bench covering its corner."""
    r = _vis(work)
    p = _need(r, ('pad_bench',))
    if p:
        return p
    problems = []
    if abs(r['z']['pad_bench'] - 10.12) > 0.005:
        problems.append('pad_bench z %.3f (want 10.12 on the sand, not 10.40 on the bench)' % r['z']['pad_bench'])
    if r['st']['pad_bench'] != 'fail' or 'st_bench' not in r['vd']:
        problems.append('pad_bench status %s, visible-ground %s (the bench covers its corner: fail)' % (r['st']['pad_bench'], r['vd'][:300]))
    return '; '.join(problems)


def test_visible_cap(work):
    """P0: visible_max_m above 0.5 m is not accepted: the gate FAILS the placement."""
    r = _vis(work)
    p = _need(r, ('pad_cap',))
    if p:
        return p
    if r['st']['pad_cap'] != 'fail' or 'visible_max_m' not in r['vd']:
        return 'pad_cap status %s, visible-ground %s' % (r['st']['pad_cap'], r['vd'][:300])
    return ''


def test_visible_window(work):
    """P1: a pad 0.31 m under drawable ground (the old window stopped at top + 0.25) must fail."""
    r = _vis(work)
    p = _need(r, ('pad_deep',))
    if p:
        return p
    if r['st']['pad_deep'] != 'fail' or 'pad_deep' not in r['vd']:
        return 'pad_deep status %s, visible-ground %s, warn %s' % (r['st']['pad_deep'], r['vd'][:200], r['vw'][:200])
    return ''


def test_visible_floor_band(work):
    """P1: a real-shape entity lifted 0.20 m onto drawable ground: the overlap check stands its floor band on the
    resolved (visible) ground, so it does not clash with the very sand it stands on."""
    r = _vis(work)
    p = _need(r, ('box_hi',))
    if p:
        return p
    problems = []
    od = json.dumps(r['chk'].get('overlap', {}).get('detail'))
    if r['st']['box_hi'] != 'ok' or 'box_hi' in od:
        problems.append('box_hi status %s, overlap %s' % (r['st']['box_hi'], od[:300]))
    if abs(r['z']['box_hi'] - 10.20) > 0.005:
        problems.append('box_hi z %.3f (want 10.20)' % r['z']['box_hi'])
    return '; '.join(problems)


def test_snap_visible_no_collision(work):
    """P2: snap "visible" with no collision under the piece measures from its BASE (origin z + bbmin z), not from
    the origin: origin z 20.30, base 20.00, drawable ground 20.12 -> origin 20.42."""
    r = _vis(work)
    p = _need(r, ('pad_nocol',))
    if p:
        return p
    if abs(r['z']['pad_nocol'] - 20.42) > 0.005 or r['st']['pad_nocol'] != 'ok':
        return 'pad_nocol z %.3f (want 20.42), status %s' % (r['z']['pad_nocol'], r['st']['pad_nocol'])
    return ''


def test_visible_review2(work):
    """review 2: one bench on bare collision does not lift a pad; an awning over a deck and a slab tilted flush with
    its slope are not buried; snap "visible" with nothing under the centre measures from the base."""
    r = _vis(work)
    p = _need(r, ('pad_onebench', 'deck_awning', 'pad_tilt', 'pad_edge'))
    if p:
        return p
    bad = [(i, r['z'][i], 'want z %s' % z) for i, z in (('pad_onebench', 10.0), ('pad_edge', 20.42)) if abs(r['z'][i] - z) > 0.005]
    bad += [(i, r['st'][i], 'reported as buried') for i in ('deck_awning', 'pad_tilt') if i in r['vd']]
    if 'pad_onebench' not in r['vd']:
        bad.append('the bench covering pad_onebench is not reported')
    return str(bad) if bad else ''


def test_visible_review3(work):
    """review 3 (P0): a deck sunk under the sand, one with a corner under a 0.6 m terrace, and one whose edge is under
    sand without collision are buried: visible-ground names all three."""
    r = _vis(work)
    p = _need(r, ('deck_sunk', 'deck_mound', 'deck_edge'))
    if p:
        return p
    miss = [i for i in ('deck_sunk', 'deck_mound', 'deck_edge') if i not in r['vd'] or r['st'][i] != 'fail']
    return 'not reported as buried: %s (%s)' % (miss, {i: r['st'][i] for i in miss}) if miss else ''


def test_visible_review4(work):
    """review 4: a thin pad buried deeper than 0.5 m is named; a pad lifted onto sand under an awning, and a deck under
    an awning with a roof above, are not."""
    r = _vis(work)
    p = _need(r, ('pad_terrace', 'pad_sunk', 'pad_liftawn', 'deck_awning'))
    if p:
        return p
    bad = ['%s not reported as buried' % i for i in ('pad_terrace', 'pad_sunk') if i not in r['vd']]
    bad += ['%s reported as buried' % i for i in ('pad_liftawn', 'deck_awning') if i in r['vd']]
    if abs(r['z']['pad_liftawn'] - 10.35) > 0.005:
        bad.append('pad_liftawn z %.3f, want 10.35' % r['z']['pad_liftawn'])
    return '; '.join(bad)


def test_box_faces_out(work):
    """review 5: the triangles of a collision box face outward (its top looks up), so `signed` lookups see it."""
    import numpy as np
    t = np.array(mapkit.box_tris((0, 0, 0), (2, 3, 4)), float).reshape(-1, 3, 3)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    bad = int((((t.mean(1) - np.array([1, 1.5, 2])) * n).sum(1) <= 0).sum())
    return '%d of %d box faces look inward' % (bad, len(t)) if bad else ''


def test_road_hidden_prop(work):
    """map_road: a prop on the road's hide list is not ground, the same prop elsewhere is, and sand is always seen."""
    import map_road
    w = mapkit.World([_sand_world(work)], region=(-50, -50, 90, 90))
    at = lambda x, y, zr, hide=(): len(map_road.visible_poke(w, [(0.0, 0.0, x, y, zr)], 0.05, 0.8, hide)[0])
    hid = [{'model': 'st_bench', 'pos': [45.5, 51.5, 10.4], 'r': 0.71}]
    far = [{'model': 'st_bench', 'pos': [30, 50, 10.4], 'r': 0.71}]
    got = [at(45.5, 51.5, 10.0), at(45.5, 51.5, 10.0, hid), at(45.5, 51.5, 10.0, far), at(34, 38, 10.0, hid)]
    return '' if got == [1, 0, 1, 1] else 'covered points %s, want [1, 0, 1, 1]' % got


def test_shape_gap(work):
    """review 2: contact of thin and tall pieces is exact, not sampled; a real gap keeps its size."""
    def b(*lohi):
        v, f = [], []
        box(v, f, *lohi)
        return [[v[i] for i in t] for t in f]
    pole, tall = b(-.02, -.02, 0, .02, .02, 6), b(-.05, -.05, 0, .05, .05, 10)
    got = [round(mapkit.shape_gap(x, y), 4) for x, y in (
        (pole, b(-.5, -.01, 2.99, .5, .01, 3.01)), (tall, b(.05, -.01, 9.5, 1.05, .01, 9.9)),
        (tall, b(.08, -.01, 9.5, 1.05, .01, 9.9)), (tall, b(.12, -.01, 9.5, 1.05, .01, 9.9)), (tall, b(-.3, -.3, 13, .3, .3, 14)))]
    want = [0, 0, .03, .07, 3.0]
    return '' if all(abs(g - w) < (1e-3 if w < 1 else .05) for g, w in zip(got, want)) else 'gaps %s, want %s' % (got, want)


def test_road_visible(work):
    """Item 2 for map_road: the road lifts its profile onto the drawable ground (snap "visible") and its gate sees a road
    buried by it, also 0.30 m deep (the poke band reaches up to where the clearance slab starts, P1). Lookup
    functions on the synthetic sand world (the full road run needs the game files)."""
    wcsv = _sand_world(work)
    problems = []
    import numpy as np
    import map_road
    import road_geom as rg
    world = mapkit.World([wcsv], region=(-50, -50, 90, 90))

    class Flat:   # a collision surface at z 10 under everything
        def sample(self, x, y, z, up, down, walk=0.0):
            return (10.0, 0)
    sx = np.arange(0.0, 31.0, 1.0)
    C = np.c_[14.0 + sx, np.full(len(sx), 20.0)]       # runs east from x 14 to 44: the sand ends at x 28
    Nl = np.c_[np.zeros(len(sx)), np.ones(len(sx))]
    vt = map_road.visible_terrain(world, Flat(), C, Nl, sx, np.full(len(sx), 10.0), 2.0, 0.5)
    if not (abs(vt[0] - 10.12) < 0.005 and vt[-1] < -1e8):
        problems.append('road visible_terrain: start %.3f (want 10.12), end %.3f (want none)' % (vt[0], vt[-1]))
    cfg = dict(map_road.DEFAULTS)
    z0 = rg.plan_profile(sx, 10.0, 10.0, 0.0, np.full(len(sx), 10.0), cfg)
    z1 = rg.plan_profile(sx, 10.0, 10.0, 0.0, np.maximum(np.full(len(sx), 10.0), vt), cfg)
    if not (z0[8:12].max() < 10.12 and z1[8:12].min() >= 10.12):
        problems.append('road profile over the sand: collision-only %.3f, lifted %.3f (want < 10.12 and >= 10.12)' % (z0[8:12].max(), z1[8:12].min()))
    cap = map_road.poke_cap(cfg, 6.0)
    # the clearance slab starts 0.25 + max(kerb, top rise) over the new surface: the poke band must reach at least that
    if cap < 0.25 + cfg['kerb_h'] + 0.05:
        problems.append('poke cap %.2f m does not reach the clearance slab (0.25 + kerb %.2f)' % (cap, cfg['kerb_h']))
    pts = [(float(i), 0.0, 20.0 + 0.5 * i, 20.0, 10.0) for i in range(6)]
    poke, n = map_road.visible_poke(world, pts, 0.05, cap)
    poke2, n2 = map_road.visible_poke(world, [(a, b, c, d, 10.12) for a, b, c, d, _ in pts], 0.05, cap)
    deep, n3 = map_road.visible_poke(world, [(a, b, c, d, 9.82) for a, b, c, d, _ in pts], 0.05, cap)   # sand 0.30 m over the road
    if not (n == 6 and len(poke) == 6 and poke[0][2] > 0.1 and n2 == 6 and not poke2):
        problems.append('road visible_poke: buried %s of %s, lifted %s of %s' % (len(poke), n, len(poke2), n2))
    if len(deep) != 6:
        problems.append('a road buried 0.30 m passed the visible check: %d of %d points (cap %.2f)' % (len(deep), n3, cap))
    return '; '.join(problems)


def _att(work):
    if ('att', work) in _CACHE:
        return _CACHE[('att', work)]
    box_ = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'}
    plq = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 0.1], 'note': 'selftest: a 10 cm plaque'}
    pl = [{'id': 'flag_top', 'archetype': 'inf_selftest_box', 'attach_to': 'pole_a', 'offset': [0, 0, 1.0]},   # child listed before its parent
          {'id': 'flag_side', 'archetype': 'inf_selftest_box', 'attach_to': 'pole_a', 'offset': [1.0, 0, 0.5], 'heading_offset': 90},
          {'id': 'flag_far', 'archetype': 'inf_selftest_box', 'attach_to': 'pole_a', 'offset': [0, 0, 4.0]},   # floats 3 m over the pole
          {'id': 'pole_a', 'archetype': 'inf_selftest_box', 'x': 8, 'y': 8, 'heading': 90},
          {'id': 'pole_b', 'archetype': 'inf_selftest_box', 'x': 8, 'y': 1},
          {'id': 'flag_in', 'archetype': 'inf_selftest_box', 'attach_to': 'pole_b', 'offset': [0, 0, 0.5]},      # half inside its parent
          {'id': 'flag_free', 'archetype': 'inf_selftest_box', 'attach_to': 'pole_b', 'offset': [0, 0, 4.0], 'attach_free': True},
          {'id': 'pole_c', 'archetype': 'inf_selftest_box', 'x': 2.0, 'y': -3},
          {'id': 'flag_w', 'archetype': 'inf_selftest_box', 'attach_to': 'pole_c', 'offset': [1.0, 0, 0.5]},    # reaches into the wall
          {'id': 'pole_d', 'archetype': 'inf_selftest_box', 'x': 8, 'y': -2},
          {'id': 'ctl_in', 'archetype': 'inf_selftest_box', 'x': 8.3, 'y': -2},                                 # control: overlaps pole_d, not attached
          {'id': 'pole_e', 'archetype': 'inf_selftest_box', 'x': 2.0, 'y': 3},
          {'id': 'plaque', 'archetype': 'inf_selftest_plaque', 'attach_to': 'pole_e', 'offset': [1.0, 0, 0.5]}]  # 10 cm thick, inside the wall
    spec = {'name': 'inf_selftest_att', 'world': [os.path.join(work, 'world.csv')], 'vanilla': False,
            'declared': {'inf_selftest_box': box_, 'inf_selftest_plaque': plq}, 'placements': pl}
    rc, out, g, b = _run_build(work, 'att', spec)
    res = {'rc': rc, 'out': out, 'g': g, 'b': b, 'spec': spec}
    if g is not None:
        res['st'] = {e['id']: e['status'] for e in g['entities']}
        res['chk'] = {c['check']: c for c in g['checks']}
        res['ent'] = {e['id']: e for e in g['entities']}
    _CACHE[('att', work)] = res
    return res


def test_attach(work):
    """Item 3: a placement fixed to another (attach_to + offset in the parent's frame): resolved after the parent even
    when listed first, may touch or overlap its own parent, is still checked against everything else; a missing parent
    or a cycle stops the build."""
    r = _att(work)
    if r['g'] is None:
        return 'map_build wrote no gate.json: ' + r['out'][-400:]
    st, chk, b = r['st'], r['chk'], r['b']
    want = {'flag_top': 'ok', 'flag_side': 'ok', 'pole_a': 'ok', 'pole_b': 'ok', 'flag_in': 'ok', 'pole_c': 'ok', 'flag_w': 'fail', 'pole_d': 'ok', 'ctl_in': 'ok'}
    problems = []
    if {k: st.get(k) for k in want} != want:
        problems.append('statuses %s, want %s' % ({k: st.get(k) for k in want}, want))
    od = json.dumps(chk.get('overlap', {}).get('detail'))
    if 'flag_w: inside' not in od:
        problems.append('child reaching into the wall not caught: %s' % od[:300])
    if 'ctl_in' not in od or 'pole_d' not in od or 'overlaps new' not in od:
        problems.append('the same overlap without attach_to must fail: %s' % od[:300])
    if 'flag_in' in od or 'pole_a' in od or 'pole_b' in od or 'flag_top' in od or 'flag_side' in od:
        problems.append('a child overlapping or touching its own parent must not fail: %s' % od[:300])
    if chk.get('ground', {}).get('ok') is False:
        problems.append('ground: attached children are fixed to the parent, not the ground: %s' % chk['ground']['detail'])
    e = {x['id']: x for x in b['entities']}
    pa = e['pole_a']['pos']
    near = lambda a, c: max(abs(u - v) for u, v in zip(a, c)) < 0.005   # noqa: E731
    if not near(e['flag_top']['pos'], (pa[0], pa[1], pa[2] + 1.0)):
        problems.append('flag_top at %s, want parent + (0, 0, 1) = %s' % (e['flag_top']['pos'], (pa[0], pa[1], pa[2] + 1.0)))
    if not near(e['flag_side']['pos'], (pa[0], pa[1] + 1.0, pa[2] + 0.5)):   # pole_a is turned 90 deg: local +x is world +y
        problems.append('flag_side at %s, want %s (offset rotated by the parent heading)' % (e['flag_side']['pos'], (pa[0], pa[1] + 1.0, pa[2] + 0.5)))
    qs, qw = e['flag_side']['q'], mapkit.quat_heading(180)
    if max(min(abs(a - c), abs(a + c)) for a, c in zip(qs, qw)) > 1e-6:
        problems.append('flag_side q %s, want heading 180 (parent 90 + heading_offset 90)' % qs)
    for nm, bad, needle in (('missing parent', [{'id': 'f', 'archetype': 'inf_selftest_box', 'attach_to': 'nope', 'offset': [0, 0, 1]}], 'nope'),
                            ('cycle', [{'id': 'a', 'archetype': 'inf_selftest_box', 'attach_to': 'b', 'offset': [0, 0, 1]},
                                       {'id': 'b', 'archetype': 'inf_selftest_box', 'attach_to': 'a', 'offset': [0, 0, 1]}], 'cycle')):
        rc2, out2, g2, _ = _run_build(work, 'att_' + nm.replace(' ', '_'), dict(r['spec'], placements=bad))
        if rc2 == 0 or needle not in out2 or 'KeyError' in out2:
            problems.append('%s must stop the build naming it (exit %s): %s' % (nm, rc2, out2[-200:]))
    return '; '.join(problems)


def test_attach_contact(work):
    """P1: a child must touch (or come within tolerance.attach_m of) its parent's shape: parent + offset alone let
    a flag float 3 m over a 1 m pole. "attach_free": true is the explicit opt-out (a warning)."""
    r = _att(work)
    if r['g'] is None:
        return 'map_build wrote no gate.json: ' + r['out'][-400:]
    problems = []
    ad = json.dumps(r['chk'].get('attach', {}).get('detail'))
    if r['st'].get('flag_far') != 'fail' or 'flag_far' not in ad:
        problems.append('flag_far (3 m over its pole) status %s, attach detail %s' % (r['st'].get('flag_far'), ad[:300]))
    if r['st'].get('flag_free') != 'ok' or 'flag_free' in ad or 'flag_free' not in json.dumps(r['chk'].get('attach-free', {}).get('detail')):
        problems.append('flag_free (attach_free) must pass with a warning: status %s, attach %s, attach-free %s' % (
            r['st'].get('flag_free'), ad[:200], r['chk'].get('attach-free')))
    for k in ('flag_top', 'flag_side', 'flag_in', 'flag_w'):
        if k in ad:
            problems.append('%s touches its parent and must not fail attach: %s' % (k, ad[:300]))
    return '; '.join(problems)


def test_attach_floor_band(work):
    """P1: an attached child has no ground band, so its bottom 0.15 m is checked against the world: a 10 cm plaque
    inside the wall must be reported (it used to be skipped: hz <= 0)."""
    r = _att(work)
    if r['g'] is None:
        return 'map_build wrote no gate.json: ' + r['out'][-400:]
    hits = r['ent'].get('plaque', {}).get('hits')
    if not hits or not any('st_col' in h for h in hits):
        return 'plaque inside the wall: hits %s, overlap-approx %s' % (hits, json.dumps(r['chk'].get('overlap-approx', {}).get('detail'))[:200])
    return ''


def test_attach_status(work):
    """P2: an attach failure (a child moved off its parent) makes that entity's status fail."""
    r = _att(work)
    if r['g'] is None:
        return 'map_build wrote no gate.json: ' + r['out'][-400:]
    sys.path.insert(0, HERE)
    import map_gate
    b2 = json.loads(json.dumps(r['b']))
    for x in b2['entities']:
        if x['id'] == 'flag_top':
            x['pos'][0] += 0.3
    g2 = map_gate.run(b2)
    a2 = {c['check']: c for c in g2['checks']}.get('attach', {})
    st2 = {e['id']: e['status'] for e in g2['entities']}
    if a2.get('ok') or 'flag_top' not in json.dumps(a2.get('detail')):
        return 'a child moved off its parent passed the attach check: %s' % a2
    if st2.get('flag_top') != 'fail':
        return 'moved child status %s (want fail)' % st2.get('flag_top')
    return ''


def test_duplicate_ids(work):
    """P2: duplicate placement ids stop map_build with a clear message (the gate, preview and attach_to key on the id)."""
    r = _att(work)
    pl = [{'id': 'same', 'archetype': 'inf_selftest_box', 'x': 8, 'y': 8}, {'id': 'same', 'archetype': 'inf_selftest_box', 'x': 8, 'y': 4}]
    rc, out, g, _ = _run_build(work, 'dup', dict(r['spec'], placements=pl))
    if rc == 0 or 'duplicate placement id' not in out or 'KeyError' in out:
        return 'duplicate ids: exit %s: %s' % (rc, out[-200:])
    return ''


def main_ai360(work):
    problems = []
    for name, fn in (('visible_ground', test_visible_ground), ('visible_upward_only', test_visible_upward_only), ('visible_outlier', test_visible_outlier),
                     ('visible_cap', test_visible_cap), ('visible_window', test_visible_window), ('visible_floor_band', test_visible_floor_band),
                     ('snap_visible_no_collision', test_snap_visible_no_collision), ('visible_review2', test_visible_review2), ('visible_review3', test_visible_review3), ('visible_review4', test_visible_review4), ('box_faces_out', test_box_faces_out), ('shape_gap', test_shape_gap), ('road_hidden_prop', test_road_hidden_prop), ('road_visible', test_road_visible), ('attach_to', test_attach),
                     ('attach_contact', test_attach_contact), ('attach_floor_band', test_attach_floor_band), ('attach_status', test_attach_status),
                     ('duplicate_ids', test_duplicate_ids)):
        try:
            p = fn(work)
        except Exception as ex:   # a missing function (before the change) or a crash is a failed test, not a crashed run
            p = '%s: %s' % (type(ex).__name__, ex)
        print('%-4s selftest %s%s' % ('FAIL' if p else 'ok', name, (': ' + p) if p else ''))
        if p:
            problems.append(name)
    return 1 if problems else 0


# ---------------------------------------------------------------- foliage boxes & unread-model entities

def _fol_world(work):
    """Synthetic world in its own folder: collision floor at z 10 (x -70..-20, y -70..20), FOLIAGE boxes
    (hit on a 60 deg rotated wall, >1 m clear including wrong-sign/world-AABB trap, above z range), and two unread
    live E rows (one with an unreadable .ydr file on the server, one with no model file at all)."""
    wd = os.path.join(work, 'fol_world')
    os.makedirs(os.path.join(wd, 'files'), exist_ok=True)
    v, f = [], []
    box(v, f, -70, -70, 9.5, -20, 20, 10.0)
    mj = os.path.join(wd, 'st_col_fol.mesh.json')
    json.dump({'verts': v, 'tris': f, 'thin_band': 0}, open(mj, 'w'))
    xml = os.path.join(wd, 'st_col_fol.ybn.xml')
    r = subprocess.run([sys.executable, '-I', MAKE_YBN, mj, xml], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError('make_ybn: ' + (r.stdout + r.stderr)[-300:])
    ybn = os.path.join(wd, 'st_col_fol.ybn')
    mapkit.xml2bin(xml, ybn)
    wcsv = os.path.join(wd, 'world_fol.csv')
    mapkit.dump([ybn], wcsv)
    bv, bf, wv, wf = [], [], [], []
    box(bv, bf, -0.5, -0.5, 0.0, 0.5, 0.5, 1.0)
    box(wv, wf, -3.0, -0.5, 0.0, 3.0, 0.5, 2.0)
    h_unr = mapkit.joaat('st_unreadable_prop')
    with open(wcsv, 'a', encoding='utf-8') as fh:
        for t in bf:
            fh.write('T,ydr:inf_selftest_box,' + ','.join('%g' % c for i in t for c in bv[i]) + '\n')
        for t in wf:
            fh.write('T,ydr:inf_selftest_wall,' + ','.join('%g' % c for i in t for c in wv[i]) + '\n')
        # foliage_hit: wall at (-50, -50, 10) heading 60 -> local (2, 0, 1) is world (-49.0, -48.268, 11.0)
        fh.write('X,ybn:st_bush_hit@FOLIAGE,-49.3,-48.6,10.2,-48.7,-48.0,11.6\n')
        # foliage_clear: wall at (-50, -30, 10) heading 60 -> st_bush_far is >1 m away from the +60 deg OBB
        # (yet inside its world AABB and inside a wrong-sign -60 deg box); st_bush_1m is >1 m past the end
        fh.write('X,ybn:st_bush_far@FOLIAGE,-49.15,-31.88,10.2,-48.85,-31.58,11.6\n')
        fh.write('X,ybn:st_bush_1m@FOLIAGE,-46.8,-30.3,10.2,-46.2,-29.7,11.6\n')
        # foliage_z: wall at (-50, -10, 10), z 10..12 -> box directly over it at z 12.5..14.0
        fh.write('X,ybn:st_bush_hi@FOLIAGE,-50.4,-10.4,12.5,-49.6,-9.6,14.0\n')
        # unread_inside: wall at (-35, -50, 10) heading 60 -> local (1.5, 0.2) is world (-34.423, -48.601)
        fh.write('E,st_unreadable_ymap,%d,-34.423,-48.601,10.1,0,0,0,1,1,1,100,32,-1,LODTYPES_DEPTH_ORPHANHD,0\n' % h_unr)
        # nomodel: box at (-35, -30, 10), hash 666785528 with no model file on the server
        fh.write('E,london_garageciasno,666785528,-34.8,-29.9,10.2,0,0,0,1,1,1,100,32,-1,LODTYPES_DEPTH_ORPHANHD,0\n')
        # control: unknown E row 5 m above foliage_z (outside -1.5..+4 m z window) -> must not trigger
        fh.write('E,st_unreadable_ymap,987654321,-50,-10,15.0,0,0,0,1,1,1,100,32,-1,LODTYPES_DEPTH_ORPHANHD,0\n')
    with open(os.path.join(wd, 'files', 'st_unreadable_prop.ydr'), 'wb') as fh:
        fh.write(b'FXAP_SELFTEST_UNREADABLE')
    json.dump({'unreadable': {'escrow-encrypted or unknown format': {'count': 1, 'examples': ['st_res/st_unreadable_prop.ydr']}}},
              open(os.path.join(wd, 'manifest.json'), 'w', encoding='utf-8'))
    return wcsv


def _fol(work):
    if ('fol', work) in _CACHE:
        return _CACHE[('fol', work)]
    wcsv = _fol_world(work)
    wall = {'bbmin': [-3.0, -0.5, 0.0], 'bbmax': [3.0, 0.5, 2.0], 'note': 'selftest'}
    box_ = {'bbmin': [-0.5, -0.5, 0.0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'}
    pl = [{'id': 'foliage_hit', 'archetype': 'inf_selftest_wall', 'x': -50, 'y': -50, 'heading': 60},
          {'id': 'foliage_clear', 'archetype': 'inf_selftest_wall', 'x': -50, 'y': -30, 'heading': 60},
          {'id': 'foliage_z', 'archetype': 'inf_selftest_wall', 'x': -50, 'y': -10, 'heading': 0},
          {'id': 'unread_inside', 'archetype': 'inf_selftest_wall', 'x': -35, 'y': -50, 'heading': 60},
          {'id': 'nomodel', 'archetype': 'inf_selftest_box', 'x': -35, 'y': -30, 'heading': 0}]
    spec = {'name': 'inf_selftest_fol', 'world': [wcsv], 'vanilla': False,
            'declared': {'inf_selftest_wall': wall, 'inf_selftest_box': box_}, 'placements': pl}
    rc, out, g, b = _run_build(work, 'fol', spec)
    res = {'rc': rc, 'out': out, 'g': g, 'b': b}
    if g is not None:
        res['st'] = {e['id']: e['status'] for e in g['entities']}
        res['chk'] = {c['check']: c for c in g['checks']}
    _CACHE[('fol', work)] = res
    return res


def test_foliage_hit(work):
    """a FOLIAGE box intersecting a rotated placement gives a soft WARN naming entity, box id/centre, depth."""
    r = _fol(work)
    p = _need(r, ('foliage_hit',))
    if p:
        return p
    fc = r['chk'].get('foliage')
    if not fc:
        return 'no foliage check in gate'
    problems = []
    if fc.get('hard') is not False or fc.get('ok') is not False:
        problems.append('foliage check must be soft WARN (ok=False, hard=False), got %s' % fc)
    if not r['g'].get('pass') or r['st'].get('foliage_hit') != 'ok':
        problems.append('foliage WARN must not fail the build: pass=%s status=%s' % (r['g'].get('pass'), r['st'].get('foliage_hit')))
    d = json.dumps(fc.get('detail'))
    for needle in ('foliage_hit', 'st_bush_hit', '-49.0', '-48.3', 'depth'):
        if needle not in d:
            problems.append('foliage detail missing %r: %s' % (needle, d[:300]))
    return '; '.join(problems)


def test_foliage_clear(work):
    """a FOLIAGE box 1 m away (including inside the rotated entity's world AABB / wrong-sign box) gives no entry."""
    r = _fol(work)
    p = _need(r, ('foliage_clear',))
    if p:
        return p
    fc = r['chk'].get('foliage')
    if not fc:
        return 'no foliage check in gate'
    entries = fc.get('detail') if isinstance(fc.get('detail'), list) else [str(fc.get('detail'))]
    d = json.dumps(entries)
    if any(x.startswith('foliage_clear:') for x in entries) or 'st_bush_far@' in d or 'st_bush_1m@' in d:
        return 'foliage_clear reported unexpectedly: %s' % d[:300]
    return ''


def test_foliage_z(work):
    """a FOLIAGE box above the entity's z range gives no entry."""
    r = _fol(work)
    p = _need(r, ('foliage_z',))
    if p:
        return p
    fc = r['chk'].get('foliage')
    if not fc:
        return 'no foliage check in gate'
    entries = fc.get('detail') if isinstance(fc.get('detail'), list) else [str(fc.get('detail'))]
    d = json.dumps(entries)
    if any(x.startswith('foliage_z:') for x in entries) or 'st_bush_hi@' in d:
        return 'foliage_z reported unexpectedly: %s' % d[:300]
    return ''


def test_unread_inside(work):
    """an E row with an unknown archetype whose file exists on the server gives unread-model WARN (not no model file)."""
    r = _fol(work)
    p = _need(r, ('unread_inside', 'foliage_z'))
    if p:
        return p
    uc = r['chk'].get('unread-model')
    if not uc:
        return 'no unread-model check in gate'
    problems = []
    if uc.get('hard') is not False or uc.get('ok') is not False:
        problems.append('unread-model must be soft WARN (ok=False, hard=False), got %s' % uc)
    if r['st'].get('unread_inside') != 'ok':
        problems.append('unread_inside status %s (want ok)' % r['st'].get('unread_inside'))
    entries = uc.get('detail') if isinstance(uc.get('detail'), list) else [str(uc.get('detail'))]
    mine = [x for x in entries if x.startswith('unread_inside:')]
    if not mine:
        problems.append('unread_inside missing from unread-model: %s' % entries)
    else:
        s = ' '.join(mine)
        if 'st_unreadable_prop.ydr' not in s:
            problems.append('unread_inside missing unreadable file name: %s' % s)
        if 'no model file' in s.lower():
            problems.append('unread_inside has an existing file and must not be listed as no model file: %s' % s)
    if any(x.startswith('foliage_z:') for x in entries):
        problems.append('out-of-z-range E row at foliage_z must not be reported: %s' % entries)
    return '; '.join(problems)


def test_nomodel(work):
    """an E row at the footprint whose archetype has no model file on the server is listed as 'no model file'."""
    r = _fol(work)
    p = _need(r, ('nomodel',))
    if p:
        return p
    uc = r['chk'].get('unread-model')
    if not uc:
        return 'no unread-model check in gate'
    problems = []
    if uc.get('hard') is not False or uc.get('ok') is not False:
        problems.append('unread-model must be soft WARN (ok=False, hard=False), got %s' % uc)
    if r['st'].get('nomodel') != 'ok':
        problems.append('nomodel status %s (want ok)' % r['st'].get('nomodel'))
    entries = uc.get('detail') if isinstance(uc.get('detail'), list) else [str(uc.get('detail'))]
    mine = [x for x in entries if x.startswith('nomodel:')]
    if not mine:
        problems.append('nomodel missing from unread-model: %s' % entries)
    else:
        s = ' '.join(mine)
        for needle in ('no model file', '666785528', 'london_garageciasno'):
            if needle not in s.lower() if needle == 'no model file' else needle not in s:
                problems.append('nomodel detail missing %r: %s' % (needle, s))
    return '; '.join(problems)


def main_ai395(work):
    problems = []
    for name, fn in (('foliage_hit', test_foliage_hit), ('foliage_clear', test_foliage_clear), ('foliage_z', test_foliage_z),
                     ('unread_inside', test_unread_inside), ('nomodel', test_nomodel)):
        try:
            p = fn(work)
        except Exception as ex:
            p = '%s: %s' % (type(ex).__name__, ex)
        print('%-4s selftest %s%s' % ('FAIL' if p else 'ok', name, (': ' + p) if p else ''))
        if p:
            problems.append(name)
    return 1 if problems else 0


def fail(msg):
    print('FAIL map pipeline selftest: ' + msg)
    return 1


# ---------------------------------------------------------------- 6A, 7b, 5-gate

def test_attach_grandchild(work):
    """6A: attach_to exempts the whole ancestor chain from overlap (grandchild vs grandparent passes and notes
    skipped pairs + why), while siblings attached to the same parent are still compared and fail when overlapping."""
    box_ = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'}
    wcsv = os.path.join(work, 'world.csv')
    # 3-level chain: pole (z 10..11) -> arm (z 10.5..11.5) -> flag (z 10.2..11.2, overlaps both arm and grandparent pole)
    pl_chain = [{'id': 'pole', 'archetype': 'inf_selftest_box', 'x': -7, 'y': 0},
                {'id': 'arm', 'archetype': 'inf_selftest_box', 'attach_to': 'pole', 'offset': [0, 0, 0.5]},
                {'id': 'flag', 'archetype': 'inf_selftest_box', 'attach_to': 'arm', 'offset': [0, 0, -0.3]}]
    spec = {'name': 'inf_selftest_att6a', 'world': [wcsv], 'vanilla': False,
            'declared': {'inf_selftest_box': box_}, 'placements': pl_chain}
    rc, out, g, _ = _run_build(work, 'att6a_chain', spec)
    if g is None:
        return 'att6a_chain wrote no gate.json: ' + out[-300:]
    problems = []
    chk = {c['check']: c for c in g['checks']}
    ov = chk.get('overlap', {})
    if rc != 0 or not g.get('pass') or not ov.get('ok'):
        problems.append('grandchild overlapping grandparent must pass (rc=%s, overlap=%s)' % (rc, ov))
    else:
        od = str(ov.get('detail', ''))
        if '3' not in od or 'ancestor' not in od.lower():
            problems.append('overlap message must note 3 skipped ancestor-chain pairs and why: %s' % od[:300])
    # Siblings attached to the same pole and overlapping each other must still FAIL overlap
    pl_sib = [{'id': 'pole', 'archetype': 'inf_selftest_box', 'x': -7, 'y': 0},
              {'id': 'sib_a', 'archetype': 'inf_selftest_box', 'attach_to': 'pole', 'offset': [0, 0, 0.5]},
              {'id': 'sib_b', 'archetype': 'inf_selftest_box', 'attach_to': 'pole', 'offset': [0.2, 0, 0.5]}]
    rc2, out2, g2, _ = _run_build(work, 'att6a_sib', dict(spec, name='inf_selftest_att6a_sib', placements=pl_sib))
    if g2 is None:
        return 'att6a_sib wrote no gate.json: ' + out2[-300:]
    ov2 = {c['check']: c for c in g2['checks']}.get('overlap', {})
    od2 = json.dumps(ov2.get('detail'))
    if rc2 == 0 or ov2.get('ok') or 'sib_a' not in od2 or 'sib_b' not in od2:
        problems.append('overlapping siblings must fail overlap (rc=%s, overlap=%s)' % (rc2, ov2))
    if 'pole overlaps' in od2 or 'overlaps new pole' in od2:
        problems.append('parent-child pair must not appear in overlap fail: %s' % od2[:200])
    return '; '.join(problems)


def _fol7b_world(work):
    """Synthetic world for an earlier job 7b: T,...@FOLIAGE triangles (ybn + ydrcol), nested a@b@c tags, and tall unread E rows."""
    wd = os.path.join(work, 'fol7b_world')
    os.makedirs(os.path.join(wd, 'files'), exist_ok=True)
    v, f = [], []
    box(v, f, -70, -70, 9.5, -20, 20, 10.0)
    mj = os.path.join(wd, 'st_col_fol7b.mesh.json')
    json.dump({'verts': v, 'tris': f, 'thin_band': 0}, open(mj, 'w'))
    xml = os.path.join(wd, 'st_col_fol7b.ybn.xml')
    r = subprocess.run([sys.executable, '-I', MAKE_YBN, mj, xml], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError('make_ybn: ' + (r.stdout + r.stderr)[-300:])
    ybn = os.path.join(wd, 'st_col_fol7b.ybn')
    mapkit.xml2bin(xml, ybn)
    wcsv = os.path.join(wd, 'world_fol7b.csv')
    mapkit.dump([ybn], wcsv)
    wv, wf, tv, tf = [], [], [], []
    box(wv, wf, -3.0, -0.5, 0.0, 3.0, 0.5, 2.0)
    box(tv, tf, -1.0, -1.0, 0.0, 1.0, 1.0, 8.0)   # 8 m tall piece for 7b-iii
    h_bush = mapkit.joaat('st_ydrcol_bush')
    h_unr = mapkit.joaat('st_tall_unreadable')
    with open(wcsv, 'a', encoding='utf-8') as fh:
        for t in wf:
            fh.write('T,ydr:inf_selftest_wall,' + ','.join('%g' % c for i in t for c in wv[i]) + '\n')
        for t in tf:
            fh.write('T,ydr:inf_selftest_tall,' + ','.join('%g' % c for i in t for c in tv[i]) + '\n')
        # 7b-i: T,...@FOLIAGE triangle intersecting wall at (-50, -50, 10) heading 60 (local (1.5,0,1) = (-49.25,-48.701,11))
        fh.write('T,ybn:st_tri_hit@FOLIAGE,-49.5,-48.9,10.5,-49.0,-48.5,10.5,-49.25,-48.7,11.5\n')
        # 7b-i: T,...@FOLIAGE triangle >1 m away from wall at (-50, -30, 10) heading 60 (inside world AABB, outside OBB)
        fh.write('T,ybn:st_tri_far@FOLIAGE,-49.1,-31.8,10.5,-48.9,-31.6,10.5,-49.0,-31.7,11.5\n')
        # 7b-i: ydrcol T,...@FOLIAGE in model space placed via E row inside wall at (-50, -10, 10) heading 0
        fh.write('T,ydrcol:st_ydrcol_bush@FOLIAGE,-0.3,-0.2,0.5,0.3,-0.2,0.5,0.0,0.2,1.5\n')
        fh.write('E,st_fol_ymap,%d,-50.0,-10.0,10.0,0,0,0,1,1,1,100,32,-1,LODTYPES_DEPTH_ORPHANHD,0\n' % h_bush)
        # 7b-ii: nested @ tags a@b@c (FOLIAGE in middle, before another @, and filename with hi@)
        fh.write('X,ybn:st_nest_mid@MAP_WEAPON@FOLIAGE@NONE,-35.3,-50.3,10.2,-34.7,-49.7,11.5\n')
        fh.write('T,ybn:st_nest_tri@FOLIAGE@MAP_WEAPON,-35.3,-30.3,10.5,-34.7,-29.7,10.5,-35.0,-30.0,11.5\n')
        fh.write('X,ybn:hi@st_nest_hi@FOLIAGE,-35.3,-10.3,10.2,-34.7,-9.7,11.5\n')
        # 7b-ii control: nested @ tags WITHOUT FOLIAGE must not trigger
        fh.write('X,ybn:st_not_fol@MAP_WEAPON@NONE,-35.3,10.3,10.2,-34.7,9.7,11.5\n')
        # 7b-iii: tall entity at (-50, 10, 10) z 10..18 -> unread E row at z 16.5 (above old +4 m cap, inside entity height)
        fh.write('E,st_tall_ymap,%d,-50.0,10.0,16.5,0,0,0,1,1,1,100,32,-1,LODTYPES_DEPTH_ORPHANHD,0\n' % h_unr)
        # 7b-iii control: tall entity at (-25, 10, 10) z 10..18 -> unread E row at z 21.5 (3.5 m above top -> must not trigger)
        fh.write('E,st_tall_ymap,%d,-25.0,10.0,21.5,0,0,0,1,1,1,100,32,-1,LODTYPES_DEPTH_ORPHANHD,0\n' % h_unr)
    with open(os.path.join(wd, 'files', 'st_tall_unreadable.ydr'), 'wb') as fh:
        fh.write(b'FXAP_SELFTEST_UNREADABLE')
    return wcsv


def _fol7b(work):
    if ('fol7b', work) in _CACHE:
        return _CACHE[('fol7b', work)]
    wcsv = _fol7b_world(work)
    wall = {'bbmin': [-3.0, -0.5, 0.0], 'bbmax': [3.0, 0.5, 2.0], 'note': 'selftest'}
    tall = {'bbmin': [-1.0, -1.0, 0.0], 'bbmax': [1.0, 1.0, 8.0], 'note': 'selftest'}
    pl = [{'id': 'tri_hit', 'archetype': 'inf_selftest_wall', 'x': -50, 'y': -50, 'heading': 60},
          {'id': 'tri_clear', 'archetype': 'inf_selftest_wall', 'x': -50, 'y': -30, 'heading': 60},
          {'id': 'tri_ydrcol', 'archetype': 'inf_selftest_wall', 'x': -50, 'y': -10, 'heading': 0},
          {'id': 'nest_mid', 'archetype': 'inf_selftest_wall', 'x': -35, 'y': -50, 'heading': 0},
          {'id': 'nest_tri', 'archetype': 'inf_selftest_wall', 'x': -35, 'y': -30, 'heading': 0},
          {'id': 'nest_hi', 'archetype': 'inf_selftest_wall', 'x': -35, 'y': -10, 'heading': 0},
          {'id': 'nest_clear', 'archetype': 'inf_selftest_wall', 'x': -35, 'y': 10, 'heading': 0},
          {'id': 'tall_hit', 'archetype': 'inf_selftest_tall', 'x': -50, 'y': 10, 'heading': 0},
          {'id': 'tall_clear', 'archetype': 'inf_selftest_tall', 'x': -25, 'y': 10, 'heading': 0}]
    spec = {'name': 'inf_selftest_fol7b', 'world': [wcsv], 'vanilla': False,
            'declared': {'inf_selftest_wall': wall, 'inf_selftest_tall': tall}, 'placements': pl}
    rc, out, g, b = _run_build(work, 'fol7b', spec)
    res = {'rc': rc, 'out': out, 'g': g, 'b': b}
    if g is not None:
        res['st'] = {e['id']: e['status'] for e in g['entities']}
        res['chk'] = {c['check']: c for c in g['checks']}
    _CACHE[('fol7b', work)] = res
    return res


def test_foliage_tri(work):
    """7b-i: T,...@FOLIAGE collision triangles (ybn and ydrcol) trigger soft foliage WARN against the rotated box."""
    r = _fol7b(work)
    p = _need(r, ('tri_hit', 'tri_clear', 'tri_ydrcol'))
    if p:
        return p
    fc = r['chk'].get('foliage')
    if not fc:
        return 'no foliage check in gate'
    problems = []
    if fc.get('hard') is not False or fc.get('ok') is not False:
        problems.append('foliage must be soft WARN, got %s' % fc)
    if not r['g'].get('pass'):
        problems.append('foliage WARN must not fail the build')
    entries = fc.get('detail') if isinstance(fc.get('detail'), list) else [str(fc.get('detail'))]
    d = json.dumps(entries)
    if not any(x.startswith('tri_hit:') and 'st_tri_hit' in x for x in entries):
        problems.append('tri_hit missing st_tri_hit in foliage: %s' % d[:300])
    if not any(x.startswith('tri_ydrcol:') and 'st_ydrcol_bush' in x for x in entries):
        problems.append('tri_ydrcol missing st_ydrcol_bush in foliage: %s' % d[:300])
    if any(x.startswith('tri_clear:') for x in entries) or 'st_tri_far' in d:
        problems.append('tri_clear reported unexpectedly: %s' % d[:300])
    return '; '.join(problems)


def test_foliage_nested_tag(work):
    """7b-ii: nested @ tag chains (a@b@c, hi@name@FOLIAGE) find FOLIAGE anywhere in the chain without false hits."""
    r = _fol7b(work)
    p = _need(r, ('nest_mid', 'nest_tri', 'nest_hi', 'nest_clear'))
    if p:
        return p
    fc = r['chk'].get('foliage')
    if not fc:
        return 'no foliage check in gate'
    entries = fc.get('detail') if isinstance(fc.get('detail'), list) else [str(fc.get('detail'))]
    d = json.dumps(entries)
    problems = []
    for eid, nm in (('nest_mid', 'st_nest_mid'), ('nest_tri', 'st_nest_tri'), ('nest_hi', 'hi@st_nest_hi')):
        if not any(x.startswith(eid + ':') and nm in x for x in entries):
            problems.append('%s missing %s in foliage: %s' % (eid, nm, d[:300]))
    if any(x.startswith('nest_clear:') for x in entries) or 'st_not_fol' in d:
        problems.append('nest_clear (no FOLIAGE flag) reported unexpectedly: %s' % d[:300])
    return '; '.join(problems)


def test_unread_tall(work):
    """7b-iii: unread-model uses the entity's own height (top of rotated box + margin), not fixed base + 4 m."""
    r = _fol7b(work)
    p = _need(r, ('tall_hit', 'tall_clear'))
    if p:
        return p
    uc = r['chk'].get('unread-model')
    if not uc:
        return 'no unread-model check in gate'
    problems = []
    if uc.get('hard') is not False or uc.get('ok') is not False:
        problems.append('unread-model must be soft WARN, got %s' % uc)
    entries = uc.get('detail') if isinstance(uc.get('detail'), list) else [str(uc.get('detail'))]
    if not any(x.startswith('tall_hit:') and 'st_tall_unreadable.ydr' in x for x in entries):
        problems.append('tall_hit (8 m tall, unread E at +6.5 m) missing from unread-model: %s' % entries)
    if any(x.startswith('tall_clear:') for x in entries):
        problems.append('tall_clear (unread E 3.5 m above top) reported unexpectedly: %s' % entries)
    return '; '.join(problems)


def _make_ytyp(path_no_ext, name, txd):
    """Compile a minimal CBaseArchetypeDef .ytyp via CodeWalker xml2bin; returns binary .ytyp path."""
    txd_tag = ('<textureDictionary>%s</textureDictionary>' % txd) if txd else '<textureDictionary />'
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<CMapTypes>\n <extensions />\n <archetypes>\n'
           '  <Item type="CBaseArchetypeDef">\n   <lodDist value="100" />\n   <flags value="32" />\n'
           '   <specialAttribute value="0" />\n   <bbMin x="-0.5" y="-0.5" z="0" />\n   <bbMax x="0.5" y="0.5" z="1" />\n'
           '   <bsCentre x="0" y="0" z="0.5" />\n   <bsRadius value="0.866" />\n   <hdTextureDist value="100" />\n'
           '   <name>%s</name>\n   %s\n   <clipDictionary />\n   <drawableDictionary />\n   <physicsDictionary />\n'
           '   <assetType>ASSET_TYPE_DRAWABLE</assetType>\n   <assetName>%s</assetName>\n   <extensions />\n'
           '  </Item>\n </archetypes>\n <name>%s</name>\n <dependencies />\n'
           ' <compositeEntityTypes itemType="CCompositeEntityType" />\n</CMapTypes>\n') % (name, txd_tag, name, name)
    xp, bp = path_no_ext + '.ytyp.xml', path_no_ext + '.ytyp'
    open(xp, 'w', encoding='utf-8').write(xml)
    mapkit.xml2bin(xp, bp)
    return bp


def test_txd_check(work):
    """5-gate: hard check `txd` verifies every new .ytyp archetype's textureDictionary exists (build stream/inputs,
    live snapshot, base game, embedded, or same name as drawable); 3-piece shared kit passes when present and fails when missing."""
    td = os.path.join(work, 'txd_assets')
    os.makedirs(td, exist_ok=True)
    wcsv = os.path.join(work, 'world.csv')
    # 3 kit pieces sharing one .ytd (kit_txd.py pattern)
    kit = [_make_ytyp(os.path.join(td, n), n, 'inf_st_kit_shared') for n in ('inf_st_kit_a', 'inf_st_kit_b', 'inf_st_kit_c')]
    ytd = os.path.join(td, 'inf_st_kit_shared.ytd')
    open(ytd, 'wb').write(b'RSC7_SELFTEST_YTD')
    pl_kit = [{'id': 'ka', 'archetype': 'inf_st_kit_a', 'x': -7, 'y': -6},
              {'id': 'kb', 'archetype': 'inf_st_kit_b', 'x': -4, 'y': -2},
              {'id': 'kc', 'archetype': 'inf_st_kit_c', 'x': -1, 'y': -2}]
    problems = []
    # Case 1: 3 pieces share one present .ytd -> PASS
    spec_ok = {'name': 'inf_st_txd_ok', 'world': [wcsv], 'vanilla': False,
               'archetypes': kit, 'extra_stream': [ytd], 'placements': pl_kit}
    rc, out, g, _ = _run_build(work, 'txd_present', spec_ok)
    if g is None:
        return 'txd_present wrote no gate.json: ' + out[-300:]
    tc = {c['check']: c for c in g['checks']}.get('txd')
    if rc != 0 or not g.get('pass') or not tc or not tc.get('ok') or not tc.get('hard'):
        problems.append('txd_present (3 pieces sharing present .ytd) must PASS hard txd: rc=%s pass=%s txd=%s' % (rc, g.get('pass'), tc))
    # Case 2: same 3 pieces, shared .ytd MISSING -> hard FAIL naming archetypes and dictionary
    spec_miss = {'name': 'inf_st_txd_miss', 'world': [wcsv], 'vanilla': False,
                 'archetypes': kit, 'placements': pl_kit}
    rc2, out2, g2, _ = _run_build(work, 'txd_missing', spec_miss)
    if g2 is None:
        return 'txd_missing wrote no gate.json: ' + out2[-300:]
    tc2 = {c['check']: c for c in g2['checks']}.get('txd')
    if rc2 == 0 or g2.get('pass') or not tc2 or tc2.get('ok') or not tc2.get('hard'):
        problems.append('txd_missing must FAIL hard txd: rc=%s pass=%s txd=%s' % (rc2, g2.get('pass'), tc2))
    else:
        d2 = json.dumps(tc2.get('detail'))
        for n in ('inf_st_kit_a', 'inf_st_kit_b', 'inf_st_kit_c'):
            if n not in d2:
                problems.append('txd_missing detail omits archetype %s: %s' % (n, d2[:300]))
        hhex = 'hash_%08X' % mapkit.joaat('inf_st_kit_shared')
        if 'inf_st_kit_shared' not in d2 and hhex.lower() not in d2.lower():
            problems.append('txd_missing detail omits dictionary name/hash: %s' % d2[:300])
    # Case 3: embedded (empty textureDictionary) + same-as-drawable -> PASS without any .ytd
    emb = _make_ytyp(os.path.join(td, 'inf_st_emb'), 'inf_st_emb', '')
    same = _make_ytyp(os.path.join(td, 'inf_st_same'), 'inf_st_same', 'inf_st_same')
    spec_es = {'name': 'inf_st_txd_es', 'world': [wcsv], 'vanilla': False, 'archetypes': [emb, same],
               'placements': [{'id': 'e1', 'archetype': 'inf_st_emb', 'x': -7, 'y': -6},
                              {'id': 's1', 'archetype': 'inf_st_same', 'x': -4, 'y': -2}]}
    rc3, out3, g3, _ = _run_build(work, 'txd_emb_same', spec_es)
    if g3 is None:
        return 'txd_emb_same wrote no gate.json: ' + out3[-300:]
    tc3 = {c['check']: c for c in g3['checks']}.get('txd')
    if rc3 != 0 or not g3.get('pass') or not tc3 or not tc3.get('ok'):
        problems.append('embedded and same-as-drawable must PASS txd: rc=%s txd=%s' % (rc3, tc3))
    # Case 4: .ytd provided in live snapshot files/ -> PASS
    snap_ytyp = _make_ytyp(os.path.join(td, 'inf_st_snap_p'), 'inf_st_snap_p', 'inf_st_snap_txd')
    fol_wcsv = _fol7b_world(work)
    open(os.path.join(os.path.dirname(fol_wcsv), 'files', 'inf_st_snap_txd.ytd'), 'wb').write(b'RSC7_SNAP_YTD')
    spec_snap = {'name': 'inf_st_txd_snap', 'world': [fol_wcsv], 'vanilla': False, 'archetypes': [snap_ytyp],
                 'placements': [{'id': 'sn1', 'archetype': 'inf_st_snap_p', 'x': -40, 'y': -40}]}
    rc4, out4, g4, _ = _run_build(work, 'txd_snap', spec_snap)
    if g4 is None:
        return 'txd_snap wrote no gate.json: ' + out4[-300:]
    tc4 = {c['check']: c for c in g4['checks']}.get('txd')
    if rc4 != 0 or not g4.get('pass') or not tc4 or not tc4.get('ok'):
        problems.append('snapshot .ytd must PASS txd: rc=%s txd=%s' % (rc4, tc4))
    return '; '.join(problems)


def main_ai395_gate(work):
    problems = []
    for name, fn in (('attach_grandchild', test_attach_grandchild), ('foliage_tri', test_foliage_tri),
                     ('foliage_nested_tag', test_foliage_nested_tag), ('unread_tall', test_unread_tall),
                     ('txd_check', test_txd_check)):
        try:
            p = fn(work)
        except Exception as ex:
            p = '%s: %s' % (type(ex).__name__, ex)
        print('%-4s selftest %s%s' % ('FAIL' if p else 'ok', name, (': ' + p) if p else ''))
        if p:
            problems.append(name)
    return 1 if problems else 0


# ---------------------------------------------------------------- review fixes

def _make_empty_ytyp(path_no_ext, name):
    """Compile a valid CMapTypes .ytyp with 0 archetypes via CodeWalker xml2bin."""
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<CMapTypes>\n <extensions />\n <archetypes />\n'
           ' <name>%s</name>\n <dependencies />\n'
           ' <compositeEntityTypes itemType="CCompositeEntityType" />\n</CMapTypes>\n') % name
    xp, bp = path_no_ext + '.ytyp.xml', path_no_ext + '.ytyp'
    open(xp, 'w', encoding='utf-8').write(xml)
    mapkit.xml2bin(xp, bp)
    return bp


def test_txd_severity(work):
    """review fix 1: missing external dictionary -> hard txd PASS + soft txd-unverified WARN naming archetype,
    dictionary, checked and unavailable sources; missing build-owned dictionary (prefix or own archetype/ytd name) -> hard FAIL."""
    td = os.path.join(work, 'rev_txd_sev')
    empty_cache = os.path.join(work, 'rev_empty_cache')
    os.makedirs(td, exist_ok=True)
    os.makedirs(empty_cache, exist_ok=True)
    wcsv = os.path.join(work, 'world.csv')
    problems = []
    old_cache = os.environ.get('INF_MAPRENDER_CACHE')
    os.environ['INF_MAPRENDER_CACHE'] = empty_cache
    try:
        # 1) External (non-prefixed, non-build-owned) dictionary not found -> txd PASS + txd-unverified WARN
        ext_ytyp = _make_ytyp(os.path.join(td, 'inf_rev_ext'), 'inf_rev_ext', 'srv_external_txd')
        spec_ext = {'name': 'inf_rev_ext_build', 'world': [wcsv], 'vanilla': False, 'archetypes': [ext_ytyp],
                    'placements': [{'id': 'e1', 'archetype': 'inf_rev_ext', 'x': -7, 'y': -6}]}
        rc, out, g, _ = _run_build(work, 'rev_txd_ext', spec_ext)
        if g is None:
            return 'rev_txd_ext wrote no gate.json: ' + out[-300:]
        chk = {c['check']: c for c in g['checks']}
        tc, tu = chk.get('txd'), chk.get('txd-unverified')
        if rc != 0 or not g.get('pass') or not tc or not tc.get('hard') or not tc.get('ok'):
            problems.append('external missing txd must PASS hard txd: rc=%s pass=%s txd=%s' % (rc, g.get('pass'), tc))
        if not tu or tu.get('hard') is not False or tu.get('ok') is not False:
            problems.append('external missing txd must emit soft WARN txd-unverified, got %s' % tu)
        else:
            ud = json.dumps(tu.get('detail')).lower()
            for tok in ('inf_rev_ext', 'srv_external_txd', 'checked', 'unavailable', 'catalog', 'snapshot', '.ytd'):
                if tok not in ud:
                    problems.append('txd-unverified detail omits %r: %s' % (tok, ud[:400]))

        # 2) Build-owned via custom spec prefix -> hard FAIL txd, no txd-unverified
        own_ytyp = _make_ytyp(os.path.join(td, 'my_rev_own'), 'my_rev_own', 'my_missing_txd')
        spec_pref = {'name': 'my_rev_pref', 'prefix': 'my_', 'world': [wcsv], 'vanilla': False, 'archetypes': [own_ytyp],
                     'placements': [{'id': 'p1', 'archetype': 'my_rev_own', 'x': -7, 'y': -6}]}
        rc2, out2, g2, _ = _run_build(work, 'rev_txd_pref', spec_pref)
        if g2 is None:
            problems.append('rev_txd_pref wrote no gate.json: ' + out2[-300:])
        else:
            chk2 = {c['check']: c for c in g2['checks']}
            tc2 = chk2.get('txd')
            if rc2 == 0 or g2.get('pass') or not tc2 or not tc2.get('hard') or tc2.get('ok'):
                problems.append('custom-prefix missing txd must hard FAIL: rc=%s txd=%s' % (rc2, tc2))
            elif 'my_rev_own' not in json.dumps(tc2.get('detail')) or 'my_missing_txd' not in json.dumps(tc2.get('detail')):
                problems.append('custom-prefix txd fail omits names: %s' % tc2)
            if 'txd-unverified' in chk2:
                problems.append('custom-prefix missing txd must not emit txd-unverified: %s' % chk2['txd-unverified'])

        # 3) Missing dictionary matching build's own new archetype name (with empty prefix '') -> hard FAIL,
        # while an external dictionary in the same build goes to txd-unverified only
        own_a = _make_ytyp(os.path.join(td, 'rev_own_a'), 'rev_own_a', 'rev_own_b')
        own_b = _make_ytyp(os.path.join(td, 'rev_own_b'), 'rev_own_b', '')
        ext_c = _make_ytyp(os.path.join(td, 'rev_ext_c'), 'rev_ext_c', 'other_srv_txd')
        spec_own = {'name': 'rev_own_mix', 'prefix': '', 'world': [wcsv], 'vanilla': False,
                    'archetypes': [own_a, own_b, ext_c],
                    'placements': [{'id': 'a1', 'archetype': 'rev_own_a', 'x': -7, 'y': -6},
                                   {'id': 'b1', 'archetype': 'rev_own_b', 'x': -4, 'y': -2},
                                   {'id': 'c1', 'archetype': 'rev_ext_c', 'x': -1, 'y': -2}]}
        rc3, out3, g3, _ = _run_build(work, 'rev_txd_own_mix', spec_own)
        if g3 is None:
            problems.append('rev_txd_own_mix wrote no gate.json: ' + out3[-300:])
        else:
            chk3 = {c['check']: c for c in g3['checks']}
            tc3, tu3 = chk3.get('txd'), chk3.get('txd-unverified')
            if rc3 == 0 or not tc3 or not tc3.get('hard') or tc3.get('ok'):
                problems.append('missing own-archetype txd must hard FAIL: rc=%s txd=%s' % (rc3, tc3))
            else:
                d3 = json.dumps(tc3.get('detail'))
                if 'rev_own_a' not in d3 or 'rev_own_b' not in d3 or 'rev_ext_c' in d3:
                    problems.append('hard txd must name rev_own_a/rev_own_b only: %s' % d3[:300])
            if not tu3 or tu3.get('hard') is not False or tu3.get('ok') is not False:
                problems.append('external txd in mixed build must emit txd-unverified: %s' % tu3)
            else:
                u3 = json.dumps(tu3.get('detail'))
                if 'rev_ext_c' not in u3 or 'other_srv_txd' not in u3 or 'rev_own_a' in u3:
                    problems.append('txd-unverified must name rev_ext_c/other_srv_txd only: %s' % u3[:300])
    finally:
        if old_cache is None:
            os.environ.pop('INF_MAPRENDER_CACHE', None)
        else:
            os.environ['INF_MAPRENDER_CACHE'] = old_cache
    return '; '.join(problems)


def test_txd_catalog_formats(work):
    """review fix 2 (formats/fallback/no PIL): unpadded hex stems (0x123456, hash_234567), empty catalog.sqlite
    falling back to catalog_vanilla.csv without importing map_catalog/PIL, #<uint32> parsing, and newer DLC filtering."""
    import sqlite3
    sys.path.insert(0, HERE)
    import map_gate
    td = os.path.join(work, 'rev_txd_fmt')
    empty_cache = os.path.join(work, 'rev_empty_cache')
    cat_cache = os.path.join(work, 'rev_cat_cache')
    os.makedirs(td, exist_ok=True)
    os.makedirs(empty_cache, exist_ok=True)
    os.makedirs(cat_cache, exist_ok=True)
    wcsv = os.path.join(work, 'world.csv')
    problems = []

    # 1) Unpadded hex stems 0x123456.ytd and hash_234567.ytd resolve hash_00123456 / hash_00234567
    hex1 = _make_ytyp(os.path.join(td, 'inf_rev_hex1'), 'inf_rev_hex1', 'hash_00123456')
    hex2 = _make_ytyp(os.path.join(td, 'inf_rev_hex2'), 'inf_rev_hex2', 'hash_00234567')
    ytd1 = os.path.join(td, '0x123456.ytd')
    ytd2 = os.path.join(td, 'hash_234567.ytd')
    open(ytd1, 'wb').write(b'RSC7_HEX1')
    open(ytd2, 'wb').write(b'RSC7_HEX2')
    old_cache = os.environ.get('INF_MAPRENDER_CACHE')
    os.environ['INF_MAPRENDER_CACHE'] = empty_cache
    try:
        spec_hex = {'name': 'inf_rev_hex', 'prefix': '', 'world': [wcsv], 'vanilla': False,
                    'archetypes': [hex1, hex2], 'extra_stream': [ytd1, ytd2],
                    'placements': [{'id': 'h1', 'archetype': 'inf_rev_hex1', 'x': -7, 'y': -6},
                                   {'id': 'h2', 'archetype': 'inf_rev_hex2', 'x': -4, 'y': -2}]}
        rc, out, g, _ = _run_build(work, 'rev_txd_hex', spec_hex)
        if g is None:
            problems.append('rev_txd_hex wrote no gate.json: ' + out[-300:])
        else:
            chk = {c['check']: c for c in g['checks']}
            if rc != 0 or not chk.get('txd', {}).get('ok') or 'txd-unverified' in chk:
                problems.append('unpadded hex .ytd stems must resolve cleanly: rc=%s txd=%s unv=%s' % (
                    rc, chk.get('txd'), chk.get('txd-unverified')))

        # 2) Empty catalog.sqlite -> fallback to catalog_vanilla.csv with #<uint32> and DLC filter, with map_catalog & PIL blocked
        db_path = os.path.join(cat_cache, 'catalog.sqlite')
        con = sqlite3.connect(db_path)
        con.execute('DROP TABLE IF EXISTS arch')
        con.execute('CREATE TABLE arch (source TEXT, txd TEXT)')
        con.execute("INSERT INTO arch VALUES ('server', 'srv_only_row')")
        con.commit()
        con.close()
        with open(os.path.join(cat_cache, 'catalog_vanilla.csv'), 'w', encoding='utf-8') as fh:
            fh.write('C,v_ok,1,y,T,0,0,0,1,1,1,100,0,A,v_rev_csv_txd,,0,mp2023_02\n')
            fh.write('C,v_hash,2,y,T,0,0,0,1,1,1,100,0,A,#19088743,,0,mp2023_02\n')   # 0x01234567
            fh.write('C,v_fut,3,y,T,0,0,0,1,1,1,100,0,A,v_rev_future_txd,,0,mp2025_02\n')
        cat_ok = _make_ytyp(os.path.join(td, 'inf_rev_cat_ok'), 'inf_rev_cat_ok', 'v_rev_csv_txd')
        cat_h = _make_ytyp(os.path.join(td, 'inf_rev_cat_h'), 'inf_rev_cat_h', 'hash_01234567')
        cat_fut = _make_ytyp(os.path.join(td, 'inf_rev_cat_fut'), 'inf_rev_cat_fut', 'v_rev_future_txd')
        spec_cat = {'name': 'inf_rev_cat', 'world': [wcsv], 'vanilla': False,
                    'archetypes': [cat_ok, cat_h, cat_fut],
                    'placements': [{'id': 'c1', 'archetype': 'inf_rev_cat_ok', 'x': -7, 'y': -6},
                                   {'id': 'c2', 'archetype': 'inf_rev_cat_h', 'x': -4, 'y': -2},
                                   {'id': 'c3', 'archetype': 'inf_rev_cat_fut', 'x': -1, 'y': -2}]}
        _, out2, _, b2 = _run_build(work, 'rev_txd_cat', spec_cat)
        if b2 is None:
            problems.append('rev_txd_cat wrote no build.json: ' + out2[-300:])
        else:
            os.environ['INF_MAPRENDER_CACHE'] = cat_cache
            saved_mods = {k: sys.modules.get(k) for k in ('map_catalog', 'PIL')}
            sys.modules['map_catalog'] = None
            sys.modules['PIL'] = None
            try:
                g2 = map_gate.run(b2)
            finally:
                for k, v in saved_mods.items():
                    if v is None:
                        sys.modules.pop(k, None)
                    else:
                        sys.modules[k] = v
            chk2 = {c['check']: c for c in g2['checks']}
            tc2, tu2 = chk2.get('txd'), chk2.get('txd-unverified')
            if not g2.get('pass') or not tc2 or not tc2.get('ok'):
                problems.append('catalog fallback must PASS hard txd: pass=%s txd=%s' % (g2.get('pass'), tc2))
            if not tu2 or tu2.get('hard') is not False or tu2.get('ok') is not False:
                problems.append('newer-DLC txd must remain unverified (WARN): %s' % tu2)
            else:
                u2 = json.dumps(tu2.get('detail'))
                if 'inf_rev_cat_fut' not in u2 or 'v_rev_future_txd' not in u2:
                    problems.append('newer-DLC txd missing from txd-unverified: %s' % u2[:300])
                for good in ('inf_rev_cat_ok', 'v_rev_csv_txd', 'inf_rev_cat_h', '01234567'):
                    if good in u2:
                        problems.append('catalog_vanilla.csv / #<uint32> entry %s failed to resolve: %s' % (good, u2[:300]))
    finally:
        if old_cache is None:
            os.environ.pop('INF_MAPRENDER_CACHE', None)
        else:
            os.environ['INF_MAPRENDER_CACHE'] = old_cache
    return '; '.join(problems)


def test_txd_empty_ytyp_and_crash(work):
    """review fix 2 (0-archetype ytyp & crash handling): a .ytyp yielding 0 archetypes FAILS hard txd with
    'no archetypes read from <file>'; any exception inside _check_txd becomes hard FAIL 'txd check crashed: ...'."""
    td = os.path.join(work, 'rev_txd_edge')
    crash_wd = os.path.join(work, 'rev_txd_crash_world')
    os.makedirs(td, exist_ok=True)
    os.makedirs(os.path.join(crash_wd, 'files.txt'), exist_ok=True)   # directory named files.txt triggers OSError on open()
    wcsv = os.path.join(work, 'world.csv')
    crash_wcsv = os.path.join(crash_wd, 'world.csv')
    shutil.copy2(wcsv, crash_wcsv)
    problems = []

    # 1) 0-archetype .ytyp -> FAIL in hard txd naming the file
    empty_ytyp = _make_empty_ytyp(os.path.join(td, 'inf_rev_empty'), 'inf_rev_empty')
    box_ = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'}
    spec_emp = {'name': 'inf_rev_empty_build', 'world': [wcsv], 'vanilla': False,
                'archetypes': [empty_ytyp], 'declared': {'inf_selftest_box': box_},
                'placements': [{'id': 'e1', 'archetype': 'inf_selftest_box', 'x': -7, 'y': -6}]}
    rc, out, g, _ = _run_build(work, 'rev_txd_empty', spec_emp)
    if g is None:
        problems.append('rev_txd_empty wrote no gate.json: ' + out[-300:])
    else:
        tc = {c['check']: c for c in g['checks']}.get('txd')
        if rc == 0 or g.get('pass') or not tc or not tc.get('hard') or tc.get('ok'):
            problems.append('0-archetype .ytyp must hard FAIL txd: rc=%s txd=%s' % (rc, tc))
        elif 'no archetypes read from inf_rev_empty.ytyp' not in json.dumps(tc.get('detail')).lower():
            problems.append('0-archetype .ytyp detail must say "no archetypes read from inf_rev_empty.ytyp": %s' % tc)

    # 2) Exception inside _check_txd -> hard FAIL 'txd check crashed: ...', gate.json still written
    ext_ytyp = _make_ytyp(os.path.join(td, 'inf_rev_crash_p'), 'inf_rev_crash_p', 'srv_triggers_snap')
    spec_cr = {'name': 'inf_rev_crash', 'world': [crash_wcsv], 'vanilla': False,
               'archetypes': [ext_ytyp], 'placements': [{'id': 'c1', 'archetype': 'inf_rev_crash_p', 'x': -7, 'y': -6}]}
    rc2, out2, g2, _ = _run_build(work, 'rev_txd_crash', spec_cr)
    if g2 is None:
        problems.append('exception in txd check crashed run() and wrote no gate.json: ' + out2[-300:])
    else:
        chk2 = {c['check']: c for c in g2['checks']}
        tc2 = chk2.get('txd')
        if rc2 == 0 or g2.get('pass') or not tc2 or not tc2.get('hard') or tc2.get('ok'):
            problems.append('crashed txd check must return hard FAIL: rc=%s txd=%s' % (rc2, tc2))
        elif 'txd check crashed:' not in str(tc2.get('detail')):
            problems.append('crashed txd detail must start with "txd check crashed:": %s' % tc2)
        if not chk2.get('readback', {}).get('ok'):
            problems.append('other hard checks lost after txd crash: %s' % chk2.get('readback'))
    return '; '.join(problems)


def test_txd_no_stale_stream(work):
    """review fix 3: only this build's own inputs count as shipped; stale .ytd or .ytyp left in out/stream from
    an older run must neither satisfy a missing .ytd nor cause a false txd FAIL."""
    td = os.path.join(work, 'rev_stale_assets')
    os.makedirs(td, exist_ok=True)
    wcsv = os.path.join(work, 'world.csv')
    problems = []

    # 1) Stale .ytd left in out/stream must NOT mask a missing build-owned .ytd
    kit_a = _make_ytyp(os.path.join(td, 'inf_rev_sa'), 'inf_rev_sa', 'inf_rev_stale_shared')
    stale_dir1 = os.path.join(work, 'rev_stale_ytd', 'build', 'stream')
    os.makedirs(stale_dir1, exist_ok=True)
    open(os.path.join(stale_dir1, 'inf_rev_stale_shared.ytd'), 'wb').write(b'RSC7_STALE_YTD')
    spec1 = {'name': 'inf_rev_stale1', 'world': [wcsv], 'vanilla': False, 'archetypes': [kit_a],
             'placements': [{'id': 'a1', 'archetype': 'inf_rev_sa', 'x': -7, 'y': -6}]}
    rc1, out1, g1, _ = _run_build(work, 'rev_stale_ytd', spec1)
    if g1 is None:
        problems.append('rev_stale_ytd wrote no gate.json: ' + out1[-300:])
    else:
        tc1 = {c['check']: c for c in g1['checks']}.get('txd')
        if rc1 == 0 or g1.get('pass') or not tc1 or tc1.get('ok') or not tc1.get('hard'):
            problems.append('stale .ytd in out/stream falsely satisfied missing txd: rc=%s txd=%s' % (rc1, tc1))

    # 2) Stale corrupt .ytyp left in out/stream must NOT cause a false txd FAIL
    emb = _make_ytyp(os.path.join(td, 'inf_rev_sb'), 'inf_rev_sb', '')
    stale_dir2 = os.path.join(work, 'rev_stale_ytyp', 'build', 'stream')
    os.makedirs(stale_dir2, exist_ok=True)
    open(os.path.join(stale_dir2, 'inf_rev_stale_junk.ytyp'), 'wb').write(b'NOT_A_YTYP')
    spec2 = {'name': 'inf_rev_stale2', 'world': [wcsv], 'vanilla': False, 'archetypes': [emb],
             'placements': [{'id': 'b1', 'archetype': 'inf_rev_sb', 'x': -7, 'y': -6}]}
    rc2, out2, g2, _ = _run_build(work, 'rev_stale_ytyp', spec2)
    if g2 is None:
        problems.append('rev_stale_ytyp wrote no gate.json: ' + out2[-300:])
    else:
        tc2 = {c['check']: c for c in g2['checks']}.get('txd')
        if rc2 != 0 or not g2.get('pass') or not tc2 or not tc2.get('ok'):
            problems.append('stale .ytyp in out/stream caused false txd FAIL: rc=%s txd=%s' % (rc2, tc2))
    return '; '.join(problems)


def test_ytd_in_archetypes_names(work):
    """review fix 4: stems of .ytd files given in spec['archetypes'] enter new_names so hard `names` catches
    unprefixed dictionaries like prop_bench_01.ytd."""
    td = os.path.join(work, 'rev_names_assets')
    os.makedirs(td, exist_ok=True)
    wcsv = os.path.join(work, 'world.csv')
    emb = _make_ytyp(os.path.join(td, 'inf_rev_nm'), 'inf_rev_nm', '')
    bad_ytd = os.path.join(td, 'prop_bench_01.ytd')
    open(bad_ytd, 'wb').write(b'RSC7_UNPREFIXED_YTD')
    problems = []

    # 1) .ytd alongside .ytyp in spec['archetypes'] -> must FAIL hard names
    spec1 = {'name': 'inf_rev_names1', 'world': [wcsv], 'vanilla': False, 'archetypes': [emb, bad_ytd],
             'placements': [{'id': 'n1', 'archetype': 'inf_rev_nm', 'x': -7, 'y': -6}]}
    rc1, out1, g1, b1 = _run_build(work, 'rev_names_ytd', spec1)
    if g1 is None:
        return 'rev_names_ytd wrote no gate.json: ' + out1[-300:]
    nc1 = {c['check']: c for c in g1['checks']}.get('names')
    if rc1 == 0 or g1.get('pass') or not nc1 or nc1.get('ok') or not nc1.get('hard'):
        problems.append('unprefixed prop_bench_01.ytd in archetypes must FAIL hard names: rc=%s names=%s' % (rc1, nc1))
    elif 'prop_bench_01' not in json.dumps(nc1.get('detail')):
        problems.append('names fail detail omits prop_bench_01: %s' % nc1)
    if b1 and 'prop_bench_01' not in (b1.get('new_archetypes') or []):
        problems.append('prop_bench_01 missing from build.new_archetypes: %s' % b1.get('new_archetypes'))

    # 2) Only a .ytd in spec['archetypes'] (no .ytyp/.ydr to dump) -> must not crash dump, must FAIL names
    box_ = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'}
    spec2 = {'name': 'inf_rev_names2', 'world': [wcsv], 'vanilla': False, 'archetypes': [bad_ytd],
             'declared': {'inf_selftest_box': box_},
             'placements': [{'id': 'n2', 'archetype': 'inf_selftest_box', 'x': -7, 'y': -6}]}
    rc2, out2, g2, _ = _run_build(work, 'rev_names_ytd_only', spec2)
    if g2 is None:
        problems.append('ytd-only archetypes wrote no gate.json: ' + out2[-300:])
    else:
        nc2 = {c['check']: c for c in g2['checks']}.get('names')
        if rc2 == 0 or not nc2 or nc2.get('ok') or 'prop_bench_01' not in json.dumps(nc2.get('detail')):
            problems.append('ytd-only prop_bench_01.ytd must FAIL names: rc=%s names=%s' % (rc2, nc2))
    return '; '.join(problems)


def test_foliage_cache_rules(work):
    """review fix 5: _load_foliage only uses .cache.pkl when csv size > 20e6 and cache mtime >= csv mtime,
    and stages cache results in locals so a half-read cache falling back to CSV cannot leak or double rows."""
    import pickle
    import numpy as np
    sys.path.insert(0, HERE)
    import map_gate
    fd = os.path.join(work, 'rev_fol_cache')
    os.makedirs(fd, exist_ok=True)
    problems = []

    # 1) Small CSV (<= 20 MB) with fresh .cache.pkl -> must ignore cache and read CSV
    small_csv = os.path.join(fd, 'small.csv')
    with open(small_csv, 'w', encoding='utf-8') as fh:
        fh.write('X,ybn:st_real_small@FOLIAGE,0,0,10,1,1,11\n')
    small_cache = small_csv + '.cache.pkl'
    with open(small_cache, 'wb') as fh:
        pickle.dump({'v': mapkit.CACHE_VERSION,
                     'rows': {'X': [['X', 'ybn:st_stale_cache@FOLIAGE', '0', '0', '10', '1', '1', '11']]},
                     'T': ([], np.zeros(0, np.int32), np.zeros((0, 9), np.float32))}, fh)
    mt = os.path.getmtime(small_csv) + 2.0
    os.utime(small_cache, (mt, mt))
    w_small = mapkit.World([small_csv], region=(-10, -10, 10, 10))
    fnames, _, _, _, _ = map_gate._load_foliage([small_csv], w_small)
    if 'st_real_small' not in fnames or 'st_stale_cache' in fnames:
        problems.append('small CSV (<= 20 MB) used stale cache: fnames=%s' % fnames)

    # 2) Big CSV (> 20 MB) with half-broken .cache.pkl -> fallback to CSV must not leak or double rows
    h_ydr = mapkit.joaat('st_half_ydr')
    ent_csv = os.path.join(fd, 'ent.csv')
    with open(ent_csv, 'w', encoding='utf-8') as fh:
        fh.write('E,st_half_ymap,%d,0,0,10,0,0,0,1,1,1,100,32,-1,LODTYPES_DEPTH_ORPHANHD,0\n' % h_ydr)
    w_ent = mapkit.World([ent_csv], region=(-10, -10, 10, 10))
    big_csv = os.path.join(fd, 'big.csv')
    pad_line = b'Z,' + (b'0' * 1020) + b'\n'
    with open(big_csv, 'wb') as fh:
        fh.write(b'X,ydrcol:st_half_ydr@FOLIAGE,-0.5,-0.5,0,0.5,0.5,1\n')
        fh.write(b'T,ybn:st_half_tri@FOLIAGE,0,0,10.5,1,0,10.5,0,1,11.5\n')
        fh.write(pad_line * 20000)   # ~20.46 MB > 20e6
    big_cache = big_csv + '.cache.pkl'
    with open(big_cache, 'wb') as fh:
        pickle.dump({
            'v': mapkit.CACHE_VERSION,
            'rows': {'X': [['X', 'ybn:st_cache_leak@FOLIAGE', '0', '0', '10', '1', '1', '11'],
                           ['X', 'ydrcol:st_half_ydr@FOLIAGE', '-0.2', '-0.2', '0', '0.2', '0.2', '1']]},
            'T': (['ybn:st_half_tri@FOLIAGE', 'ybn:st_boom@FOLIAGE'],
                  np.array([0, 1], np.int32),
                  np.array([[0, 0, 10.5, 1, 0, 10.5, 0, 1, 11.5]], np.float32)),
        }, fh)
    mt2 = os.path.getmtime(big_csv) + 2.0
    os.utime(big_cache, (mt2, mt2))
    fnames2, _, _, ftnames2, ftris2 = map_gate._load_foliage([big_csv], w_ent)
    if 'st_cache_leak' in fnames2 or fnames2.count('st_half_ydr') != 1:
        problems.append('half-read cache leaked/doubled boxes: fnames=%s' % fnames2)
    if ftnames2.count('st_half_tri') != 1 or len(ftris2) != 1:
        problems.append('half-read cache doubled triangles: ftnames=%s len=%d' % (ftnames2, len(ftris2)))
    return '; '.join(problems)


def main_ai395_review(work):
    problems = []
    for name, fn in (('txd_severity', test_txd_severity), ('txd_catalog_formats', test_txd_catalog_formats),
                     ('txd_empty_ytyp_and_crash', test_txd_empty_ytyp_and_crash),
                     ('txd_no_stale_stream', test_txd_no_stale_stream),
                     ('ytd_in_archetypes_names', test_ytd_in_archetypes_names),
                     ('foliage_cache_rules', test_foliage_cache_rules)):
        try:
            p = fn(work)
        except Exception as ex:
            p = '%s: %s' % (type(ex).__name__, ex)
        print('%-4s selftest %s%s' % ('FAIL' if p else 'ok', name, (': ' + p) if p else ''))
        if p:
            problems.append(name)
    return 1 if problems else 0


# ---------------------------------------------------------------- review2 fixes

def _make_ytyp_no_xml(xml_dir, bin_dir, name, txd):
    """Compile a minimal CBaseArchetypeDef .ytyp into bin_dir while keeping its .ytyp.xml in a separate xml_dir,
    so no sibling .ytyp.xml sits beside the binary .ytyp (matches real kit models)."""
    os.makedirs(xml_dir, exist_ok=True)
    os.makedirs(bin_dir, exist_ok=True)
    txd_tag = ('<textureDictionary>%s</textureDictionary>' % txd) if txd else '<textureDictionary />'
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<CMapTypes>\n <extensions />\n <archetypes>\n'
           '  <Item type="CBaseArchetypeDef">\n   <lodDist value="100" />\n   <flags value="32" />\n'
           '   <specialAttribute value="0" />\n   <bbMin x="-0.5" y="-0.5" z="0" />\n   <bbMax x="0.5" y="0.5" z="1" />\n'
           '   <bsCentre x="0" y="0" z="0.5" />\n   <bsRadius value="0.866" />\n   <hdTextureDist value="100" />\n'
           '   <name>%s</name>\n   %s\n   <clipDictionary />\n   <drawableDictionary />\n   <physicsDictionary />\n'
           '   <assetType>ASSET_TYPE_DRAWABLE</assetType>\n   <assetName>%s</assetName>\n   <extensions />\n'
           '  </Item>\n </archetypes>\n <name>%s</name>\n <dependencies />\n'
           ' <compositeEntityTypes itemType="CCompositeEntityType" />\n</CMapTypes>\n') % (name, txd_tag, name, name)
    xp = os.path.join(xml_dir, name + '.ytyp.xml')
    bp = os.path.join(bin_dir, name + '.ytyp')
    open(xp, 'w', encoding='utf-8').write(xml)
    mapkit.xml2bin(xp, bp)
    return bp


def test_snapshot_ytd_listing_and_pull(work):
    """review2 fix 1: map_snapshot lists .ytd in files.txt (LIST_EXT) without adding it to MAP_EXT or pulling
    any .ytd; other pulled files are identical to the same listing without .ytd lines."""
    sys.path.insert(0, HERE)
    import map_snapshot
    problems = []
    if not hasattr(map_snapshot, 'LIST_EXT') or 'ytd' not in map_snapshot.LIST_EXT:
        problems.append('map_snapshot.LIST_EXT missing ytd')
    if 'ytd' in map_snapshot.MAP_EXT:
        problems.append('map_snapshot.MAP_EXT must not include ytd')
    if not hasattr(map_snapshot, 'select_pull'):
        return '; '.join(problems + ['map_snapshot.select_pull missing'])
    ensure_lines = [
        'ensure [MAP]',
        'ensure inf_kiosk',
        'ensure inf_other_pack',
        'ensure inf_txd_only',
        'stop inf_stopped_map',
    ]
    listing_base = [
        'M ./[local]/[MAP]/inf_live_map/fxmanifest.lua',
        'M ./[local]/inf_kiosk/fxmanifest.lua',
        'M ./[local]/inf_other_pack/fxmanifest.lua',
        'M ./[local]/inf_txd_only/fxmanifest.lua',
        'M ./[local]/[MAP]/inf_stopped_map/fxmanifest.lua',
        'F 100 ./[local]/[MAP]/inf_live_map/stream/a.ymap',
        'F 200 ./[local]/[MAP]/inf_live_map/stream/a.ybn',
        'F 300 ./[local]/[MAP]/inf_live_map/stream/a.ytyp',
        'F 400 ./[local]/[MAP]/inf_live_map/stream/a.ydr',
        'F 500 ./[local]/inf_kiosk/stream/kiosk.ydr',
        'F 600 ./[local]/inf_other_pack/stream/other.ydr',
        'F 700 ./[local]/[MAP]/inf_stopped_map/stream/s.ymap',
        'F 800 ./[local]/[MAP]/inf_stopped_map/stream/s.ydr',
    ]
    ytd_lines = [
        'F 1024 ./[local]/[MAP]/inf_live_map/stream/inf_live_map_txd.ytd',
        'F 2048 ./[local]/inf_kiosk/stream/inf_kiosk_txd.ytd',
        'F 3072 ./[local]/inf_other_pack/stream/inf_other_txd.ytd',
        'F 4096 ./[local]/inf_txd_only/stream/inf_txd_only.ytd',
        'F 5120 ./[local]/[MAP]/inf_stopped_map/stream/inf_stopped_txd.ytd',
    ]
    map_snapshot.PROP_PACKS = {'inf_kiosk'}   # kit: prop packs come from INF_PROP_PACKS; this case declares one
    res1, files1, owner1 = map_snapshot.live_resources(ensure_lines, listing_base + ytd_lines)
    res0, _, owner0 = map_snapshot.live_resources(ensure_lines, listing_base)
    pull1 = map_snapshot.select_pull(res1, owner1)
    pull0 = map_snapshot.select_pull(res0, owner0)
    for ln in ytd_lines:
        yp = ln.split(' ', 2)[2]
        if yp not in files1 or yp not in owner1:
            problems.append('ytd line missing from live_resources listing: %s' % yp)
    pulled_ytds = [p for p in pull1 if p.lower().endswith('.ytd')]
    if pulled_ytds:
        problems.append('select_pull must never pull .ytd files, got: %s' % pulled_ytds)
    if pull1 != pull0:
        problems.append('pulled files changed when .ytd lines added: with=%s without=%s' % (pull1, pull0))
    want = sorted([
        './[local]/[MAP]/inf_live_map/stream/a.ymap',
        './[local]/[MAP]/inf_live_map/stream/a.ybn',
        './[local]/[MAP]/inf_live_map/stream/a.ytyp',
        './[local]/[MAP]/inf_live_map/stream/a.ydr',
        './[local]/inf_kiosk/stream/kiosk.ydr',
    ])
    if pull1 != want:
        problems.append('unexpected pull selection: got=%s want=%s' % (pull1, want))
    by_name = {r['name']: r for r in res1}
    if not by_name.get('inf_txd_only', {}).get('live') or by_name['inf_txd_only']['counts'].get('ytd') != 1:
        problems.append('inf_txd_only should be live with ytd count 1, got %s' % by_name.get('inf_txd_only'))
    if by_name.get('inf_stopped_map', {}).get('live') is not False:
        problems.append('inf_stopped_map must stay not live, got %s' % by_name.get('inf_stopped_map'))
    return '; '.join(problems)


def test_txd_hash_only_with_ytd_inventory(work):
    """review2 fix 2 (new snapshot ytd_listed=true): hash-only textureDictionary (no sibling .ytyp.xml)
    hard-FAILs when absent from build inputs, live snapshot resources and base-game catalog; resolves when listed
    in a live resource; ignores .ytd listed only in a stopped resource."""
    xdir = os.path.join(work, 'rev2_xml_tmp')
    bdir = os.path.join(work, 'rev2_bin_noxml')
    snap_new = os.path.join(work, 'rev2_snap_new')
    empty_cache = os.path.join(work, 'rev2_empty_cache')
    for d in (xdir, bdir, snap_new, empty_cache):
        os.makedirs(d, exist_ok=True)
    wcsv = os.path.join(snap_new, 'world.csv')
    shutil.copy2(os.path.join(work, 'world.csv'), wcsv)
    json.dump({
        'taken_utc': '2026-12-04T0000Z',
        'ytd_listed': True,
        'live_resources': [
            {'name': 'inf_live_pack', 'res': './[local]/[MAP]/inf_live_pack', 'why': 'ensure inf_live_pack',
             'counts': {'ymap': 1, 'ytd': 1}, 'mb': 0.1},
        ],
        'live_ytd_resources': ['./[local]/[MAP]/inf_live_pack', './[local]/inf_txd_pack'],
    }, open(os.path.join(snap_new, 'manifest.json'), 'w', encoding='utf-8'))
    open(os.path.join(snap_new, 'files.txt'), 'w', encoding='utf-8').write(
        'M ./[local]/[MAP]/inf_live_pack/fxmanifest.lua\n'
        'M ./[local]/inf_txd_pack/fxmanifest.lua\n'
        'M ./[local]/[MAP]/inf_stopped_pack/fxmanifest.lua\n'
        'F 100 ./[local]/[MAP]/inf_live_pack/stream/a.ymap\n'
        'F 1024 ./[local]/[MAP]/inf_live_pack/stream/inf_r2_live_txd.ytd\n'
        'F 1024 ./[local]/inf_txd_pack/stream/inf_r2_txdonly.ytd\n'
        'F 1024 ./[local]/[MAP]/inf_stopped_pack/stream/inf_r2_stopped_txd.ytd\n'
    )
    problems = []
    old_cache = os.environ.get('INF_MAPRENDER_CACHE')
    os.environ['INF_MAPRENDER_CACHE'] = empty_cache
    try:
        # 1) P1: hash-only (no .ytyp.xml) missing everywhere -> hard FAIL txd with exact message, no txd-unverified
        miss_yp = _make_ytyp_no_xml(xdir, bdir, 'inf_r2_miss', 'inf_r2_forgotten_txd')
        spec1 = {'name': 'inf_r2_miss_b', 'world': [wcsv], 'vanilla': False, 'archetypes': [miss_yp],
                 'placements': [{'id': 'm1', 'archetype': 'inf_r2_miss', 'x': -7, 'y': -6}]}
        rc1, out1, g1, _ = _run_build(work, 'rev2_hash_miss', spec1)
        if g1 is None:
            return 'rev2_hash_miss wrote no gate.json: ' + out1[-300:]
        chk1 = {c['check']: c for c in g1['checks']}
        tc1 = chk1.get('txd')
        h_miss = 'hash_%08X' % mapkit.joaat('inf_r2_forgotten_txd')
        want_msg1 = 'textureDictionary %s of inf_r2_miss not found in build inputs, live snapshot or base-game catalog; ship the .ytd with the archetypes' % h_miss
        if rc1 == 0 or g1.get('pass') or not tc1 or not tc1.get('hard') or tc1.get('ok'):
            problems.append('hash-only missing txd with ytd_listed must hard FAIL: rc=%s txd=%s unv=%s' % (rc1, tc1, chk1.get('txd-unverified')))
        elif want_msg1 not in json.dumps(tc1.get('detail')):
            problems.append('hash-only missing txd message mismatch: got=%s want=%s' % (tc1.get('detail'), want_msg1))
        if 'txd-unverified' in chk1:
            problems.append('hash-only missing txd with ytd_listed must not emit txd-unverified: %s' % chk1['txd-unverified'])

        # 2) Hash-only resolved by live snapshot .ytd listing (both map resource and ytd-only resource) -> PASS
        live_yp = _make_ytyp_no_xml(xdir, bdir, 'inf_r2_live', 'inf_r2_live_txd')
        txdo_yp = _make_ytyp_no_xml(xdir, bdir, 'inf_r2_txdo', 'inf_r2_txdonly')
        spec2 = {'name': 'inf_r2_live_b', 'world': [wcsv], 'vanilla': False, 'archetypes': [live_yp, txdo_yp],
                 'placements': [{'id': 'l1', 'archetype': 'inf_r2_live', 'x': -7, 'y': -6},
                                {'id': 'l2', 'archetype': 'inf_r2_txdo', 'x': -4, 'y': -2}]}
        rc2, out2, g2, _ = _run_build(work, 'rev2_hash_live', spec2)
        if g2 is None:
            problems.append('rev2_hash_live wrote no gate.json: ' + out2[-300:])
        else:
            chk2 = {c['check']: c for c in g2['checks']}
            tc2 = chk2.get('txd')
            if rc2 != 0 or not g2.get('pass') or not tc2 or not tc2.get('ok') or 'txd-unverified' in chk2:
                problems.append('live snapshot ytd must resolve hash-only txd cleanly: rc=%s txd=%s unv=%s' % (
                    rc2, tc2, chk2.get('txd-unverified')))

        # 3) .ytd listed ONLY in a STOPPED resource -> NOT present -> hard FAIL txd
        stop_yp = _make_ytyp_no_xml(xdir, bdir, 'inf_r2_stop', 'inf_r2_stopped_txd')
        spec3 = {'name': 'inf_r2_stop_b', 'world': [wcsv], 'vanilla': False, 'archetypes': [stop_yp],
                 'placements': [{'id': 's1', 'archetype': 'inf_r2_stop', 'x': -7, 'y': -6}]}
        rc3, out3, g3, _ = _run_build(work, 'rev2_hash_stopped', spec3)
        if g3 is None:
            problems.append('rev2_hash_stopped wrote no gate.json: ' + out3[-300:])
        else:
            chk3 = {c['check']: c for c in g3['checks']}
            tc3 = chk3.get('txd')
            h_stop = 'hash_%08X' % mapkit.joaat('inf_r2_stopped_txd')
            if rc3 == 0 or g3.get('pass') or not tc3 or not tc3.get('hard') or tc3.get('ok'):
                problems.append('stopped-resource ytd must NOT count as present: rc=%s txd=%s' % (rc3, tc3))
            elif h_stop not in json.dumps(tc3.get('detail')) or 'inf_r2_stop' not in json.dumps(tc3.get('detail')):
                problems.append('stopped-resource fail omits hash/archetype: %s' % tc3)

        # 4) Named build-owned prefix missing with ytd_listed -> hard FAIL with exact message
        pref_dir = os.path.join(work, 'rev2_pref_xml')
        os.makedirs(pref_dir, exist_ok=True)
        pref_yp = _make_ytyp(os.path.join(pref_dir, 'inf_r2_pref'), 'inf_r2_pref', 'inf_r2_pref_miss')
        spec4 = {'name': 'inf_r2_pref_b', 'world': [wcsv], 'vanilla': False, 'archetypes': [pref_yp],
                 'placements': [{'id': 'p1', 'archetype': 'inf_r2_pref', 'x': -7, 'y': -6}]}
        rc4, out4, g4, _ = _run_build(work, 'rev2_pref_new', spec4)
        if g4 is None:
            problems.append('rev2_pref_new wrote no gate.json: ' + out4[-300:])
        else:
            tc4 = {c['check']: c for c in g4['checks']}.get('txd')
            want_msg4 = 'textureDictionary inf_r2_pref_miss of inf_r2_pref not found in build inputs, live snapshot or base-game catalog; ship the .ytd with the archetypes'
            if rc4 == 0 or g4.get('pass') or not tc4 or not tc4.get('hard') or tc4.get('ok'):
                problems.append('named prefix missing with ytd_listed must hard FAIL: rc=%s txd=%s' % (rc4, tc4))
            elif want_msg4 not in json.dumps(tc4.get('detail')):
                problems.append('named prefix fail message mismatch: got=%s want=%s' % (tc4.get('detail'), want_msg4))
    finally:
        if old_cache is None:
            os.environ.pop('INF_MAPRENDER_CACHE', None)
        else:
            os.environ['INF_MAPRENDER_CACHE'] = old_cache
    return '; '.join(problems)


def test_txd_old_snapshot_rules(work):
    """review2 fix 2 (old snapshot without ytd_listed): prefix-only matches and unnamed hashes go to soft
    txd-unverified saying 'snapshot predates ytd listing, take a new snapshot'; own_hashes matches stay hard FAIL."""
    xdir = os.path.join(work, 'rev2_old_xml_tmp')
    bdir = os.path.join(work, 'rev2_old_noxml')
    pdir = os.path.join(work, 'rev2_old_withxml')
    snap_old = os.path.join(work, 'rev2_snap_old')
    empty_cache = os.path.join(work, 'rev2_empty_cache')
    for d in (xdir, bdir, pdir, snap_old, empty_cache):
        os.makedirs(d, exist_ok=True)
    wcsv = os.path.join(snap_old, 'world.csv')
    shutil.copy2(os.path.join(work, 'world.csv'), wcsv)
    json.dump({
        'taken_utc': '2026-12-01T2212Z',
        'live_resources': [{'name': 'inf_old_map', 'res': './[local]/inf_old_map', 'why': 'ensure inf_old_map',
                            'counts': {'ymap': 1}, 'mb': 0.1}],
    }, open(os.path.join(snap_old, 'manifest.json'), 'w', encoding='utf-8'))
    open(os.path.join(snap_old, 'files.txt'), 'w', encoding='utf-8').write(
        'M ./[local]/inf_old_map/fxmanifest.lua\n'
        'F 100 ./[local]/inf_old_map/stream/a.ymap\n'
    )
    problems = []
    old_cache = os.environ.get('INF_MAPRENDER_CACHE')
    os.environ['INF_MAPRENDER_CACHE'] = empty_cache
    try:
        # 1) Old snapshot: prefix-only + unnamed hash -> hard txd PASS + soft txd-unverified with predates notice
        pref_yp = _make_ytyp(os.path.join(pdir, 'inf_r2_old_pref'), 'inf_r2_old_pref', 'inf_r2_other_live_txd')
        hash_yp = _make_ytyp_no_xml(xdir, bdir, 'inf_r2_old_hash', 'inf_r2_other_unnamed')
        spec1 = {'name': 'inf_r2_old_soft', 'world': [wcsv], 'vanilla': False, 'archetypes': [pref_yp, hash_yp],
                 'placements': [{'id': 'o1', 'archetype': 'inf_r2_old_pref', 'x': -7, 'y': -6},
                                {'id': 'o2', 'archetype': 'inf_r2_old_hash', 'x': -4, 'y': -2}]}
        rc1, out1, g1, _ = _run_build(work, 'rev2_old_soft', spec1)
        if g1 is None:
            return 'rev2_old_soft wrote no gate.json: ' + out1[-300:]
        chk1 = {c['check']: c for c in g1['checks']}
        tc1, tu1 = chk1.get('txd'), chk1.get('txd-unverified')
        if rc1 != 0 or not g1.get('pass') or not tc1 or not tc1.get('hard') or not tc1.get('ok'):
            problems.append('old snapshot prefix-only/unnamed must PASS hard txd: rc=%s txd=%s' % (rc1, tc1))
        if not tu1 or tu1.get('hard') is not False or tu1.get('ok') is not False:
            problems.append('old snapshot prefix-only/unnamed must emit soft txd-unverified: %s' % tu1)
        else:
            ud = json.dumps(tu1.get('detail'))
            h_un = 'hash_%08X' % mapkit.joaat('inf_r2_other_unnamed')
            for tok in ('inf_r2_old_pref', 'inf_r2_other_live_txd', 'inf_r2_old_hash', h_un,
                        'snapshot predates ytd listing, take a new snapshot'):
                if tok not in ud:
                    problems.append('old snapshot txd-unverified omits %r: %s' % (tok, ud[:400]))

        # 2) Old snapshot: match of build's own name (own_hashes) -> MUST stay hard FAIL
        own_a = _make_ytyp(os.path.join(pdir, 'inf_r2_old_own_a'), 'inf_r2_old_own_a', 'inf_r2_old_own_b')
        own_b = _make_ytyp(os.path.join(pdir, 'inf_r2_old_own_b'), 'inf_r2_old_own_b', '')
        spec2 = {'name': 'inf_r2_old_own', 'world': [wcsv], 'vanilla': False, 'archetypes': [own_a, own_b],
                 'placements': [{'id': 'w1', 'archetype': 'inf_r2_old_own_a', 'x': -7, 'y': -6},
                                {'id': 'w2', 'archetype': 'inf_r2_old_own_b', 'x': -4, 'y': -2}]}
        rc2, out2, g2, _ = _run_build(work, 'rev2_old_own', spec2)
        if g2 is None:
            problems.append('rev2_old_own wrote no gate.json: ' + out2[-300:])
        else:
            chk2 = {c['check']: c for c in g2['checks']}
            tc2 = chk2.get('txd')
            if rc2 == 0 or g2.get('pass') or not tc2 or not tc2.get('hard') or tc2.get('ok'):
                problems.append('old snapshot own_hashes match must stay hard FAIL: rc=%s txd=%s' % (rc2, tc2))
            elif 'inf_r2_old_own_b' not in json.dumps(tc2.get('detail')) or 'inf_r2_old_own_a' not in json.dumps(tc2.get('detail')):
                problems.append('old snapshot own_hashes fail omits names: %s' % tc2)
            if 'txd-unverified' in chk2:
                problems.append('old snapshot own_hashes match must not emit txd-unverified: %s' % chk2['txd-unverified'])
    finally:
        if old_cache is None:
            os.environ.pop('INF_MAPRENDER_CACHE', None)
        else:
            os.environ['INF_MAPRENDER_CACHE'] = old_cache
    return '; '.join(problems)


def test_txd_missing_spec_ytyp(work):
    """review2 fix 3: a spec .ytyp input that does not exist at gate time must hard FAIL txd with
    'archetype file missing: <path>', not silently skip."""
    import copy
    sys.path.insert(0, HERE)
    import map_gate
    wcsv = os.path.join(work, 'world.csv')
    td = os.path.join(work, 'rev2_miss_ytyp_assets')
    os.makedirs(td, exist_ok=True)
    problems = []

    # 1) Only spec .ytyp input is missing -> hard FAIL txd (not silent empty return)
    box_ = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'}
    spec1 = {'name': 'inf_r2_miss_base', 'world': [wcsv], 'vanilla': False,
             'declared': {'inf_selftest_box': box_},
             'placements': [{'id': 'b1', 'archetype': 'inf_selftest_box', 'x': -7, 'y': -6}]}
    _, out1, _, b1 = _run_build(work, 'rev2_miss_ytyp_only', spec1)
    if b1 is None:
        return 'rev2_miss_ytyp_only wrote no build.json: ' + out1[-300:]
    ghost = os.path.join(work, 'no_such_dir', 'inf_r2_ghost.ytyp')
    b1_mut = copy.deepcopy(b1)
    b1_mut['spec']['archetypes'] = [ghost]
    g1 = map_gate.run(b1_mut)
    tc1 = {c['check']: c for c in g1['checks']}.get('txd')
    if g1.get('pass') or not tc1 or not tc1.get('hard') or tc1.get('ok'):
        problems.append('missing-only spec .ytyp must hard FAIL txd: pass=%s txd=%s' % (g1.get('pass'), tc1))
    elif ('archetype file missing: ' + ghost) not in (tc1.get('detail') if isinstance(tc1.get('detail'), list) else [str(tc1.get('detail'))]):
        problems.append('missing-only spec .ytyp wrong detail: %s' % tc1)

    # 2) Mix of one valid .ytyp and one missing .ytyp -> still hard FAIL naming the missing path
    real_yp = _make_ytyp(os.path.join(td, 'inf_r2_real_ok'), 'inf_r2_real_ok', '')
    spec2 = {'name': 'inf_r2_miss_mix', 'world': [wcsv], 'vanilla': False, 'archetypes': [real_yp],
             'placements': [{'id': 'r1', 'archetype': 'inf_r2_real_ok', 'x': -7, 'y': -6}]}
    _, out2, _, b2 = _run_build(work, 'rev2_miss_ytyp_mix', spec2)
    if b2 is None:
        problems.append('rev2_miss_ytyp_mix wrote no build.json: ' + out2[-300:])
    else:
        b2_mut = copy.deepcopy(b2)
        b2_mut['spec']['archetypes'] = list(b2_mut['spec'].get('archetypes', [])) + [ghost]
        g2 = map_gate.run(b2_mut)
        tc2 = {c['check']: c for c in g2['checks']}.get('txd')
        if g2.get('pass') or not tc2 or not tc2.get('hard') or tc2.get('ok'):
            problems.append('mixed valid+missing spec .ytyp must hard FAIL txd: pass=%s txd=%s' % (g2.get('pass'), tc2))
        elif ('archetype file missing: ' + ghost) not in (tc2.get('detail') if isinstance(tc2.get('detail'), list) else [str(tc2.get('detail'))]):
            problems.append('mixed spec .ytyp wrong detail: %s' % tc2)
    return '; '.join(problems)


def main_ai395_review2(work):
    problems = []
    for name, fn in (('snapshot_ytd_listing_and_pull', test_snapshot_ytd_listing_and_pull),
                     ('txd_hash_only_with_ytd_inventory', test_txd_hash_only_with_ytd_inventory),
                     ('txd_old_snapshot_rules', test_txd_old_snapshot_rules),
                     ('txd_missing_spec_ytyp', test_txd_missing_spec_ytyp)):
        try:
            p = fn(work)
        except Exception as ex:
            p = '%s: %s' % (type(ex).__name__, ex)
        print('%-4s selftest %s%s' % ('FAIL' if p else 'ok', name, (': ' + p) if p else ''))
        if p:
            problems.append(name)
    return 1 if problems else 0

# ---------------------------------------------------------------- carried over

def test_own_model_same_name(work):
    """a build's own .ydr with the same name as a model already in the world (world.models holds numpy arrays)
    crashed map_gate.run with 'numpy.ndarray' object has no attribute 'append'; the build's own triangles must win.
    world.csv already models inf_selftest_box as a 1 m cube, which hits the wall at x 3..3.4; the build's own copy is
    one small triangle 40 m above its origin, so only an own-model-wins gate passes the piece at the wall."""
    import copy
    sys.path.insert(0, HERE)
    import map_gate
    box_ = {'bbmin': [-0.5, -0.5, 0], 'bbmax': [0.5, 0.5, 1.0], 'note': 'selftest'}
    spec = {'name': 'inf_st_own441', 'world': [os.path.join(work, 'world.csv')], 'vanilla': False,
            'declared': {'inf_selftest_box': box_},
            'placements': [{'id': 'atwall', 'archetype': 'inf_selftest_box', 'x': 3.2, 'y': 0, 'z': 10.0}]}
    _, out, g0, b = _run_build(work, 'own441', spec)
    if b is None or g0 is None:
        return 'own441 wrote no build.json/gate.json: ' + out[-300:]
    st0 = {e['id']: e['status'] for e in g0['entities']}
    if st0 != {'atwall': 'fail'}:
        return 'snapshot cube at the wall must fail first, got %s' % st0
    acsv = os.path.join(work, 'own441', 'own_archetypes.csv')
    with open(acsv, 'w', encoding='utf-8') as fh:
        fh.write('T,ydr:inf_selftest_box,0,0,40,0.2,0,40,0,0.2,40' + chr(10))
    bm = copy.deepcopy(b)
    bm['archetypes_csv'] = acsv
    g = map_gate.run(bm)
    st = {e['id']: e['status'] for e in g['entities']}
    if st != {'atwall': 'ok'}:
        od = json.dumps({c['check']: c.get('detail') for c in g['checks'] if not c.get('ok')})
        return 'build own model must replace the world cube: statuses %s, failing %s' % (st, od[:300])
    return ''


def test_vox_noise():
    """a model face at z 0 sampled as a + u(b-a) + v(c-a) lands at -2.8e-17, and floor(z / 0.3) put it in voxel -1,
    which holds the ground 0.16 m under an attached piece (no ground band): tool walls on a bay floor failed `overlap`
    with the ground mesh. Voxel keys must not move on float noise; a real point 1 mm below 0 must still be -1."""
    import numpy as np
    t = np.array([[[0, 0, 0.5], [1.3, 0, 0], [0, 1.7, 0]]], float)
    k = mapkit.vox_keys(mapkit.sample_points(t, 0.15), 0.3)
    if k[:, 2].min() != 0:
        return 'face at z 0 gave voxel z %d (float noise)' % k[:, 2].min()
    if mapkit.vox_keys(np.array([[0.0, 0.0, -0.001]]), 0.3)[0, 2] != -1:
        return 'a point 1 mm below 0 must stay in voxel -1'
    return ''


def main_ai441(work):
    p = ''
    try:
        p = test_own_model_same_name(work)
    except Exception as ex:
        p = '%s: %s' % (type(ex).__name__, ex)
    print('%-4s selftest own_model_same_name%s' % ('FAIL' if p else 'ok', (': ' + p) if p else ''))
    try:
        q = test_vox_noise()
    except Exception as ex:
        q = '%s: %s' % (type(ex).__name__, ex)
    print('%-4s selftest vox_noise%s' % ('FAIL' if q else 'ok', (': ' + q) if q else ''))
    return 1 if p or q else 0



if __name__ == '__main__':
    tmp = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix='mapselftest_')
    try:
        rc = main(tmp)
        if rc == 0:
            rc = main_ai360(tmp)
            if rc == 0:
                rc = main_ai395(tmp)
            if rc == 0:  # catalogue hides DLC packs newer than the server's game build 3095 (mp2023_02)
                from map_catalog import newer_dlc
                ok478 = all(newer_dlc(p) for p in ('mp2023_03', 'mp2024_01', 'mp2025_02_g9ec', 'patch2026_01')) and \
                    not any(newer_dlc(p) for p in ('mp2023_02', 'mp2023_02_g9ec', 'mp2023_01', 'patchday27ng', 'mpheist4', ''))
                print(('ok  ' if ok478 else 'FAIL') + ' selftest catalog_newer_dlc')
                rc = 0 if ok478 else 1
            if rc == 0:
                rc = main_ai395_gate(tmp)
            if rc == 0:
                rc = main_ai395_review(tmp)
            if rc == 0:
                rc = main_ai395_review2(tmp)
            if rc == 0:
                rc = main_ai441(tmp)
            print(SUMMARY[0] + ', ref cases ok, ref cases ok' if rc == 0 else 'FAIL map pipeline selftest: ref/ref cases')
    finally:
        if len(sys.argv) <= 1:
            shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(rc)
