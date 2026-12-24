"""Self-test for MapKit.cs .yft fragment and SLOD .ydd drawable-dictionary readers (ref item 3).

    python -I readers_selftest.py [work dir] [--baseline <old.csv>]

Tests real snapshot files from <WORK_DIR>/map-snapshot/2026-12-02T0524Z/files (override with EZ_SNAP_FILES):
1. yft_streetlight: prop_streetlight_01.yft emits D, T(ydr:), T(ydrcol:), X(ydrcol:) inside archetype bbox and
   mapkit.World places it as triangles instead of a box.
2. yft_bones_and_bounds: bone-transformed meshes (prop_railway_barrier_02, prop_barebulb_01) and fragment bounds
   (prop_ind_light_05 BoundGeometry not double-transformed, prop_barebulb_01 BoundBox transformed cleanly) stay inside
   their v_traffic_lights.ytyp archetype bboxes.
3. ydd_slod_prisonyard: SLOD .ydd drawables emit D and T(ydr:) keyed by real archetype name so joaat(name) matches
   cs6_04.ymap and cs6_lod.ymap E rows in unmodified mapkit.World.
4. ydd_other_resources: ez_godsign and ez_pdm SLOD .ydd files emit all drawables with >0 triangles.
5. legacy_formats: existing .ydr (incl. BoundBox-bearing .ydr), .ybn, .ymap, .ytyp dump cleanly (and byte-identical
   when --baseline <csv> is supplied).
"""
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402

SNAP_FILES = os.environ.get('EZ_SNAP_FILES', (os.environ.get('EZ_SNAPSHOT_ROOT') or os.path.expanduser('~/map-kit-data/map-snapshot')).replace(os.sep, '/').rstrip('/') + '/2026-12-02T0524Z/files')
ROAD = SNAP_FILES + '/[local]/[core]/[studio]/ez_cdn_road/stream'
PRISON = SNAP_FILES + '/[local]/ez_map_prisonyard/stream'
GODSIGN = SNAP_FILES + '/[local]/[core]/[studio]/ez_godsign/stream/vanilla_cut'
PDM = SNAP_FILES + '/[local]/[core]/[studio]/ez_pdm/stream/game'
LEGACY_FILES = [
    ROAD + '/prop_chall_lamp_01.ydr',
    SNAP_FILES + '/[local]/map_center/stream/prop_parking_sign_06.ydr',
    SNAP_FILES + '/[local]/myserver_props_a/stream/myserver_prop_a.ydr',
    PRISON + '/cs6_04_0.ybn',
    PRISON + '/cs6_04.ymap',
    ROAD + '/v_traffic_lights.ytyp',
]


def _tri_bounds(t_rows, prefix):
    pts = []
    for p in t_rows:
        if p[1] == prefix or p[1].startswith(prefix + '@'):
            pts.append([float(v) for v in p[2:11]])
    if not pts:
        return 0, None, None
    arr = np.array(pts, float).reshape(-1, 3)
    return len(pts), arr.min(0), arr.max(0)


def _box_bounds(x_rows, prefix):
    pts = []
    for p in x_rows:
        if p[1] == prefix or p[1].startswith(prefix + '@'):
            pts.append([float(v) for v in p[2:5]])
            pts.append([float(v) for v in p[5:8]])
    if not pts:
        return 0, None, None
    arr = np.array(pts, float)
    return len(pts) // 2, arr.min(0), arr.max(0)


def _outside_margin(lo, hi, bbmin, bbmax):
    return float(max(np.max(np.array(bbmin) - lo), np.max(hi - np.array(bbmax)), 0.0))


def test_yft_streetlight(work):
    csv = os.path.join(work, 'yft_streetlight.csv')
    mapkit.dump([ROAD + '/v_traffic_lights.ytyp', ROAD + '/bkr_id1_33_critical_0.ymap', ROAD + '/prop_streetlight_01.yft'], csv)
    rows = mapkit.read_rows([csv])
    arcs = mapkit.archetypes_from_rows(rows, 'test')
    a = arcs[mapkit.joaat('prop_streetlight_01')]
    d_names = {p[1] for p in rows.get('D', [])}
    if 'prop_streetlight_01' not in d_names:
        return 'missing D row for prop_streetlight_01'
    nt, lo, hi = _tri_bounds(rows.get('T', []), 'ydr:prop_streetlight_01')
    if nt == 0:
        return 'prop_streetlight_01 emitted 0 visible triangles'
    err = _outside_margin(lo, hi, a['bbmin'], a['bbmax'])
    if err > 0.05:
        return 'prop_streetlight_01 visible tris outside archetype bbox by %.3f m' % err
    nct, clo, chi = _tri_bounds(rows.get('T', []), 'ydrcol:prop_streetlight_01')
    ncx, xlo, xhi = _box_bounds(rows.get('X', []), 'ydrcol:prop_streetlight_01')
    if nct == 0 or ncx == 0:
        return 'expected both T and X ydrcol rows for prop_streetlight_01, got T=%d X=%d' % (nct, ncx)
    for lbl, rlo, rhi in (('col-tri', clo, chi), ('col-box', xlo, xhi)):
        cerr = _outside_margin(rlo, rhi, a['bbmin'], a['bbmax'])
        if cerr > 0.15:
            return 'prop_streetlight_01 %s outside archetype bbox by %.3f m' % (lbl, cerr)
    w = mapkit.World([csv])
    if 'prop_streetlight_01' not in w.models:
        return 'World.models missing prop_streetlight_01'
    if w.placed.get('prop_streetlight_01', 0) == 0:
        return 'World did not place prop_streetlight_01 entities as meshes'
    if len(w.coll) == 0:
        return 'World dropped prop_streetlight_01 collision (check @NONE flags)'
    if any(o == 'box:prop_streetlight_01' for o in w.box_owner):
        return 'prop_streetlight_01 still emitted as box in World.box_owner'
    return ''


def test_yft_bones_and_bounds(work):
    csv = os.path.join(work, 'yft_bones.csv')
    names = ['prop_railway_barrier_02', 'prop_barebulb_01', 'prop_ind_light_05']
    files = [ROAD + '/v_traffic_lights.ytyp'] + [ROAD + '/' + n + '.yft' for n in names]
    mapkit.dump(files, csv)
    rows = mapkit.read_rows([csv])
    arcs = mapkit.archetypes_from_rows(rows, 'test')
    for n in names:
        a = arcs[mapkit.joaat(n)]
        nt, lo, hi = _tri_bounds(rows.get('T', []), 'ydr:' + n)
        if nt == 0:
            return '%s emitted 0 triangles' % n
        err = _outside_margin(lo, hi, a['bbmin'], a['bbmax'])
        if err > 0.05:
            return '%s visible tris outside archetype bbox by %.3f m (bone transform bug)' % (n, err)
    # prop_ind_light_05: BoundGeometry children must NOT be double-transformed by ChildrenTransformation1
    a5 = arcs[mapkit.joaat('prop_ind_light_05')]
    nct5, clo5, chi5 = _tri_bounds(rows.get('T', []), 'ydrcol:prop_ind_light_05')
    if nct5 == 0:
        return 'prop_ind_light_05 emitted 0 ydrcol triangles'
    err5 = _outside_margin(clo5, chi5, a5['bbmin'], a5['bbmax'])
    if err5 > 0.15:
        return 'prop_ind_light_05 ydrcol tris outside archetype bbox by %.3f m (double-transform bug)' % err5
    # prop_barebulb_01: BoundBox-only collision must lie inside archetype bbox (Z ~0.63..0.86)
    ab = arcs[mapkit.joaat('prop_barebulb_01')]
    ncxb, xlob, xhib = _box_bounds(rows.get('X', []), 'ydrcol:prop_barebulb_01')
    if ncxb < 3:
        return 'prop_barebulb_01 expected >=3 ydrcol X boxes, got %d' % ncxb
    errb = _outside_margin(xlob, xhib, ab['bbmin'], ab['bbmax'])
    if errb > 0.05:
        return 'prop_barebulb_01 ydrcol boxes outside archetype bbox by %.3f m' % errb
    return ''


def test_ydd_slod_prisonyard(work):
    csv = os.path.join(work, 'ydd_prison.csv')
    mapkit.dump([
        PRISON + '/cs6_04_props_prop04_slod_children.ydd',
        PRISON + '/cs6_lod_slod3_04_children.ydd',
        PRISON + '/cs6_04.ymap',
        PRISON + '/cs6_lod.ymap',
    ], csv)
    rows = mapkit.read_rows([csv])
    d_names = {p[1] for p in rows.get('D', [])}
    if len(d_names) < 16:
        return 'expected >=16 D rows from prisonyard .ydd files, got %d' % len(d_names)
    if 'cs6_lod_slod2_07' not in d_names:
        return 'cs6_lod_slod2_07 missing from D rows (ydd hash->name keying failed)'
    w = mapkit.World([csv])
    if 'cs6_lod_slod2_07' not in w.models or len(w.models['cs6_lod_slod2_07']) == 0:
        return 'World.models missing triangles for cs6_lod_slod2_07'
    if w.placed.get('cs6_lod_slod2_07', 0) == 0:
        return 'cs6_lod_slod2_07 not placed from cs6_lod.ymap'
    prop04_placed = [n for n, c in w.placed.items() if n.startswith('cs6_04_props_prop04_') and c > 0]
    if len(prop04_placed) < 12:
        return 'expected >=12 prop04 SLOD models placed from cs6_04.ymap, got %d' % len(prop04_placed)
    if len(w.mesh) == 0:
        return 'World.mesh has 0 triangles for prisonyard SLOD entities'
    return ''


def test_ydd_other_resources(work):
    csv = os.path.join(work, 'ydd_other.csv')
    mapkit.dump([
        GODSIGN + '/ch2_03_sign_slod_children.ydd',
        PDM + '/dt1_22_slod1_children.ydd',
    ], csv)
    rows = mapkit.read_rows([csv])
    t_by_tag = {}
    for p in rows.get('T', []):
        t_by_tag[p[1]] = t_by_tag.get(p[1], 0) + 1
    for need in ('ydr:ch2_03_sign_lod', 'ydr:ch2_03_signstructure_lod', 'ydr:dt1_22_showroom_lod'):
        if t_by_tag.get(need, 0) == 0:
            return 'missing triangles for %s (got tags: %s)' % (need, sorted(t_by_tag)[:10])
    d_names = {p[1] for p in rows.get('D', [])}
    if len(d_names) != 9:  # 2 from ch2_03_sign + 7 from dt1_22_slod1
        return 'expected 9 drawables from ch2_03_sign + dt1_22_slod1, got %d' % len(d_names)
    return ''


def test_legacy_formats(work, baseline=None):
    csv = os.path.join(work, 'legacy.csv')
    mapkit.dump(LEGACY_FILES, csv)
    rows = mapkit.read_rows([csv])
    for k in ('D', 'T', 'M', 'E', 'A'):
        if not rows.get(k):
            return 'legacy dump missing row kind %s' % k
    if any(p[1].startswith('ydrcol:prop_parking_sign_06') for p in rows.get('X', [])):
        return 'legacy .ydr BoundBox behavior changed for prop_parking_sign_06'
    if baseline:
        b_old = open(baseline, 'rb').read()
        b_new = open(csv, 'rb').read()
        if b_old != b_new:
            return 'legacy CSV differs from baseline (%d vs %d bytes)' % (len(b_old), len(b_new))
    return ''


def main(argv):
    baseline = None
    pos = []
    i = 0
    while i < len(argv):
        if argv[i] == '--baseline' and i + 1 < len(argv):
            baseline = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    work = pos[0] if pos else tempfile.mkdtemp(prefix='readers_selftest_')
    os.makedirs(work, exist_ok=True)
    tests = [
        ('yft_streetlight', lambda: test_yft_streetlight(work)),
        ('yft_bones_and_bounds', lambda: test_yft_bones_and_bounds(work)),
        ('ydd_slod_prisonyard', lambda: test_ydd_slod_prisonyard(work)),
        ('ydd_other_resources', lambda: test_ydd_other_resources(work)),
        ('legacy_formats', lambda: test_legacy_formats(work, baseline)),
    ]
    fails = 0
    for name, fn in tests:
        try:
            err = fn()
        except Exception as exc:  # noqa: BLE001 - report full test failure cleanly
            err = '%s: %s' % (type(exc).__name__, exc)
        if err:
            fails += 1
            print('FAIL readers_selftest %s: %s' % (name, err))
        else:
            print('ok   readers_selftest %s' % name)
    if fails:
        print('FAIL readers_selftest (%d/%d failed)' % (fails, len(tests)))
        return 1
    print('ok   readers_selftest all %d passed' % len(tests))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
