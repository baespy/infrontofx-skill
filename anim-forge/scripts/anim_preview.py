"""Frame strip + short mp4 of a clip on its real skeleton and mesh, from CodeWalker XML only. No Blender.

    python -I anim_preview.py --skel <x.yft.xml|x.ydr.xml> --ycd <dict.ycd.xml> --clip <name> --out <dir>
                              [--mesh a.ydd.xml --mesh b.ydr.xml ...] [--model <drawable name for UV clips>]
                              [--frames 8] [--views front,side,q34] [--size 300] [--mp4 [view]] [--title ".."] [--sticks]

Skeletal clips: linear blend skinning on the CPU (world(frame) x inverse(world(rest)) per bone; BlendIndices index the
geometry's BoneIDs). UV clips (tracks 17/18, BoneId 0): every shader i of --model whose clip hash is
joaat(model) + i + 1 (the game's rule, checked on v_minigame.ycd) gets (u, v, 1)·UV0 and (u, v, 1)·UV1 per frame.
Drawn with a z-buffer, textured from the DiffuseSampler .dds beside the XML when there is one, flat-shaded otherwise.
Outputs <out>/strip_<clip>.jpg and with --mp4 <out>/clip_<clip>.mp4 (imageio-ffmpeg). A render of the files, not a game
capture: the strip says so.
"""
import argparse
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animkit as k  # noqa: E402

VIEWS = {'front': (0.0, 0.0), 'side': (90.0, 0.0), 'q34': (35.0, 12.0), 'back': (180.0, 0.0), 'top': (0.0, 80.0),
         'left': (-90.0, 0.0)}
BG = (24, 26, 30)


def load_textures(path):
    """shader index -> RGB array of its DiffuseSampler texture (a .dds beside the XML), when present."""
    r = ET.parse(path).getroot()
    folder = os.path.dirname(os.path.abspath(path))
    out = {}
    for i, s in enumerate(r.findall('.//ShaderGroup/Shaders/Item')):
        for p in s.findall('Parameters/Item'):
            if p.get('type') == 'Texture' and p.get('name', '').lower() in ('diffusesampler', 'texturesampler'):
                name = (p.findtext('Name') or '').strip()
                f = os.path.join(folder, name + '.dds')
                if name and os.path.exists(f):
                    try:
                        out[i] = np.asarray(Image.open(f).convert('RGB'), dtype=np.float32) / 255.0
                    except Exception as ex:  # unreadable format: flat shading for that shader
                        print('TEXTURE unreadable', f, ex)
    return out


def load_mesh(path, lod='DrawableModelsHigh'):
    """-> list of dicts P (n,3), W (n,4), I (n,4) skeleton indices, T (m,3), UV (n,2) or None, shader int, tex array."""
    r = ET.parse(path).getroot()
    texs = load_textures(path)
    out = []
    models = r.findall('.//%s/Item' % lod) or r.findall('.//DrawableModels/Item')
    for m in models:
        for g in m.findall('Geometries/Item'):
            lay = [e.tag for e in g.find('VertexBuffer/Layout')]
            data = g.find('VertexBuffer/Data')
            if data is None:
                data = g.find('VertexBuffer/Data2')
            ids_el = g.find('BoneIDs')
            bone_ids = [int(x) for x in ids_el.text.replace(',', ' ').split()] if ids_el is not None and ids_el.text else [0]
            P, Wt, Ix, UV = [], [], [], []
            for line in data.text.strip().splitlines():
                vals = dict(zip(lay, line.strip().split('   ')))
                P.append([float(x) for x in vals['Position'].split()])
                if 'BlendWeights' in vals:
                    Wt.append([float(x) for x in vals['BlendWeights'].split()])
                    Ix.append([int(x) for x in vals['BlendIndices'].split()])
                if 'TexCoord0' in vals:
                    UV.append([float(x) for x in vals['TexCoord0'].split()])
            P = np.array(P)
            if Wt:
                Wt = np.array(Wt) / 255.0
                Wt /= np.maximum(Wt.sum(1, keepdims=True), 1e-6)
                Ix = np.array([[bone_ids[i] if i < len(bone_ids) else 0 for i in row] for row in Ix])
            else:
                Wt = np.tile([1.0, 0, 0, 0], (len(P), 1))
                Ix = np.zeros((len(P), 4), int)
            sh = int(g.find('ShaderIndex').get('value')) if g.find('ShaderIndex') is not None else 0
            out.append({'P': P, 'W': Wt, 'I': Ix, 'T': np.array(g.find('IndexBuffer/Data').text.split(), int).reshape(-1, 3),
                        'UV': np.array(UV) if UV else None, 'shader': sh, 'tex': texs.get(sh)})
    return out


def euler(q):
    """x, y, z angles of R = Rz Ry Rx (x is the bone's own length axis, turned first)."""
    R = k.qmat(q)
    return np.array([np.arctan2(R[2, 1], R[2, 2]), np.arcsin(np.clip(-R[2, 0], -1, 1)), np.arctan2(R[1, 0], R[0, 0])])


def from_euler(x, y, z):
    (a, b, c), (d, e, g) = np.cos([x / 2, y / 2, z / 2]), np.sin([x / 2, y / 2, z / 2])
    return np.array([d * b * c - a * e * g, a * e * c + d * b * g, a * b * g - d * e * c, a * b * c + d * e * g])


# The game moves these bones itself on a player ped (mp_freemode.expr in multiplayer.yed). A clip does not key them,
# and half of the skin of the thigh and the upper arm hangs on them, so a render without them shows legs that are not in the game.
# bone: (driver, kind, factors of the driver's x, y, z angles against its rest)
HELPERS = {}
for _s in 'LR':
    HELPERS['RB_%s_ThighRoll' % _s] = ('SKEL_%s_Thigh' % _s, 'rot', (0.5, 1.0, 1.0))
    HELPERS['RB_%s_ArmRoll' % _s] = ('SKEL_%s_UpperArm' % _s, 'rot', (-0.6, 0.0, 0.0))
    HELPERS['RB_%s_ForeArmRoll' % _s] = ('SKEL_%s_Hand' % _s, 'rot', (0.5, 0.0, 0.0))
    HELPERS['MH_%s_Knee' % _s] = ('SKEL_%s_Calf' % _s, 'move', (-0.035, 0.0))
    HELPERS['MH_%s_Elbow' % _s] = ('SKEL_%s_Forearm' % _s, 'move', (0.025, -0.015))
HELPERS['RB_Neck_1'] = ('SKEL_Head', 'rot', (0.5, 0.5, 0.5))


def helper_pose(bones, tracks, f):
    """{bone index: (t, q)} of the helper bones the game drives, for frame f."""
    by = {b['name']: b for b in bones}
    out = {}
    for name, (drv, kind, w) in HELPERS.items():
        b, d = by.get(name), by.get(drv)
        if b is None or d is None or (d['tag'], 1) not in tracks or (b['tag'], 1) in tracks:
            continue
        r, q = np.array(d['r'], float), np.array(tracks[(d['tag'], 1)][f], float)
        e = euler(k.qmul(k._qconj(r), q / np.linalg.norm(q)))
        t, rest = np.array(b['t'], float), np.array(b['r'], float)
        if kind == 'rot':
            out[b['i']] = (t, k.qmul(rest, from_euler(*(np.array(w) * e))))
        else:
            out[b['i']] = (t + np.array([w[0] * e[2], w[1] * e[2], 0.0]), rest)
    return out


def world_mats(bones, tracks, f, helpers=True):
    W = [None] * len(bones)
    hp = helper_pose(bones, tracks, f) if helpers and tracks is not None else {}
    for b in bones:
        t = np.array(b['t'], float)
        q = np.array(b['r'], float)
        if tracks is not None:
            if (b['tag'], 0) in tracks:
                t = tracks[(b['tag'], 0)][f]
            if (b['tag'], 1) in tracks:
                q = tracks[(b['tag'], 1)][f]
        if b['i'] in hp:
            t, q = hp[b['i']]
        M = np.eye(4)
        M[:3, :3] = k.qmat(q / (np.linalg.norm(q) or 1)) * np.array(b['s'], float)[None, :]
        M[:3, 3] = t
        W[b['i']] = M if b['parent'] < 0 else W[b['parent']] @ M
    return np.array(W) if W else np.zeros((0, 4, 4))


def view_mat(yaw, pitch):
    y, p = np.radians(yaw), np.radians(pitch)
    Rz = np.array([[np.cos(y), -np.sin(y), 0], [np.sin(y), np.cos(y), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    return Rx @ Rz


LIGHT = np.array([0.35, 0.8, 0.5]) / np.linalg.norm([0.35, 0.8, 0.5])


def raster(canvas, zbuf, box, items, R, scale, centre):
    """items: (V (n,3), T (m,3), UV (n,2)|None, tex|None). Camera looks from +Y (model front faces +Y) after R."""
    x0, y0, w, h = box
    H, W = zbuf.shape
    for V, T, UV, tex in items:
        C = (V - centre) @ R.T
        sx = x0 + w / 2 - C[:, 0] * scale   # camera on +Y looking at -Y: screen right is -X
        sy = y0 + h * 0.92 - C[:, 2] * scale
        dz = C[:, 1]                       # larger = nearer the camera
        A, B, Cc = C[T[:, 0]], C[T[:, 1]], C[T[:, 2]]
        N = np.cross(B - A, Cc - A)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        shade = np.abs(N @ LIGHT) * 0.7 + 0.3
        for ti, (a, b, c) in enumerate(T):
            xs = np.array([sx[a], sx[b], sx[c]])
            ys = np.array([sy[a], sy[b], sy[c]])
            xa, xb = max(int(np.floor(xs.min())), 0), min(int(np.ceil(xs.max())), W - 1)
            ya, yb = max(int(np.floor(ys.min())), 0), min(int(np.ceil(ys.max())), H - 1)
            if xa > xb or ya > yb:
                continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9:
                continue
            gx, gy = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
            l0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            l1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
            l2 = 1 - l0 - l1
            inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
            if not inside.any():
                continue
            z = l0 * dz[a] + l1 * dz[b] + l2 * dz[c]
            zb = zbuf[ya:yb + 1, xa:xb + 1]
            win = inside & (z > zb)
            if not win.any():
                continue
            zb[win] = z[win]
            if tex is not None and UV is not None:
                u = l0 * UV[a, 0] + l1 * UV[b, 0] + l2 * UV[c, 0]
                v = l0 * UV[a, 1] + l1 * UV[b, 1] + l2 * UV[c, 1]
                th, tw = tex.shape[:2]
                px = (np.mod(u[win], 1.0) * (tw - 1)).astype(int)
                py = (np.mod(v[win], 1.0) * (th - 1)).astype(int)
                col = tex[py, px] * (0.55 + 0.45 * shade[ti])
            else:
                g = shade[ti]
                col = np.array([0.92, 0.86, 0.78]) * g
            canvas[ya:yb + 1, xa:xb + 1][win] = col


def sticks(img, box, joints, parents, R, scale, centre):
    d = ImageDraw.Draw(img)
    x0, y0, w, h = box
    S = (joints - centre) @ R.T
    pts = np.stack([x0 + w / 2 - S[:, 0] * scale, y0 + h * 0.92 - S[:, 2] * scale], 1)
    for i, p in enumerate(parents):
        if p >= 0:
            d.line([tuple(pts[i]), tuple(pts[p])], fill=(230, 90, 40), width=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--skel', default=None)
    ap.add_argument('--ycd', required=True)
    ap.add_argument('--clip', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--mesh', action='append', default=[])
    ap.add_argument('--model', default=None)
    ap.add_argument('--frames', type=int, default=8)
    ap.add_argument('--views', default='front,side,q34')
    ap.add_argument('--size', type=int, default=300)
    ap.add_argument('--mp4', nargs='?', const='q34', default=None)
    ap.add_argument('--mp4-fps', type=float, default=0, help='video frame rate; 0 = the clip rate (60 fps clips render at 60)')
    ap.add_argument('--title', default='')
    ap.add_argument('--label', default='Render of the read-back files, not a game capture')
    ap.add_argument('--sticks', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    bones = k.read_skeleton_xml(a.skel) if a.skel else []
    tags = {b['tag'] for b in bones}
    ycd = k.read_ycd_xml(a.ycd)
    clip = k.find_clip(ycd, a.clip)
    if clip is None:
        raise SystemExit('clip %s not in %s (have %s)' % (a.clip, a.ycd, [c['hash'] for c in ycd['clips']][:20]))
    v = k.clip_view(ycd, clip, tags or None)
    tracks = v['tracks']
    parts = [p for m in a.mesh for p in load_mesh(m)]
    uvclips = {}
    if a.model:
        for p in parts:
            c = k.find_clip(ycd, 'hash_%08X' % ((k.joaat(a.model) + p['shader'] + 1) & 0xFFFFFFFF))
            if c is not None:
                uvclips[p['shader']] = k.clip_view(ycd, c)
    rest = world_mats(bones, None, 0)
    inv_rest = np.linalg.inv(rest) if len(rest) else rest
    parents = [b['parent'] for b in bones]
    F = v['frames']

    def frame_items(f, parts=parts):
        Wm = world_mats(bones, tracks, f) if bones else None
        S = Wm @ inv_rest if bones else None
        items = []
        for p in parts:
            P = p['P']
            if bones:
                Ph = np.c_[P, np.ones(len(P))]
                V = np.zeros((len(P), 3))
                for j in range(4):
                    V += p['W'][:, j:j + 1] * np.einsum('nij,nj->ni', S[p['I'][:, j]], Ph)[:, :3]
            else:
                V = P
            UV = p['UV']
            if UV is not None and p['shader'] in uvclips:
                uc = uvclips[p['shader']]
                ff = min(f, uc['frames'] - 1)
                r0 = uc['tracks'].get((0, 17), np.tile([1.0, 0, 0], (uc['frames'], 1)))[ff]
                r1 = uc['tracks'].get((0, 18), np.tile([0, 1.0, 0], (uc['frames'], 1)))[ff]
                h3 = np.c_[UV, np.ones(len(UV))]
                UV = np.stack([h3 @ r0, h3 @ r1], 1)
            items.append((V, p['T'], UV, p['tex']))
        return items, (Wm[:, :3, 3] if bones else np.zeros((0, 3)))

    picks = sorted(set(int(round(x)) for x in np.linspace(0, F - 1, a.frames)))
    geoms = {f: frame_items(f) for f in picks}
    pts = [it[0] for g in geoms.values() for it in g[0]] or [g[1] for g in geoms.values()]
    allp = np.concatenate(pts)
    lo, hi = allp.min(0), allp.max(0)
    centre = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    span = max(hi[2] - lo[2], hi[0] - lo[0], hi[1] - lo[1], 0.2)
    views = [x for x in a.views.split(',') if x in VIEWS]
    S = a.size
    scale = S * 0.85 / span
    head = 46
    Wimg, Himg = S * len(picks) + 70, head + S * len(views)
    canvas = np.zeros((Himg, Wimg, 3), np.float32) + np.array(BG) / 255.0
    zbuf = np.full((Himg, Wimg), -1e9)
    for r, vn in enumerate(views):
        R = view_mat(*VIEWS[vn])
        for c, f in enumerate(picks):
            items, joints = geoms[f]
            raster(canvas, zbuf, (70 + c * S, head + r * S, S, S), items, R, scale, centre)
    img = Image.fromarray((canvas.clip(0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
        small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 12)
    except OSError:
        font = small = ImageFont.load_default()
    for r, vn in enumerate(views):
        R = view_mat(*VIEWS[vn])
        d.text((6, head + r * S + 6), vn, fill=(180, 180, 180), font=small)
        for c, f in enumerate(picks):
            box = (70 + c * S, head + r * S, S, S)
            d.line([(box[0] + 4, box[1] + S * 0.92), (box[0] + S - 4, box[1] + S * 0.92)], fill=(110, 110, 110))
            if a.sticks or not parts:
                sticks(img, box, geoms[f][1], parents, R, scale, centre)
            if r == 0:
                d.text((box[0] + 6, head + 4), 'f%d  %.2fs' % (f, f / v['fps']), fill=(200, 200, 200), font=small)
    title = a.title or '%s  |  %d frames, %.3f s at %.0f fps' % (a.clip, F, v['duration'], v['fps'])
    d.text((8, 4), title, fill=(240, 240, 240), font=font)
    d.text((8, 24), a.label, fill=(250, 190, 90), font=small)
    strip = os.path.join(a.out, 'strip_%s.jpg' % a.clip)
    img.save(strip, quality=88)
    print('STRIP', strip, img.size)

    if a.mp4:
        render_mp4(a, v, span, centre, len(parts) > 0)


_MP = {}


def _mp4_init(skel, ycd_path, clip_name, meshes, model):
    """Worker state for the parallel mp4 render: skeleton, clip tracks, medium-LOD meshes when complete, UV clips."""
    bones = k.read_skeleton_xml(skel) if skel else []
    ycd = k.read_ycd_xml(ycd_path)
    v = k.clip_view(ycd, k.find_clip(ycd, clip_name), {b['tag'] for b in bones} or None)
    parts = [p for m in meshes for p in load_mesh(m)]
    med = [p for m in meshes for p in load_mesh(m, 'DrawableModelsMed')]
    parts = med if med and len(med) >= len(parts) else parts   # the medium LOD when every geometry has one
    uvclips = {}
    if model:
        for p in parts:
            c = k.find_clip(ycd, 'hash_%08X' % ((k.joaat(model) + p['shader'] + 1) & 0xFFFFFFFF))
            if c is not None:
                uvclips[p['shader']] = k.clip_view(ycd, c)
    rest = world_mats(bones, None, 0)
    _MP.update(bones=bones, tracks=v['tracks'], parts=parts, uvclips=uvclips,
               inv_rest=np.linalg.inv(rest) if len(rest) else rest, parents=[b['parent'] for b in bones])


def _mp4_items(f):
    bones, parts = _MP['bones'], _MP['parts']
    Wm = world_mats(bones, _MP['tracks'], f) if bones else None
    S = Wm @ _MP['inv_rest'] if bones else None
    items = []
    for p in parts:
        P = p['P']
        if bones:
            Ph = np.c_[P, np.ones(len(P))]
            V = np.zeros((len(P), 3))
            for j in range(4):
                V += p['W'][:, j:j + 1] * np.einsum('nij,nj->ni', S[p['I'][:, j]], Ph)[:, :3]
        else:
            V = P
        UV = p['UV']
        if UV is not None and p['shader'] in _MP['uvclips']:
            uc = _MP['uvclips'][p['shader']]
            ff = min(f, uc['frames'] - 1)
            r0 = uc['tracks'].get((0, 17), np.tile([1.0, 0, 0], (uc['frames'], 1)))[ff]
            r1 = uc['tracks'].get((0, 18), np.tile([0, 1.0, 0], (uc['frames'], 1)))[ff]
            h3 = np.c_[UV, np.ones(len(UV))]
            UV = np.stack([h3 @ r0, h3 @ r1], 1)
        items.append((V, p['T'], UV, p['tex']))
    return items, (Wm[:, :3, 3] if bones else np.zeros((0, 3)))


def _mp4_frames(job):
    fs, R, scale, centre, size, draw_sticks, label, fps_clip = job
    try:
        small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 12)
    except OSError:
        small = ImageFont.load_default()
    out = []
    for f in fs:
        items, joints = _mp4_items(f)
        cv = np.zeros((size, size, 3), np.float32) + np.array(BG) / 255.0
        zb = np.full((size, size), -1e9)
        raster(cv, zb, (0, 0, size, size), items, R, scale, centre)
        fr = Image.fromarray((cv.clip(0, 1) * 255).astype(np.uint8))
        if draw_sticks or not _MP['parts']:
            sticks(fr, (0, 0, size, size), joints, _MP['parents'], R, scale, centre)
        ImageDraw.Draw(fr).text((8, 6), '%s f%d %.2fs (render, not game)' % (label, f, f / fps_clip), fill=(240, 200, 120), font=small)
        out.append(fr.tobytes())
    return out


def render_mp4(a, v, span, centre, has_mesh):
    """mp4 at the clip's own key rate (60 fps by default) unless --mp4-fps is given;
    frames render in parallel processes (the 12k-triangle ped takes about 1.5 s per frame on one core)."""
    from concurrent.futures import ProcessPoolExecutor
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = os.environ.get('INF_FFMPEG', 'ffmpeg')
    R = view_mat(*VIEWS.get(a.mp4, VIEWS['q34']))
    Wv = 480
    F = v['frames']
    mp4 = os.path.join(a.out, 'clip_%s.mp4' % a.clip)
    fps = max(1, int(round(v['fps'])))
    want = a.mp4_fps or fps
    stride = max(1, int(round(fps / want)))
    fps_out = max(1, int(round(fps / stride)))
    frames = list(range(0, F, stride))
    workers = max(1, min(k.pool_workers(per_worker_gb=1.2), len(frames) // 8 or 1))
    chunks = [list(c) for c in np.array_split(frames, workers * 3) if len(c)]
    jobs = [(c, R, Wv * 0.85 / span, centre, Wv, a.sticks or not has_mesh, a.clip, v['fps']) for c in chunks]
    initargs = (a.skel, a.ycd, a.clip, a.mesh, a.model)
    if workers == 1:
        _mp4_init(*initargs)
        rendered = [b for j in jobs for b in _mp4_frames(j)]
    else:
        with ProcessPoolExecutor(workers, initializer=_mp4_init, initargs=initargs) as ex:
            rendered = [b for res in ex.map(_mp4_frames, jobs) for b in res]
    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (Wv, Wv),
                          '-r', str(fps_out), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', mp4],
                         stdin=subprocess.PIPE)
    loops = 2 if F < fps * 3 else 1
    n = 0
    for _ in range(loops):
        for fb in rendered:
            p.stdin.write(fb)
            n += 1
    p.stdin.close()
    p.wait()
    print('MP4', mp4, n, 'frames at', fps_out, 'fps,', workers, 'workers')

if __name__ == '__main__':
    main()
