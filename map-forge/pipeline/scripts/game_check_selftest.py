"""map_game_check can go red and green: a withdrawn police-station map must FAIL, a small correct lot must PASS, and each fault put into that lot must fail its own check.
python -X utf8 game_check_selftest.py [--fast]     (--fast skips the withdrawn map, which needs <WORK_DIR>/police-map)"""
import glob, json, os, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import map_game_check as m, ymap_entities as Y
lim = json.load(open(m.LIMITS)); out = []
def quad(x, y, z, a): return np.array([[[x, y, z], [x + a, y, z], [x + a, y + a, z]], [[x, y, z], [x + a, y + a, z], [x, y + a, z]]], float)
def lot(refl=.25, lamp=1.2, road=-.2, wall=.5, spacing=8, film=None):
    """40 m square of paving and one wall, intensity 1.2, 5 m up every 8 m, a game road mesh 0.2 m under it"""
    G = [(quad(0, 0, 0, 40), refl, 0), (np.array([[[0, 40, 0], [40, 40, 0], [40, 40, 6]], [[0, 40, 0], [40, 40, 6], [0, 40, 6]]], float), wall, 0)]
    L = [[x, y, 5, 0, 0, -1, lamp, 18, 4, -2, -2, 0] for x in range(4, 40, spacing) for y in range(4, 40, spacing)]
    K = [(1, ('hw1_rd_test',), np.zeros(3), [0, 0, 0, 1], 1, 1, 'LODTYPES_DEPTH_HD')]; return G, L, K, {1: [(quad(-10, -10, road, 60), .1, 0)] + ([(quad(-10, -10, film, 60), .1, 2)] if film else [])}
def fails(counts=50, big=(), inside=0, **k):
    with open(os.devnull, 'w') as d: o, sys.stdout = sys.stdout, d; R = m.judge(*lot(**k), lim, {'x': counts}, list(big), inside, set(), []); sys.stdout = o
    return {r['check'] for r in R if not r['ok']}
def expect(name, got, want): out.append(got == want); print('%s %-42s %s' % ('ok  ' if got == want else 'BAD ', name, sorted(got)))
expect('correct lot', fails() - {'lights'}, set())
expect('lights: one lamp every 20 m', {'lights'} & fails(spacing=20), set()); expect('lights: one every 2 m', {'lights'} & fails(spacing=2, lamp=.3), {'lights'})
expect('game road 0.2 m over our paving', fails(road=.2) - {'lights'}, {'drawn'}); expect('game road 2 mm under ours (flickers)', fails(road=-.002) - {'lights'}, {'drawn'}); expect('a road-dirt decal 5 cm over ours is no ground', fails(film=.05) - {'lights'}, {'decals'}); expect('paving 0.77 (HQ)', fails(refl=.77, lamp=1.0) - {'lights'}, {'reflectance'})
expect('lamps ten times stronger', fails(lamp=15) - {'lights'}, {'white', 'lit'}); expect('no lamps', fails(lamp=0) - {'lights'}, {'lit'})
expect('1,949 entities in one ymap', fails(counts=1949) - {'lights'}, {'entities'}); expect('big piece without LOD', fails(big=['x']) - {'lights'}, {'lod'}); expect('398 indoor props outside', fails(inside=398) - {'lights'}, {'interior'})
def up(ax, ay, bx, by, z0, z1): return np.array([[[ax, ay, z0], [bx, by, z0], [bx, by, z1]], [[ax, ay, z0], [bx, by, z1], [ax, ay, z1]]], float)
def shed(closed):
    """a roofed block 16 x 16 m on the lot: closed on four sides nobody sees that ground, with the front open they do"""
    G = lot()[0]; S = [(12, 12, 28, 12), (12, 28, 28, 28), (12, 12, 12, 28)] + [(28, 12, 28, 28)] * closed
    G += [(up(*q, 0, 4), .3, 0) for q in S] + [(np.array([[[12, 12, 4], [28, 12, 4], [28, 28, 4]], [[12, 12, 4], [28, 28, 4], [12, 28, 4]]], float), .2, 0)]
    return G
def dark_inside(closed):
    G = shed(closed); roof = {}
    for T, *_ in G:
        for x, y, z in m.top_cells(m.upward(T)): roof.setdefault((x, y), []).append(z)
    o = m.reached(roof, {(x, -1): {0.0} for x in range(160)}, m.samples(G[1:], .08, False)[0]); return 0.0 in o.get((80, 80), ())
quiet = {}; orig = m.reached
def passes(solid):
    G, L, K, cut = lot(); G += [(up(0, 20, 40, 20, 0, 3), .3, 0)] + [(up(*q, 0, 3), .3, 0) for q in ((0, 40, 40, 40), (0, 20, 0, 40), (40, 20, 40, 40))]
    m.reached = lambda *a: quiet.setdefault('o', orig(*a)); quiet.clear(); cut = {1: [(quad(-10, -10, -.2, 60), .1, 0)]}
    with open(os.devnull, 'w') as d: o, sys.stdout = sys.stdout, d; m.judge(G, L, K, cut, lim, {'x': 1}, [], 0, set(), [], solid=solid); sys.stdout = o
    m.reached = orig; return 0.0 in [round(z, 1) for z in quiet['o'].get((80, 120), ())]
W4 = np.concatenate([up(*q, 0, 3) for q in ((0, 20, 40, 20), (0, 40, 40, 40), (0, 20, 0, 40), (40, 20, 40, 40))])
expect('panes with collision stop a body', {'in'} if passes(W4) else set(), set()); expect('the same panes without collision do not', {'in'} if passes(up(90, 90, 91, 90, 0, 3)) else set(), {'in'})
D = "data_file 'DLC_ITYP_REQUEST' 'stream/a.ytyp'\n"; F = "files {\n 'stream/a.ytyp',\n}\n"; reg = lambda t: {'registered'} if m.unregistered(t, ['a.ytyp']) else set()
expect('model file requested and listed', reg(F + D), set()); expect('model file never requested (car-dealer map)', reg("this_is_a_map 'yes'\n"), {'registered'}); expect('requested, not under files (second map)', reg(D), {'registered'}); expect('request only in a comment', reg(F + '-- ' + D), {'registered'}); expect('request by wildcard', reg(F.replace('a.ytyp', '*.ytyp') + D.replace('a.ytyp', '*.ytyp')), set())
expect('ground in a closed block is not seen', {'seen'} if dark_inside(1) else set(), set()); expect('one side open: seen', {'seen'} if dark_inside(0) else set(), {'seen'})
def room(refl, lamp):
    R = []; G = [(quad(0, 0, 0, 10), refl, 0), (up(0, 0, 10, 0, 0, 3), .5, 0)]; L = [[x, y, 2.9, 0, 0, -1, lamp, 8, 4, -2, -2, 0] for x in (2, 5, 8) for y in (2, 5, 8)]
    with open(os.devnull, 'w') as d: o, sys.stdout = sys.stdout, d; m.judge_rooms('t', {1: ('r', G, L, set(), 9)}, lim, m.teller(R)); sys.stdout = o
    return {q['check'] for q in R if not q['ok']}
expect('MLO room, good', room(.3, 1.5), set()); expect('MLO room, lamps too strong', room(.3, 9), {'mlo-white'}); expect('MLO room, pale and dark', room(.85, 0), {'mlo-pale', 'mlo-dark'})
D = glob.glob('<YOUR_SERVER_REPO>/resources/*ez*/myserver_map_dealer/stream/ez_dealer_hall.ytyp') if '--fast' not in sys.argv else []
if D: expect('rooms read from a shipped .ytyp', {q[0] for v in m.rooms(D[0], m.LOCAL + 'maprender/gamecheck').values() for q in v}, {'limbo', 'hall', 'bay'})
F = HERE + '/fixtures/ymap_split.ymap'; expect('split ymap', {'ymap'} if Y.fault(Y.entities(F)) else set(), {'ymap'})
def lodfile(t, parent, child):                           # one SLOD1 over one LOD, written in the given order
    import lod_ymap as LY, mapkit; E = [dict(archetype='a', pos=[0, 0, 0], rot=[0, 0, 0, 1], lod=500, child_lod=170, level='LOD', parent=parent, num_children=0, flags=0), dict(archetype='b', pos=[0, 0, 0], rot=[0, 0, 0, 1], lod=1500, child_lod=500, level='SLOD1', parent=-1, num_children=1, flags=0)]
    open(t + '/x.ymap.xml', 'w').write(LY.ymap_xml('x', None, 2, 18, E if child == 0 else E[::-1], [[-9] * 3, [9] * 3] * 2)); mapkit.xml2bin(t + '/x.ymap.xml', t + '/x%d.ymap' % child); return m.late_parents(t + '/x%d.ymap' % child, t)
with tempfile.TemporaryDirectory() as t: expect('far model listed after its child', set(lodfile(t, 1, 0)), {(0, 1)}); expect('far model listed first', set(lodfile(t, 0, 1)), set())
with tempfile.TemporaryDirectory() as t: expect('the same ymap after fix()', {'ymap'} if Y.fault(Y.fix(F, t + '/a.ymap', t)) else set(), set())
def cube(lo, hi, flip=False):
    """12 triangles of a box, counter-clockwise seen from outside (flip: inside out)"""
    lo, hi = np.array(lo, float), np.array(hi, float); c, T = (lo + hi) / 2, []
    for ax in range(3):
        u, v = [i for i in range(3) if i != ax]
        for side in (lo, hi):
            q = []
            for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)): p = lo.copy(); p[ax], p[u], p[v] = side[ax], (lo, hi)[a][u], (lo, hi)[b][v]; q.append(p)
            for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])): t = t[::-1] if np.dot(np.cross(t[1] - t[0], t[2] - t[0]), (q[0] + q[2]) / 2 - c) < 0 else t; T.append(t[::-1] if flip else t)
    return np.array(T)
WALK = {(x, y): [0.0] for x in range(-100, 101, 3) for y in range(-100, 101, 3) if not -4 < x * .25 < 12 or not -4 < y * .25 < 12}          # ground cells of 25 cm around a 10 m lot
import re
def seen(G, walk=WALK, **k):
    """the facing result: (fails, share of back faces in %)"""
    R = []
    with open(os.devnull, 'w') as d: o, sys.stdout = sys.stdout, d; m.facing(G, walk, R, rays=60, eyes=300, aerial=30, **k); sys.stdout = o
    return R[0]['ok'], float(re.findall(r'on ([\d.]+) %', R[0]['text'])[0]) if 'BACK' in R[0]['text'] else None
def lot_(*parts): return [(quad(-30, -30, 0, 60), .3, 0, 'ground')] + [(T, .3, b, n) for T, n, b in parts]
expect('facing: a house the right way round', {'facing'} if not seen(lot_((cube((0, 0, 0), (8, 8, 6)), 'house', 0)))[0] else set(), set())
expect('facing: the same house inside out', {'facing'} if not seen(lot_((cube((0, 0, 0), (8, 8, 6), 1), 'house', 0)))[0] else set(), {'facing'})
r = seen([(g[0][:, ::-1], *g[1:]) for g in lot_((cube((0, 0, 0), (8, 8, 6)), 'house', 0))]); expect('facing: everything inside out reads over 90 %', {'over'} if r[1] > 90 else set(), {'over'})
expect('facing: glass inside out is left out', {'facing'} if not seen(lot_((cube((0, 0, 0), (8, 8, 6), 1), 'house', 1)))[0] else set(), set())
S = np.array([[[-25, 0, 0], [25, 0, 0], [25, 0, 8]], [[-25, 0, 0], [25, 0, 8], [-25, 0, 8]]], float); expect('facing: a thin sheet written twice back to back', {'facing'} if not seen(lot_((S, 'sheet', 0), (S[:, ::-1], 'sheet', 0)))[0] else set(), set())
expect('facing: one sheet, seen from its back', {'facing'} if not seen(lot_((S, 'sheet', 0)))[0] else set(), {'facing'})
expect('facing: an eye inside a solid is left out', {'facing'} if not seen([(cube((-.6, -.6, 0), (.6, .6, 2)), .3, 0, 'pillar')], {(0, 0): [0.0]})[0] else set(), set())
B = cube((-25, -25, 0), (-12, -12, 6)); B[:2] = cube((-25, -25, 0), (-12, -12, 6), 1)[:2]          # one wall of 6 turned round
expect('facing: one model with a bad face (over 5 %)', {'facing'} if not seen(lot_((cube((0, 0, 0), (8, 8, 6)), 'house', 0), (B, 'shed', 0)))[0] else set(), {'facing'})
expect('facing: no walkable ground is not measured', {'facing'} if not seen(lot_((cube((0, 0, 0), (8, 8, 6)), 'house', 0)), {})[0] else set(), {'facing'})
def inside(files, lo=(10, 10, -1), hi=(20, 20, 8)):
    """interiors: our ground 0..40 m, one game interior box, a pack folder holding the given files"""
    R = []
    with tempfile.TemporaryDirectory() as t, open(os.devnull, 'w') as d:
        for f, text in files.items(): os.makedirs(os.path.dirname(t + '/' + f), exist_ok=True); open(t + '/' + f, 'w').write(text)
        o, sys.stdout = sys.stdout, d; m.interiors([(quad(0, 0, 0, 40), .3, 0, 'g')], t, R, lambda box: [('v_test', np.array(lo, float), np.array(hi, float), ['x_milo_.ymap'])]); sys.stdout = o
    return {q['check'] for q in R if not q['ok']}
off = 'local ids = {}\nCreateThread(function() local i = GetInteriorAtCoords(%s)\n DisableInterior(i, true) end)\n'
expect('interiors: nothing switches the interior off', inside({}), {'interiors'}); expect('interiors: DisableInterior at a point in its box', inside({'p/client.lua': off % '15.0, 15.0, 2.0'}), set())
expect('interiors: the point is outside its box', inside({'p/client.lua': off % '50.0, 15.0, 2.0'}), {'interiors'}); expect('interiors: a point but no DisableInterior', inside({'p/client.lua': 'local i = GetInteriorAtCoords(15.0, 15.0, 2.0)\n'}), {'interiors'})
expect('interiors: the point is only in a comment', inside({'p/client.lua': off % '50.0, 15.0, 2.0' + '-- vector3(15.0, 15.0, 2.0)\n'}), {'interiors'}); expect('interiors: 40 m above our ground is not ours', inside({}, (10, 10, 40), (20, 20, 50)), set())
expect('interiors: 2 m below our ground still counts', inside({}, (10, 10, -6), (20, 20, -1)), {'interiors'}); expect('interiors: 9 m below our ground does not', inside({}, (10, 10, -15), (20, 20, -9)), set())
if '--fast' not in sys.argv:
    hq = glob.glob('<WORK_DIR>/police-map/ship/removed_hq_*/stream'); sc = glob.glob(m.CACHE + '/scenes/-402_-442_18_-22_*.csv')
    if not hq or not sc: print('BAD  the withdrawn map or its scene is not on this PC (use --fast)'); out.append(False)
    else:
        with tempfile.TemporaryDirectory() as t: r = subprocess.run([sys.executable, '-X', 'utf8', '-I', HERE + '/map_game_check.py', 'check', '--stream', hq[0], '--scene', sc[0], '--json', t + '/j'], capture_output=True, text=True, encoding='utf-8'); R = json.load(open(t + '/j', encoding='utf-8'))
        expect('withdrawn police-station map (exit %d)' % r.returncode, {q['check'] for q in R if not q['ok']} - {'facing', 'interiors'} if r.returncode else set(), {'ymap', 'drawn', 'decals', 'reflectance', 'white', 'lit', 'lights', 'entities', 'lod', 'interior'})
        expect('withdrawn police-station map: facing and interiors fail too', {q['check'] for q in R if not q['ok']} & {'facing', 'interiors'}, {'facing', 'interiors'})
print('GAME_CHECK SELFTEST', 'OK' if all(out) else 'FAIL', '%d/%d' % (sum(out), len(out))); sys.exit(not all(out))
