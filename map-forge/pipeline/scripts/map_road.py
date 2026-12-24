"""Road route (ref): a new road spur that joins a real base-game road, built as streamed chunks and gated.

    python -I map_road.py road.json [--no-build] [--no-render] [--mutations]

road.json (defaults in DEFAULTS below):
  name        ez_ prefix; chunks <name>_c<k> (.ydr/.ytyp), collision <name>_col<k>.ybn, ymap <name>_map
  out         output folder
  target      {"x", "y", "z" (optional; default the real ground + clearance)}: where the spur ends
  world       live-map snapshot CSVs (<WORK_DIR>/map-snapshot/latest.json world_csv)
  visible_world  CSVs with the drawable ground, used ONLY for the visible-ground lift and check. Never put them in
              `world`: their terrain meshes then count as obstacles and the spur picks another junction (Paleto, ref)
  textures    {"asphalt", "kerb", "walk", "skirt_sand", "skirt_grass"}: folders/prefixes of CC0 diff + nor_gl JPGs
  join        "auto" (default) or {"node": [area, id]} to force a base-game path node
  snap        "visible" (or cfg.lift_to_visible: true): set the road on the highest VISIBLE ground mesh across its
              footprint instead of the collision (ref; Paleto beach sand is drawn 0.12 m over its collision). Needs
              the drawable ground in a `visible_world` CSV (MapVanilla --names rows + entities). The gate's `visible ground`
              check always runs: it FAILS when an upward drawable stands more than cfg.visible_m (0.05) above the
              road surface, up to the height where `clearance` starts (poke_cap); a warning when no visible mesh is in
              the world. Only upward faces count, a point far above the rest of its station is left out of the lift, and
              cfg.visible_max_m (default 0.5, the most allowed) FAILS the gate when raised above 0.5.
Steps (seconds per step in <out>/report.json): survey (RoadKit: base collision with materials, path nodes; MapVanilla:
entities) -> join (every land path node near the target, measured on its real surface: class sealed/track, band,
mouth, slope, length needed at max_grade) -> plan (Bezier centreline, grade-limited profile over the terrain) ->
geometry (carriageway + kerb returns + kerbs + sidewalks + embankment + paint) -> gate-geo (seam, grade, cross slope,
radius, terrain, clearance against live buildings/props) -> build (prop-pipeline per chunk <= chunk_m) -> collision
(make_ybn per chunk, RoadKit read-back with materials) -> ymap (chunks + street lights, read back) -> ynd (vehicle path
nodes joined to the base-game node, read back) -> gate-files (every file read back, collision = visual) -> render.
--mutations runs the geometric gate on four broken variants (moved join, step at the seam, too steep, through a
building); each must fail its own check. Exit 0 only when every hard check passed.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
import road_geom as rg  # noqa: E402
import road_lib as rl  # noqa: E402

PROP = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'prop-forge', 'pipeline', 'scripts', 'build_prop.py'))
MAKE_YBN = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/mapcol/make_ybn.py'
BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')

DEFAULTS = dict(max_grade=0.08, max_cross=0.04, search_radius=220.0, max_len=150.0, allow_track=True, mouth_inset=0.3,
                vcurve_m=15.0, min_radius_m=25.0, kerb_radius=6.0, station_m=1.0, lanes=2, lane_w=3.5, shoulder=0.3,
                kerb_w=0.2, kerb_h=0.15, walk_w=2.0, walk_fall=0.02, crown=0.02, transition_m=8.0, clearance_m=0.03,
                skirt_slope=2.0, skirt_max_m=14.0, skirt_bury=0.3, paint_lift=0.012, tile_asphalt=4.0, tile_walk=2.0,
                tile_skirt=4.0, chunk_m=45.0, lights_every=30.0, light_archetype='prop_streetlight_01', lod_dist=300.0,
                seam_tol_m=0.05, angle_tol_deg=2.0, headroom_m=4.5, end_clear_m=0.04, visible_m=0.05, visible_max_m=0.5,
                lift_to_visible=False)
MAT_IDS = {'asphalt': 4, 'kerb': 1, 'walk': 15, 'cap': 1, 'skirt': 19}


class Ctx:
    def __init__(self, spec):
        self.spec = spec
        self.cfg = dict(DEFAULTS, **spec.get('cfg', {}))
        if spec.get('snap') == 'visible':
            self.cfg['lift_to_visible'] = True
        self.vworld = None   # set by main(): World with the drawable ground (spec visible_world) for the visible lift and check
        self.out = spec['out']
        self.name = spec['name']
        self.T = {}
        self.checks = []

    def check(self, name, ok, detail, hard=True, **data):
        c = {'check': name, 'ok': bool(ok), 'hard': hard, 'detail': detail}
        c.update(data)
        self.checks.append(c)
        print('%-5s %-22s %s' % ('PASS' if ok else ('FAIL' if hard else 'WARN'), name, detail))
        return ok


def timed(ctx, step):
    class _T:
        def __enter__(self):
            self.t = time.time()

        def __exit__(self, *a):
            ctx.T[step] = round(ctx.T.get(step, 0) + time.time() - self.t, 2)
    return _T()


# ---------------------------------------------------------------- survey

def survey(ctx):
    t = ctx.spec['target']
    R = ctx.cfg['search_radius'] + 60
    reg = [t['x'] - R, t['y'] - R, t['x'] + R, t['y'] + R]
    d = os.path.join(ctx.out, 'survey')
    os.makedirs(d, exist_ok=True)
    meta_p = os.path.join(d, 'survey.json')
    meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
    if meta.get('region') != reg:
        ctx_c, ctx_v = os.path.join(d, 'coll.csv'), os.path.join(d, 'vanilla.csv')
        rl.roadkit('coll', mapkit.GTA_DIR, ctx_c, ','.join('%.1f' % v for v in reg))
        areas = rl.areas_around(*reg, pad=300)
        rl.roadkit('yndget', mapkit.GTA_DIR, os.path.join(d, 'ynd'), ','.join(map(str, areas)))
        mapkit.vanilla([tuple(reg)], ctx_v, names=[ctx.cfg['light_archetype']])
        json.dump({'region': reg, 'areas': areas, 'taken': time.strftime('%Y-%m-%dT%H:%M:%S')}, open(meta_p, 'w'))
    ctx.region = reg
    ctx.surf = rl.Surface(os.path.join(d, 'coll.csv'))
    ctx.ynds = rl.load_ynds(os.path.join(d, 'ynd'))
    ctx.vanilla_csv = os.path.join(d, 'vanilla.csv')
    print('survey: %d collision triangles (MAP_DYNAMIC), %d path areas' % (len(ctx.surf.tri), len(ctx.ynds)))


def load_world(ctx, box, extra=()):
    worlds = list(ctx.spec.get('world', [])) + [ctx.vanilla_csv] + list(extra)
    return mapkit.World(worlds, region=box)


# ---------------------------------------------------------------- visible ground (ref)

VISIBLE_CAP = 0.5   # m: the most a drawable may stand above the collision and still count as ground


def visible_terrain(world, surf, C, Nl, s, zguess, half, vmax, outlier=0.10):
    """Highest VISIBLE ground mesh across the footprint at each station, found next to the collision surface under the
    same point (window collision - 0.5 .. + vmax, upward faces only); -1e9 where there is none. Like footprint_terrain,
    for the lift. A point whose drawable stands more than `outlier` above the station's median rise over its own
    collision is a prop (bench, kerb), not the ground mesh: it is left out of the lift (visible_poke still sees it)."""
    out = np.full(len(s), -1e9)
    if world is None or len(world.mesh) == 0:
        return out
    for i in range(len(s)):
        pr = []
        for o in np.arange(-half, half + 1e-9, 0.5):
            p = C[i] + o * Nl[i]
            h = surf.sample(p[0], p[1], zguess[i], 8.0, 25.0, walk=0.0)
            if h is None:
                continue
            v = world.visible_ground(p[0], p[1], h[0] - 0.5, h[0] + min(vmax, VISIBLE_CAP))
            pr.append((v[0] - h[0], v[0]) if v else (0.0, None))   # bare collision counts as rise 0 (review 2)
        if pr:
            med = float(np.median([r for r, _ in pr]))
            out[i] = max([z for r, z in pr if z is not None and r <= med + outlier] or [-1e9])
    return out


def poke_cap(cfg, half):
    """How far above the new surface a drawable must still be looked for: up to where the `clearance` slab starts
    (0.25 m over the highest new surface of its 4 m segment, which is the kerb top or the cross-slope rise), so the two
    bands overlap and a road buried 0.30 m cannot pass both (review, ref)."""
    return max(cfg['visible_max_m'], 0.25 + cfg['kerb_h'] + 0.10 + cfg['max_cross'] * 2 * half)


def visible_poke(world, pts, tol, cap, hide=()):
    """pts: [(s, offset, x, y, z of the new surface)]. An upward drawable between z + tol and z + cap (poke_cap: where
    the clearance slab takes over) covers the road; a prop of the `hide` list (model, pos, r) is looked through. Returns (covered points [(s, offset, rise m, owner)], points measured)."""
    poke, measured = [], 0
    if world is None or len(world.mesh) == 0:
        return poke, measured
    for si, o, x, y, zr in pts:
        v = world.visible_ground(x, y, zr - 0.5, zr + cap)
        gone = {h['model'] for h in hide if math.hypot(h['pos'][0] - x, h['pos'][1] - y) <= h['r']}
        if v and v[1] in gone:
            v = max([(h[0], h[1]) for h in world.heights_at(x, y, True, signed=True)
                     if h[2] >= 0.6 and zr - 0.5 <= h[0] <= zr + cap and h[1] not in gone], default=None)
        if v is None:
            continue
        measured += 1
        if v[0] > zr + tol:
            poke.append((round(si, 1), round(o, 1), round(v[0] - zr, 3), v[1]))
    return poke, measured


# ---------------------------------------------------------------- join + plan

def target_z(ctx):
    t = ctx.spec['target']
    if t.get('z') is not None:
        return float(t['z'])
    h = ctx.surf.sample(t['x'], t['y'], None, 500, 500)
    if h is None:
        raise RuntimeError('no base ground under the target: give target.z')
    return h[0] + ctx.cfg['end_clear_m']


def do_join(ctx):
    zt = target_z(ctx)
    ctx.zt = zt
    T = (ctx.spec['target']['x'], ctx.spec['target']['y'])
    cands = rg.join_candidates(ctx.surf, ctx.ynds, T, zt, ctx.cfg)
    js = ctx.spec.get('join', 'auto')
    if isinstance(js, dict) and js.get('node'):
        pick = next((c for c in cands if c['node'] == list(js['node'])), None)
        summary = {}
    else:
        pick, summary = rg.pick_join(cands, ctx.cfg)
    json.dump({'target': [T[0], T[1], zt], 'pick': pick, 'summary': summary, 'candidates': cands}, open(os.path.join(ctx.out, 'join.json'), 'w'), indent=1)
    for cls, s in summary.items():
        print('join %-6s best node %s (%s): %.0f m away, %.1f m of height, needs >= %.0f m at %.0f%% -> %s' % (
            cls, s['best_node'], s['street'] or 'no name', s['dist'], s['dz'], s['lreq'], ctx.cfg['max_grade'] * 100,
            'fits' if s['fits'] else 'does not fit max_len %.0f m' % ctx.cfg['max_len']))
    if pick is None:
        raise RuntimeError('no real road within %.0f m can reach the target at %.0f%% within %.0f m: the site needs another access (join.json)' % (
            ctx.cfg['search_radius'], ctx.cfg['max_grade'] * 100, ctx.cfg['max_len']))
    ctx.join = pick
    return pick


def do_plan(ctx, mut=None):
    j, cfg = ctx.join, ctx.cfg
    M = np.array(j['mouth'][:2])
    t0 = np.array(j['t0'])
    T = np.array([ctx.spec['target']['x'], ctx.spec['target']['y']])
    z0, zt = j['mouth'][2], ctx.zt
    lreq = rg.required_length(z0, zt, j['slope0'], cfg)
    if cfg.get('mouth_fit', True) and mut != 'moved_join':
        # a jagged track edge: pull the straight seam into the road until both corners are on it
        W0 = cfg['lanes'] * cfg['lane_w'] / 2 + cfg['shoulder'] + cfg['kerb_radius']
        nl0 = np.array([-t0[1], t0[0]])
        for _ in range(3):
            gaps, ec = rg.mouth_gaps(ctx.surf, j, M, nl0, W0, cfg)
            if max(gaps) <= 0.0:
                break
            M = M - (max(gaps) + 0.05) * t0
        h = ctx.surf.sample(M[0], M[1], z0, 1, 1)
        z0 = h[0] if h else z0
        pl = ctx.surf.plane(M[0], M[1], z0, r=1.0)
        if pl:
            j = dict(j, slope0=float(np.dot(pl[0], t0)))
        lreq = rg.required_length(z0, zt, j['slope0'], cfg)
    if mut == 'moved_join':      # the seam 3 m off the road edge, onto the verge
        M = M + 3.0 * t0
        h = ctx.surf.sample(M[0], M[1], z0, 2, 2)
        z0 = h[0] if h else z0
    if mut == 'too_steep':       # straight and short: the drop is taken over 60 % of the distance
        T = M + 0.6 * (T - M)
        lreq = 0.0
    cl = rg.plan_centreline(M, t0, T, lreq, cfg)
    s = rg.stations_for(cl['length'], cfg)
    C, Tg, L = rg.resample(cl['ctrl'], s)
    s[-1] = min(s[-1], L)
    Nl = np.c_[-Tg[:, 1], Tg[:, 0]]
    hw = cfg['lanes'] * cfg['lane_w'] / 2 + cfg['shoulder']
    half = hw + cfg['kerb_w'] + cfg['walk_w']
    zlin = z0 + (zt - z0) * s / s[-1]
    terr = rg.footprint_terrain(ctx.surf, C, Nl, s, zlin, half)
    if cfg.get('lift_to_visible'):
        terr = np.maximum(terr, visible_terrain(ctx.vworld, ctx.surf, C, Nl, s, zlin, half, cfg['visible_max_m']))
    z = rg.plan_profile(s, z0, zt, j['slope0'], terr, cfg)
    ctx.join_used = j
    if mut == 'seam_step':
        z = z + 0.15
    nl0 = Nl[0]
    base = rg.mouth_profile(ctx.surf, (M[0], M[1]), z0 if mut != 'seam_step' else z0, nl0, hw + cfg['kerb_radius'] + cfg['kerb_w'] + cfg['walk_w'] + 1)
    rm = rg.RoadModel(cfg, s, C, Tg, z, base, ctx.surf)
    plan = {'mouth': [float(M[0]), float(M[1]), float(z0)], 't0': t0.tolist(), 'target': [float(T[0]), float(T[1]), float(zt)], 'lreq': lreq,
            'centreline': cl, 'length': float(s[-1]), 'stations': len(s), 'z_start': float(z[0]), 'z_end': float(z[-1]),
            'terrain': terr.tolist(), 'z': z.tolist(), 's': s.tolist()}
    return rm, plan


# ---------------------------------------------------------------- geometric gate

def geo_gate(ctx, rm, plan, vis, world, tag=''):
    cfg, surf, j = ctx.cfg, ctx.surf, ctx.join
    out = []

    def ck(name, ok, detail, hard=True, **kw):
        out.append(dict(check=name, ok=bool(ok), hard=hard, detail=detail, **kw))

    s, z = rm.s, rm.zc
    t0 = np.array(plan['t0'])
    M = np.array(plan['mouth'][:2])
    hw = cfg['lanes'] * cfg['lane_w'] / 2 + cfg['shoulder']
    W0 = rm.half_w(0.0)
    # 1 seam on the road: both mouth corners and the centre lie inside the road band measured across the base road
    gaps, ec = rg.mouth_gaps(surf, j, M, rm.Nl[0], W0, cfg)
    worst = max(gaps)
    ck('seam on road edge', worst <= cfg['seam_tol_m'] and gaps[1] >= -ec + 0.5,
       'mouth corners and centre %s m from the road band edge (+ = off the road; limit %.2f m out, centre short of the road centre line)' % (gaps, cfg['seam_tol_m']), gaps_m=gaps)
    # 2 seam step: every carriageway vertex at s = 0 against the base surface under it
    steps, miss = [], 0
    for o in np.linspace(-W0, W0, 25):
        p = rm.xy(0.0, o)
        zr = rm.z_road(0.0, o)
        h = surf.sample(p[0], p[1], zr, 0.6, 0.6)
        if h is None:
            miss += 1
            continue
        steps.append(zr - h[0])
    st = float(np.max(np.abs(steps))) if steps else 99
    ck('seam step', st <= cfg['seam_tol_m'] and miss == 0, 'largest step %.3f m over %d seam points (%d without base surface), limit %.2f' % (st, len(steps), miss, cfg['seam_tol_m']), step_m=round(st, 4))
    # 3 seam angles: heading of the first 2 m against the planned junction direction; grade against the road slope
    p0, p2 = rm.xy(0.0, 0.0), rm.xy(2.0, 0.0)
    hd = rl.ang_diff(rl.heading_deg(*(p2 - p0)), rl.heading_deg(*t0))
    jang = math.degrees(math.acos(min(1, abs(float(np.dot(t0, np.array(j['dir'])))))))   # 90 = square to the road
    g0 = (rm.z_road(1.0, 0) - rm.z_road(0.0, 0)) / 1.0
    pl = surf.plane(p0[0], p0[1], rm.z_road(0, 0), r=1.0)
    sb = float(np.dot(pl[0], t0)) if pl else g0
    br = abs(math.degrees(math.atan(g0) - math.atan(sb)))
    ck('seam angle', hd <= cfg['angle_tol_deg'] and br <= cfg['angle_tol_deg'] and jang >= 70,
       'heading %.2f deg off the junction direction, slope break %.2f deg (road %.1f%%, spur %.1f%%), junction angle %.0f deg (limit >= 70)' % (hd, br, sb * 100, g0 * 100, jang),
       heading_deg=round(hd, 3), slope_break_deg=round(br, 3))
    # 4 width: spur lanes and lane width against the base road (path node lanes, measured band)
    bw = j['band'][1] - j['band'][0]
    ck('width match', cfg['lanes'] >= j['lanes'] and 3.0 <= cfg['lane_w'] <= 3.75,
       'spur %d x %.2f m lanes + %.1f m shoulders; base road %d lanes on a %.1f m band (%s); mouth %.1f m wide' % (
           cfg['lanes'], cfg['lane_w'], cfg['shoulder'], j['lanes'], bw, j['class'], 2 * W0))
    # 5 grade
    gr = np.abs(np.diff(z) / np.diff(s))
    gm = float(gr.max())
    ck('grade', gm <= cfg['max_grade'] + 1e-4, 'steepest %.1f%% at s %.0f m (limit %.0f%%); %.0f m long, %.2f m -> %.2f m' % (
        gm * 100, s[int(gr.argmax())], cfg['max_grade'] * 100, s[-1], z[0], z[-1]), max_grade=round(gm, 4))
    # 5b end height: the terrain envelope can lift a short road so it stays under max grade but ends above its target
    # (ref: the too_steep mutation ended 4 m high and passed every check)
    # The planned end is the target z, or the highest terrain across the end station + clearance when that is higher:
    # on a cross-slope the uphill edge lifts the end legitimately (review: a 2 % cross-slope over +-6 m failed).
    te = plan['terrain'][-1] if plan.get('terrain') else -1e9
    z_ok = max(plan['target'][2], te + cfg['clearance_m']) if te > -1e8 else plan['target'][2]
    dz_end = float(z[-1] - z_ok)
    ck('end height', abs(dz_end) <= cfg['seam_tol_m'], 'road ends %.2f m %s its planned end z %.2f (target %.2f, end terrain %s; limit %.2f m)' % (
        abs(dz_end), 'above' if dz_end > 0 else 'below', z_ok, plan['target'][2], '%.2f' % te if te > -1e8 else '-',
        cfg['seam_tol_m']), end_dz_m=round(dz_end, 3))
    # 6 cross slope
    xs, xs_t = [], []
    for si in s:
        W = rm.half_w(si)
        v = abs(rm.z_road(si, W * 0.95) - rm.z_road(si, 0)) / (W * 0.95)
        v2 = abs(rm.z_road(si, -W * 0.95) - rm.z_road(si, 0)) / (W * 0.95)
        (xs if si >= cfg['transition_m'] else xs_t).append(max(v, v2))
    xm = max(xs) if xs else 0
    xt = max(xs_t) if xs_t else 0
    ck('cross slope', xm <= cfg['max_cross'] + 1e-6 and xt <= 2 * cfg['max_cross'],
       'max %.1f%% on the spur (limit %.0f%%), %.1f%% inside the %.0f m mouth transition (follows the base road, limit %.0f%%)' % (
           xm * 100, cfg['max_cross'] * 100, xt * 100, cfg['transition_m'], 2 * cfg['max_cross'] * 100))
    ck('radius', plan['centreline']['min_radius'] >= cfg['min_radius_m'], 'tightest curve radius %.0f m (limit %.0f)' % (plan['centreline']['min_radius'], cfg['min_radius_m']))
    # 7 terrain: no base surface just above the new surface inside the footprint (it would show through)
    poke, pts, vpts = [], 0, []
    for si in np.arange(0.5, s[-1], 1.0):
        W = rm.half_w(si) + cfg['kerb_w'] + cfg['walk_w']
        for o in np.arange(-W, W + 1e-9, 0.5):
            p = rm.xy(si, o)
            zr = rm.z_road(si, max(-rm.half_w(si), min(rm.half_w(si), o))) + (cfg['kerb_h'] if abs(o) > rm.half_w(si) else 0)
            pts += 1
            vpts.append((float(si), float(o), float(p[0]), float(p[1]), float(zr)))
            for h in surf.all_at(p[0], p[1]):
                if zr + cfg['seam_tol_m'] < h[0] < zr + cfg['headroom_m']:
                    poke.append((round(si, 1), round(o, 1), round(h[0] - zr, 2), surf.owner[h[3]]))
                    break
    ck('terrain under surface', not poke, '%d of %d footprint points have base surface above the new surface%s' % (
        len(poke), pts, (': first ' + str(poke[:3])) if poke else ''), points=len(poke))
    # 8 clearance: live buildings, props and meshes inside the space above the road (boxes per 4 m)
    hits = {}
    for sa in np.arange(0.0, s[-1] - 0.5, 4.0):
        sb_ = min(sa + 4.0, s[-1])
        sm = (sa + sb_) / 2
        cxy, tt, nn = rm.frame(sm)
        W = max(rm.half_w(sa), rm.half_w(sb_)) + cfg['kerb_w'] + cfg['walk_w']
        g = (rm.z_road(sb_, 0) - rm.z_road(sa, 0)) / max(sb_ - sa, 1e-6)
        t3 = np.array([tt[0], tt[1], g]) / math.sqrt(1 + g * g)
        n3 = np.array([nn[0], nn[1], 0.0])
        u3 = np.cross(t3, n3)
        # the slab starts 0.25 m above the highest new surface of this segment (kerb tops, a mouth that follows the base road)
        top_rel = max(rm.z_road(si, o) - (rm.z_road(sa, 0) + g * (si - sa)) for si in (sa, sm, sb_) for o in np.linspace(-rm.half_w(si), rm.half_w(si), 9))
        bot = 0.25 + max(cfg['kerb_h'], top_rel)
        half = np.array([(sb_ - sa) / 2, W, (cfg['headroom_m'] - bot) / 2])
        cen = np.array([cxy[0], cxy[1], rm.z_road(sm, 0) + bot + half[2]])
        R = np.c_[t3, n3, u3]
        for own, kind, top in world.box_hits(cen, R, half):
            hits.setdefault(own, (kind, round(float(sm), 1)))
    # small base-game props the spec allows to hide (bushes, fences): they go to a hide list for a client script
    import fnmatch
    pats = cfg.get('hide_ok', [])
    hide_names = {k for k in hits if k.startswith('box:') and any(fnmatch.fnmatch(k[4:], p) for p in pats)}
    hide = []
    if hide_names:
        names = {n[4:] for n in hide_names}
        A = world.archetypes
        for e in world.entities:
            a = A.get(e['hash'])
            if not a or a['name'] not in names:
                continue
            p = np.array(e['pos'][:2])
            k = int(np.argmin(np.linalg.norm(rm.C - p, axis=1)))
            si = rm.s[k]
            off = float(np.dot(p - rm.C[k], rm.Nl[k]))
            reach = rm.half_w(si) + cfg['kerb_w'] + cfg['walk_w'] + float(np.max(np.abs(np.array(a['bbmax'][:2]) - np.array(a['bbmin'][:2])))) / 2
            if abs(off) <= reach and 0 <= si <= rm.s[-1] and abs(e['pos'][2] - rm.z_road(si, 0)) < 6:
                hide.append({'model': a['name'], 'pos': [round(float(v), 3) for v in e['pos']], 's': round(float(si), 1), 'offset': round(off, 1),
                             'r': round(float(np.abs(np.array([a['bbmin'][:2], a['bbmax'][:2]])).max()) * 1.42, 2)})
    rest = {k: v for k, v in hits.items() if k not in hide_names}
    ck('clearance', not rest, ('nothing live above the road up to %.1f m' % cfg['headroom_m'] if not rest else
       '%d live objects inside the road space: %s' % (len(rest), ', '.join('%s (%s at s %.0f)' % (k, v[0], v[1]) for k, v in list(rest.items())[:6]))) +
       ('; %d small base props to hide (hide_ok): %s' % (len(hide), ', '.join(sorted({h['model'] for h in hide}))) if hide else ''),
       owners=sorted(rest), hide=hide)
    # 9 visible ground (ref): the drawn ground can stand above its collision; the road then looks buried. Props on
    # this road's own hide list are gone in game, so they are looked through
    vp, vn = visible_poke(ctx.vworld or world, vpts, cfg['visible_m'], poke_cap(cfg, rm.half_w(0.0) + cfg['kerb_w'] + cfg['walk_w']), hide)
    if cfg['visible_max_m'] > VISIBLE_CAP:
        ck('visible ground cap', False, 'cfg.visible_max_m %.2f is above the %.2f m cap (a drawable that high over the collision is a prop or a wall, not ground)' % (
            cfg['visible_max_m'], VISIBLE_CAP))
    if vn:
        ck('visible ground', not vp, '%d of %d footprint points have drawable ground above the new surface by more than %.2f m%s' % (
            len(vp), vn, cfg['visible_m'], (': first ' + str(vp[:3]) + '; set "snap": "visible" to lift the road onto it') if vp else ''), points=len(vp))
    else:
        ck('visible ground', False, 'no drawable ground mesh in the world around the road (give the visible ground CSVs in `visible_world`): visible clearance not measured', hard=False, points=0)
    return out


# ---------------------------------------------------------------- files

TEX_KEYS = {'asphalt': 'asphalt', 'kerb': 'kerb', 'cap': 'kerb', 'walk': 'walk', 'skirt': 'skirt'}
SOLID = {'paint_w': (0.86, 0.86, 0.83), 'paint_y': (0.86, 0.62, 0.08)}
# kerb concrete (concrete_floor_worn_001): its normal map is almost flat, so prop-pipeline's DirectX curl test cannot
# tell dx from gl (dx 0.47 / gl 0.60, ref) and fails the chunk; the kerb goes without a normal map
NO_NORMAL = {'kerb'}


def write_obj(path, V, UV, F, FM, origin, tex):
    """Y-up OBJ for Blender's importer ((x, y, z) world -> (x, z, -y) file), vertices relative to origin, one material
    per surface with CC0 diff + normal maps (map_Kd, map_Bump)."""
    base = os.path.splitext(path)[0]
    mtl = base + '.mtl'
    used = sorted(set(FM))
    with open(mtl, 'w') as f:
        for m in used:
            f.write('newmtl %s\nKd 1 1 1\nNs 10\n' % m)
            if m in SOLID:
                f.write('Kd %.3f %.3f %.3f\n' % SOLID[m])
            else:
                t = tex[TEX_KEYS[m]]
                f.write('map_Kd %s\n' % t['diff'])
                if TEX_KEYS[m] not in NO_NORMAL:
                    f.write('map_Bump %s\n' % t['nor'])
            f.write('\n')
    keep = np.unique(F.reshape(-1))
    remap = -np.ones(len(V), int)
    remap[keep] = np.arange(len(keep))
    with open(path, 'w') as f:
        f.write('mtllib %s\n' % os.path.basename(mtl))
        for v in V[keep] - origin:
            f.write('v %.4f %.4f %.4f\n' % (v[0], v[2], -v[1]))
        for t in UV[keep]:
            f.write('vt %.5f %.5f\n' % (t[0], t[1]))
        for m in used:
            f.write('usemtl %s\ns 1\n' % m)
            for tri, fm in zip(F, FM):
                if fm == m:
                    a, b, c = remap[tri] + 1
                    f.write('f %d/%d %d/%d %d/%d\n' % (a, a, b, b, c, c))


def chunk_ranges(L, chunk_m):
    n = max(1, int(math.ceil(L / chunk_m)))
    e = np.linspace(0, L, n + 1)
    return [(float(e[k]), float(e[k + 1])) for k in range(n)]


def select(fs, a, b, last):
    return (fs >= a) & ((fs <= b) if last else (fs < b))


def find_tex(spec):
    tex = {}
    for k, prefix in spec['textures'].items():
        tex[k] = {'diff': prefix + '_diff_1k.jpg', 'nor': prefix + '_nor_gl_1k.jpg'}
        for p in tex[k].values():
            if not os.path.exists(p):
                raise RuntimeError('texture missing: ' + p)
    return tex


def build_chunks(ctx, vis, col, plan):
    cfg = ctx.cfg
    V, UV, F, FM, FS = vis.arrays()
    tex = find_tex(ctx.spec)
    skirt_key = ctx.skirt_key
    tex['skirt'] = tex[skirt_key]
    ranges = chunk_ranges(plan['length'], cfg['chunk_m'])
    chunks = []
    for k, (a, b) in enumerate(ranges):
        sel = select(FS, a, b, k == len(ranges) - 1)
        Fk = F[sel]
        pts = V[np.unique(Fk.reshape(-1))]
        lo, hi = pts.min(0), pts.max(0)
        origin = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
        nm = '%s_c%d' % (ctx.name, k)
        d = os.path.join(ctx.out, 'chunks', nm)
        os.makedirs(d, exist_ok=True)
        obj = os.path.join(d, nm + '.obj')
        write_obj(obj, V, UV, Fk, FM[sel], origin, tex)
        chunks.append({'name': nm, 's': [a, b], 'origin': origin.tolist(), 'obj': obj.replace('\\', '/'), 'tris': int(sel.sum()),
                       'size': (hi - lo).tolist(), 'bbmin': (lo - origin).tolist(), 'bbmax': (hi - origin).tolist(), 'dir': d.replace('\\', '/')})
    return chunks


def run_prop(ch, cfg):
    spec = {'name': ch['name'], 'out': ch['dir'] + '/prop', 'source': {'type': 'file', 'path': ch['obj']}, 'max_tris': max(60000, ch['tris'] * 2),
            'texture_max': 1024, 'collision': 'none', 'lod_dist': cfg['lod_dist'], 'flags': 32,
            'pbr': {'normal': 'file', 'source_convention': 'gl', 'bumpiness': 0.8}}
    sp = ch['dir'] + '/prop_spec.json'
    json.dump(spec, open(sp, 'w'), indent=1)
    t = time.time()
    r = subprocess.run([sys.executable, '-I', PROP, sp], capture_output=True, text=True, encoding='utf-8', errors='replace')
    last = [ln for ln in r.stdout.splitlines() if ln.startswith('BUILD')]
    return {'name': ch['name'], 'ok': r.returncode == 0, 'seconds': round(time.time() - t, 1), 'line': (last or [r.stdout[-300:]])[-1],
            'ydr': spec['out'] + '/stream/' + ch['name'] + '.ydr', 'ytyp': spec['out'] + '/stream/' + ch['name'] + '.ytyp'}


def read_T(csv):
    rows = mapkit.read_rows([csv])
    return np.array([list(map(float, p[2:11])) for p in rows.get('T', [])], float).reshape(-1, 3, 3), rows


class TriIdx(rl.Surface):
    """Surface over plain triangles (read-back meshes)."""

    def __init__(self, tri, cell=2.0):
        self.tri = np.asarray(tri, float).reshape(-1, 3, 3)
        self.mat = np.zeros(len(self.tri), int)
        self.owner = ['x'] * len(self.tri)
        n = np.cross(self.tri[:, 1] - self.tri[:, 0], self.tri[:, 2] - self.tri[:, 0])
        self.nrm = n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        self.cell = cell
        self.idx = mapkit.World._index(self.tri, cell)


def surface_gap(a_tris, b_idx, tol_window=0.3):
    """For the centroid of every walkable triangle of a, the nearest walkable surface of b at the same (x, y)."""
    n = np.cross(a_tris[:, 1] - a_tris[:, 0], a_tris[:, 2] - a_tris[:, 0])
    nz = np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    area = np.linalg.norm(n, axis=1) / 2
    worst, miss, cnt = 0.0, 0, 0
    for t in a_tris[(nz >= 0.6) & (area > 0.01)]:
        p = t.mean(0)
        hs = [h[0] for h in b_idx.all_at(p[0], p[1]) if h[2] >= 0.6 and abs(h[0] - p[2]) <= tol_window]
        cnt += 1
        if not hs:
            miss += 1
            continue
        worst = max(worst, min(abs(h - p[2]) for h in hs))
    return worst, miss, cnt


def collision(ctx, col, plan, chunks):
    V, UV, F, FM, FS = col.arrays()
    mats = sorted(set(FM))
    mat_ids = dict(MAT_IDS, skirt=rl.MAT['grass'] if ctx.skirt_key == 'skirt_grass' else rl.MAT['sand'])
    res = []
    ranges = [tuple(c['s']) for c in chunks]
    for k, (a, b) in enumerate(ranges):
        sel = select(FS, a, b, k == len(ranges) - 1)
        Fk = F[sel]
        keep = np.unique(Fk.reshape(-1))
        remap = -np.ones(len(V), int)
        remap[keep] = np.arange(len(keep))
        nm = '%s_col%d' % (ctx.name, k)
        d = os.path.join(ctx.out, 'collision')
        os.makedirs(d, exist_ok=True)
        mesh = {'verts': V[keep].tolist(), 'tris': remap[Fk].tolist(), 'thin_band': 0,
                'materials': [{'type': mat_ids[m]} for m in mats], 'tri_mat': [mats.index(m) for m in FM[sel]]}
        mj = os.path.join(d, nm + '.mesh.json')
        json.dump(mesh, open(mj, 'w'))
        xml = os.path.join(d, nm + '.ybn.xml')
        r = subprocess.run([sys.executable, '-I', MAKE_YBN, mj, xml], capture_output=True, text=True)
        ybn = os.path.join(ctx.out, 'stream', nm + '.ybn')
        if r.returncode != 0:
            res.append({'name': nm, 'ok': False, 'detail': r.stdout[-300:]})
            continue
        mapkit.xml2bin(xml, ybn)
        rb = os.path.join(d, nm + '.readback.csv')
        rl.roadkit('collf', ybn, rb)
        rows = [ln.rstrip('\n').split(',') for ln in open(rb) if ln.startswith('C,')]
        tri = np.array([list(map(float, p[5:14])) for p in rows], float).reshape(-1, 3, 3)
        want = V[Fk]
        # quantised vertices: compare sorted triangle centroids
        ca = np.sort(tri.mean(1).round(1).view([('x', float), ('y', float), ('z', float)]).ravel())
        err = 99.0
        if len(tri) == len(want):
            from scipy.spatial import cKDTree
            kd = cKDTree(want.reshape(-1, 3))
            err = float(kd.query(tri.reshape(-1, 3))[0].max())
        got_m = sorted({int(p[3]) for p in rows})
        flags = sorted({p[2] for p in rows})
        ok = len(tri) == len(want) and err <= 0.03 and got_m == sorted({mat_ids[m] for m in FM[sel]}) and all('MAP_DYNAMIC' in f for f in flags)
        res.append({'name': nm, 'ok': ok, 'tris': len(tri), 'want': len(want), 'max_vertex_err_m': round(err, 4), 'materials': got_m,
                    'flags': flags, 'ybn': ybn.replace('\\', '/'), 'readback': rb, 'n_centroids': len(ca)})
    return res


def light_spots(ctx, rm, world_vanilla_rows):
    """Street lights on the sidewalk, alternating sides every lights_every m, arm over the road."""
    cfg = ctx.cfg
    name = cfg['light_archetype']
    # the arm direction comes from the archetype box (its centre leans the way the arm reaches): the lights are
    # fragments (.yft) and MapVanilla's mesh of them is in bone space, the arm folded to the base (ref)
    a = mapkit.archetypes_from_rows(world_vanilla_rows, 'v').get(mapkit.joaat(name))
    if a is None:
        return [], 'no archetype %s in the base game' % name
    arm = (np.array(a['bbmin'][:2]) + np.array(a['bbmax'][:2])) / 2
    arm_ang = math.degrees(math.atan2(arm[1], arm[0]))
    hw = rm.half_w(rm.s[-1])
    out = []
    for k, si in enumerate(np.arange(cfg['kerb_radius'] + 8, rm.s[-1] - 3, cfg['lights_every'])):
        sg = 1 if k % 2 == 0 else -1
        o = sg * (hw + cfg['kerb_w'] + 0.45)
        p = rm.xy(si, o)
        z = rm.z_road(si, sg * hw) + cfg['kerb_h'] + 0.003 + cfg['walk_fall'] * 0.25
        _, tt, nn = rm.frame(si)
        want = -sg * nn                              # towards the road
        want_ang = math.degrees(math.atan2(want[1], want[0]))
        heading = (want_ang - arm_ang) % 360
        out.append({'id': 'light%d' % k, 'archetype': name, 'pos': [float(p[0]), float(p[1]), float(z)], 'heading': round(heading, 2), 's': float(si)})
    return out, 'arm reaches %.2f m at %.0f deg in model space' % (float(np.hypot(*arm)), arm_ang)


def write_ymap(ctx, chunks, lights, vrows):
    cfg = ctx.cfg
    ents = []
    A = mapkit.archetypes_from_rows(vrows, 'vanilla')
    for ch in chunks:
        ents.append({'archetype': ch['name'], 'pos': ch['origin'], 'rot': (0.0, 0.0, 0.0, 1.0), 'lod': cfg['lod_dist'], 'flags': 32,
                     'corners': mapkit.box_corners(ch['rb_min'], ch['rb_max'], ch['origin'], (0, 0, 0, 1))})
    la = A.get(mapkit.joaat(cfg['light_archetype']))
    for l in lights:
        q = mapkit.quat_heading(l['heading'])
        ents.append({'archetype': l['archetype'], 'pos': l['pos'], 'rot': mapkit.ymap_rot(q), 'lod': 100.0, 'flags': 32,
                     'corners': mapkit.box_corners(la['bbmin'], la['bbmax'], l['pos'], q)})
    smin, smax, emin, emax = mapkit.extents(ents)
    nm = ctx.name + '_map'
    xml = os.path.join(ctx.out, 'ymap', nm + '.ymap.xml')
    os.makedirs(os.path.dirname(xml), exist_ok=True)
    open(xml, 'w').write(mapkit.ymap_xml(nm, ents, smin, smax, emin, emax))
    ymap = os.path.join(ctx.out, 'stream', nm + '.ymap')
    mapkit.xml2bin(xml, ymap)
    rb = os.path.join(ctx.out, 'ymap', 'readback.csv')
    mapkit.dump([ymap], rb)
    rows = mapkit.read_rows([rb])
    got = [(int(p[2]), np.array(list(map(float, p[3:6])))) for p in rows.get('E', [])]
    err = max(float(np.abs(g[1] - np.array(e['pos'])).max()) for g, e in zip(got, ents)) if len(got) == len(ents) else 99
    hashes_ok = [g[0] for g in got] == [mapkit.joaat(e['archetype']) for e in ents]
    m = rows.get('M', [[None] * 20])[0]
    ext = np.array(list(map(float, m[4:16]))) if m[0] else np.zeros(12)
    ext_err = float(np.abs(ext - np.r_[smin, smax, emin, emax]).max())
    return {'ymap': ymap.replace('\\', '/'), 'entities': len(ents), 'read': len(got), 'pos_err_m': err, 'hashes_ok': hashes_ok,
            'extents_err_m': ext_err, 'light_archetype_found': la is not None}


# ---------------------------------------------------------------- main

def write_hide(ctx, hide):
    """Small base props in the road space (spec cfg.hide_ok): JSON plus a client script that hides each one with
    CreateModelHide at its exact position (radius 0.5 m). Nothing is hidden until a resource ships this script."""
    json.dump(hide, open(os.path.join(ctx.out, 'hide_props.json'), 'w'), indent=1)
    L = ['-- generated by map_road.py (ref): base-game props inside the new road ' + ctx.name, 'local hide = {']
    for h in hide:
        L.append('  {`%s`, vector3(%.3f, %.3f, %.3f)},' % (h['model'], *h['pos']))
    L += ['}', 'CreateThread(function()', '  for _, h in ipairs(hide) do', '    CreateModelHide(h[2].x, h[2].y, h[2].z, 0.5, h[1], true)', '  end', 'end)']
    open(os.path.join(ctx.out, 'hide_props.lua'), 'w').write(chr(10).join(L) + chr(10))


def finish(ctx, t0):
    ctx.T['total'] = round(time.time() - t0, 2)
    hard_ok = all(c['ok'] for c in ctx.checks if c['hard'])
    json.dump({'pass': hard_ok, 'checks': ctx.checks}, open(os.path.join(ctx.out, 'gate.json'), 'w'), indent=1)
    rep = {'pass': hard_ok, 'seconds': ctx.T, 'name': ctx.name, 'out': ctx.out, 'finished': time.strftime('%Y-%m-%dT%H:%M:%S')}
    rep.update(getattr(ctx, 'report', {}))
    json.dump(rep, open(os.path.join(ctx.out, 'report.json'), 'w'), indent=1)
    print('ROAD %s  %.1f s  (%s)' % ('PASS' if hard_ok else 'FAIL', ctx.T['total'], ', '.join('%s %.0fs' % kv for kv in ctx.T.items() if kv[0] != 'total')))
    return 0 if hard_ok else 1


def skirt_material(ctx, rm):
    """Sand or grass embankment: the commoner of the two under the road's edges."""
    sand = grass = 0
    for si in rm.s[::3]:
        for sg in (1, -1):
            p = rm.xy(si, sg * (rm.half_w(si) + 3))
            h = ctx.surf.sample(p[0], p[1], rm.z_road(si, 0), 3, 20)
            if h:
                sand += h[1] in (18, 19, 20, 21, 22, 23, 24)
                grass += h[1] in (46, 47, 48)
    return 'skirt_grass' if grass > sand else 'skirt_sand'


def mutations(ctx, world):
    res = []
    # too_steep: the planner either builds a steep road (grade) or keeps the grade and ends high (end height)
    expect = {'moved_join': 'seam on road edge', 'seam_step': 'seam step', 'too_steep': 'grade|end height', 'through_building': 'clearance'}
    for mut, want in expect.items():
        t = time.time()
        saved_spec, saved_join, saved_zt = dict(ctx.spec), ctx.join, ctx.zt
        if mut == 'through_building':
            ctx.spec = dict(ctx.spec, target=ctx.spec.get('mutation_building_target', {'x': -405.0, 'y': 6342.0}))
            ctx.zt = target_z(ctx)
            cands = rg.join_candidates(ctx.surf, ctx.ynds, (ctx.spec['target']['x'], ctx.spec['target']['y']), ctx.zt, dict(ctx.cfg, max_len=400))
            ctx.join, _ = rg.pick_join(cands, dict(ctx.cfg, max_len=400))
        rm, plan = do_plan(ctx, None if mut == 'through_building' else mut)
        vis, col = rg.build_geometry(rm, ctx.surf, ctx.cfg)
        g = geo_gate(ctx, rm, plan, vis, world)
        failed = [c['check'] for c in g if c['hard'] and not c['ok']]
        caught = any(w in failed for w in want.split('|'))
        res.append({'mutation': mut, 'expected_fail': want, 'failed': failed, 'caught': caught, 'seconds': round(time.time() - t, 1),
                    'detail': next((c['detail'] for c in g if c['check'] in want.split('|') and not c['ok']),
                                   next((c['detail'] for c in g if c['check'] in want.split('|')), ''))})
        print('MUTATION %-17s expected %-18s failed %s -> %s' % (mut, want, failed, 'CAUGHT' if caught else 'MISSED'))
        ctx.spec, ctx.join, ctx.zt = saved_spec, saved_join, saved_zt
    json.dump(res, open(os.path.join(ctx.out, 'mutations.json'), 'w'), indent=1)
    return res


def road_box(rm, pad=30):
    lo, hi = rm.C.min(0) - pad, rm.C.max(0) + pad
    return (lo[0], lo[1], hi[0], hi[1])


def main(argv):
    spec = json.load(open(argv[0], encoding='utf-8'))
    ctx = Ctx(spec)
    os.makedirs(ctx.out, exist_ok=True)
    os.makedirs(os.path.join(ctx.out, 'stream'), exist_ok=True)
    t0 = time.time()
    ctx.report = {}
    with timed(ctx, 'survey'):
        survey(ctx)
    with timed(ctx, 'join'):
        try:
            pick = do_join(ctx)
        except RuntimeError as e:
            ctx.check('join', False, str(e))
            return finish(ctx, t0)

    with timed(ctx, 'world'):
        world = load_world(ctx, tuple(ctx.region))
        vw = ctx.spec.get('visible_world')
        ctx.vworld = load_world(ctx, tuple(ctx.region), vw) if vw else world
    # try the feasible join candidates in order (shortest first) until one passes the whole geometric gate
    with timed(ctx, 'plan'):
        jd = json.load(open(os.path.join(ctx.out, 'join.json')))
        order = [pick] + [c for c in sorted(jd['candidates'], key=lambda c: (c['est_len'], c['angle']))
                          if c is not pick and c['class'] == pick['class'] and c['est_len'] <= ctx.cfg['max_len'] and c['node'] != pick['node']]
        tries, best = [], None
        for cand in order[:int(ctx.cfg.get('join_tries', 8))]:
            ctx.join = cand
            rm, plan = do_plan(ctx)
            vis, col = rg.build_geometry(rm, ctx.surf, ctx.cfg)
            g = geo_gate(ctx, rm, plan, vis, world)
            bad = [c['check'] for c in g if c['hard'] and not c['ok']]
            tries.append({'node': cand['node'], 'length': round(plan['length'], 1), 'failed': bad})
            print('try node %s: %.1f m, %s' % (cand['node'], plan['length'], 'passes' if not bad else 'fails ' + '; '.join(
                '%s (%s)' % (c['check'], c['detail'][:110]) for c in g if c['hard'] and not c['ok'])))
            if best is None or len(bad) < best[0]:
                best = (len(bad), cand, rm, plan, vis, col, g)
            if not bad:
                break
        _, ctx.join, rm, plan, vis, col, g = best   # none passes: go on with the one that failed the fewest checks (still a FAIL)
        ctx.report['join_tries'] = tries
        u = ctx.join
        ctx.check('join', True, 'node %s %s (%s, %d lanes, band %s m), mouth (%.2f, %.2f, %.2f) on %s; %d candidate(s) tried' % (
            u['node'], u['street'] or '(no name)', u['class'], u['lanes'], u['band'], *plan['mouth'],
            ctx.surf.matnames.get(u['mouth_mat'], u['mouth_mat']), len(tries)), hard=True)
        ctx.report['join'] = ctx.join
        json.dump(plan, open(os.path.join(ctx.out, 'plan.json'), 'w'))
        print('plan: node %s, %.1f m (needs >= %.1f m), radius >= %.0f m, z %.2f -> %.2f' % (
            ctx.join['node'], plan['length'], plan['lreq'], plan['centreline']['min_radius'], plan['z_start'], plan['z_end']))
    with timed(ctx, 'geometry'):
        ctx.skirt_key = skirt_material(ctx, rm)
        V, UV, F, FM, FS = vis.arrays()
        print('geometry: %d visual triangles, %d collision triangles, embankment %s' % (len(F), len(col.f), ctx.skirt_key))
    with timed(ctx, 'gate_geo'):
        for c in g:
            if c['check'] == 'clearance' and c.get('hide'):
                write_hide(ctx, c['hide'])
            ctx.check(c.pop('check'), c.pop('ok'), c.pop('detail'), c.pop('hard'), **c)
    if '--mutations' in argv:
        with timed(ctx, 'mutations'):
            ms = mutations(ctx, world)
            ctx.check('mutation tests', all(m['caught'] for m in ms), '; '.join('%s -> %s' % (m['mutation'], 'caught by ' + m['expected_fail'] if m['caught'] else 'MISSED') for m in ms))
            ctx.report['mutations'] = ms
    if '--no-build' in argv:
        return finish(ctx, t0)
    with timed(ctx, 'chunks'):
        chunks = build_chunks(ctx, vis, col, plan)
        with ThreadPoolExecutor(3) as ex:
            built = list(ex.map(lambda ch: run_prop(ch, ctx.cfg), chunks))
        for ch, b in zip(chunks, built):
            ch.update(b)
            ok = b['ok'] and os.path.exists(b['ydr'])
            if ok:
                for f in (b['ydr'], b['ytyp']):
                    shutil.copy(f, os.path.join(ctx.out, 'stream', os.path.basename(f)))
            ctx.check('chunk %s' % ch['name'], ok, 'prop-pipeline %s in %.0f s (%d tris, s %.0f-%.0f m)' % (b['line'][:80], b['seconds'], ch['tris'], ch['s'][0], ch['s'][1]))
    with timed(ctx, 'readback'):
        allv = []
        for ch in chunks:
            if not ch.get('ok'):
                continue
            rb = os.path.join(ch['dir'], 'readback.csv')
            mapkit.dump([ch['ydr'], ch['ytyp']], rb)
            tri, rows = read_T(rb)
            d = rows.get('D', [])
            a = rows.get('A', [])
            if d:
                ch['rb_min'], ch['rb_max'] = list(map(float, d[0][2:5])), list(map(float, d[0][5:8]))
            box_err = float(max(np.abs(np.array(ch['rb_min']) - ch['bbmin']).max(), np.abs(np.array(ch['rb_max']) - ch['bbmax']).max())) if d else 99
            arch_ok = bool(a) and int(a[0][2]) == mapkit.joaat(ch['name'])
            ctx.check('readback %s' % ch['name'], bool(d) and len(tri) == ch['tris'] and box_err <= 0.02 and arch_ok,
                      'CodeWalker: %d of %d triangles, box within %.3f m, ytyp archetype %s' % (len(tri), ch['tris'], box_err, 'ok' if arch_ok else 'MISSING'))
            allv.append(tri + np.array(ch['origin']))
        ctx.report['chunks'] = [{k: ch.get(k) for k in ('name', 's', 'origin', 'tris', 'seconds', 'ok')} for ch in chunks]
    with timed(ctx, 'collision'):
        cres = collision(ctx, col, plan, chunks)
        for c in cres:
            ctx.check('collision %s' % c['name'], c['ok'], 'read back %s/%s triangles, vertices within %s m, materials %s, flags %s' % (
                c.get('tris'), c.get('want'), c.get('max_vertex_err_m'), c.get('materials'), c.get('flags')))
        coll_tris = np.concatenate([read_T_col(c['readback']) for c in cres if c['ok']]) if any(c['ok'] for c in cres) else np.zeros((0, 3, 3))
        if allv and len(coll_tris):
            vis_t = np.concatenate(allv)
            g1, m1, n1 = surface_gap(coll_tris, TriIdx(vis_t))
            g2, m2, n2 = surface_gap(vis_t, TriIdx(coll_tris))
            ctx.check('collision = visual', g1 <= 0.05 and g2 <= 0.05 and m1 == 0 and m2 == 0,
                      'collision -> visual %.3f m (%d of %d points without visual), visual -> collision %.3f m (%d of %d without collision), limit 0.05' % (g1, m1, n1, g2, m2, n2))
    with timed(ctx, 'ymap'):
        vrows = mapkit.read_rows([ctx.vanilla_csv])
        lights, note = light_spots(ctx, rm, vrows)
        lres = []
        for l in lights:
            q = mapkit.quat_heading(l['heading'])
            A = mapkit.archetypes_from_rows(vrows, 'v')
            a = A.get(mapkit.joaat(l['archetype']))
            R = mapkit.rot_matrix(q)
            c = np.array(l['pos']) + R @ ((np.array(a['bbmin']) + np.array(a['bbmax'])) / 2)
            half = (np.array(a['bbmax']) - np.array(a['bbmin'])) / 2
            hits = world.box_hits(c, R, half, ignore_floor_below=l['pos'][2] + 0.1)
            lres.append((l['id'], [h[0] for h in hits]))
        bad = [x for x in lres if x[1]]
        ctx.check('street lights', not bad, '%d lights (%s), %s' % (len(lights), note, 'none touch live objects' if not bad else 'clash: %s' % bad), hard=False)
        if all(ch.get('rb_min') for ch in chunks):
            y = write_ymap(ctx, chunks, lights, vrows)
            ctx.check('ymap readback', y['read'] == y['entities'] and y['pos_err_m'] < 0.005 and y['hashes_ok'] and y['extents_err_m'] < 0.01 and y['light_archetype_found'],
                      '%d of %d entities read back, positions within %.4f m, archetypes %s, extents within %.4f m' % (
                          y['read'], y['entities'], y['pos_err_m'], 'match' if y['hashes_ok'] else 'DIFFER', y['extents_err_m']))
            ctx.report['ymap'] = y
            ctx.report['lights'] = lights
    with timed(ctx, 'ynd'):
        import road_ynd
        yres = road_ynd.build(ctx, rm, plan)
        for c in yres['checks']:
            ctx.check(c['check'], c['ok'], c['detail'], c.get('hard', True))
        ctx.report['ynd'] = {k: v for k, v in yres.items() if k != 'checks'}
    json.dump({'plan': {k: plan[k] for k in ('mouth', 't0', 'target', 'length', 'centreline')}, 'chunks': [{k: ch.get(k) for k in ('name', 'obj', 'origin', 's')} for ch in chunks],
               'lights': ctx.report.get('lights', []), 'skirt': ctx.skirt_key, 'region': ctx.region}, open(os.path.join(ctx.out, 'build.json'), 'w'), indent=1)
    if '--no-render' not in argv:
        with timed(ctx, 'render'):
            import road_render_job
            r = road_render_job.run(ctx, rm, plan, chunks)
            ctx.check('renders', r['ok'], r['detail'], hard=False)
    return finish(ctx, t0)


def read_T_col(csv):
    rows = [ln.rstrip('\n').split(',') for ln in open(csv) if ln.startswith('C,')]
    return np.array([list(map(float, p[5:14])) for p in rows], float).reshape(-1, 3, 3)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
