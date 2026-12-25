"""Side-by-side check of a video clip against the ped clip made from it: video | render from the same camera.

    python -I video_compare.py --job <out>/compare_job.json

The job (written by video_to_anim.py) names the skeleton XML, meshes, read-back .ycd XML, clip, camera (clip space),
video file, segment start frame, speed, clip fps and outputs. Left panel: the video frame with the clip's joints
reprojected (green) and MediaPipe's keypoints (red). Right panel: the ped mesh rendered from the video camera over a
dimmed copy of the frame. Frames render in parallel processes (1.5 s per frame for the 12k-triangle ped on one core).
Writes compare_<ped>.mp4 at the clip rate (60 fps by default) and compare_<ped>.jpg (8 frames, both panels).
Render of the read-back files, not a game capture.
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402
import anim_preview as ap  # noqa: E402
import video_fit as vf  # noqa: E402

_W = {}


def _font(n):
    try:
        return ImageFont.truetype('C:/Windows/Fonts/LeelawUI.ttf', n)   # has Thai glyphs
    except OSError:
        return ImageFont.load_default()


def _init(job):
    bones = k.read_skeleton_xml(job['skel'])
    ycd = k.read_ycd_xml(job['ycd'])
    clip = k.find_clip(ycd, job['clip'])
    v = k.clip_view(ycd, clip, {b['tag'] for b in bones})
    parts = [p for m in job['mesh'] for p in ap.load_mesh(m)]
    rest = ap.world_mats(bones, None, 0)
    cam = dict(job['cam'])
    cam['R'] = np.array(cam['R'])
    cam['c'] = np.array(cam['c'])
    pose = dict(np.load(job['pose']))
    rig = vf.Rig(bones)
    _W.update(job=job, bones=bones, tracks=v['tracks'], parts=parts, inv_rest=np.linalg.inv(rest), cam=cam, pose=pose,
              rig=rig, frames=v['frames'])


def _video_frame(path, j):
    import cv2
    cap = _W.get('cap')
    if cap is None or _W.get('cap_next') != j:
        if cap is not None:
            cap.release()
        cap = cv2.VideoCapture(path)
        cap.set(cv2.CAP_PROP_POS_FRAMES, j)
    ok, fr = cap.read()
    _W['cap'], _W['cap_next'] = cap, j + 1
    if not ok:
        return None
    return cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)


def _render(g):
    job, cam, bones = _W['job'], _W['cam'], _W['bones']
    s = job['panel_h'] / cam['H']
    pw, ph = int(round(cam['W'] * s)), int(job['panel_h'])
    j = job['start'] + int(round(g / job['fps'] * job['fps_video'] / job['speed']))
    rgb = _video_frame(job['video'], j)
    base = Image.fromarray(rgb).resize((pw, ph), Image.BILINEAR) if rgb is not None else Image.new('RGB', (pw, ph))
    Wm = ap.world_mats(bones, _W['tracks'], min(g, _W['frames'] - 1))
    S = Wm @ _W['inv_rest']
    sc = dict(cam)
    sc['f'], sc['cx'], sc['cy'] = cam['f'] * s, cam['cx'] * s, cam['cy'] * s
    items = []
    for p in _W['parts']:
        Ph = np.c_[p['P'], np.ones(len(p['P']))]
        V = np.zeros((len(p['P']), 3))
        for q in range(4):
            V += p['W'][:, q:q + 1] * np.einsum('nij,nj->ni', S[p['I'][:, q]], Ph)[:, :3]
        Xc = (V - sc['c']) @ sc['R']
        z = np.maximum(Xc[:, 2], 1e-3)
        u = sc['f'] * Xc[:, 0] / z + sc['cx']
        vv = sc['f'] * Xc[:, 1] / z + sc['cy']
        Vp = np.stack([pw / 2 - u, -z * sc['f'], 0.92 * ph - vv], 1)   # raster maps these back to (u, v); depth in
        # pixel units so the flat shading sees true normals
        items.append((Vp, p['T'], p['UV'], p['tex']))
    dim = np.asarray(base, np.float32) / 255.0 * 0.35
    zb = np.full((ph, pw), -1e9)
    ap.raster(dim, zb, (0, 0, pw, ph), items, np.eye(3), 1.0, np.zeros(3))
    right = Image.fromarray((dim.clip(0, 1) * 255).astype(np.uint8))
    left = base.copy()
    d = ImageDraw.Draw(left)
    joints = Wm[:, :3, 3]
    for a, bn in vf.EVAL:
        m = vf.MP[a]
        kp = _W['pose']['kp'][j, m] * s if j < len(_W['pose']['kp']) else None
        if kp is not None and np.all(np.isfinite(kp)):
            d.ellipse([kp[0] - 4, kp[1] - 4, kp[0] + 4, kp[1] + 4], outline=(255, 60, 60), width=2)
        uv = vf.project(joints[_W['rig'].i(bn)][None], sc)[0]
        d.ellipse([uv[0] - 2.5, uv[1] - 2.5, uv[0] + 2.5, uv[1] + 2.5], fill=(60, 255, 90))
    img = Image.new('RGB', (pw * 2 + 6, ph + 26), (20, 20, 24))
    img.paste(left, (0, 26))
    img.paste(right, (pw + 6, 26))
    dd = ImageDraw.Draw(img)
    f = _font(13)
    dd.text((6, 5), 'video f%d  (red MediaPipe, green clip joints)' % j, fill=(230, 230, 230), font=f)
    dd.text((pw + 12, 5), '%s %s f%d %.2fs  render, not game' % (job['ped'], job['clip'], g, g / job['fps']), fill=(250, 190, 90), font=f)
    return g, img.tobytes(), img.size


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument('--job', required=True)
    a = ap_.parse_args()
    job = json.load(open(a.job, encoding='utf-8'))
    _init(job)
    F = _W['frames']
    frames = list(range(0, F, max(1, int(job.get('stride', 1)))))
    workers = int(job.get('workers') or k.pool_workers(per_worker_gb=1.2))
    chunks = [list(c) for c in np.array_split(frames, workers * 3) if len(c)]   # contiguous: sequential video reads
    picks = [frames[int(round(x))] for x in np.linspace(0, len(frames) - 1, 8)]
    out = {}
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = 'ffmpeg'
    fps = job['fps'] / max(1, int(job.get('stride', 1)))
    p = None
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(job,)) as ex:
        for res in ex.map(_render_many, chunks):          # results come back in frame order
            for g, b, size in res:
                if p is None:
                    w2, h2 = size[0] - size[0] % 2, size[1] - size[1] % 2
                    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % size,
                                          '-r', str(fps), '-i', '-', '-vf', 'crop=%d:%d:0:0' % (w2, h2), '-c:v', 'libx264',
                                          '-pix_fmt', 'yuv420p', '-crf', '20', job['mp4']], stdin=subprocess.PIPE)
                p.stdin.write(b)
                if g in picks:
                    out[g] = (b, size)
    p.stdin.close()
    p.wait()
    tiles = [Image.frombytes('RGB', out[g][1], out[g][0]) for g in picks]
    tw, th = tiles[0].size
    scale = 0.5
    tw2, th2 = int(tw * scale), int(th * scale)
    sheet = Image.new('RGB', (tw2 * 4, th2 * 2 + 60), (20, 20, 24))
    for n, t in enumerate(tiles):
        sheet.paste(t.resize((tw2, th2), Image.BILINEAR), ((n % 4) * tw2, 60 + (n // 4) * th2))
    d = ImageDraw.Draw(sheet)
    d.text((8, 4), job.get('title', ''), fill=(240, 240, 240), font=_font(15))
    d.text((8, 24), job.get('metrics_line', ''), fill=(150, 220, 150), font=_font(13))
    d.text((8, 42), 'Render of the read-back files, not a game capture', fill=(250, 190, 90), font=_font(12))
    sheet.save(job['sheet'], quality=88)
    print('COMPARE', job['mp4'], len(frames), 'frames at', fps, 'fps;', job['sheet'])


def _render_many(gs):
    return [_render(g) for g in gs]


if __name__ == '__main__':
    main()
