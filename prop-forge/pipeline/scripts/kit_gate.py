"""Gate for a procedural kit as a set (ref): pieces that must join on a grid really do, without holes.

    python -I kit_gate.py kit.json          (run by build_kit.py; reads every <out>/<piece>/{spec,prep,gate}.json)

Hard checks:
  piece gate        every piece passed its own prop gate (build_prop.py)
  grid              a piece with "kit" has its bounds on each connect axis exactly at +-size/2 (5 mm)
  seam profile      faces that share a profile tag have the same solid cross-section: cells of a 5 cm grid just inside
                    each connect plane that are inside the mesh (ray parity), IoU >= 0.95 between faces
  seam collision    those solid cells are inside the piece's collision boxes (>= 97 %): two neighbours joined on the grid
                    leave no hole a ped or car can pass, and no visible part is left without collision at the seam
  texel density     each material has the same texture pixels per metre on every piece (within 25 % of the median), so
                    no piece looks blurrier or sharper than its neighbour
ref (kit.json "txd"): shared .ytd built and read back, every texture a piece names is in it, power of two with mips;
  materials per .ydr <= 128; WARN when a .ydr/.ytd is over 16 MiB.
Soft (WARN): High triangles within the category budget (GTA V props, ref: 406 models), a Medium LOD above 1000 tris.
"profile" in a piece's kit is a tag for all its connect faces, or {"+x": "tag", ...} per face. Writes kit_gate.json
and kit_sheet.jpg (day render per piece with its numbers) in the kit's out folder.
"""
import json
import math
import os
import statistics
import sys

# GTA V High-LOD triangles, category max without DLC outliers (lab/results/job/tris, 406 models, read-only extract)
BUDGETS = {'gazebo': 2000, 'stage': 6000, 'fountain': 4000, 'sign': 2500, 'wall': 3500, 'railing': 1000, 'stairs': 3000,
           'column': 3500, 'statue': 6500, 'arch': 2500, 'planter': 3500, 'hedge': 2000, 'floor': 1000}


def inside_box(p, b):
    lo, hi, rx = b
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    h = [(hi[i] - lo[i]) / 2 for i in range(3)]
    x, y, z = p[0] - c[0], p[1] - c[1], p[2] - c[2]
    if rx:
        a = -math.radians(rx)
        y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
    e = 0.002
    return abs(x) <= h[0] + e and abs(y) <= h[1] + e and abs(z) <= h[2] + e


def cells(face, pts):
    ax_other = 1 if face[1] == 'x' else 0
    return {(round(p[ax_other] / 0.05 - 0.5), round(p[2] / 0.05 - 0.5)) for p in pts}


def main():
    kit = json.load(open(sys.argv[1], encoding='utf-8'))
    out = kit['out']
    checks, pieces, faces_by_tag = [], {}, {}
    def ck(name, ok, detail='', hard=True):
        checks.append({'check': name, 'ok': bool(ok), 'hard': hard, 'detail': detail})
        print('KIT', 'ok  ' if ok else ('FAIL' if hard else 'warn'), name, '-', detail)
    for key in kit['pieces']:
        d = '%s/%s' % (out, key)
        try:
            spec = json.load(open(d + '/spec.json', encoding='utf-8'))
            prep = json.load(open(d + '/prep.json', encoding='utf-8'))
            gate = json.load(open(d + '/gate.json', encoding='utf-8'))
        except (OSError, ValueError) as e:
            ck('%s built' % key, False, str(e))
            continue
        pieces[key] = (spec, prep, gate)
        ck('%s: prop gate passed' % key, gate.get('passed'), gate.get('sheet', ''))
        kf = prep.get('kit')
        if spec.get('kit') and kf:
            lo, hi = kf['bounds']
            sx, sy = kf['size']
            bad = []
            for c in kf['connect']:
                ax = 0 if c[1] == 'x' else 1
                want = (1 if c[0] == '+' else -1) * (sx if ax == 0 else sy) / 2
                have = hi[ax] if c[0] == '+' else lo[ax]
                if abs(have - want) > 0.005:
                    bad.append('%s at %.3f, grid %.3f' % (c, have, want))
            ck('%s: connect faces on the grid' % key, not bad, '; '.join(bad) or 'size %s, faces %s' % (kf['size'], kf['connect']))
            prof = spec['kit'].get('profile')
            boxes = kf['boxes']
            for c in kf['connect']:
                pts = kf['seam_solid'].get(c, [])
                tag = prof.get(c) if isinstance(prof, dict) else prof
                if tag:
                    faces_by_tag.setdefault(tag, []).append(('%s%s' % (key, c), cells(c, pts)))
                cov = sum(1 for p in pts if any(inside_box(p, b) for b in boxes))
                share = cov / len(pts) if pts else 0.0
                ck('%s %s: seam solid inside collision (>= 97 %%)' % (key, c), pts and share >= 0.97,
                   '%d of %d cells (%.1f %%)' % (cov, len(pts), 100 * share))
        cat = spec.get('category')
        tris = prep.get('tris', 0)
        if cat in BUDGETS:
            ck('%s: High %d tris within the %s budget %d (GTA V props)' % (key, tris, cat, BUDGETS[cat]), tris <= BUDGETS[cat], '', hard=False)
        if tris > 1000:
            ck('%s: Medium LOD above 1000 tris' % key, len(prep.get('lods') or []) >= 1,
               'lods %s' % [l['tris'] for l in prep.get('lods') or []], hard=False)
    for tag, fl in faces_by_tag.items():
        ref_name, ref = fl[0]
        for name, cs in fl[1:]:
            iou = len(ref & cs) / max(1, len(ref | cs))
            ck('seam profile "%s": %s matches %s (IoU >= 0.95)' % (tag, name, ref_name), iou >= 0.95, 'IoU %.3f, %d vs %d cells' % (iou, len(cs), len(ref)))
        if len(fl) == 1:
            ck('seam profile "%s": only one face carries it' % tag, True, ref_name, hard=False)
    dens = {}
    for key, (spec, prep, gate) in pieces.items():
        for m in prep['materials']:
            v = (prep.get('texel_px_per_m') or {}).get(str(m['index']))
            if v and m.get('source'):
                dens.setdefault(m['source'], []).append((key, v))
    for src, vals in dens.items():
        med = statistics.median(v for _, v in vals)
        off = [(k, v) for k, v in vals if abs(v - med) > 0.25 * med]
        ck('texel density of %s within 25 %% of %.0f px/m on %d pieces' % (src, med, len(vals)), not off, 'off: %s' % off if off else '')
    # ref: shared texture dictionary, materials per file, file sizes
    n_shaders = {k: len(g.get('info', {}).get('codewalker_shaders', [])) for k, (_, _, g) in pieces.items()}
    ck('materials per file <= 128 on every .ydr', pieces and max(n_shaders.values() or [0]) <= 128,
       'most: %d (%s)' % (max(n_shaders.values() or [0]), max(n_shaders, key=n_shaders.get) if n_shaders else '-'))
    sizes = {}
    for key in pieces:
        for f in (os.listdir('%s/%s/stream' % (out, key)) if os.path.isdir('%s/%s/stream' % (out, key)) else []):
            fp = '%s/%s/stream/%s' % (out, key, f)
            if os.path.isfile(fp):
                sizes[f] = os.path.getsize(fp)
    if kit.get('txd'):
        yj = os.path.join(out, 'ytd', 'ytd.json')
        yt = json.load(open(yj, encoding='utf-8')) if os.path.exists(yj) else None
        ck('shared texture dictionary %s.ytd built and read back by CodeWalker' % kit['txd'], yt and yt['textures'] and not yt['problems'],
           '%d textures, %d bytes' % (len(yt['textures']), yt['bytes']) if yt else 'no ytd.json (kit_txd.py failed?)')
        if yt:
            want = set()
            for key, (spec, prep, gate) in pieces.items():
                want |= set(prep.get('textures', []))
            miss, stray = sorted(want - set(yt['textures'])), sorted(set(yt['textures']) - want)
            ck('every texture a piece names is in the .ytd, none stray', not miss and not stray, 'missing %s, stray %s' % (miss, stray))
            bad = [(n, t) for n, t in yt['textures'].items() if t['mips'] < 2 or (t['w'] & (t['w'] - 1)) or (t['h'] & (t['h'] - 1))]
            ck('.ytd textures are power of two with mips', not bad, 'bad: %s' % bad[:4])
            sizes[kit['txd'] + '.ytd'] = yt['bytes']
        was = kit.get('size_before_bytes')
        tot = sum(v for k, v in sizes.items())
        ck('kit total on disk (%d .ydr/.ytyp + .ytd)' % len([k for k in sizes if k.endswith('.ydr')]), True,
           '%.1f MiB%s' % (tot / 1048576.0, (' (embedded copies before: %.1f MiB)' % (was / 1048576.0)) if was else ''), hard=False)
    big = {k: v for k, v in sizes.items() if v > 16 * 1024 * 1024}
    top = ', '.join('%s %.2f MiB' % (k, v / 1048576.0) for k, v in sorted(sizes.items(), key=lambda kv: -kv[1])[:3])
    ck('no .ydr / .ytd over 16 MiB', not big, (', '.join('%s %.1f MiB' % (k, v / 1048576.0) for k, v in sorted(big.items()))) or 'largest: ' + top, hard=False)
    hard_fail = [c for c in checks if c['hard'] and not c['ok']]
    res = {'passed': not hard_fail, 'checks': checks, 'pieces': sorted(pieces)}
    json.dump(res, open(os.path.join(out, 'kit_gate.json'), 'w'), indent=1)
    sheet(out, pieces, res)
    print('KIT GATE', 'PASS' if res['passed'] else 'FAIL (%d)' % len(hard_fail), os.path.join(out, 'kit_sheet.jpg'))
    sys.exit(0 if res['passed'] else 1)


def sheet(out, pieces, res):
    from PIL import Image, ImageDraw, ImageFont
    keys = sorted(pieces)
    W, H, cols = 360, 300, 4
    rows = (len(keys) + cols - 1) // cols
    im = Image.new('RGB', (W * cols, H * rows + 60), (28, 30, 34))
    dr = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 15)
    except OSError:
        f = ImageFont.load_default()
    for i, k in enumerate(keys):
        spec, prep, gate = pieces[k]
        x, y = (i % cols) * W, (i // cols) * H
        p = os.path.join(out, k, 'verify', 'day.png')
        if os.path.exists(p):
            t = Image.open(p).convert('RGB')
            t.thumbnail((W - 10, H - 50))
            im.paste(t, (x + 5, y + 5))
        lods = '/'.join(str(l['tris']) for l in prep.get('lods') or [])
        dr.text((x + 6, y + H - 44), '%s  %d tris%s' % (k, prep.get('tris', 0), ('  LOD ' + lods) if lods else ''), fill=(230, 230, 230), font=f)
        sz = prep.get('size_m', [0, 0, 0])
        dr.text((x + 6, y + H - 24), '%.1f x %.1f x %.1f m  gate %s' % (sz[0], sz[1], sz[2], 'PASS' if gate.get('passed') else 'FAIL'),
                fill=(140, 220, 140) if gate.get('passed') else (240, 120, 120), font=f)
    n_ok = sum(1 for c in res['checks'] if c['ok'])
    dr.text((8, H * rows + 8), 'kit gate %s: %d/%d checks ok. Blender render of the exported files read back - not an in-game capture'
            % ('PASS' if res['passed'] else 'FAIL', n_ok, len(res['checks'])), fill=(230, 230, 230), font=f)
    im.save(os.path.join(out, 'kit_sheet.jpg'), quality=88)


if __name__ == '__main__':
    main()
