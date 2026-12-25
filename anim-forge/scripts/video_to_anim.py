"""One command from a dance video (TikTok/YouTube link or an mp4) to a gated ped clip for the male and female
freemode peds, with accuracy numbers and a side-by-side video.

    python -I video_to_anim.py <url|video.mp4> --out <dir> [--name soda_pop] [--start 3 --seconds 20] [--speed 0.6]
                               [--mirror] [--fps 60] [--peds male,female] [--fov 69.4] [--cutoff 7] [--max-real 15]
                               [--crowd] [--no-hands] [--no-preview] [--from fetch|pose|fit|hands|build|eval|compare]

Steps (each timed in <out>/report.json):
  fetch    yt-dlp the link (title kept in meta.json) or copy the file; transcode to H.264 without audio (the music is
           never part of the clip), --mirror flips it (mirrored tutorials), --start/--seconds trim (video seconds)
  pose     MediaPipe Pose Landmarker heavy in the pose venv (video_pose.py) -> pose.npz
  fit      pick the segment automatically unless --start/--seconds were given: the longest run of frames with one
           whole body inside the picture (all 12 body joints in frame, mean visibility >= 0.6), capped at --max-real
           seconds of dance time; --speed: "0.6x"/"0.5x speed" in the title sets it when not given (tutorials are
           often slowed), so the clip plays at the real tempo; video_fit.fit -> <dict>.ycd.xml at --fps (60 default)
  build    anim_build.py per ped (source xml, gate, sheet, q34 mp4) -> <out>/<ped>/
  eval     read-back clip reprojected into the video: PCK@5% / @10% of body height on 12 joints, every frame of the
           segment; foot sliding in cm -> metrics in report.json
  compare  video_compare.py: compare_<ped>.mp4 (video | render from the video camera) and compare_<ped>.jpg
Exit 0 only when every ped's gate passed and PCK@10% (all keypoints) >= 95. report.json is machine-readable for
automation (passed, per ped gate + metrics, paths, licence notes).

Needs: PED_REF_M (and PED_REF_F for the female ped), INF_POSE_PY (a Python with mediapipe and opencv; default this one),
INF_POSE_MODEL (pose_landmarker_heavy.task, Apache 2.0 per Google's model card; default ../models/), ffmpeg, and yt-dlp for
links. Use only videos you have the right to use. Nothing is installed on a server.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

import animkit as k  # noqa: E402
import video_fingers  # noqa: E402
import video_fit as vf  # noqa: E402
from paths import PARTS, REF_F, REF_M, need_skel  # noqa: E402

POSE_PY = os.environ.get('INF_POSE_PY') or sys.executable      # the Python that has mediapipe and opencv


def _ped(sex, folder, feet):
    return {'skel': os.path.join(folder, 'mp_%s_freemode_01.yft.xml' % sex),
            'mesh': [os.path.join(folder, x + '.ydd.xml') for x in PARTS[:4] + (feet,) + PARTS[5:]]}


PEDS = {'male': _ped('m', REF_M, 'feet_000_u'), 'female': _ped('f', REF_F, 'feet_000_r')}
STEPS = ['fetch', 'pose', 'fit', 'hands', 'build', 'eval', 'compare']
LICENCE = {'pose_model': 'MediaPipe Pose Landmarker heavy (BlazePose GHUM 3D): Apache 2.0 (Google model card, checked 2026-12-02)',
           'mediapipe': 'Apache 2.0', 'video': 'the source video stays local and is never shipped; only the motion goes into the clip',
           'not_used': 'SMPL-family models (WHAM, GVHMR, 4D-Humans): SMPL licence is non-commercial; RTMPose body7 weights: dataset terms not cleared'}


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return os.environ.get('INF_FFMPEG', 'ffmpeg')


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        raise RuntimeError('%s failed (%d): %s' % (os.path.basename(cmd[0]), p.returncode, (p.stderr or p.stdout)[-1500:]))
    return p.stdout


def step_fetch(a, st):
    src_dir = os.path.join(a.out, 'src')
    os.makedirs(src_dir, exist_ok=True)
    meta = {'source': a.src}
    if re.match(r'https?://', a.src):
        out = run(['yt-dlp', '--no-warnings', '--no-playlist', '-f', 'mp4/best', '-o', os.path.join(src_dir, 'source.%(ext)s'),
                   '--print', 'after_move:%(filepath)s\t%(title)s\t%(duration)s\t%(view_count)s', '--no-simulate', a.src])
        line = out.strip().splitlines()[-1].split('\t')
        meta.update(file=line[0], title=line[1] if len(line) > 1 else '', duration=line[2] if len(line) > 2 else '',
                    views=line[3] if len(line) > 3 else '')
    else:
        dst = os.path.join(src_dir, 'source' + os.path.splitext(a.src)[1])
        shutil.copyfile(a.src, dst)
        meta.update(file=dst, title=os.path.basename(a.src))
    cmd = [ffmpeg(), '-v', 'error', '-y']
    if a.start is not None:
        cmd += ['-ss', str(a.start)]
    cmd += ['-i', meta['file']]
    if a.seconds is not None:
        cmd += ['-t', str(a.seconds)]
    vfl = ['hflip'] if a.mirror else []
    cmd += (['-vf', ','.join(vfl)] if vfl else []) + ['-an', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p',
                                                       os.path.join(a.out, 'video.mp4')]
    run(cmd)
    meta.update(trim_start_s=a.start, trim_seconds=a.seconds, mirror=a.mirror)
    json.dump(meta, open(os.path.join(a.out, 'meta.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('FETCH %s -> video.mp4 (title: %s)' % (meta['file'], meta.get('title', '')[:80]))
    st['meta'] = meta


def step_pose(a, st):
    if not os.path.exists(POSE_PY):
        raise RuntimeError('pose venv missing: %s (see SKILL.md, video route)' % POSE_PY)
    out = run([POSE_PY, '-I', os.path.join(HERE, 'video_pose.py'), '--video', os.path.join(a.out, 'video.mp4'),
               '--out', os.path.join(a.out, 'pose.npz')])
    print(out.strip().splitlines()[-1])
    if a.crowd:
        pz, first = os.path.join(a.out, 'pose.npz'), os.path.join(a.out, 'pose_first.npz')
        shutil.copyfile(pz, first)
        out = run([POSE_PY, '-I', os.path.join(HERE, 'video_pose_multi.py'), '--video', os.path.join(a.out, 'video.mp4'),
                   '--pose', first, '--out', pz])
        print('\n'.join(ln for ln in out.splitlines() if ln.startswith('POSE2') and 'frame ' not in ln))


def speed_from_title(title):
    m = re.search(r'(0?\.\d+)\s*x\b', title or '', re.I) or re.search(r'\bx\s*(0?\.\d+)', title or '', re.I)
    return float(m.group(1)) if m else None


def pick_segment(pose, speed, max_real, min_real=10.0, gap_s=0.3):
    """Longest run of frames with one whole body in the picture. Returns (start, end, quality share)."""
    kp, vis = np.asarray(pose['kp']), np.asarray(pose['vis'])
    W, H = [float(x) for x in pose['size']]
    body = [vf.MP[x] for x, _ in vf.EVAL]
    F = len(kp)
    good = np.zeros(F, bool)
    for f in range(F):
        if np.isnan(vis[f, 0]):
            continue
        p = kp[f, body]
        inside = (p[:, 0] > 0) & (p[:, 0] < W) & (p[:, 1] > 0) & (p[:, 1] < H)
        good[f] = inside.all() and np.nanmean(vis[f, body]) >= 0.6
    fps = float(pose['fps'])
    gap = int(gap_s * fps / speed)
    best, cur_s, last_good = (0, 0), None, -10 ** 9
    for f in range(F):
        if good[f]:
            if cur_s is None or f - last_good > gap:
                cur_s = f
            last_good = f
            if f + 1 - cur_s > best[1] - best[0]:
                best = (cur_s, f + 1)
    s, e = best
    max_frames = int(max_real * fps / speed)
    if e - s > max_frames:                       # keep the middle: titles and endings sit at the edges
        mid = (s + e) // 2
        s, e = mid - max_frames // 2, mid - max_frames // 2 + max_frames
    return s, e, float(good[s:e].mean()) if e > s else 0.0, (e - s) / fps * speed >= min_real


def step_fit(a, st):
    pose = dict(np.load(os.path.join(a.out, 'pose.npz')))
    meta = json.load(open(os.path.join(a.out, 'meta.json'), encoding='utf-8'))
    speed = a.speed or speed_from_title(meta.get('title')) or 1.0
    if any(v is not None for v in (a.start, a.seconds, meta.get('trim_start_s'), meta.get('trim_seconds'))):
        s, e, q, long_enough = 0, int(pose['frames']), 1.0, True
    else:
        s, e, q, long_enough = pick_segment(pose, speed, a.max_real)
    if e - s < 30:
        raise RuntimeError('no usable segment: one whole body in the picture for under 1 s')
    bones = k.read_skeleton_xml(PEDS['male']['skel'])
    t0 = time.time()
    opts = json.loads(a.fit_opts) if a.fit_opts else {}
    os.makedirs(os.path.join(a.out, 'xml'), exist_ok=True)
    xml = os.path.join(a.out, 'xml', a.dict + '.ycd.xml')
    anim, cam, info = vf.fit(bones, pose, fps=a.fps, speed=speed, start=s, end=e, fov=a.fov, cutoff=a.cutoff, opts=opts)
    anim['name'] = a.name
    k.write_ycd_xml(xml, [anim], [{'name': a.name, 'anim': a.name}])
    camj = {kk: (v.tolist() if hasattr(v, 'tolist') else v) for kk, v in cam.items()}
    fit = {'segment': [s, e], 'segment_quality': q, 'segment_ge_10s': long_enough, 'speed': speed,
           'speed_from': 'arg' if a.speed else ('title' if speed_from_title(meta.get('title')) else 'default'),
           'clip_seconds': anim['duration'], 'frames': anim['frames'], 'fps': a.fps, 'cam': camj, 'info': info,
           'seconds': round(time.time() - t0, 1)}
    json.dump(fit, open(os.path.join(a.out, 'fit.json'), 'w'), indent=1)
    print('FIT video frames %d-%d (%.1f s video, quality %.2f), speed %.2f (%s) -> %d frames %.2f s at %d fps in %.1fs' % (
        s, e, (e - s) / float(pose['fps']), q, speed, fit['speed_from'], anim['frames'], anim['duration'], a.fps, fit['seconds']))


def step_hands(a, st):
    """Wrist turn and fingers from MediaPipe Hand Landmarker (Apache 2.0) on top of the body clip."""
    hz, xml = os.path.join(a.out, 'hands.npz'), os.path.join(a.out, 'xml', a.dict + '.ycd.xml')
    body = os.path.join(a.out, 'xml', a.dict + '.body.ycd.xml')
    old_body = not os.path.exists(body) or os.path.getmtime(body) < os.path.getmtime(os.path.join(a.out, 'fit.json'))
    if a.no_hands or not os.path.isfile(video_fingers.PRIOR):
        if not old_body:                           # an earlier run put hands into the clip
            shutil.copyfile(body, xml)
        print('HANDS skipped (%s)' % ('--no-hands' if a.no_hands else 'no finger_prior.json: build it with make_finger_prior.py'))
        return
    if not os.path.exists(hz) or os.path.getmtime(hz) < os.path.getmtime(os.path.join(a.out, 'pose.npz')):
        out = run([POSE_PY, '-I', os.path.join(HERE, 'video_hands.py'), '--video', os.path.join(a.out, 'video.mp4'),
                   '--pose', os.path.join(a.out, 'pose.npz'), '--out', hz, '--multi', '--crop', '320'])
        print(out.strip().splitlines()[-1] if out.strip() else 'HANDS detect done')
    if old_body:
        shutil.copyfile(xml, body)                 # the body-only clip, kept so a rerun of this step starts clean
    args = ['--ycd', body, '--pose', os.path.join(a.out, 'pose.npz'), '--hands', hz, '--fit', os.path.join(a.out, 'fit.json'), '--out', xml]
    out = run([sys.executable, '-I', os.path.join(HERE, 'video_hand_fit.py'), '--skel', PEDS['male']['skel']] + args)
    print('HANDS', out.strip().splitlines()[-1][:300] if out.strip() else '')


def spec_for(a, ped):
    p = PEDS[ped]
    return {'name': '%s-%s' % (a.name, ped), 'dict': a.dict, 'out': os.path.join(a.out, ped), 'fps': a.fps,
            'source': {'type': 'xml', 'path': os.path.join(a.out, 'xml', a.dict + '.ycd.xml')},
            'skeleton': {'xml': p['skel']},
            'clips': [{'name': a.name, 'anim': a.name, 'loop': False, 'ped': True}], 'motion': 'dance',
            'preview': {'mesh': p['mesh'], 'views': 'front,side,q34', 'frames': 8, 'size': 260,
                        **({} if a.no_preview else {'mp4': 'q34'})}}


def step_build(a, st):
    st['gate'] = {}
    for ped in a.peds:
        spec = spec_for(a, ped)
        os.makedirs(spec['out'], exist_ok=True)
        sp = os.path.join(spec['out'], 'spec.json')
        json.dump(spec, open(sp, 'w'), indent=1)
        p = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'anim_build.py'), sp], capture_output=True, text=True)
        tail = [ln for ln in p.stdout.splitlines() if ln.startswith(('GATE', 'BUILD', '[', 'SHEET'))]
        print('\n'.join('  %s %s' % (ped, ln) for ln in tail[-14:]))
        gate = json.load(open(os.path.join(spec['out'], 'gate.json'))) if os.path.exists(os.path.join(spec['out'], 'gate.json')) else {'passed': False}
        st['gate'][ped] = {'passed': bool(gate.get('passed')) and p.returncode == 0,
                           'failed_checks': [c['check'] for c in gate.get('checks', []) if not c['ok']]}


def _readback(a, ped):
    return os.path.join(a.out, ped, 'readback', a.dict + '.ycd.xml')


def _cam(fit):
    cam = dict(fit['cam'])
    cam['R'], cam['c'] = np.array(cam['R']), np.array(cam['c'])
    return cam


def step_eval(a, st):
    pose = dict(np.load(os.path.join(a.out, 'pose.npz')))
    fit = json.load(open(os.path.join(a.out, 'fit.json')))
    st['metrics'] = {}
    for ped in a.peds:
        bones = k.read_skeleton_xml(PEDS[ped]['skel'])
        ycd = k.read_ycd_xml(_readback(a, ped))
        v = k.clip_view(ycd, k.find_clip(ycd, a.name), {b['tag'] for b in bones})
        m = vf.evaluate(bones, v['tracks'], v['frames'], v['fps'], _cam(fit), pose, fit['segment'][0], fit['segment'][1], fit['speed'])
        st['metrics'][ped] = m
        fs = m['foot_slide']
        print('EVAL %s PCK@10%% %.2f%%  PCK@5%% %.2f%%  (all %d keypoint-frames; visible-only %.2f / %.2f), mean error %.2f%% of height, '
              'foot slide median %.1f cm per contact, %.1f cm/s in contact' % (
                  ped, m['all']['pck10'], m['all']['pck5'], m['all']['n'], m['visible']['pck10'], m['visible']['pck5'],
                  m['mean_err_pct_height'], fs['per_contact_cm_median'], fs['speed_cm_s_mean']))


def step_compare(a, st):
    fit = json.load(open(os.path.join(a.out, 'fit.json')))
    for ped in a.peds:
        m = (st.get('metrics') or {}).get(ped)
        line = ('PCK@10%% %.2f%%  PCK@5%% %.2f%% of body height (12 joints, every frame vs MediaPipe), foot slide %.1f cm/contact' % (
            m['all']['pck10'], m['all']['pck5'], m['foot_slide']['per_contact_cm_median'])) if m else ''
        job = {'skel': PEDS[ped]['skel'], 'mesh': PEDS[ped]['mesh'], 'ycd': _readback(a, ped), 'clip': a.name, 'cam': fit['cam'],
               'pose': os.path.join(a.out, 'pose.npz'), 'video': os.path.join(a.out, 'video.mp4'), 'start': fit['segment'][0],
               'speed': fit['speed'], 'fps': a.fps, 'fps_video': fit['info']['fps_video'], 'ped': ped, 'panel_h': 720,
               'mp4': os.path.join(a.out, 'compare_%s.mp4' % ped), 'sheet': os.path.join(a.out, 'compare_%s.jpg' % ped),
               'title': '%s on %s ped: video | render from the video camera' % (a.name, ped), 'metrics_line': line}
        jp = os.path.join(a.out, 'compare_job_%s.json' % ped)
        json.dump(job, open(jp, 'w'), indent=1)
        print(run([sys.executable, '-I', os.path.join(HERE, 'video_compare.py'), '--job', jp]).strip().splitlines()[-1])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src')
    ap.add_argument('--out', required=True)
    ap.add_argument('--name', default='video_dance')
    ap.add_argument('--dict', default=None)
    ap.add_argument('--start', type=float, default=None)
    ap.add_argument('--seconds', type=float, default=None)
    ap.add_argument('--speed', type=float, default=None)
    ap.add_argument('--mirror', action='store_true')
    ap.add_argument('--fps', type=int, default=60)
    ap.add_argument('--fov', type=float, default=None)
    ap.add_argument('--cutoff', type=float, default=7.0)
    ap.add_argument('--max-real', type=float, default=15.0)
    ap.add_argument('--peds', default='male,female' if REF_F else 'male')
    ap.add_argument('--no-preview', action='store_true')
    ap.add_argument('--no-hands', action='store_true', help='skip the wrist/finger step')
    ap.add_argument('--fit-opts', default=None, help='JSON options for video_fit.fit (see solve_frame and fit)')
    ap.add_argument('--crowd', action='store_true', help='other people in the picture or fast arms: second body pass in 9 views (video_pose_multi.py, about 1 s per frame)')
    ap.add_argument('--from', dest='from_step', default='fetch', choices=STEPS)
    a = ap.parse_args()
    a.peds = [p for p in a.peds.split(',') if p]
    for p in ['male'] + a.peds:
        need_skel(PEDS[p]['skel'])
    a.dict = a.dict or 'video@' + a.name
    os.makedirs(a.out, exist_ok=True)
    rp = os.path.join(a.out, 'report.json')
    rep = json.load(open(rp)) if os.path.exists(rp) and a.from_step != 'fetch' else {}
    rep.update(source=a.src, name=a.name, dict=a.dict, licence=LICENCE, steps=[s for s in rep.get('steps', [])
                                                                              if STEPS.index(s['step']) < STEPS.index(a.from_step)])
    st = {'gate': rep.get('gate'), 'metrics': rep.get('metrics')}
    ok = True
    for name in STEPS[STEPS.index(a.from_step):]:
        t0 = time.time()
        try:
            globals()['step_' + name](a, st)
            code = 0
        except Exception as e:  # report the step and stop
            print('ERROR in %s: %s' % (name, e))
            code = 1
        rep['steps'].append({'step': name, 'exit': code, 'seconds': round(time.time() - t0, 1)})
        print('[%s] exit %d in %.1fs' % (name, code, time.time() - t0))
        if code:
            ok = False
            break
    rep['gate'], rep['metrics'] = st.get('gate'), st.get('metrics')
    if os.path.exists(os.path.join(a.out, 'fit.json')):
        fj = json.load(open(os.path.join(a.out, 'fit.json')))
        rep['fit'] = {kk: fj[kk] for kk in ('segment', 'segment_quality', 'segment_ge_10s', 'speed', 'speed_from', 'clip_seconds', 'frames', 'fps')}
    gates = rep.get('gate') or {}
    mets = rep.get('metrics') or {}
    rep['passed'] = bool(ok and gates and all(g['passed'] for g in gates.values()) and mets
                         and all(m['all']['pck10'] >= 95 for m in mets.values()))
    rep['outputs'] = {ped: {'ycd': os.path.join(a.out, ped, 'stream', a.dict + '.ycd'), 'sheet': os.path.join(a.out, ped, 'sheet.jpg'),
                            'compare_mp4': os.path.join(a.out, 'compare_%s.mp4' % ped),
                            'compare_sheet': os.path.join(a.out, 'compare_%s.jpg' % ped)} for ped in a.peds}
    rep['seconds_total'] = round(sum(s['seconds'] for s in rep['steps']), 1)
    json.dump(rep, open(rp, 'w'), indent=1)
    print('VIDEO2ANIM', 'PASS' if rep['passed'] else 'FAIL', 'in %.1fs ->' % rep['seconds_total'], rp)
    sys.exit(0 if rep['passed'] else 1)


if __name__ == '__main__':
    main()
