"""Quality gate and grade sheet for a built prop (ref). Runs after propkit export and prop_verify.

    python -I prop_gate.py <spec.json>

Checks (hard = must pass before anyone is shown the prop):
  hard  lint.json from propkit export all ok
  hard  CodeWalker reads the .ydr (YdrDump: shaders, embedded textures) and the .ytyp (ListYtyp: archetype hash = joaat(name))
  hard  CodeWalker XML (cw.ps1 toxml) triangle count equals the Sollumz read-back triangle count
  hard  archetype fields: flags, lodDist, empty txd and physics dictionary; bound box present when collision = box
  hard  per concept view (when spec.concept_dir or a turnaround source gives view_<name>.png): silhouette IoU >= spec.iou_min
        (default 0.85) after scaling the render to the concept's height, aligned bottom-centre
  hard  not mirrored: colour error against the concept is not clearly worse than against the flipped concept
  hard  (ref) materials per file <= 128 (CodeWalker's shader count)
  hard  (ref) spec.txd: no texture embedded in the .ydr, every sampler names a texture of the kit's shared .ytd
        (checked as a set by kit_gate.py), the archetype's textureDictionary = spec.txd
  warn  (ref) a .ydr/.ytyp over 16 MiB
  info  mean colour difference (CIE76 delta E) per view, triangle and texture budgets, file sizes
Writes <out>/gate.json and <out>/sheet.jpg (concept beside render per view, day/night/scale, facts, "render, not in-game").
Exit code 0 = gate passed, 1 = failed.
"""
import os as _os, subprocess as _sp, sys as _sys  # ref: studio-fast runs this tool; STUDIO_FAST=off = the Python below
if __name__ == '__main__' and _os.environ.get('STUDIO_FAST', '') != 'off':
    _exe = _os.environ.get('STUDIO_FAST') or ''
    if _os.path.isfile(_exe):
        _r = _sp.run([_exe, 'prop-gate'] + _sys.argv[1:], capture_output=True)
        # 101 = a Rust panic, 2 + "unknown subcommand" = an exe older than this tool: run the Python below instead
        if not (_r.returncode == 101 or (_r.returncode == 2 and b'unknown subcommand' in _r.stderr)):
            _sys.stdout.buffer.write(_r.stdout); _sys.stderr.buffer.write(_r.stderr); _sys.exit(_r.returncode)
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
# High-LOD triangle budgets per kind of prop: about the largest game prop of that kind plus headroom, measured on 90
# game props (ref, lab/results/job/tris). A one-off hero prop may pass it (soft check) but then needs a Medium LOD.
BUDGETS = {'bench': 2000, 'bin': 1200, 'barrier': 400, 'cone': 400, 'road_sign': 100, 'vending': 800, 'atm': 400,
           'kiosk': 800, 'box': 800, 'bus_stop': 1800, 'phone_box': 1800, 'street_light': 2000}
LOD_TAGS = (('high', 'DrawableModelsHigh'), ('medium', 'DrawableModelsMedium'), ('low', 'DrawableModelsLow'),
            ('very_low', 'DrawableModelsVeryLow'))
IDX_RE = r'<IndexBuffer>\s*<Data>(.*?)</Data>'
CW_DIR = os.environ.get('EZ_CW_DIR', os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')).replace(os.sep, '/') + '/tools/cw')
YTYP_DIR = os.environ.get('EZ_YTYP_DIR', CW_DIR)


def joaat(s):
    h = 0
    for c in s.lower().encode():
        h = (h + c) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


def run(cmd, timeout=120):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except Exception as e:  # missing tool, timeout
        return -1, str(e)


def alpha_mask(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None:
        return None, None
    if im.shape[2] == 4:
        m = (im[..., 3] > 127).astype(np.uint8)
        rgb = im[..., :3]
    else:
        rgb = im
        m = (np.linalg.norm(rgb.astype(np.float32) - 255, axis=2) > 28).astype(np.uint8)
    ys, xs = np.where(m > 0)
    if len(xs) == 0:
        return None, None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return m[y0:y1, x0:x1], rgb[y0:y1, x0:x1]


def compare(concept_png, render_png):
    cm, crgb = alpha_mask(concept_png)
    rm, rrgb = alpha_mask(render_png)
    if cm is None or rm is None:
        return None
    H = cm.shape[0]
    k = H / rm.shape[0]
    rw = max(1, int(round(rm.shape[1] * k)))
    rm = cv2.resize(rm, (rw, H), interpolation=cv2.INTER_NEAREST)
    rrgb = cv2.resize(rrgb, (rw, H), interpolation=cv2.INTER_AREA)
    W = max(cm.shape[1], rw) + 4
    def canvas(m, rgb):
        cm_ = np.zeros((H, W), np.uint8)
        cc = np.zeros((H, W, 3), np.uint8)
        x = (W - m.shape[1]) // 2
        cm_[:, x:x + m.shape[1]] = m
        cc[:, x:x + m.shape[1]] = rgb
        return cm_, cc
    A, Ac = canvas(cm, crgb)
    B, Bc = canvas(rm, rrgb)
    inter = (A & B).sum()
    iou = inter / max(1, (A | B).sum())
    lab = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2LAB).astype(np.float32) * np.array([100 / 255, 1, 1], np.float32)
    both = (A & B) > 0
    de = float(np.linalg.norm(lab(Ac) - lab(Bc), axis=2)[both].mean()) if both.any() else None
    Af, Afc = A[:, ::-1], Ac[:, ::-1]
    bothf = (Af & B) > 0
    def_ = float(np.linalg.norm(lab(np.ascontiguousarray(Afc)) - lab(Bc), axis=2)[bothf].mean()) if bothf.any() else None
    return {'iou': round(float(iou), 4), 'delta_e': round(de, 2) if de is not None else None,
            'delta_e_flipped': round(def_, 2) if def_ is not None else None, 'w_h_concept': [int(cm.shape[1]), int(H)],
            'w_h_render_scaled': [rw, H]}


def font(size):
    for f in ('C:/Windows/Fonts/segoeui.ttf', 'C:/Windows/Fonts/arial.ttf'):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def fit(im, h):
    k = h / im.height
    return im.resize((max(1, int(im.width * k)), h), Image.LANCZOS)


def on_white(path, h):
    im = Image.open(path).convert('RGBA')
    bg = Image.new('RGBA', im.size, (236, 238, 241, 255))
    bg.alpha_composite(im)
    return fit(bg.convert('RGB'), h)


def main():
    spec_path = sys.argv[1]
    spec = json.load(open(spec_path, encoding='utf-8'))
    name, out = spec['name'], spec['out']
    stream, vdir = os.path.join(out, 'stream'), os.path.join(out, 'verify')
    ydr, ytyp = os.path.join(stream, name + '.ydr'), os.path.join(stream, name + '.ytyp')
    checks, info = [], {}
    def ck(n, ok, detail='', hard=True):
        checks.append({'check': n, 'ok': bool(ok), 'hard': hard, 'detail': detail})

    lint = json.load(open(os.path.join(out, 'lint.json'), encoding='utf-8')) if os.path.exists(os.path.join(out, 'lint.json')) else []
    ck('propkit lint all ok', lint and all(c['ok'] for c in lint), '%d checks' % len(lint))
    rb = json.load(open(os.path.join(vdir, 'readback.json'), encoding='utf-8'))
    sol_tris = sum(m['tris'] for m in rb['models'])

    code, txt = run([os.path.join(CW_DIR, 'YdrDump.exe'), ydr])
    emb = re.findall(r'^\s*TX (\S+) (\d+)x(\d+) fmt=(\S+) mips=(\d+)', txt, re.M)
    shaders = re.search(r'^SHADERS (\d+)', txt, re.M)
    ck('CodeWalker YdrDump reads the .ydr', code == 0 and shaders and (emb or spec.get('txd')),
       'shaders %s, embedded %s' % (shaders.group(1) if shaders else '?', emb))
    code, txt = run([os.path.join(YTYP_DIR, 'ListYtyp.exe'), ytyp])
    want = '%08X' % joaat(name)
    ck('CodeWalker ListYtyp: archetype hash = joaat(name)', code == 0 and want in txt.upper(), 'want %s, got %s' % (want, ' '.join(txt.split())[:80]))
    xml_dir = os.path.join(out, 'cwread')
    code, txt = run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(HERE, 'cw.ps1'), 'toxml', ydr, xml_dir], timeout=180)
    xml_path = os.path.join(xml_dir, name + '.ydr.xml')
    cw_tris = None
    if code == 0 and os.path.exists(xml_path):
        x = open(xml_path, encoding='utf-8', errors='replace').read()
        cw_lod = {}
        for key, tag in LOD_TAGS:
            sec = re.search(r'<%s>(.*?)</%s>' % (tag, tag), x, re.S)
            if sec:
                cw_lod[key] = sum(len(d.split()) for d in re.findall(IDX_RE, sec.group(1), re.S)) // 3
        cw_tris = cw_lod.get('high')
        info['codewalker_lod_tris'] = cw_lod
        # the stand-alone CodeWalker.Core has no name table: shader files come back as hash_<joaat(name)>
        names = {'hash_%08X' % joaat(n): n for n in ('default.sps', 'emissive.sps', 'normal_spec.sps', 'normal.sps', 'spec.sps',
                                                     'normal_spec_emissive.sps', 'cutout.sps', 'normal_spec_reflect.sps', 'spec_reflect.sps')}
        info['codewalker_shaders'] = [names.get(f.upper().replace('HASH_', 'hash_'), f)
                                      for f in re.findall(r'<FileName>([\w.]+)</FileName>', x) if not f.endswith('.dds')]
        info['codewalker_tangents'] = '<Tangent' in x
        info['codewalker_texture_refs'] = sorted(set(re.findall(r'<Item name="(?:Diffuse|Bump|Spec|Environment)Sampler" type="Texture">\s*<Name>([^<]+)</Name>', x)))
        info['codewalker_embedded'] = len(re.findall(r'<TextureDictionary>\s*<Item>', x))
    ck('CodeWalker XML triangles = Sollumz read-back triangles (High LOD)', cw_tris == sol_tris, 'codewalker %s, sollumz %s' % (cw_tris, sol_tris))
    n_sh = len(info.get('codewalker_shaders', []))   # ref: a drawable with more than 128 materials breaks the game's shader group
    ck('materials per file <= 128 (CodeWalker reads the .ydr shaders)', 0 < n_sh <= 128, '%d shaders' % n_sh)
    if spec.get('txd'):
        refs = info.get('codewalker_texture_refs', [])
        want = set(json.load(open(os.path.join(out, 'prep.json'), encoding='utf-8'))['textures'])
        ck('shared dictionary %s: no texture embedded in the .ydr' % spec['txd'], not emb and not info.get('codewalker_embedded'),
           'embedded %s, TextureDictionary items %s' % (emb, info.get('codewalker_embedded')))
        ck('shared dictionary %s: every sampler names a texture of the kit dictionary' % spec['txd'], refs and set(refs) <= want,
           'sampler textures %s' % refs)
    cw_lod = info.get('codewalker_lod_tris', {})
    sol_lod = {}
    for m in rb['models']:
        for k, v in (m.get('lods') or {}).items():
            sol_lod[k] = sol_lod.get(k, 0) + v
    want_lods = spec.get('lods') or []
    if not want_lods and os.path.exists(os.path.join(out, 'prep.json')):   # procedural: LODs the builder made (ref)
        want_lods = [l['tris'] for l in json.load(open(os.path.join(out, 'prep.json'), encoding='utf-8')).get('lods') or []]
    if want_lods:
        levels = ['medium', 'low', 'very_low'][:len(want_lods)]
        got = [cw_lod.get(k) for k in levels]
        ck('LOD levels present and lighter each step', cw_tris and all(got) and all(a > b for a, b in zip([cw_tris] + got, got)),
           'codewalker %s' % {k: cw_lod.get(k) for k in ['high'] + levels})
        ck('LOD triangles: CodeWalker = Sollumz read-back', all(cw_lod.get(k) == sol_lod.get(k) for k in levels),
           'codewalker %s, sollumz %s' % ({k: cw_lod.get(k) for k in levels}, {k: sol_lod.get(k) for k in levels}))
    elif sol_tris > 400:
        ck('Medium LOD for a prop over 400 tris (game props have one at 20-45%)', False, 'add "lods": [0.4, 0.15]', hard=False)
    pbr_mats = [mt for m in rb['models'] for mt in m['materials'] if mt['shader'] == 'normal_spec.sps']
    if spec.get('pbr'):
        ck('normal_spec.sps material with embedded normal + spec maps', pbr_mats and all(mt.get('normal') and mt.get('spec') for mt in pbr_mats),
           json.dumps(pbr_mats)[:200])
        ck('CodeWalker reads normal_spec.sps and the vertex layout has tangents',
           'normal_spec.sps' in info.get('codewalker_shaders', []) and info.get('codewalker_tangents'),
           'shaders %s, tangents %s' % (sorted(set(info.get('codewalker_shaders', []))), info.get('codewalker_tangents')))
        for mt in json.load(open(os.path.join(out, 'prep.json'), encoding='utf-8'))['materials']:
            cj = os.path.join(out, 'tex', '%s.convention.json' % mt.get('normal')) if mt.get('normal') else None
            if cj and os.path.exists(cj):
                sc = json.load(open(cj))
                ck('normal map %s is DirectX like the game (curl-free share dx > gl)' % mt['normal'], sc['dx'] > sc['gl'] or sc.get('flat'),
                   'dx %.3f, gl %.3f (game maps: dx 0.77-0.95 > gl)' % (sc['dx'], sc['gl']))
    if spec['source'].get('relief'):
        prep = json.load(open(os.path.join(out, 'prep.json'), encoding='utf-8'))
        rel = prep.get('relief') or {}
        built = len(rel.get('raised', [])) + len(rel.get('recessed', []))
        ck('every relief layer built as geometry', built == len(spec['source']['relief']) and built > 0,
           'raised %s, recessed %s of %d layers' % (rel.get('raised'), rel.get('recessed'), len(spec['source']['relief'])))
        want_m = sorted(L.get('name', '') for L in spec['source']['relief'] if L.get('view') == 'right' and L.get('mirror', True))
        if want_m:   # ref: a right-view layer is built on the left side too
            ck('every right-view relief layer mirrored onto the left side', sorted(rel.get('mirrored', [])) == want_m,
               'mirrored %s of %s' % (rel.get('mirrored'), want_m))
    cat = spec.get('category')
    if cat in BUDGETS:
        ck('High LOD within the %s budget (%d, game props)' % (cat, BUDGETS[cat]), sol_tris <= BUDGETS[cat],
           '%d tris; over budget is allowed for a one-off hero prop with LODs' % sol_tris, hard=False)

    ar = rb['archetypes'][0] if rb['archetypes'] else {}
    ck('archetype flags/lodDist/txd/phys', ar and ar['flags'] == int(spec.get('flags', 32)) and abs(ar['lodDist'] - float(spec.get('lod_dist', 100))) < 0.01
       and ar['txd'] == (spec.get('txd') or '') and ar['phys'] == '', json.dumps(ar)[:200])
    if spec.get('collision', 'box') in ('box', 'boxes', 'kit'):
        boxes = [b for b in rb['bounds'] if b['type'] == 'sollumz_bound_box']
        ck('collision bound present', boxes, json.dumps(rb['bounds'])[:160])
        if spec.get('collision') == 'kit':   # ref: every builder box (kit.collide) reached the .ydr
            want = json.load(open(os.path.join(out, 'prep.json'), encoding='utf-8')).get('builder_boxes')
            ck('collision: every builder box exported', want is None or len(boxes) == want, '%d boxes read back, builder %s' % (len(boxes), want))
        if spec.get('collision') == 'boxes' and ar:
            lo, hi = ar.get('bbMin', [0, 0, 0]), ar.get('bbMax', [0, 0, 0])
            inside = all(b['min'][i] >= lo[i] - 0.02 and b['max'][i] <= hi[i] + 0.02 for b in boxes for i in range(3))
            ck('collision: stacked boxes inside the model bounds', len(boxes) >= 1 and inside, '%d boxes (equal slabs merge: a plain box gives 1)' % len(boxes))
    max_tris = int(spec.get('max_tris', 10000))
    ck('triangle budget', sol_tris <= max_tris, '%d <= %d' % (sol_tris, max_tris), hard=False)
    ck('textures embedded, DDS with mips', rb['textures'] and all(t['mips'] > 1 for t in rb['textures']), json.dumps(rb['textures'])[:200])
    info['bytes'] = {f: os.path.getsize(os.path.join(stream, f)) for f in os.listdir(stream) if os.path.isfile(os.path.join(stream, f))}
    big = {k: v for k, v in info['bytes'].items() if v > 16 * 1024 * 1024}   # ref: file size warning
    ck('no file over 16 MiB (.ydr, .ytyp)', not big, ', '.join('%s %.1f MiB' % (k, v / 1048576.0) for k, v in info['bytes'].items()), hard=False)

    cdir = spec.get('concept_dir') or (spec['source'].get('dir') if spec['source']['type'] == 'turnaround' else None)
    iou_min = float(spec.get('iou_min', 0.85))
    views = {}
    if cdir:
        for v in ('front', 'right', 'back'):
            cp, rp = os.path.join(cdir, 'view_%s.png' % v), os.path.join(vdir, 'ortho_%s.png' % v)
            if os.path.exists(cp) and os.path.exists(rp):
                r = compare(cp, rp)
                views[v] = r
                if r:
                    ck('silhouette IoU %s >= %.2f' % (v, iou_min), r['iou'] >= iou_min, str(r['iou']))
                    if r['delta_e'] is not None and r['delta_e_flipped'] is not None:
                        ck('not mirrored (%s)' % v, r['delta_e'] <= r['delta_e_flipped'] * 1.05,
                           'dE %.1f vs flipped %.1f' % (r['delta_e'], r['delta_e_flipped']))
                        if spec['source']['type'] == 'turnaround':
                            # the design is painted on by projection, so colours must match; faces without UVs
                            # (black pieces) gave dE 26.8 against 7.7 while every other check passed (ref)
                            de_max = float(spec.get('delta_e_max', 15.0))
                            ck('colour difference %s <= %.0f (turnaround paints the design on)' % (v, de_max),
                               r['delta_e'] <= de_max, 'mean dE %.1f' % r['delta_e'])
                        else:
                            ck('colour difference %s (info)' % v, True, 'mean dE %.1f' % r['delta_e'], hard=False)
    else:
        info['concept'] = 'none given: silhouette and colour checks skipped'
    passed = all(c['ok'] for c in checks if c['hard'])

    # grade sheet (spec.sheet_h: 540 for hero props; ref round 3 was judged on a 1948 px JPEG)
    H = int(spec.get('sheet_h', 360))
    tiles = []
    for v in ('front', 'right', 'back'):
        rp = os.path.join(vdir, 'ortho_%s.png' % v)
        cp = os.path.join(cdir, 'view_%s.png' % v) if cdir else None
        pair = []
        if cp and os.path.exists(cp):
            pair.append(('concept\n' + v, on_white(cp, H)))
        if os.path.exists(rp):
            label = 'render ' + v + ('\nIoU %.2f' % views[v]['iou'] if views.get(v) else '')
            pair.append((label, on_white(rp, H)))
        tiles.append(pair)
    layer = os.path.join(vdir, 'ingame_layer.png')
    if spec.get('ingame') and os.path.exists(layer):   # mock-up: the render composited on the real screenshot
        bg = Image.open(spec['ingame']['shot']).convert('RGBA')
        fg = Image.open(layer).convert('RGBA').resize(bg.size)
        Image.alpha_composite(bg, fg).convert('RGB').save(os.path.join(vdir, 'ingame mockup.png'))
    lit = [(n, fit(Image.open(os.path.join(vdir, n + '.png')).convert('RGB'), H)) for n in ('day', 'night', 'detail', 'closeup', 'scale', 'ingame mockup')
           if os.path.exists(os.path.join(vdir, n + '.png'))]
    pad = 14
    row1_w = sum(sum(t.width for _, t in pair) + pad * len(pair) for pair in tiles) + pad
    row2_w = sum(t.width for _, t in lit) + pad * (len(lit) + 1)
    W = max(row1_w, row2_w, 1200)
    sheet = Image.new('RGB', (W, 2 * H + 94 + 200), (24, 26, 30))
    d = ImageDraw.Draw(sheet)
    f1, f2 = font(20), font(17)
    x, y = pad, pad
    for pair in tiles:
        for lab, t in pair:
            sheet.paste(t, (x, y + 50))
            d.multiline_text((x, y), lab, fill=(230, 230, 230), font=f2, spacing=2)
            x += t.width + pad
        x += pad
    x, y = pad, H + 60 + pad
    for lab, t in lit:
        sheet.paste(t, (x, y + 26))
        d.text((x, y), lab, fill=(230, 230, 230), font=f1)
        x += t.width + pad
    y = 2 * H + 94 + 30
    seen, tl = set(), []
    for t in rb['textures']:  # the read-back loads one embedded texture once per material that uses it (.001 copies)
        base = t['name'].split('.dds')[0]
        if base not in seen:
            seen.add(base)
            tl.append('%s %dx%d %s mips %d' % (base, t['size'][0], t['size'][1], t['fourcc'], t['mips']))
    tex = ', '.join(tl)
    lines = ['%s   %d tris   %s' % (name, sol_tris, tex),
             'shaders: %s   files: %s' % (', '.join(sorted({m['shader'] for mm in rb['models'] for m in mm['materials']})),
                                         ', '.join('%s %d KB' % (k, v // 1024) for k, v in info['bytes'].items())),
             'gate: %s   (%d hard checks, %d failed)' % ('PASS' if passed else 'FAIL', sum(c['hard'] for c in checks),
                                                       sum(1 for c in checks if c['hard'] and not c['ok'])),
             'Blender EEVEE render of the exported files read back - not an in-game capture']
    for i, ln in enumerate(lines):
        d.text((pad, y + i * 28), ln, fill=(120, 220, 140) if (i == 2 and passed) else ((240, 120, 110) if i == 2 else (220, 220, 220)), font=f2)
    sheet.save(os.path.join(out, 'sheet.jpg'), quality=95, subsampling=0)
    gate = {'name': name, 'passed': passed, 'checks': checks, 'views': views, 'info': info, 'sheet': os.path.join(out, 'sheet.jpg')}
    json.dump(gate, open(os.path.join(out, 'gate.json'), 'w'), indent=1)
    for c in checks:
        print('GATE', 'ok  ' if c['ok'] else ('FAIL' if c['hard'] else 'warn'), c['check'], '-', c['detail'][:160])
    print('GATE RESULT', 'PASS' if passed else 'FAIL', os.path.join(out, 'sheet.jpg'))
    sys.exit(0 if passed else 1)


if __name__ == '__main__':
    main()
