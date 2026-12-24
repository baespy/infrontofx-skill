"""A real-looking MLO building through map_mlo (ref training track): a 14 x 10 m car showroom with a back office.

    python -I mlo_building.py <out dir> [--assets <dir of CC0 materials>] [--at x,y,heading] [--no-mutations] [--no-render]

Steps (seconds of each go to <out>/report.json):
  site      base-game ground (MapVanilla) + the live snapshot (map-snapshot/latest.json world_csv) under the footprint;
            the floor goes 0.12 m above the highest ground, the plinth 0.4 m below the lowest, steps cover the front drop
  textures  ambientCG 1K JPG sets (Color, NormalDX, Roughness) -> PNG at power-of-two sizes; sign and glass made here
  geometry  three shell parts (exterior in limbo, one per room) + collision OBJ, all with world-scale UVs (mlo_geom)
  mlo       map_mlo.run: Blender/Sollumz shell ydrs (mlo_shell), ytyp, ybn, ymap, CodeWalker read-back gate (+ mutations)
  render    mlo_render: exterior day, interior through the door, top cut-away (Blender -b, from the read-back ydrs)
Interior space: x across the facade, y depth (facade at -y), z up, floor top at z = 0, origin at the footprint centre.
"""
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mapkit  # noqa: E402
from mlo_geom import Mesh  # noqa: E402

NAME = 'ez_mlo_showroom'
W2, D2, T = 7.0, 5.0, 0.3            # half outer width / depth, exterior wall thickness
XI, YI = W2 - T, D2 - T               # inner faces
H, C, PAR, CAP = 4.5, 4.2, 5.2, 5.3   # wall top = roof top, ceiling, parapet top, cap top
PY0, PY1 = 1.5, 1.65                  # partition wall
PM = (PY0 + PY1) / 2
BASE = 0.45                           # base course / window sill height
PL = (W2 + 0.5, -D2 - 1.6, D2 + 0.5)  # plinth half width, front edge (terrace), back edge
FR = 0.07                             # window / door frame member

# openings: (name, wall, span lo, span hi, z lo, z hi, kind)
OPEN = [('door', 'front', -1.06, 1.06, 0.0, 2.6, 'door'),
        ('win_l', 'front', -6.3, -1.6, BASE, 3.3, 'window'),
        ('win_r', 'front', 1.6, 6.3, BASE, 3.3, 'window'),
        ('win_e', 'east', -3.9, 0.6, BASE, 3.3, 'window'),
        ('win_b', 'back', -5.6, -2.0, 0.9, 2.5, 'window'),
        ('pdoor', 'part', 3.6, 4.6, 0.0, 2.2, 'door'),
        ('pwin', 'part', -5.8, -1.8, 0.9, 2.2, 'window')]

MATS = {  # name: (ambientCG id or None, tile metres (u, v), shader, colour for the OBJ preview)
    'facade': ('PaintedPlaster017', (2.0, 1.0), 'normal_spec', (0.92, 0.91, 0.88)),
    'brick': ('Bricks090', (1.5, 1.5), 'normal_spec', (0.62, 0.35, 0.25)),
    'concrete': ('Concrete034', (1.1, 0.55), 'normal_spec', (0.7, 0.7, 0.68)),
    'stone': ('Concrete049', (1.1, 1.1), 'normal_spec', (0.45, 0.45, 0.44)),
    'frame': ('Metal046B', (1.0, 1.0), 'normal_spec', (0.12, 0.12, 0.13)),
    'metal': ('Metal055A', (1.0, 1.0), 'normal_spec', (0.6, 0.6, 0.62)),
    'gravel': ('Gravel043', (1.6, 1.6), 'normal_spec', (0.45, 0.45, 0.43)),
    'int_wall': ('Plaster001', (2.0, 2.0), 'normal_spec', (0.93, 0.93, 0.92)),
    'ceiling': ('OfficeCeiling001', (3.85, 3.85), 'normal_spec', (0.95, 0.95, 0.95)),
    'floor_tile': ('Tiles140', (2.0, 2.0), 'normal_spec', (0.2, 0.2, 0.21)),
    'floor_wood': ('WoodFloor051', (1.8, 1.8), 'normal_spec', (0.6, 0.4, 0.25)),
    'tile_white': ('Tiles141', (2.0, 2.0), 'normal_spec', (0.9, 0.9, 0.88)),
    'sign': (None, (1.0, 1.0), 'default', (0.1, 0.1, 0.1)),
    'glass': (None, (2.0, 2.0), 'glass_pv', (0.6, 0.7, 0.75)),
}
TEX_PX = {'floor_tile': 1024, 'facade': 1024}   # others 512 (normal 512, spec 256)


# ---------------------------------------------------------------- site

def site(out, at, world_csvs):
    """Real ground under the plinth footprint (rotated by heading), from base game + live snapshot."""
    os.makedirs(out, exist_ok=True)
    x, y, hd = at
    R = np.array([[math.cos(math.radians(hd)), -math.sin(math.radians(hd))], [math.sin(math.radians(hd)), math.cos(math.radians(hd))]])
    pad = 14.0
    region = (x - pad, y - pad, x + pad, y + pad)
    vcsv = out + '/vanilla_site.csv'
    if not os.path.exists(vcsv):   # 50 m around: the renders show the real terrain too
        mapkit.vanilla((x - 50, y - 50, x + 50, y + 50), vcsv)
    w = mapkit.World([vcsv] + list(world_csvs), region=region)

    def g(lx, ly):
        wx, wy = R @ np.array([lx, ly]) + (x, y)
        r = w.ground(wx, wy, 0.0, up=40, down=40)
        return (r[0], r[1]) if r else (None, None)
    grid = []
    for lx in np.arange(-PL[0], PL[0] + 0.01, 0.5):
        for ly in np.arange(PL[1], PL[2] + 0.01, 0.5):
            z, own = g(lx, ly)
            grid.append((lx, ly, z, own))
    zs = [p[2] for p in grid if p[2] is not None]
    miss = sum(1 for p in grid if p[2] is None)
    front = []
    for lx in np.arange(-2.2, 2.21, 0.4):
        for dy in (0.3, 0.8, 1.3, 1.8, 2.3, 2.8):
            z, _ = g(lx, PL[1] - dy)
            if z is not None:
                front.append(z)
    near = [e for e in w.entities if np.hypot(e['pos'][0] - x, e['pos'][1] - y) < 12]
    floor = round(max(zs) + 0.12, 2)
    res = {'at': [x, y, hd], 'ground_min': round(min(zs), 3), 'ground_max': round(max(zs), 3), 'samples': len(grid), 'missing': miss,
           'floor_z': floor, 'plinth_bottom_local': round(min(zs) - 0.4 - floor, 3), 'front_ground_local': round(float(np.median(front)) - floor, 3) if front else -0.3,
           'owners': sorted({p[3] for p in grid if p[3]}), 'entities_within_12m': [{'hash': e['hash'], 'pos': [round(v, 2) for v in e['pos']]} for e in near],
           'world': [vcsv] + list(world_csvs), 'grid': [[round(p[0], 2), round(p[1], 2), None if p[2] is None else round(p[2], 3)] for p in grid]}
    json.dump(res, open(out + '/site.json', 'w'), indent=1)
    return res


# ---------------------------------------------------------------- textures

def textures(assets, out):
    """PNG sources for mlo_shell: <out>/tex/<mat>.png, <mat>_n.png (DirectX normal), <mat>_s.png (spec from roughness)."""
    from PIL import Image, ImageDraw, ImageFont
    td = out + '/tex'
    os.makedirs(td, exist_ok=True)
    info = {}
    for mat, (aid, tile, shader, col) in MATS.items():
        if not aid:
            continue
        d = os.path.join(assets, aid)
        pick = lambda key: next((os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith('_%s.jpg' % key)), None)
        c, n, r = pick('Color'), pick('NormalDX'), pick('Roughness')
        if not (c and n and r):
            raise SystemExit('material %s: %s lacks Color/NormalDX/Roughness jpg' % (mat, d))
        px = TEX_PX.get(mat, 512)
        im = Image.open(c).convert('RGB')
        k = px / max(im.size)
        size = (max(4, int(im.size[0] * k)), max(4, int(im.size[1] * k)))
        im.resize(size, Image.LANCZOS).save(td + '/%s.png' % mat)
        Image.open(n).convert('RGB').resize((min(512, size[0]), min(512, size[1]) if size[1] <= size[0] else 512), Image.LANCZOS).save(td + '/%s_n.png' % mat)
        rr = np.asarray(Image.open(r).convert('L').resize((max(4, size[0] // 2), max(4, size[1] // 2)), Image.LANCZOS)).astype(np.float32) / 255
        sp = (np.clip((1 - rr) * 0.8, 0, 1) * 255).astype(np.uint8)
        Image.fromarray(np.dstack([sp] * 3), 'RGB').save(td + '/%s_s.png' % mat)
        info[mat] = {'source': 'ambientCG ' + aid + ' (CC0)', 'files': [os.path.basename(c), os.path.basename(n), os.path.basename(r)], 'size': list(size)}
    # sign: 13.2 x 0.8 m band, drawn at its true aspect then squeezed into 1024 x 128
    band = 2 * 6.6, 0.8
    cw, ch = 2112, 128
    im = Image.new('RGB', (cw, ch), (24, 25, 28))
    dr = ImageDraw.Draw(im)
    try:
        fb, fs = ImageFont.truetype('arialbd.ttf', 82), ImageFont.truetype('arial.ttf', 30)
    except OSError:
        fb = fs = ImageFont.load_default()
    dr.rectangle([0, 0, cw, 6], fill=(200, 30, 36))
    dr.rectangle([0, ch - 7, cw, ch], fill=(200, 30, 36))
    t1 = 'PALETO  MOTORS'
    w1 = dr.textlength(t1, font=fb)
    dr.text(((cw - w1) / 2, 14), t1, font=fb, fill=(240, 240, 236))
    dr.text((40, 48), 'SALES  ·  SERVICE', font=fs, fill=(190, 190, 190))
    w2 = dr.textlength('EST. 2026', font=fs)
    dr.text((cw - 40 - w2, 48), 'EST. 2026', font=fs, fill=(190, 190, 190))
    im.resize((1024, 128), Image.LANCZOS).save(td + '/sign.png')
    info['sign'] = {'source': 'drawn here (PIL)', 'size': [1024, 128], 'band_m': band}
    g = Image.new('RGBA', (64, 64), (150, 175, 182, 70))
    g.save(td + '/glass.png')
    info['glass'] = {'source': 'flat tint, alpha 70/255 (DXT5)', 'size': [64, 64]}
    json.dump(info, open(td + '/sources.json', 'w'), indent=1)
    return info


# ---------------------------------------------------------------- geometry

def wall_boxes(wall, openings):
    """Boxes of one wall with its openings cut out, split at the base-course height. Returns [(lo, hi)]."""
    if wall == 'front':
        span, thick, axis = (-W2, W2), (-D2, -D2 + T), 'x'
    elif wall == 'back':
        span, thick, axis = (-W2, W2), (D2 - T, D2), 'x'
    elif wall == 'east':
        span, thick, axis = (-YI, YI), (XI, W2), 'y'
    elif wall == 'west':
        span, thick, axis = (-YI, YI), (-W2, -XI), 'y'
    else:  # partition
        span, thick, axis = (-XI, XI), (PY0, PY1), 'x'
    top = C if wall == 'part' else H
    ops = sorted([o for o in openings if o[1] == wall], key=lambda o: o[2])
    rects, s = [], span[0]
    for o in ops:
        if o[2] > s:
            rects.append((s, o[2], 0.0, top))
        if o[4] > 0:
            rects.append((o[2], o[3], 0.0, o[4]))
        rects.append((o[2], o[3], o[5], top))
        s = o[3]
    if s < span[1]:
        rects.append((s, span[1], 0.0, top))
    out = []
    for a, b, z0, z1 in rects:
        zs = [z0] + ([BASE] if z0 < BASE < z1 and wall != 'part' else []) + [z1]
        for za, zb in zip(zs[:-1], zs[1:]):
            if axis == 'x':
                out.append(((a, thick[0], za), (b, thick[1], zb)))
            else:
                out.append(((thick[0], a, za), (thick[1], b, zb)))
    return out


def opening_frame(m, o, glass_mesh, col=None):
    """Frame members lining an opening (proud of both wall faces by 2 cm), a mullion for wide windows, and glass."""
    name, wall, a, b, z0, z1, kind = o
    if wall in ('front', 'back'):
        y0, y1 = (-D2, -D2 + T) if wall == 'front' else (D2 - T, D2)
        g0, g1 = y0 - 0.02, y1 + 0.02
        mk = lambda u0, u1, v0, v1, w0=g0, w1=g1: m.box((u0, w0, v0), (u1, w1, v1), 'frame' if wall != 'part' else 'metal')
        ym = (y0 + y1) / 2
        glass = lambda: (glass_mesh.quad('glass', (a, ym, z0), (b, ym, z0), (b, ym, z1), (a, ym, z1), normal=(0, -1, 0)),
                         glass_mesh.quad('glass', (a, ym, z0), (b, ym, z0), (b, ym, z1), (a, ym, z1), normal=(0, 1, 0)))
    elif wall == 'part':
        g0, g1 = PY0 - 0.02, PY1 + 0.02
        mk = lambda u0, u1, v0, v1, w0=g0, w1=g1: m.box((u0, w0, v0), (u1, w1, v1), 'metal')
        ym = PM
        glass = lambda: (glass_mesh.quad('glass', (a, ym, z0), (b, ym, z0), (b, ym, z1), (a, ym, z1), normal=(0, -1, 0)),
                         glass_mesh.quad('glass', (a, ym, z0), (b, ym, z0), (b, ym, z1), (a, ym, z1), normal=(0, 1, 0)))
    else:  # east wall: span is y
        x0, x1 = XI, W2
        g0, g1 = x0 - 0.02, x1 + 0.02
        mk = lambda u0, u1, v0, v1, w0=g0, w1=g1: m.box((w0, u0, v0), (w1, u1, v1), 'frame')
        xm = (x0 + x1) / 2
        glass = lambda: (glass_mesh.quad('glass', (xm, a, z0), (xm, b, z0), (xm, b, z1), (xm, a, z1), normal=(1, 0, 0)),
                         glass_mesh.quad('glass', (xm, a, z0), (xm, b, z0), (xm, b, z1), (xm, a, z1), normal=(-1, 0, 0)))
    mk(a, a + FR, z0 if kind == 'door' else z0 + FR, z1 - FR)
    mk(b - FR, b, z0 if kind == 'door' else z0 + FR, z1 - FR)
    mk(a, b, z1 - FR, z1)
    if kind == 'window':
        mk(a, b, z0, z0 + FR)
        if b - a > 3.0:  # mullion around the glass plane only
            c = (a + b) / 2
            if wall in ('front', 'back', 'part'):
                yc = (g0 + g1) / 2
                mk(c - 0.03, c + 0.03, z0 + FR, z1 - FR, yc - 0.05, yc + 0.05)
            else:
                xc = (g0 + g1) / 2
                mk(c - 0.03, c + 0.03, z0 + FR, z1 - FR, xc - 0.05, xc + 0.05)
        glass()


def geometry(out, s):
    """s: site result. Writes ext.obj, showroom.obj, office.obj, collision.obj. Returns the layout for the spec."""
    tiles = {k: v[1] for k, v in MATS.items()}
    ext, show, off, col = Mesh(tiles), Mesh(tiles), Mesh(tiles), Mesh(tiles)
    zb = min(s['plinth_bottom_local'], -0.5)
    # plinth: sides down into the ground, top only outside the walls (no coplanar faces under the floors)
    pw, pf, pb = PL
    ext.box((-pw, pf, zb), (pw, pb, 0.0), 'stone', skip={'+z', '-z'})
    for lo, hi in (((-pw, pf), (pw, -D2)), ((-pw, -D2), (-W2, D2)), ((W2, -D2), (pw, D2)), ((-pw, D2), (pw, pb))):
        ext.quad('stone', (lo[0], lo[1], 0), (hi[0], lo[1], 0), (hi[0], hi[1], 0), (lo[0], hi[1], 0), normal=(0, 0, 1))
        col.quad('c', (lo[0], lo[1], 0), (hi[0], lo[1], 0), (hi[0], hi[1], 0), (lo[0], hi[1], 0), normal=(0, 0, 1))
    col.box((-pw, pf, zb), (pw, pb, 0.0), 'c', skip={'-z', '+z'})   # no top under the floors: one walkable surface per spot
    # front steps down to the real ground in front of the terrace
    drop = -s['front_ground_local']
    steps = []
    if drop > 0.06:
        n = max(1, int(math.ceil(drop / 0.18)))
        rise, tread = drop / n, 0.32
        for k in range(1, n + 1):
            lo, hi = (-2.2, pf - k * tread, -drop - 0.3), (2.2, pf - (k - 1) * tread, -k * rise)
            ext.box(lo, hi, 'stone', skip={'-z'})
            col.box(lo, hi, 'c', skip={'-z'})
            steps.append([lo, hi])
    # walls: exterior part keeps every side except the inner one; the inner faces go to the room parts
    walls = {w: wall_boxes(w, OPEN) for w in ('front', 'back', 'east', 'west', 'part')}
    outer = {'front': '-y', 'back': '+y', 'east': '+x', 'west': '-x'}
    inner = {'front': '+y', 'back': '-y', 'east': '-x', 'west': '+x'}
    for w in ('front', 'back', 'east', 'west'):
        skin = 'facade' if w == 'front' else 'brick'
        for lo, hi in walls[w]:
            om = 'stone' if hi[2] <= BASE + 1e-6 and w == 'front' else skin
            skip = {inner[w]}
            if lo[2] <= 1e-6:
                skip.add('-z')
            if hi[2] >= H - 1e-6:
                skip.add('+z')
            if w in ('east', 'west'):
                if lo[1] <= -YI + 1e-6:
                    skip.add('-y')
                if hi[1] >= YI - 1e-6:
                    skip.add('+y')
            ext.box(lo, hi, skin, mats={outer[w]: om}, skip=skip)
            col.box(lo, hi, 'c')
            # inner face, clipped to the room height and the interior span
            z0, z1 = lo[2], min(hi[2], C)
            if z1 <= z0:
                continue
            if w in ('front', 'back'):
                a, b = max(lo[0], -XI), min(hi[0], XI)
                if b <= a:
                    continue
                yy = hi[1] if w == 'front' else lo[1]
                tgt = show if w == 'front' else off
                tgt.quad('int_wall', (a, yy, z0), (b, yy, z0), (b, yy, z1), (a, yy, z1), normal=(0, 1 if w == 'front' else -1, 0))
            else:
                xx = lo[0] if w == 'east' else hi[0]
                for tgt, ya, yb in ((show, -YI, PY0), (off, PY1, YI)):
                    a, b = max(lo[1], ya), min(hi[1], yb)
                    if b > a:
                        tgt.quad('int_wall', (xx, a, z0), (xx, b, z0), (xx, b, z1), (xx, a, z1), normal=(-1 if w == 'east' else 1, 0, 0))
    # side walls of the inner wall faces between partition and walls (the partition ends) belong to the rooms
    for lo, hi in walls['part']:
        sk = {'+y'} | ({'-z'} if lo[2] <= 1e-6 else set()) | ({'+z'} if hi[2] >= C - 1e-6 else set())
        sk |= ({'-x'} if lo[0] <= -XI + 1e-6 else set()) | ({'+x'} if hi[0] >= XI - 1e-6 else set())
        show.box(lo, hi, 'int_wall', skip=sk)
        off.quad('int_wall', (lo[0], PY1, lo[2]), (hi[0], PY1, lo[2]), (hi[0], PY1, hi[2]), (lo[0], PY1, hi[2]), normal=(0, 1, 0))
        col.box(lo, hi, 'c')
    # parapet, cap, roof, ceilings, floors
    for lo, hi, out_side, in_side, skin in (((-W2, -D2, H), (W2, -D2 + T, PAR), '-y', '+y', 'facade'), ((-W2, D2 - T, H), (W2, D2, PAR), '+y', '-y', 'brick'),
                                            ((-W2, -YI, H), (-XI, YI, PAR), '-x', '+x', 'brick'), ((XI, -YI, H), (W2, YI, PAR), '+x', '-x', 'brick')):
        skip = {'-z', '+z'} | ({'-y', '+y'} if out_side in ('-x', '+x') else set())
        ext.box(lo, hi, skin, mats={in_side: 'concrete'}, skip=skip)
        col.box(lo, hi, 'c')
    e = 0.04
    for lo, hi in (((-W2 - e, -D2 - e, PAR), (W2 + e, -YI + e, CAP)), ((-W2 - e, YI - e, PAR), (W2 + e, D2 + e, CAP)),
                   ((-W2 - e, -YI + e, PAR), (-XI + e, YI - e, CAP)), ((XI - e, -YI + e, PAR), (W2 + e, YI - e, CAP))):
        ext.box(lo, hi, 'concrete')
    ext.quad('gravel', (-XI, -YI, H), (XI, -YI, H), (XI, YI, H), (-XI, YI, H), normal=(0, 0, 1))
    col.box((-XI, -YI, C), (XI, YI, H), 'c')
    show.quad('ceiling', (-XI, -YI, C), (XI, -YI, C), (XI, PY0, C), (-XI, PY0, C), normal=(0, 0, -1))
    off.quad('ceiling', (-XI, PY1, C), (XI, PY1, C), (XI, YI, C), (-XI, YI, C), normal=(0, 0, -1))
    show.quad('floor_tile', (-XI, -YI, 0), (XI, -YI, 0), (XI, PY0, 0), (-XI, PY0, 0), normal=(0, 0, 1))
    off.quad('floor_wood', (-XI, PY1, 0), (XI, PY1, 0), (XI, YI, 0), (-XI, YI, 0), normal=(0, 0, 1))
    pd = next(o for o in OPEN if o[0] == 'pdoor')
    show.quad('metal', (pd[2], PY0, 0), (pd[3], PY0, 0), (pd[3], PY1, 0), (pd[2], PY1, 0), normal=(0, 0, 1))
    fd = next(o for o in OPEN if o[0] == 'door')
    ext.quad('metal', (fd[2], -D2, 0), (fd[3], -D2, 0), (fd[3], -YI, 0), (fd[2], -YI, 0), normal=(0, 0, 1))
    for lo, hi in (((-XI, -YI), (XI, PY0)), ((-XI, PY1), (XI, YI)), ((pd[2], PY0), (pd[3], PY1)), ((fd[2], -D2), (fd[3], -YI))):
        col.quad('c', (lo[0], lo[1], 0), (hi[0], lo[1], 0), (hi[0], hi[1], 0), (lo[0], hi[1], 0), normal=(0, 0, 1))
    # facade details: sign band, canopy over the door, window sills, frames, glass
    ext.box((-6.6, -D2 - 0.14, 3.5), (6.6, -D2, 4.3), 'frame', mats={'-y': 'sign'}, skip={'+y'})
    for i, f in enumerate(ext.faces):
        if f[0] == 'sign':  # the sign picture spans the band face once
            ext.faces[i] = ('sign', f[1], [((p[0] + 6.6) / 13.2, (p[2] - 3.5) / 0.8) for p in f[1]])
    ext.box((-1.9, -D2 - 1.3, 2.95), (1.9, -D2, 3.08), 'frame', skip={'+y'})
    col.box((-1.9, -D2 - 1.3, 2.95), (1.9, -D2, 3.08), 'c')
    for o in OPEN:
        if o[1] == 'front' and o[6] == 'window':
            ext.box((o[2] - 0.06, -D2 - 0.07, BASE - 0.06), (o[3] + 0.06, -D2, BASE), 'concrete', skip={'+y'})
    for o in OPEN:
        tgt = show if o[1] == 'part' else ext
        opening_frame(tgt, o, tgt)
        if o[6] == 'window':  # glass blocks walking through a window
            if o[1] == 'east':
                col.box((W2 - T / 2 - 0.01, o[2], o[4]), (W2 - T / 2 + 0.01, o[3], o[5]), 'c')
            else:
                yc = {'front': -D2 + T / 2, 'back': D2 - T / 2, 'part': PM}[o[1]]
                col.box((o[2], yc - 0.01, o[4]), (o[3], yc + 0.01, o[5]), 'c')
    # car display turntable in the showroom
    tt = ((-2.4, -1.8), 2.1, 0.12)
    show.cylinder(tt[0], tt[1], 0.0, tt[2], 'tile_white', 'metal', seg=40)
    col.cylinder(tt[0], tt[1], 0.0, tt[2], 'c', 'c', seg=40)
    cols = {k: v[3] for k, v in MATS.items()}
    paths = {}
    for nm, m in (('ext', ext), ('showroom', show), ('office', off)):
        paths[nm] = m.write(out + '/%s.obj' % nm, cols)
    paths['collision'] = col.write(out + '/collision.obj')
    return {'paths': paths, 'steps': steps, 'plinth_bottom': zb, 'turntable': tt,
            'tris': {nm: int(len(m.tris())) for nm, m in (('ext', ext), ('showroom', show), ('office', off), ('collision', col))}}


# ---------------------------------------------------------------- spec

def portal_corners(o):
    name, wall, a, b, z0, z1, kind = o
    if wall == 'front':
        y = -D2 + T / 2
        return [[b, y, z0], [b, y, z1], [a, y, z1], [a, y, z0]]      # normal -y: out of the showroom
    if wall == 'back':
        y = D2 - T / 2
        return [[a, y, z0], [a, y, z1], [b, y, z1], [b, y, z0]]      # normal +y: out of the office
    if wall == 'east':
        x = W2 - T / 2
        return [[x, b, z0], [x, b, z1], [x, a, z1], [x, a, z0]]      # normal +x
    return [[a, PM, z0], [a, PM, z1], [b, PM, z1], [b, PM, z0]]       # partition: normal +y, showroom -> office


def build_spec(out, s, geo, mutations=True):
    rooms = [{'name': 'showroom', 'bbMin': [-XI - 0.15, -YI - 0.15, -0.15], 'bbMax': [XI + 0.15, PY1, C + 0.15], 'timecycle': 'int_carshowroom'},
             {'name': 'office', 'bbMin': [-XI - 0.15, PY0, -0.15], 'bbMax': [XI + 0.15, YI + 0.15, C + 0.15], 'timecycle': 'int_carshowroom'}]
    owner = {'front': ('showroom', 'limbo'), 'east': ('showroom', 'limbo'), 'back': ('office', 'limbo'), 'part': ('showroom', 'office')}
    portals = []
    for o in OPEN:
        f, t = owner[o[1]]
        portals.append({'name': o[0], 'from': f, 'to': t, 'corners': portal_corners(o), 'kind': o[6]})
    ents = [  # base-game props; on_floor puts the model's bbMin.z on that height
        {'archetype': 'v_ilev_csr_door_l', 'pos': [-0.985, -D2 + T / 2, 0], 'on_floor': 0.0, 'heading': 0, 'portal': 'door'},
        {'archetype': 'v_ilev_csr_door_r', 'pos': [0.985, -D2 + T / 2, 0], 'on_floor': 0.0, 'heading': 0, 'portal': 'door'},
        {'archetype': 'prop_office_desk_01', 'pos': [3.7, -0.9, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'showroom'},
        {'archetype': 'v_corp_offchair', 'pos': [3.7, -0.2, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'showroom'},
        {'archetype': 'v_corp_cd_chair', 'pos': [3.25, -1.85, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'showroom'},
        {'archetype': 'v_corp_cd_chair', 'pos': [4.15, -1.85, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'showroom'},
        {'archetype': 'prop_laptop_01a', 'pos': [3.7, -0.95, 0], 'on_floor': 0.72, 'heading': 180, 'room': 'showroom'},
        {'archetype': 'v_res_tre_sofa_s', 'pos': [-6.2, 0.2, 0], 'on_floor': 0.0, 'heading': 270, 'room': 'showroom'},
        {'archetype': 'v_corp_sidetable', 'pos': [-6.15, -1.6, 0], 'on_floor': 0.0, 'heading': 270, 'room': 'showroom'},
        {'archetype': 'prop_plant_int_02a', 'pos': [6.15, 1.0, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'showroom'},
        {'archetype': 'prop_plant_int_03a', 'pos': [-6.2, 1.05, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'showroom'},
        {'archetype': 'prop_plant_int_02a', 'pos': [6.15, -4.2, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'showroom'},
        {'archetype': 'prop_watercooler', 'pos': [1.6, 1.2, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'showroom'},
        {'archetype': 'prop_office_desk_01', 'pos': [-3.8, 3.0, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'office'},
        {'archetype': 'v_corp_offchair', 'pos': [-3.8, 3.75, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'office'},
        {'archetype': 'prop_laptop_01a', 'pos': [-3.8, 2.95, 0], 'on_floor': 0.72, 'heading': 180, 'room': 'office'},
        {'archetype': 'v_med_cor_filingcab', 'pos': [-6.35, 4.1, 0], 'on_floor': 0.0, 'heading': 90, 'room': 'office'},
        {'archetype': 'v_corp_deskdraw', 'pos': [-1.4, 4.3, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'office'},
        {'archetype': 'prop_printer_01', 'pos': [-1.4, 4.3, 0], 'on_floor': 0.675, 'heading': 180, 'room': 'office'},
        {'archetype': 'prop_couch_01', 'pos': [1.8, 4.15, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'office'},
        {'archetype': 'prop_vend_coffe_01', 'pos': [6.25, 4.25, 0], 'on_floor': 0.0, 'heading': 180, 'room': 'office'},
        {'archetype': 'prop_bin_10b', 'pos': [-2.6, 4.35, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'office'},
        {'archetype': 'prop_plant_int_02a', 'pos': [6.2, 2.15, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'office'},
    ]
    sets = [{'name': NAME + '_lounge', 'entities': [
        {'archetype': 'v_corp_facebeanbag', 'pos': [-4.9, 0.6, 0], 'on_floor': 0.0, 'heading': 225, 'room': 'showroom'},
        {'archetype': 'prop_plant_int_01b', 'pos': [-6.15, -3.9, 0], 'on_floor': 0.0, 'heading': 0, 'room': 'showroom'}]}]
    mats = {}
    for k, (aid, tile, shader, col) in MATS.items():
        mats[k] = {'shader': shader + '.sps', 'diffuse': out + '/tex/%s.png' % k}
        if shader == 'normal_spec':
            mats[k].update(normal=out + '/tex/%s_n.png' % k, spec=out + '/tex/%s_s.png' % k, normal_convention='dx')
    spec = {'name': NAME, 'out': out + '/build',
            'shell': {'parts': [{'name': NAME + '_ext', 'mesh': geo['paths']['ext'], 'room': 'limbo'},
                                {'name': NAME + '_show', 'mesh': geo['paths']['showroom'], 'room': 'showroom'},
                                {'name': NAME + '_office', 'mesh': geo['paths']['office'], 'room': 'office'}],
                      'materials': mats, 'collision': geo['paths']['collision'], 'thin_band': 0, 'glass': ['glass']},
            'rooms': rooms, 'portals': portals, 'entities': ents, 'entity_sets': sets,
            'at': {'x': s['at'][0], 'y': s['at'][1], 'z': s['floor_z'], 'heading': s['at'][2]}, 'lod_dist': 200,
            'site': {'world': s['world'], 'floor_above_ground_max': 0.6, 'plinth_bottom_local': geo['plinth_bottom']},
            'wall_m': 0.3}
    p = out + '/spec.json'
    json.dump(spec, open(p, 'w'), indent=1)
    return p


def main(argv):
    out = os.path.abspath(argv[0]).replace('\\', '/')
    assets = argv[argv.index('--assets') + 1] if '--assets' in argv else os.path.join(out, 'assets')
    at = tuple(float(v) for v in argv[argv.index('--at') + 1].split(',')) if '--at' in argv else (-440.0, 6478.0, 45.0)
    os.makedirs(out, exist_ok=True)
    T, t0 = {}, time.time()
    snap = json.load(open((os.environ.get('EZ_SNAPSHOT_ROOT') or os.path.expanduser('~/map-kit-data/map-snapshot')).replace(os.sep, '/').rstrip('/') + '/latest.json'))
    t = time.time()
    s = site(out + '/site', at, [snap['world_csv']])
    T['site'] = time.time() - t
    print('SITE ground %.2f..%.2f floor %.2f plinth %.2f front %.2f (snapshot %s)' % (s['ground_min'], s['ground_max'], s['floor_z'], s['plinth_bottom_local'],
                                                                                      s['front_ground_local'], snap['taken_utc']))
    t = time.time()
    textures(assets, out)
    T['textures'] = time.time() - t
    t = time.time()
    geo = geometry(out, s)
    T['geometry'] = time.time() - t
    print('GEOMETRY', geo['tris'], 'steps', len(geo['steps']))
    sp = build_spec(out, s, geo)
    import map_mlo
    t = time.time()
    code = map_mlo.run(sp, preview=True, mutations='--no-mutations' not in argv)
    T['mlo'] = time.time() - t
    rep = json.load(open(out + '/build/report.json'))
    if '--no-render' not in argv:
        import mlo_render
        t = time.time()
        rep['renders'] = mlo_render.render(sp, out + '/renders')
        T['render'] = time.time() - t
    T['total'] = time.time() - t0
    report = {'pass': rep['pass'], 'mutations_caught': all(m['caught'] for m in rep.get('mutations', [])) if rep.get('mutations') else None,
              'seconds': {k: round(v, 1) for k, v in T.items()}, 'mlo_seconds': rep['seconds'], 'site': {k: v for k, v in s.items() if k != 'grid'},
              'geometry_tris': geo['tris'], 'files': rep['files'], 'renders': rep.get('renders'), 'gate': out + '/build/gate.json',
              'snapshot': snap['taken_utc']}
    json.dump(report, open(out + '/report.json', 'w'), indent=1)
    print('BUILDING', 'PASS' if code == 0 else 'FAIL', json.dumps(report['seconds']))
    return code


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
