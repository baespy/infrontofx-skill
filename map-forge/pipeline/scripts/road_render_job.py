"""Renders for map_road.py (ref road track): the built chunk meshes with their CC0 textures on the base-game
surroundings (base collision, textured by its material), sun and sky, three views: the join close-up, the whole
spur from above, a driver's eye view. Blender runs headless (-b) with road_render.py. These are renders of the map
files, not in-game captures: base-game buildings and terrain appear as their collision shapes.
"""
import json
import math
import os
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get('BLENDER', 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe')

CLASSES = {  # material index -> (class, colour if no texture)
    'sand': ({18, 19, 20, 21, 22, 23, 24}, (0.76, 0.68, 0.52)),
    'grass': ({46, 47, 48, 49, 50}, (0.32, 0.42, 0.18)),
    'road': ({4, 5, 6, 7}, (0.18, 0.18, 0.19)),
    'dirt': ({31, 32, 33, 35, 36, 37, 38}, (0.45, 0.36, 0.26)),
    'rock': ({9, 10, 11, 16, 17, 179}, (0.45, 0.43, 0.40)),
}


def terrain_obj(ctx, box, path):
    s = ctx.surf
    lo = s.tri.min(1)
    hi = s.tri.max(1)
    keep = (hi[:, 0] >= box[0]) & (lo[:, 0] <= box[2]) & (hi[:, 1] >= box[1]) & (lo[:, 1] <= box[3])
    tri, mat = s.tri[keep], s.mat[keep]
    tex = ctx.spec['textures']
    texmap = {'sand': tex.get('skirt_sand'), 'grass': tex.get('skirt_grass'), 'road': tex.get('asphalt'), 'dirt': tex.get('skirt_sand'), 'rock': tex.get('kerb')}
    cls = np.array(['other'] * len(mat), object)
    for k, (ids, _) in CLASSES.items():
        cls[np.isin(mat, list(ids))] = k
    mtl = path[:-4] + '.mtl'
    with open(mtl, 'w') as f:
        for k in list(CLASSES) + ['other']:
            col = CLASSES[k][1] if k in CLASSES else (0.55, 0.55, 0.55)
            f.write('newmtl t_%s\nKd %.3f %.3f %.3f\n' % (k, *col))
            if texmap.get(k):
                f.write('map_Kd %s_diff_1k.jpg\n' % texmap[k])
            f.write('\n')
    with open(path, 'w') as f:
        f.write('mtllib %s\n' % os.path.basename(mtl))
        for t in tri.reshape(-1, 3):
            f.write('v %.3f %.3f %.3f\n' % (t[0], t[2], -t[1]))
        for t in tri.reshape(-1, 3):
            f.write('vt %.4f %.4f\n' % (t[0] / 12.0, t[1] / 12.0))
        for k in list(CLASSES) + ['other']:
            ids = np.nonzero(cls == k)[0]
            if not len(ids):
                continue
            f.write('usemtl t_%s\n' % k)
            for i in ids:
                a = 3 * i + 1
                f.write('f %d/%d %d/%d %d/%d\n' % (a, a, a + 1, a + 1, a + 2, a + 2))
    return int(keep.sum())


def look(cam, tgt):
    d = np.asarray(tgt, float) - np.asarray(cam, float)
    return {'loc': [float(v) for v in cam], 'dir': [float(v) for v in d / np.linalg.norm(d)]}


def run(ctx, rm, plan, chunks):
    out = os.path.join(ctx.out, 'render')
    os.makedirs(out, exist_ok=True)
    lo, hi = rm.C.min(0) - 60, rm.C.max(0) + 60
    box = (lo[0], lo[1], hi[0], hi[1])
    ntri = terrain_obj(ctx, box, os.path.join(out, 'terrain.obj'))
    L = plan['length']
    M = np.array(plan['mouth'])
    t0 = np.array(plan['t0'])
    n0 = np.array([-t0[1], t0[0]])
    zm = rm.z_road(0, 0)
    mouth = np.r_[M[:2], zm]
    cams = {}
    # 1 join close-up: from the base road, beside and above the mouth, looking at the seam
    c1 = np.r_[M[:2] - 9.0 * t0 + 9.0 * n0, zm + 5.0]
    cams['join'] = dict(look(c1, np.r_[M[:2] + 4.0 * t0, zm]), lens=24)
    # 2 whole spur from above (orthographic)
    ctr = (rm.C.min(0) + rm.C.max(0)) / 2
    span = rm.C.max(0) - rm.C.min(0) + 40
    ext = float(max(span[0], span[1] * 1600 / 900))   # ortho_scale spans the image width: fit the height too
    cams['top'] = {'loc': [float(ctr[0]), float(ctr[1]), float(max(rm.zc) + 150)], 'dir': [0, 0, -1], 'ortho': ext, 'up': [0, 1, 0]}
    # 3 driver's eye: right-hand lane, 1.2 m above the road, 10 m in, looking 30 m ahead
    s1, s2 = 10.0, 40.0
    o = -rm.cfg['lane_w'] / 2
    p1, p2 = rm.xy(s1, o), rm.xy(s2, o)
    cams['driver'] = dict(look(np.r_[p1, rm.z_road(s1, o) + 1.2], np.r_[p2, rm.z_road(s2, o) + 0.9]), lens=24)
    # 4 overview from the beach end looking back up the spur
    pe, te = rm.xy(L, 0), rm.frame(L)[1]
    c4 = np.r_[pe + 25 * te + 15 * rm.frame(L)[2], rm.z_road(L, 0) + 12]
    cams['overview'] = dict(look(c4, np.r_[rm.xy(L * 0.45, 0), rm.z_road(L * 0.45, 0)]), lens=28)
    job = {'chunks': [[c['obj'], c['origin']] for c in chunks], 'terrain': os.path.join(out, 'terrain.obj').replace('\\', '/'), 'cams': cams,
           'out': out.replace('\\', '/'), 'sea': True, 'res': [1600, 900], 'sun': {'elev': 38, 'azim': 225},
           'lights': [l['pos'] + [l['heading']] for l in ctx.report.get('lights', [])]}
    lights = ctx.report.get('lights', [])
    if lights:
        # proxy street light from the archetype box (pole, arm, lamp head): the fragment mesh is not readable here
        import mapkit
        rows = mapkit.read_rows([ctx.vanilla_csv])
        arc = mapkit.archetypes_from_rows(rows, 'v').get(mapkit.joaat(ctx.cfg['light_archetype']))
        if arc:
            lo_, hi_ = np.array(arc['bbmin']), np.array(arc['bbmax'])
            arm = (lo_[:2] + hi_[:2]) / 2
            far = arm / max(np.linalg.norm(arm), 1e-6) * (np.linalg.norm(hi_[:2] - lo_[:2]) - 0.4)
            top = hi_[2]
            boxes = [((-0.09, -0.09, 0), (0.09, 0.09, top - 0.2))]
            for i in range(8):
                p0 = far * i / 8
                boxes.append(((p0[0] - 0.06, p0[1] - 0.06, top - 0.45 + 0.15 * i / 8), (p0[0] + 0.06, p0[1] + 0.06, top - 0.3 + 0.15 * i / 8)))
            boxes.append(((far[0] - 0.3, far[1] - 0.3, top - 0.45), (far[0] + 0.3, far[1] + 0.3, top - 0.25)))
            lp = os.path.join(out, 'lights.obj')
            with open(lp, 'w') as f:
                f.write('mtllib lights.mtl\nusemtl metal\n')
                nv = 0
                for l in lights:
                    a = math.radians(l['heading'])
                    R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
                    for b0, b1 in boxes:
                        tris = np.array(mapkit.box_tris(b0, b1), float).reshape(-1, 3) @ R.T + np.array(l['pos'])
                        for v in tris:
                            f.write('v %.3f %.3f %.3f\n' % (v[0], v[2], -v[1]))
                        for i in range(0, len(tris), 3):
                            f.write('f %d %d %d\n' % (nv + i + 1, nv + i + 2, nv + i + 3))
                        nv += len(tris)
            open(os.path.join(out, 'lights.mtl'), 'w').write('newmtl metal\nKd 0.35 0.36 0.37\n')
            job['lights_obj'] = lp.replace(os.sep, '/')
    jp = os.path.join(out, 'job.json')
    json.dump(job, open(jp, 'w'), indent=1)
    r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', os.path.join(HERE, 'road_render.py'), '--', jp], capture_output=True, text=True, encoding='utf-8', errors='replace')
    got = [k for k in cams if os.path.exists(os.path.join(out, k + '.png'))]
    open(os.path.join(out, 'blender.log'), 'w', encoding='utf-8').write(r.stdout[-20000:] + r.stderr[-5000:])
    return {'ok': len(got) == len(cams), 'detail': '%d of %d views rendered (%s) in %s; base surroundings = %d collision triangles (render, not in game)' % (
        len(got), len(cams), ', '.join(got), out.replace('\\', '/'), ntri)}
