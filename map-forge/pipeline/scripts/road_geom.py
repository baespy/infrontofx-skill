"""Road planning and geometry for map_road.py (ref road track).

join candidates (vehicle path nodes on real roads) -> centreline (cubic Bezier from the road edge, radius-limited) ->
vertical profile (grade-limited, never under the terrain) -> cross-sections (crown, kerb returns at the mouth,
kerbs, sidewalks, embankment down to the terrain) -> triangle strips with materials, UVs in road coordinates.

Road frame: s = metres along the centreline from the seam, o = metres to the left of the direction of travel.
"""
import math

import numpy as np

import road_lib as rl

# ---------------------------------------------------------------- join


def join_candidates(surf, ynds, target, zt, cfg):
    """Every land vehicle node within cfg['search_radius'] of the target, measured at its real road surface:
    class (sealed / track), road band across, mouth point on the target side, height, slope, required length."""
    T = np.asarray(target[:2], float)
    g = cfg['max_grade']
    idx = {(y.area, n['id']): n for y in ynds.values() for n in y.nodes[:y.vc]}
    out = []
    for key, n in idx.items():
        c = n['pos']
        if n['water'] or np.hypot(*(c[:2] - T)) > cfg['search_radius']:
            continue
        if n['offroad'] and not cfg.get('allow_offroad', False):   # Flags0 bit 8: beach and field routes, no road under them
            continue
        nb = [idx[(l['area'], l['node'])]['pos'] for l in n['links'] if (l['area'], l['node']) in idx and not idx[(l['area'], l['node'])]['water']]
        if not nb:
            continue
        d = (nb[0] - nb[1])[:2] if len(nb) >= 2 else (nb[0] - c)[:2]
        if np.linalg.norm(d) < 1e-6:
            continue
        d = d / np.linalg.norm(d)
        h = surf.sample(c[0], c[1], c[2], 1.0, 1.5)
        if h is None:
            continue
        cls = 'sealed' if h[1] in rl.ROAD_MATS else 'track' if h[1] in rl.TRACK_MATS | {18, 19, 20} else None
        if cls is None:
            continue
        roadset = rl.ROAD_MATS if cls == 'sealed' else rl.ROAD_MATS | rl.TRACK_MATS | {18, 19, 20}
        offs, zs, ms = rl.cross_section(surf, c[:2], d, h[0], half=15.0, step=0.25)
        band = rl.road_band(offs, zs, ms, roadset)
        if band is None:
            continue
        fl = [rl.lanes(l) for l in n['links'] if (l['area'], l['node']) in idx]
        nl = max(1, max(a + b for a, b in fl)) if fl else 2
        cap = nl * 4.5 / 2 + 1.0              # a track band runs into the beach: cap it by the lane count
        band = (max(band[0], -cap), min(band[1], cap))
        nrm = np.array([-d[1], d[0]])
        sgn = 1.0 if np.dot(T - c[:2], nrm) > 0 else -1.0
        edge = band[1] if sgn > 0 else band[0]
        M = c[:2] + (edge - sgn * cfg['mouth_inset']) * nrm
        hm = surf.sample(M[0], M[1], h[0], 0.5, 0.5)
        if hm is None:
            continue
        pl = surf.plane(M[0], M[1], hm[0], r=1.0)
        t0 = sgn * nrm
        slope0 = float(np.dot(pl[0], t0)) if pl else 0.0
        dist = float(np.hypot(*(T - M)))
        ang = math.degrees(math.acos(max(-1, min(1, np.dot((T - M) / max(dist, 1e-6), t0)))))
        dz = abs(hm[0] - zt)
        lreq = required_length(hm[0], zt, slope0, cfg)
        est = max(dist * (1 + 0.004 * ang), lreq)
        poly = [idx[(l['area'], l['node'])]['pos'][:2].tolist() for l in n['links'] if (l['area'], l['node']) in idx]
        out.append({'node': list(key), 'street': n['street'], 'class': cls, 'node_pos': c.round(3).tolist(), 'dir': d.round(4).tolist(),
                    'band': [round(float(band[0]), 2), round(float(band[1]), 2)], 'lanes': nl, 'mouth': [float(M[0]), float(M[1]), float(hm[0])],
                    'mouth_mat': int(hm[1]), 't0': t0.round(5).tolist(), 'slope0': round(slope0, 4), 'dist': round(dist, 1), 'angle': round(ang, 1),
                    'lreq': round(lreq, 1), 'est_len': round(est, 1), 'dz': round(dz, 2), 'neighbours': poly})
    return out


def required_length(z0, zt, slope0, cfg):
    """Shortest spur whose constant middle grade stays at 97 % of max_grade, after the vertical curves that turn the
    road's own slope at the mouth (slope0) into the spur grade and the grade into level at the end (see plan_profile)."""
    g = cfg['max_grade'] * 0.97
    Lv = cfg['vcurve_m']
    dz = zt - z0
    g0 = float(np.clip(slope0, -cfg['max_grade'], cfg['max_grade']))
    # dz = g0 Lv / 2 + gm (L - Lv), |gm| <= g
    return Lv + abs(dz - g0 * Lv / 2) / g


def mouth_gaps(surf, j, M, nl0, W0, cfg):
    """Distance of the two mouth corners and the centre from the base road band edge (+ = off the road), measured
    across the base road at the nearest point of the join node's polyline. Returns (gaps, |edge| at the centre)."""
    c = np.array(j['node_pos'][:2])
    segs = [(c, np.array(q)) for q in j['neighbours']]
    roadset = rl.ROAD_MATS if j['class'] == 'sealed' else rl.ROAD_MATS | rl.TRACK_MATS | {18, 19, 20}
    cap = j['lanes'] * 4.5 / 2 + 1.0
    gaps, ec = [], 0.0
    for o in (-W0, 0.0, W0):
        p = np.asarray(M[:2], float) + o * np.asarray(nl0)
        best = None
        for a, b in segs:
            ab = b - a
            t = float(np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-9), 0, 1))
            f = a + t * ab
            dd = float(np.linalg.norm(p - f))
            if best is None or dd < best[0]:
                best = (dd, f, ab / max(np.linalg.norm(ab), 1e-9))
        dd, f, dl = best
        nl_ = np.array([-dl[1], dl[0]])
        side = 1.0 if np.dot(p - f, nl_) > 0 else -1.0
        offs, zs, ms = rl.cross_section(surf, f, dl, j['mouth'][2], half=15.0, step=0.25)
        b = rl.road_band(offs, zs, ms, roadset)
        e = abs(float(np.clip((b[1] if side > 0 else b[0]), -cap, cap))) if b else 0.0
        if o == 0.0:
            ec = e
        gaps.append(round(float(side * np.dot(p - f, nl_) - e), 3))
    return gaps, ec


def pick_join(cands, cfg):
    """Sealed road first when one fits within max_len; else the shortest track. Returns (pick, per-class summary)."""
    summary = {}
    for cls in ('sealed', 'track'):
        cs = sorted([c for c in cands if c['class'] == cls], key=lambda c: c['est_len'])
        if cs:
            b = cs[0]
            summary[cls] = {'best_node': b['node'], 'street': b['street'], 'est_len': b['est_len'], 'dist': b['dist'], 'dz': b['dz'],
                            'lreq': b['lreq'], 'fits': bool(b['est_len'] <= cfg['max_len']), 'candidates': len(cs)}
    for cls in ('sealed', 'track'):
        if cls == 'track' and not cfg.get('allow_track', True):
            continue
        cs = sorted([c for c in cands if c['class'] == cls and c['est_len'] <= cfg['max_len']], key=lambda c: (c['est_len'], c['angle']))
        if cs:
            return cs[0], summary
    return None, summary


# ---------------------------------------------------------------- centreline


def bezier(P, n=400):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3) * P[0] + 3 * ((1 - t) ** 2) * t * P[1] + 3 * (1 - t) * t * t * P[2] + t ** 3 * P[3]


def poly_len(p):
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def min_radius(p):
    a, b, c = p[:-2], p[1:-1], p[2:]
    ab, bc, ca = np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)
    cr = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
    r = ab * bc * ca / np.maximum(2 * cr, 1e-12)
    return float(r.min()) if len(r) else 1e9


def plan_centreline(M, t0, T, lreq, cfg):
    """Cubic Bezier from mouth M (leaving along t0) to the target T, end heading searched: the shortest curve that is
    at least lreq long, has radius >= min_radius_m and stays straight over the kerb returns."""
    M, t0, T = np.asarray(M, float), np.asarray(t0, float), np.asarray(T, float)
    D = float(np.linalg.norm(T - M))
    best = None
    for phi in range(0, 360, 5):
        t1 = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi))])
        for a in np.linspace(0.2, 1.2, 11):
            for b in np.linspace(0.1, 1.2, 12):
                P = [M, M + a * D * t0, T - b * D * t1, T]
                p = bezier(P)
                L = poly_len(p)
                R = min_radius(p)
                if R < cfg['min_radius_m']:
                    continue
                # the first kerb_radius + 4 m must stay straight (the kerb returns are built in the road frame)
                k = np.searchsorted(np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))], cfg['kerb_radius'] + 4)
                q = p[:k] - M
                dev = float(np.abs(t0[0] * q[:, 1] - t0[1] * q[:, 0]).max()) if k > 1 else 0.0
                if dev > 0.15:
                    continue
                short = max(0.0, lreq - L)
                score = short * 100 + (L - max(lreq, D)) + 2000.0 / R
                if best is None or score < best[0]:
                    best = (score, P, L, R, phi, a, b)
    if best is None:
        raise RuntimeError('no centreline: radius %.0f m cannot be met from the mouth to the target' % cfg['min_radius_m'])
    return {'ctrl': [list(map(float, q)) for q in best[1]], 'length': best[2], 'min_radius': best[3], 'end_heading_math': best[4]}


def resample(ctrl, stations):
    p = bezier([np.asarray(q, float) for q in ctrl], 4000)
    cum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    C = np.c_[np.interp(stations, cum, p[:, 0]), np.interp(stations, cum, p[:, 1])]
    Tg = np.gradient(C, axis=0)
    Tg /= np.linalg.norm(Tg, axis=1)[:, None]
    return C, Tg, cum[-1]


def stations_for(L, cfg):
    """Dense stations over the kerb returns (angle steps of the quarter circle), then every station_m."""
    Rk = cfg['kerb_radius']
    th = np.radians(np.linspace(90, 0, 13))
    s_ret = Rk - Rk * np.sin(th)
    rest = np.arange(Rk + cfg['station_m'], L, cfg['station_m'])
    s = np.unique(np.r_[s_ret, rest, L].round(4))
    return s[s <= L + 1e-6]


# ---------------------------------------------------------------- profile


def footprint_terrain(surf, C, Nl, s, zguess, half):
    """Highest base surface across the footprint at each station (None where nothing is under it)."""
    out = np.full(len(s), -1e9)
    for i in range(len(s)):
        for o in np.arange(-half, half + 1e-9, 0.5):
            p = C[i] + o * Nl[i]
            h = surf.sample(p[0], p[1], zguess[i], 8.0, 25.0, walk=0.0)
            if h is not None:
                out[i] = max(out[i], h[0])
    return out


def plan_profile(s, z0, zt, slope0, terrain, cfg):
    """z(s): grade ramps from the road slope at the mouth to a constant grade and back to 0 at the end (vertical
    curves of vcurve_m), then lifted onto a grade-limited envelope of the terrain so the road never runs under it."""
    L = s[-1]
    g = cfg['max_grade']
    Lv = min(cfg['vcurve_m'], L / 4)
    g0 = float(np.clip(slope0, -g, g))
    gm = ((zt - z0) - g0 * Lv / 2) / (L - Lv)
    gr = np.where(s < Lv, g0 + (gm - g0) * s / Lv, np.where(s > L - Lv, gm * (L - s) / Lv, gm))
    z = z0 + np.r_[0, np.cumsum((gr[1:] + gr[:-1]) / 2 * np.diff(s))]
    z += (zt - z[-1]) * s / L            # close the small integration error at the end
    lb = terrain + cfg['clearance_m']
    lb[s < cfg['kerb_radius'] * 0.5] = -1e9   # on the mouth the road surface itself is the reference
    gl = g * 0.97
    env = np.full(len(s), -1e9)
    for k in np.nonzero(lb > -1e8)[0]:
        env = np.maximum(env, lb[k] - gl * np.abs(s - s[k]))
    z = np.maximum(z, env)
    z[0] = z0
    return z


# ---------------------------------------------------------------- geometry


class Mesh:
    """Triangles with material, UV and the station s of each triangle (for chunking)."""

    def __init__(self):
        self.v, self.uv, self.f, self.fm, self.fs = [], [], [], [], []

    def grid(self, P, UV, S, mat, flip=False):
        """P (rows, cols, 3) world points, UV (rows, cols, 2), S (rows,) station per row: quads -> 2 triangles each."""
        P, UV = np.asarray(P, float), np.asarray(UV, float)
        r, c = P.shape[:2]
        base = len(self.v)
        self.v.extend(P.reshape(-1, 3).tolist())
        self.uv.extend(UV.reshape(-1, 2).tolist())
        for i in range(r - 1):
            for j in range(c - 1):
                a, b, cc, d = base + i * c + j, base + i * c + j + 1, base + (i + 1) * c + j + 1, base + (i + 1) * c + j
                sm = float((S[i] + S[i + 1]) / 2)
                for t in ((a, b, cc), (a, cc, d)):
                    if len({tuple(self.v[k]) for k in t}) < 3:
                        continue
                    self.f.append(t[::-1] if flip else t)
                    self.fm.append(mat)
                    self.fs.append(sm)

    def arrays(self):
        return np.array(self.v, float), np.array(self.uv, float), np.array(self.f, int).reshape(-1, 3), np.array(self.fm), np.array(self.fs)


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class RoadModel:
    """Everything needed to evaluate the road surface anywhere in road coordinates."""

    def __init__(self, cfg, s, C, Tg, z, base_dz, surf):
        self.cfg, self.s, self.C, self.Tg, self.zc = cfg, s, C, Tg, z
        self.Nl = np.c_[-Tg[:, 1], Tg[:, 0]]
        self.base_o, self.base_z = base_dz
        self.surf = surf

    def frame(self, s):
        x = np.interp(s, self.s, self.C[:, 0])
        y = np.interp(s, self.s, self.C[:, 1])
        tx = np.interp(s, self.s, self.Tg[:, 0])
        ty = np.interp(s, self.s, self.Tg[:, 1])
        n = math.hypot(tx, ty)
        return np.array([x, y]), np.array([tx / n, ty / n]), np.array([-ty / n, tx / n])

    def xy(self, s, o):
        c, t, nl = self.frame(s)
        return c + o * nl

    def half_w(self, s):
        c = self.cfg
        Rk = c['kerb_radius']
        hw = c['lanes'] * c['lane_w'] / 2 + c['shoulder']
        if s >= Rk:
            return hw
        return hw + Rk - math.sqrt(max(0.0, Rk * Rk - (Rk - s) ** 2))

    def cross(self, s, o):
        c = self.cfg
        hw = c['lanes'] * c['lane_w'] / 2 + c['shoulder']
        crown = -c['crown'] * min(abs(o), hw)
        w = smoothstep(s / c['transition_m'])
        base = np.interp(o, self.base_o, self.base_z)
        return (1 - w) * base + w * crown

    def z_road(self, s, o):
        return float(np.interp(s, self.s, self.zc)) + self.cross(s, o)


def mouth_profile(surf, M, z0, nl0, half):
    o = np.arange(-half, half + 1e-9, 0.25)
    dz = []
    for oo in o:
        p = np.asarray(M[:2]) + oo * nl0
        h = surf.sample(p[0], p[1], z0, 0.6, 0.6)
        dz.append((h[0] - z0) if h else np.nan)
    dz = np.array(dz)
    if np.isnan(dz).any():
        good = ~np.isnan(dz)
        dz = np.interp(o, o[good], dz[good])
    return o, dz


def build_geometry(rm, surf, cfg):
    """Visual and collision triangles in world space. Materials: asphalt, kerb, walk, skirt, cap, paint_w, paint_y."""
    m = Mesh()
    c = cfg
    s = rm.s
    L = s[-1]
    Rk, kw, kh, ww = c['kerb_radius'], c['kerb_w'], c['kerb_h'], c['walk_w']
    hw = c['lanes'] * c['lane_w'] / 2 + c['shoulder']
    T_A, T_W, T_K, T_S = c['tile_asphalt'], c['tile_walk'], 1.0, c['tile_skirt']

    def P3(si, o, z):
        p = rm.xy(si, o)
        return [p[0], p[1], z]

    # carriageway: 9 columns across (flare included)
    cols = np.linspace(-1, 1, 9)
    P, UV = [], []
    for si in s:
        W = rm.half_w(si)
        row, uv = [], []
        for k in cols:
            o = k * W
            row.append(P3(si, o, rm.z_road(si, o)))
            uv.append([o / T_A, si / T_A])
        P.append(row)
        UV.append(uv)
    m.grid(P, UV, s, 'asphalt', flip=True)

    # kerbs, sidewalks, embankment per side; kerb returns over s < Rk as quarter circles in road coordinates
    th = np.radians(np.linspace(90, 0, 13))
    for sg in (1, -1):
        # rows: return arc (theta) then straight stations
        rows = []
        for t in th:
            rows.append(('arc', t))
        for si in s[s > Rk + 1e-6]:
            rows.append(('str', si))

        def pt(row, r):
            """r = metres from the carriageway edge outwards (0 = kerb face)."""
            kind, v = row
            if kind == 'arc':
                rr = Rk - r
                si = Rk - rr * math.sin(v)
                o = sg * (hw + Rk - rr * math.cos(v))
                return si, o
            return v, sg * (hw + r)

        def outward(row):
            kind, v = row
            if kind == 'arc':   # towards the arc centre
                return np.array([math.sin(v), sg * math.cos(v)])
            return np.array([0.0, float(sg)])

        Pk, Uk, Pw, Uw, Ss, Pskirt, Uskirt = [], [], [], [], [], [], []
        arcl = 0.0
        prev = None
        for row in rows:
            si_e, o_e = pt(row, 0.0)
            ze = rm.z_road(si_e, o_e)
            zt_ = ze + kh
            if prev is not None:
                arcl += float(np.hypot(si_e - prev[0], o_e - prev[1]))
            prev = (si_e, o_e)
            kerb = []
            for r, zz in ((0.0, ze - 0.02), (0.0, zt_), (kw, zt_ + 0.003)):
                si_, o_ = pt(row, r)
                kerb.append(P3(si_, o_, zz))
            Pk.append(kerb)
            Uk.append([[0, arcl / T_K], [0.15, arcl / T_K], [0.3, arcl / T_K]])
            walk = []
            for r in (kw, kw + ww / 2, kw + ww):
                si_, o_ = pt(row, r)
                walk.append(P3(si_, o_, zt_ + 0.003 + c['walk_fall'] * (r - kw)))
            Pw.append(walk)
            Uw.append([[(r - kw) / T_W, arcl / T_W] for r in (kw, kw + ww / 2, kw + ww)])
            Ss.append(si_e)
            # embankment from the sidewalk edge down to the terrain (slope 1:skirt_slope), buried skirt_bury m
            si_o, o_o = pt(row, kw + ww)
            zo = zt_ + 0.003 + c['walk_fall'] * ww
            dvec = outward(row)
            pts = [P3(si_o, o_o, zo)]
            hz = None
            x = 0.0
            base_xy = rm.xy(si_o, o_o)
            _, tt, nn = rm.frame(si_o)
            world_dir = dvec[0] * tt + dvec[1] * nn
            for _ in range(6):
                q = base_xy + world_dir * x
                h = surf.sample(q[0], q[1], zo, 1.0, 30.0, walk=0.0)
                hz = h[0] if h else zo - 1.0
                x_new = max(0.0, (zo - hz)) * c['skirt_slope']
                if abs(x_new - x) < 0.05:
                    x = x_new
                    break
                x = x_new
            x = min(x, c['skirt_max_m'])
            q = base_xy + world_dir * (x + 0.3)
            h = surf.sample(q[0], q[1], zo, 1.0, 30.0, walk=0.0)
            hz = h[0] if h else zo - 1.0
            pts.append([q[0], q[1], min(hz, zo) - c['skirt_bury']])
            Pskirt.append(pts)
            Uskirt.append([[0, arcl / T_S], [(x + 0.3) / T_S, arcl / T_S]])
        flip = sg < 0
        m.grid(Pk, Uk, Ss, 'kerb', flip=sg > 0)       # columns run outwards: the left side needs the other winding
        m.grid(Pw, Uw, Ss, 'walk', flip=sg > 0)
        m.grid(Pskirt, Uskirt, Ss, 'skirt', flip=sg > 0)
        # caps at the seam: the end of the kerb return and sidewalk, down to the ground
        row0 = rows[0]
        prof = [pt(row0, r) for r in (0.0, kw, kw + ww)]
        zs_ = [rm.z_road(*prof[0]) + kh, rm.z_road(*prof[0]) + kh + 0.003, rm.z_road(*prof[0]) + kh + 0.003 + c['walk_fall'] * ww]
        top = [P3(si_, o_, zz) for (si_, o_), zz in zip(prof, zs_)]
        bot = []
        for (si_, o_), zz in zip(prof, zs_):
            q = rm.xy(si_, o_)
            h = surf.sample(q[0], q[1], zz, 0.5, 5.0)
            bot.append([q[0], q[1], (h[0] if h else zz - kh) - 0.05])
        m.grid([top, bot], [[[0, 0], [0.3, 0], [2, 0]], [[0, 0.3], [0.3, 0.3], [2, 0.3]]], [0, 0], 'cap', flip=flip)
    # end cap across the whole section at s = L
    W = rm.half_w(L)
    oo = [-(W + kw + ww), -(W + kw), -W, -W, 0, W, W, W + kw, W + kw + ww]
    top, bot = [], []
    for i, o in enumerate(oo):
        zr = rm.z_road(L, o if abs(o) <= W else math.copysign(W, o))
        zz = zr + (kh if (abs(o) > W or i in (2, 6)) else 0)   # 2 and 6: kerb top above the carriageway edge
        top.append(P3(L, o, zz))
        q = rm.xy(L, o)
        h = surf.sample(q[0], q[1], zz, 0.5, 30.0, walk=0.0)
        bot.append([q[0], q[1], (h[0] if h else zz - 1) - c['skirt_bury']])
    m.grid([top, bot], [[[o / 2, 0] for o in oo], [[o / 2, 0.5] for o in oo]], [L, L], 'cap', flip=True)
    vis = Mesh()
    vis.v, vis.uv, vis.f, vis.fm, vis.fs = list(m.v), list(m.uv), list(m.f), list(m.fm), list(m.fs)
    paint(vis, rm, cfg)
    return vis, m


def paint(m, rm, cfg):
    """Lane markings as thin strips paint_lift m above the asphalt: edge lines (white), double centre line (yellow),
    stop line on the lane that leaves the spur."""
    c = cfg
    hw_l = c['lanes'] * c['lane_w'] / 2
    lift = c['paint_lift']
    Rk = c['kerb_radius']
    s0, s1 = Rk + 0.3, rm.s[-1] - 1.0

    def strip(o0, o1, sa, sb, mat):
        ss = np.r_[np.arange(sa, sb, 1.0), sb]
        P = [[[*rm.xy(si, o), rm.z_road(si, o) + lift] for o in (o0, o1)] for si in ss]
        UV = [[[0, si], [0.1, si]] for si in ss]
        m.grid(P, UV, ss, mat, flip=True)
    for sg in (1, -1):
        e = sg * (hw_l - 0.05)
        strip(min(e, e - sg * 0.12), max(e, e - sg * 0.12), s0, s1, 'paint_w')
        strip(min(sg * 0.08, sg * 0.20), max(sg * 0.08, sg * 0.20), s0 + 1.5, s1, 'paint_y')
    strip(0.25, hw_l - 0.25, s0, s0 + 0.45, 'paint_w')   # stop line (traffic leaving the spur keeps right: o > 0)
