"""One command from animation source data to a checked .ycd (+ the .ytyp that binds it) and a grade sheet.

    python -I anim_build.py <spec.json> [--from source|binary|readback|bind|gate|preview]

spec.json keys:
  name     job name; dict: clip dictionary name (file <dict>.ycd); out: work folder; fps (default 60 for smoothness;
           the game's own body clips key at 30 and the engine interpolates)
  source   {"type": "readback", "path": "x.ycd.xml"} the XML GtaAssets.exe wrote for a game file (gate + preview only)
           {"type": "py", "path": "keys.py"}  keys.py defines build(ctx) -> {"anims": [...], "clips": [...]}
                                               (animkit.write_ycd_xml format; ctx below)
           {"type": "xml", "path": "x.ycd.xml"} a ClipDictionary XML from elsewhere (Sollumz export, CodeWalker)
           {"type": "ycd", "path": "x.ycd"}     an existing binary (gate and preview only)
           {"type": "blender", "author": "author.py", "ycd": "in.ycd.xml"?} headless Blender + Sollumz export_ycd
                                               (blender_ycd.py; author(ctx) keys the armature; also saves a .blend)
           {"type": "bvh", "path": "x.bvh", "start_s", "seconds", "smooth", "tpose_frame" (0; null = zero pose is rest),
                   "map" {game bone: [bvh joint, correction]} (default bvh.CMU_MAP), "scale"} CMU mocap retargeted
                                               (bvh.py; per clip start_s/seconds override; ped skeleton only)
  skeleton {"xml": "<x.yft.xml|x.ydr.xml>"} or {"ydr": "<x.ydr>"} (read back through CodeWalker first) or omitted (UV only)
  clips    gate expectations: [{"name", "anim"?, "frames"?, "duration"?, "loop"?, "pose"?}]; also top-level loop, frames,
           max_rot_step_deg, max_pos_step_m, pop_deg, unknown_bones ("warn" for game clips), allow_tracks
  bind     optional, props: {"ytyp": "<x.ytyp>", "model": "<archetype>", "uv": true, "autoplay": false, "ydr": "<x.ydr>"}
           sets clipDictionary and flags (UV 0x400; autoplay 0x200|0x80000, the values the game's own v_minigame and
           v_fastfood archetypes carry) and checks UV clip hashes = joaat(model) + shader index + 1 on a UV-capable shader
  preview  {"mesh": [xml...], "model": "<for UV>", "views": "front,side,q34", "frames": 8, "mp4": "q34", "size": 300,
            "mp4_fps": 0 (the clip rate: 60 fps clips render at 60, in parallel processes)}

ctx for keys.py: ctx.fps, ctx.bones (name -> bone dict with tag, t, r, s), ctx.k (animkit: keyed_rotation,
keyed_vector, qaxis, qmul, joaat), ctx.spec.
Steps are timed in <out>/report.json; exit 0 only when the gate passed; <out>/sheet.jpg is the one image to show.
Nothing here installs anything on a server. Needs the prop pipeline's cw.ps1 (or INF_CW_PS1) and INF_CW_DIR.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import animkit as k  # noqa: E402

CW = os.environ.get('INF_CW_PS1', os.path.join(HERE, '..', '..', 'prop-forge', 'pipeline', 'scripts', 'cw.ps1'))
DEFAULT_FPS = 60   # clips are built and previewed at 60 fps
STEPS = ['source', 'binary', 'readback', 'bind', 'gate', 'preview']
UV_SHADERS = ['default', 'default_terrain_wet', 'emissive', 'emissive_additive_uv_alpha', 'emissive_clip', 'emissivestrong',
              'glass_emissive', 'glass_env', 'normal', 'normal_decal', 'normal_decal_pxm', 'normal_pxm', 'normal_spec_decal',
              'normal_spec_decal_pxm', 'normal_terrain_wet', 'ptfx_model', 'spec', 'weapon_emissivestrong_alpha']
# ^ shaders whose Sollumz definition (szio Shaders.xml) has globalAnimUV0/1, read 2026-12-02


def cw(mode, src, dst):
    env = {kk: vv for kk, vv in os.environ.items() if kk != 'PSModulePath'}
    p = subprocess.run([shutil.which('powershell') or shutil.which('pwsh') or 'powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.abspath(CW), mode, src, dst],
                       capture_output=True, text=True, env=env, timeout=300)
    if p.returncode != 0:
        raise RuntimeError('cw.ps1 %s %s failed: %s' % (mode, src, (p.stderr or p.stdout)[-800:]))
    return p.stdout.strip()


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def step_source(spec, out):
    src = spec['source']
    os.makedirs(os.path.join(out, 'xml'), exist_ok=True)
    dst = os.path.join(out, 'xml', spec['dict'] + '.ycd.xml')
    if src['type'] == 'py':
        sp = importlib.util.spec_from_file_location('keys_' + spec['name'], src['path'])
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        bones = {}
        sk = skeleton_xml(spec, out)
        for b in (k.read_skeleton_xml(sk) if sk else []):
            bones[b['name']] = b
        ctx = types.SimpleNamespace(fps=float(spec.get('fps', DEFAULT_FPS)), bones=bones, k=k, spec=spec)
        res = mod.build(ctx)
        k.write_ycd_xml(dst, res['anims'], res['clips'])
        print('SOURCE keys.py -> %d animations, %d clips' % (len(res['anims']), len(res['clips'])))
    elif src['type'] == 'bvh':
        import bvh as bvhmod
        sk = skeleton_xml(spec, out)
        bones = k.read_skeleton_xml(sk)
        data = bvhmod.read_bvh(src['path'])
        anims, clips = [], []
        for c in spec['clips']:
            a = bvhmod.retarget(bones, data, fps=float(spec.get('fps', DEFAULT_FPS)), start_s=float(c.get('start_s', src.get('start_s', 0))),
                                seconds=c.get('seconds', src.get('seconds')), inplace=src.get('inplace', True),
                                smooth=int(src.get('smooth', 1)), tpose_frame=src.get('tpose_frame', 0),
                                mapping={g: tuple(v) for g, v in src['map'].items()} if src.get('map') else None,
                                scale=src.get('scale'))
            a['name'] = c.get('anim', c['name'])
            anims.append(a)
            clips.append({'name': c['name'], 'anim': a['name']})
            print('SOURCE bvh %s %.2f s from %.2f s -> %d frames, hip scale %.4f' % (
                os.path.basename(src['path']), a['duration'], float(c.get('start_s', src.get('start_s', 0))), a['frames'], a['scale']))
        k.write_ycd_xml(dst, anims, clips)
    elif src['type'] == 'blender':
        cmd = [sys.executable, '-I', os.path.join(HERE, 'blender_ycd.py'), '--skel', skeleton_xml(spec, out), '--out', dst,
               '--fps', str(spec.get('fps', DEFAULT_FPS)), '--blend', os.path.join(out, 'xml', spec['dict'] + '.blend')]
        if src.get('author'):
            cmd += ['--author', src['author']]
        if src.get('ycd'):
            cmd += ['--ycd', src['ycd']]
        p = subprocess.run(cmd, capture_output=True, text=True)
        print(p.stdout.strip()[-1200:])
        if p.returncode != 0:
            raise SystemExit('blender_ycd failed: %s' % (p.stderr or p.stdout)[-800:])
    elif src['type'] == 'xml':
        shutil.copyfile(src['path'], dst)
        print('SOURCE xml copied')
    elif src['type'] == 'readback':
        os.makedirs(os.path.join(out, 'readback'), exist_ok=True)
        shutil.copyfile(src['path'], os.path.join(out, 'readback', spec['dict'] + '.ycd.xml'))
        print('SOURCE readback XML of a game file (GtaAssets extract); binary and readback steps skipped')
    elif src['type'] == 'ycd':
        os.makedirs(os.path.join(out, 'stream'), exist_ok=True)
        shutil.copyfile(src['path'], os.path.join(out, 'stream', spec['dict'] + '.ycd'))
        print('SOURCE binary copied (no XML step)')
    else:
        raise SystemExit('unknown source type %s' % src['type'])


def skeleton_xml(spec, out):
    sk = spec.get('skeleton') or {}
    if sk.get('xml'):
        return sk['xml']
    if sk.get('ydr'):
        d = os.path.join(out, 'skel')
        os.makedirs(d, exist_ok=True)
        x = os.path.join(d, os.path.basename(sk['ydr']) + '.xml')
        if not os.path.exists(x) or os.path.getmtime(x) < os.path.getmtime(sk['ydr']):
            cw('toxml', sk['ydr'], d)
        return x
    return None


def step_binary(spec, out):
    if spec['source']['type'] in ('ycd', 'readback'):
        print('BINARY given')
        return
    os.makedirs(os.path.join(out, 'stream'), exist_ok=True)
    print('BINARY', cw('frombin', os.path.join(out, 'xml', spec['dict'] + '.ycd.xml'), os.path.join(out, 'stream', spec['dict'] + '.ycd')))


def step_readback(spec, out):
    if spec['source']['type'] == 'readback':
        return
    rb = os.path.join(out, 'readback')
    os.makedirs(rb, exist_ok=True)
    print('READBACK', cw('toxml', os.path.join(out, 'stream', spec['dict'] + '.ycd'), rb))


def step_bind(spec, out):
    b = spec.get('bind')
    if not b:
        print('BIND none (character clip or script-played prop clip)')
        return
    import xml.etree.ElementTree as ET
    work = os.path.join(out, 'bind')
    os.makedirs(work, exist_ok=True)
    cw('toxml', b['ytyp'], work)
    x = os.path.join(work, os.path.basename(b['ytyp']) + '.xml')
    tree = ET.parse(x)
    hit = 0
    for a in tree.getroot().iter('Item'):
        if a.get('type') != 'CBaseArchetypeDef' or not k.same_name(a.findtext('name'), b['model']):
            continue
        cd = a.find('clipDictionary')
        cd.text = spec['dict']
        fl = a.find('flags')
        v = int(fl.get('value'))
        if b.get('uv'):
            v |= 0x400
        if b.get('autoplay'):
            v |= 0x200 | 0x80000
        fl.set('value', str(v))
        hit += 1
    if not hit:
        raise SystemExit('archetype %s not in %s' % (b['model'], b['ytyp']))
    name = os.path.splitext(os.path.basename(b['ytyp']))[0]
    patched = os.path.join(work, 'patched', name + '.ytyp.xml')
    os.makedirs(os.path.dirname(patched), exist_ok=True)
    tree.write(patched, encoding='utf-8', xml_declaration=True)
    dst = os.path.join(out, 'stream', name + '.ytyp')
    print('BIND', cw('frombin', patched, dst))
    cw('toxml', dst, os.path.join(out, 'readback'))
    if b.get('ydr'):
        shutil.copyfile(b['ydr'], os.path.join(out, 'stream', os.path.basename(b['ydr'])))
        cw('toxml', b['ydr'], os.path.join(out, 'readback'))


def step_gate(spec, out):
    import xml.etree.ElementTree as ET
    rbx = os.path.join(out, 'readback', spec['dict'] + '.ycd.xml')
    ycd = k.read_ycd_xml(rbx)
    sk = skeleton_xml(spec, out)
    tags = {b['tag'] for b in k.read_skeleton_xml(sk)} if sk else None
    clips = spec.get('clips') or [{'name': c['hash']} for c in ycd['clips']]
    g = dict(spec)
    g['clips'] = clips
    g['fps'] = float(spec.get('fps', DEFAULT_FPS))
    g.setdefault('check_jitter', spec['source']['type'] != 'readback')   # game clips are measured, not judged
    res = k.gate_clip(ycd, g, tags)
    if spec['source']['type'] != 'readback':
        raw = open(os.path.join(out, 'stream', spec['dict'] + '.ycd'), 'rb').read(8)
        res.append((raw[:4] == b'RSC7' and int.from_bytes(raw[4:8], 'little') == 46, 'binary is RSC7 version 46 like the game\'s clip dictionaries'))
    b = spec.get('bind')
    if b:
        name = os.path.splitext(os.path.basename(b['ytyp']))[0]
        t = ET.parse(os.path.join(out, 'readback', name + '.ytyp.xml')).getroot()
        arch = [a for a in t.iter('Item') if a.get('type') == 'CBaseArchetypeDef' and k.same_name(a.findtext('name'), b['model'])]
        res.append((len(arch) == 1, 'archetype %s read back from the .ytyp' % b['model']))
        if arch:
            a = arch[0]
            fl = int(a.find('flags').get('value'))
            res.append((k.same_name(a.findtext('clipDictionary'), spec['dict']), 'archetype clipDictionary = %s (%s)' % (spec['dict'], a.findtext('clipDictionary'))))
            if b.get('uv'):
                res.append((bool(fl & 0x400), 'archetype flag 0x400 UV animation (flags %d)' % fl))
            if b.get('autoplay'):
                res.append((fl & 0x80200 == 0x80200, 'archetype flags 0x200 has-anim + 0x80000 auto-start (flags %d)' % fl))
        if b.get('uv') and b.get('ydr'):
            d = ET.parse(os.path.join(out, 'readback', os.path.basename(b['ydr']) + '.xml')).getroot()
            shaders = [(s.findtext('Name') or '').strip() for s in d.findall('.//ShaderGroup/Shaders/Item')]
            ok_names = {n for n in UV_SHADERS} | {'hash_%08x' % k.joaat(n) for n in UV_SHADERS}
            base = k.joaat(b['model'])
            def has_uv(c):
                anims = [k.find_anim(ycd, part[0]) for part in c['parts']]
                return any(t in (17, 18) for an in anims if an for (_, t) in an['tracks'])
            uv = [c for c in ycd['clips'] if has_uv(c)]
            res.append((len(uv) > 0, 'UV clips present (%d)' % len(uv)))
            for c in uv:
                txt = c['hash'].lower()
                idx = None
                for i in range(len(shaders)):
                    if txt == 'hash_%08x' % ((base + i + 1) & 0xFFFFFFFF) or txt == ('%s_uv_%d' % (b['model'], i)).lower():
                        idx = i
                res.append((idx is not None, 'UV clip %s = joaat(%s) + shader index + 1 (index %s)' % (c['hash'], b['model'], idx)))
                if idx is not None:
                    res.append((shaders[idx].lower() in ok_names, 'shader %d (%s) supports globalAnimUV' % (idx, shaders[idx])))
    passed = all(ok for ok, _ in res)
    json.dump({'passed': passed, 'checks': [{'ok': ok, 'check': lab} for ok, lab in res]}, open(os.path.join(out, 'gate.json'), 'w'), indent=1)
    for ok, lab in res:
        print('GATE', 'ok  ' if ok else 'FAIL', lab)
    print('GATE', 'PASS' if passed else 'FAIL', '%d/%d' % (sum(ok for ok, _ in res), len(res)))
    if not passed:
        raise SystemExit(1)


def step_preview(spec, out):
    pv = spec.get('preview') or {}
    sk = skeleton_xml(spec, out)
    rbx = os.path.join(out, 'readback', spec['dict'] + '.ycd.xml')
    ycd = k.read_ycd_xml(rbx)
    gate = json.load(open(os.path.join(out, 'gate.json')))
    from PIL import Image, ImageDraw, ImageFont
    names = [c['name'] for c in (spec.get('clips') or [])] or [c['hash'] for c in ycd['clips']]
    strips = []
    for cn in names:
        cmd = [sys.executable, '-I', os.path.join(HERE, 'anim_preview.py'), '--ycd', rbx, '--clip', cn, '--out', out,
               '--frames', str(pv.get('frames', 8)), '--views', pv.get('views', 'front,side,q34'), '--size', str(pv.get('size', 300))]
        if sk:
            cmd += ['--skel', sk]
        for m in pv.get('mesh', []):
            cmd += ['--mesh', m]
        if pv.get('model'):
            cmd += ['--model', pv['model']]
        if pv.get('mp4'):
            cmd += ['--mp4', pv['mp4']]
        if pv.get('sticks'):
            cmd += ['--sticks']
        if pv.get('mp4_fps'):
            cmd += ['--mp4-fps', str(pv['mp4_fps'])]
        p = subprocess.run(cmd, capture_output=True, text=True)
        print(p.stdout.strip()[-400:], p.stderr.strip()[-600:])
        if p.returncode != 0:
            raise SystemExit(p.returncode)
        strips.append(os.path.join(out, 'strip_%s.jpg' % cn))
    imgs = [Image.open(s) for s in strips]
    lines = ['%s %s' % ('PASS' if c['ok'] else 'FAIL', c['check']) for c in gate['checks']]
    try:
        font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 13)
    except OSError:
        font = ImageFont.load_default()
    W = max(i.width for i in imgs)
    foot = 18 * (len(lines) + 2)
    sheet = Image.new('RGB', (W, sum(i.height for i in imgs) + foot), (24, 26, 30))
    y = 0
    for i in imgs:
        sheet.paste(i, (0, y))
        y += i.height
    d = ImageDraw.Draw(sheet)
    d.text((8, y + 4), '%s  dict %s  gate %s' % (spec['name'], spec['dict'], 'PASS' if gate['passed'] else 'FAIL'), fill=(240, 240, 240), font=font)
    for j, ln in enumerate(lines):
        d.text((8, y + 22 + 18 * j), ln[:200], fill=(150, 220, 150) if ln.startswith('PASS') else (240, 120, 110), font=font)
    sheet.save(os.path.join(out, 'sheet.jpg'), quality=88)
    print('SHEET', os.path.join(out, 'sheet.jpg'), sheet.size)


def main():
    a = sys.argv[1:]
    if not a or set(a) & {'-h', '--help'}:
        raise SystemExit(__doc__)
    spec = json.load(open(a[0], encoding='utf-8'))
    out = spec['out']
    os.makedirs(out, exist_ok=True)
    start = a[a.index('--from') + 1] if '--from' in a else 'source'
    report = {'spec': os.path.abspath(a[0]), 'name': spec['name'], 'steps': [], 'started': time.strftime('%Y-%m-%dT%H:%M:%S')}
    ok = True
    for st in STEPS[STEPS.index(start):]:
        t0 = time.time()
        try:
            globals()['step_' + st](spec, out)
            code = 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            if e.code not in (0, None, 1):
                print(e.code)
        except Exception as e:  # report the step, keep the traceback short
            code = 1
            print('ERROR in %s: %s' % (st, e))
        dt = round(time.time() - t0, 1)
        report['steps'].append({'step': st, 'exit': code, 'seconds': dt})
        print('[%s] exit %d in %.1fs' % (st, code, dt))
        if code:
            ok = False
            break
    report['seconds_total'] = round(sum(s['seconds'] for s in report['steps']), 1)
    report['passed'] = ok
    json.dump(report, open(os.path.join(out, 'report.json'), 'w'), indent=1)
    print('BUILD', 'PASS' if ok else 'FAIL', 'in %.1fs' % report['seconds_total'], '->', os.path.join(out, 'sheet.jpg') if ok else '')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
