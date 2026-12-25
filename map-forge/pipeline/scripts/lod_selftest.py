"""Mutation tests for the LOD gate: break one rule at a time in the written files and check that exactly that rule fails.

    python -I lod_selftest.py demo <empty folder>                       builds a small street with map_lod.py first, then tests it
    python -I lod_selftest.py <build dir of a passing map_lod.py run> [--only name,name]

Each case edits the binaries the gate reads (ymap XML -> xml2bin, ytyp XML -> xml2bin, ydr XML -> cw.ps1 frombin, or swaps a ydr file) and
runs lod_gate.run on the result. The unchanged build must pass first. A case passes when its expected check fails (other checks may fail
too: breaking a parent link also breaks numChildren). Writes <build>/mutations.json and prints one line per case.
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lod_gate  # noqa: E402
import mapkit  # noqa: E402


def items(xml):
    """spans of the entity <Item> blocks of a ymap XML"""
    return [(m.start(), m.end()) for m in re.finditer(r'<Item type="CEntityDef">.*?</Item>', xml, re.S)]


def set_field(xml, idx, field, value):
    a, b = items(xml)[idx]
    blk = xml[a:b]
    if '<%s>' % field in blk:
        new = re.sub(r'<%s>[^<]*</%s>' % (field, field), '<%s>%s</%s>' % (field, value, field), blk)
    else:
        new = re.sub(r'<%s value="[^"]*"' % field, '<%s value="%s"' % (field, value), blk)
    assert new != blk, 'field %s not changed' % field
    return xml[:a] + new + xml[b:]


def top(xml, tag, value):
    new = re.sub(r'<%s value="[^"]*"' % tag, '<%s value="%s"' % (tag, value), xml, count=1)
    assert new != xml
    return new


def house_obj(path, size, storeys, bays):
    """a house with a plinth, window frames on four sides and a parapet, so every level of detail has something to lose"""
    v, f = [], []

    def box(x0, y0, z0, x1, y1, z1):
        b = len(v)
        v.extend((x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
        f.extend([b + i for i in q] for q in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)))

    w, d, h = size
    box(-w / 2, -d / 2, 0, w / 2, d / 2, h * storeys)
    box(-w / 2 - 0.15, -d / 2 - 0.15, 0, w / 2 + 0.15, d / 2 + 0.15, 0.5)
    box(-w / 2 - 0.12, -d / 2 - 0.12, h * storeys, w / 2 + 0.12, d / 2 + 0.12, h * storeys + 0.5)
    for k in range(storeys):
        z = h * k + 1.0
        for i in range(bays):
            for side in (-1, 1):
                x, y = -w / 2 + w * (i + 0.5) / bays, -d / 2 + d * (i + 0.5) / bays
                box(x - 0.45, side * d / 2 - 0.07, z, x + 0.45, side * d / 2 + 0.07, z + 1.5)
                box(side * w / 2 - 0.07, y - 0.45, z, side * w / 2 + 0.07, y + 0.45, z + 1.5)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write('o house\n' + ''.join('v %g %g %g\n' % p for p in v) + 'vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\n')
        fh.write(''.join('f ' + ' '.join('%d/%d' % (i + 1, k + 1) for k, i in enumerate(q)) + '\n' for q in f))


def demo(folder):
    """flat ground of 120 x 60 m and six houses in two groups; returns the build folder of a passing map_lod run"""
    folder = os.path.abspath(folder).replace('\\', '/')
    os.makedirs(folder, exist_ok=True)
    mesh = {'verts': [[-60, -30, 20], [60, -30, 20], [60, 30, 20], [-60, 30, 20]], 'tris': [[0, 1, 2], [0, 2, 3]]}
    json.dump(mesh, open(folder + '/ground.json', 'w'))
    maker = os.path.join(HERE, '..', '..', '..', 'tools', 'mapcol', 'make_ybn.py')
    subprocess.run([sys.executable, '-I', maker, folder + '/ground.json', folder + '/ground.ybn.xml'], check=True)
    mapkit.xml2bin(folder + '/ground.ybn.xml', folder + '/ground.ybn')
    mapkit.dump([folder + '/ground.ybn'], folder + '/world.csv')
    house_obj(folder + '/block.obj', (10, 9, 3.2), 5, 4)
    house_obj(folder + '/shop.obj', (9, 8, 3.4), 3, 3)
    spots = [(-44, 0), (-32, 2), (-20, 0), (24, 0), (36, 2), (48, 0)]
    spec = {'name': 'inf_lodt', 'out': folder + '/build', 'world': [folder + '/world.csv'], 'region': [-60, -30, 60, 30],
            'pieces': {'inf_lodt_block': {'source': folder + '/block.obj', 'lods': [0.4, 0.2]}, 'inf_lodt_shop': {'source': folder + '/shop.obj', 'lods': [0.4, 0.2]}},
            'placements': [{'id': 'h%d' % i, 'archetype': 'inf_lodt_block' if i % 2 == 0 else 'inf_lodt_shop', 'x': x, 'y': y, 'heading': 0, 'z_hint': 20.5} for i, (x, y) in enumerate(spots)],
            'lod': {'cluster_m': 16.0}}
    json.dump(spec, open(folder + '/spec.json', 'w'), indent=1)
    if subprocess.run([sys.executable, '-I', os.path.join(HERE, 'map_lod.py'), folder + '/spec.json', '--no-preview']).returncode:
        raise SystemExit('FAIL lod_selftest: the demo street did not pass map_lod')
    return folder + '/build'


def main():
    if sys.argv[1:2] == ['demo']:
        sys.argv[1:3] = [demo(sys.argv[2])]
    out = os.path.abspath(sys.argv[1]).replace('\\', '/')
    only = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else None
    ctx = json.load(open(os.path.join(out, 'build.json'), encoding='utf-8'))
    wd = os.path.join(out, 'mutations')
    shutil.rmtree(wd, ignore_errors=True)
    os.makedirs(wd)
    names = list(ctx['ydrs'])
    hd_name = os.path.splitext(os.path.basename(ctx['hd_ymap']))[0]
    lod_name = os.path.splitext(os.path.basename(ctx['lod_ymap']))[0]
    hd_xml = open(os.path.join(out, hd_name + '.ymap.xml'), encoding='utf-8').read()
    lod_xml = open(os.path.join(out, lod_name + '.ymap.xml'), encoding='utf-8').read()
    base = lod_gate.run(dict(ctx, workdir=os.path.join(wd, 'base')))
    results = [{'case': 'unchanged build', 'expect': 'all hard checks pass', 'ok': base['pass'], 'failed': [c['check'] for c in base['checks'] if c['hard'] and not c['ok']]}]
    print('%-4s %-34s %s' % ('PASS' if base['pass'] else 'FAIL', 'unchanged build', results[0]['failed']))
    n_hd = len(items(hd_xml))
    lod_idx = [i for i in range(len(items(lod_xml)))]
    slod_i = next(i for i in lod_idx if 'LODTYPES_DEPTH_SLOD1' in lod_xml[slice(*items(lod_xml)[i])])
    first_lod = next(i for i in lod_idx if 'LODTYPES_DEPTH_LOD<' in lod_xml[slice(*items(lod_xml)[i])])
    block = next(i for i in range(n_hd) if hd_xml[slice(*items(hd_xml)[i])].count('LODTYPES_DEPTH_HD<') and 'inf_lodt_block' in hd_xml[slice(*items(hd_xml)[i])])

    def ymaps(hd=None, lod=None, tag='m'):
        c = dict(ctx)
        for nm, key, text in ((hd_name, 'hd_ymap', hd), (lod_name, 'lod_ymap', lod)):
            if text is not None:
                x = os.path.join(wd, '%s_%s.ymap.xml' % (tag, nm))
                open(x, 'w', encoding='utf-8').write(text)
                mapkit.xml2bin(x, os.path.join(wd, '%s_%s.ymap' % (tag, nm)))
                c[key] = os.path.join(wd, '%s_%s.ymap' % (tag, nm)).replace('\\', '/')
        return c

    def swap_ydr(name, src):
        c = copy.deepcopy(ctx)
        c['ydrs'][name] = ctx['ydrs'][src] if src in ctx['ydrs'] else src
        return c

    def ydr_xml(name):
        cache = os.path.join(out, 'readback_cache')
        d = lod_gate.read_ydr(ctx['ydrs'][name], cache)
        xdir = os.path.join(cache, lod_gate._key(ctx['ydrs'][name]) + '_xml')
        return xdir, os.path.join(xdir, os.path.basename(ctx['ydrs'][name]) + '.xml')

    def edited_ydr(name, fn, tag):
        xdir, xml = ydr_xml(name)
        d = os.path.join(wd, tag)
        shutil.copytree(xdir, d)
        p = os.path.join(d, os.path.basename(xml))
        txt = open(p, encoding='utf-8').read()
        new = fn(txt)
        assert new != txt, 'ydr xml not changed'
        open(p, 'w', encoding='utf-8').write(new)
        o = os.path.join(wd, tag + '.ydr')
        r = subprocess.run([shutil.which('powershell') or shutil.which('pwsh') or 'powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.normpath(lod_gate.CW_PS1), 'frombin', p, o], capture_output=True, text=True)
        assert r.returncode == 0 and os.path.exists(o), r.stdout + r.stderr
        c = copy.deepcopy(ctx)
        c['ydrs'][name] = o.replace('\\', '/')
        return c

    def torn_low(txt):
        """keep only the first 40 % of the triangles of the Low level: a torn model"""
        def cut(m):
            data = m.group(2).split()
            keep = (int(len(data) * 0.4) // 3) * 3
            return m.group(1) + ' '.join(data[:keep]) + m.group(3)
        a = txt.index('<DrawableModelsLow>')
        b = txt.index('</DrawableModelsLow>')
        sec = re.sub(r'(<IndexBuffer>\s*<Data>)(.*?)(</Data>)', cut, txt[a:b], flags=re.S)
        return txt[:a] + sec + txt[b:]

    def ytyp_edit(ytyp_name, fn, tag):
        f = next(y for y in ctx['ytyps'] if os.path.basename(y) == ytyp_name + '.ytyp')
        x = os.path.join(wd, tag + '.ytyp.xml')
        mapkit.bin2xml(f, x)
        txt = open(x, encoding='utf-8').read()
        new = fn(txt)
        assert new != txt, 'ytyp xml not changed'
        open(x, 'w', encoding='utf-8').write(new)
        o = os.path.join(wd, ytyp_name + '.ytyp')
        os.makedirs(os.path.join(wd, tag), exist_ok=True)
        o = os.path.join(wd, tag, ytyp_name + '.ytyp')
        mapkit.xml2bin(x, o)
        c = copy.deepcopy(ctx)
        c['ytyps'] = [o.replace('\\', '/') if os.path.basename(y) == ytyp_name + '.ytyp' else y for y in ctx['ytyps']]
        return c

    lods = [n for n in names if '_lod_' in n and not n.endswith('slod_1')]
    big_hd = next(n for n in names if n.endswith('block'))
    cases = [
        ('parent index out of range', 'parent-exists', lambda: ymaps(hd=set_field(hd_xml, block, 'parentIndex', 99))),
        ('HD points at an SLOD1 entity', 'parent-level', lambda: ymaps(hd=set_field(hd_xml, block, 'parentIndex', slod_i))),
        ('HD lodDist beyond parent childLodDist', 'distances', lambda: ymaps(hd=set_field(hd_xml, block, 'lodDist', 400))),
        ('childLodDist beyond the entity lodDist', 'distances', lambda: ymaps(lod=set_field(lod_xml, first_lod, 'childLodDist', 500))),
        ('numChildren one too many', 'numChildren', lambda: ymaps(lod=set_field(lod_xml, first_lod, 'numChildren', 9))),
        ('HD ymap lost its parent name', 'ymap-kinds', lambda: ymaps(hd=re.sub(r'<parent>[^<]*</parent>', '<parent />', hd_xml, count=1))),
        ('flag "LOD in parented ymap" cleared', 'ymap-kinds', lambda: ymaps(hd=set_field(hd_xml, block, 'flags', 32))),
        ('LOD ymap flags 0', 'ymap-kinds', lambda: ymaps(lod=top(lod_xml, 'flags', 0))),
        ('entity extents too small', 'extents', lambda: ymaps(hd=re.sub(r'(<entitiesExtentsMax x=")([^"]+)', lambda m: m.group(1) + str(float(m.group(2)) - 6), hd_xml, count=1))),
        ('HD entity moved 30 m out of its LOD parent', 'extents', lambda: ymaps(hd=re.sub(r'(<position x=")([^"]+)', lambda m: m.group(1) + str(float(m.group(2)) + 30), hd_xml, count=1))),
        ('LOD archetype flags 32', 'archetypes', lambda: ytyp_edit(lods[0], lambda t: re.sub(r'<flags value="536870912"', '<flags value="32"', t), 'arch')),
        ('LOD model as heavy as the HD pieces', 'tri-budget', lambda: swap_ydr(lods[-1], big_hd)),
        ('LOD model of another shape', 'silhouette', lambda: swap_ydr(lods[-1], next(n for n in names if n not in lods and n != big_hd))),
        ('Med switch before the High switch', 'drawable-levels', lambda: edited_ydr(big_hd, lambda t: re.sub(r'<LodDistMed value="[^"]+"', '<LodDistMed value="20"', t), 'dist')),
        ('Low level torn', 'drawable-level-shape', lambda: edited_ydr(big_hd, torn_low, 'torn')),
        ('big building without a LOD parent', 'coverage', lambda: ymaps(hd=set_field(set_field(hd_xml, block, 'parentIndex', -1), block, 'lodLevel', 'LODTYPES_DEPTH_ORPHANHD'))),
        ('LOD without an SLOD1 parent', 'slod', lambda: ymaps(lod=set_field(lod_xml, first_lod, 'parentIndex', -1))),
        ('LOD model missing from the ytyps', 'readback', lambda: dict(ctx, ytyps=[y for y in ctx['ytyps'] if os.path.basename(y) != lods[0] + '.ytyp'])),
    ]
    for name, want, fn in cases:
        if only and name not in only:
            continue
        t0 = time.time()
        try:
            c = fn()
            g = lod_gate.run(dict(c, workdir=os.path.join(wd, 'g%d' % len(results))))
            failed = [x['check'] for x in g['checks'] if x['hard'] and not x['ok']]
            ok = want in failed
            detail = next((x['detail'] for x in g['checks'] if x['check'] == want and not x['ok']), '')
            detail = detail if isinstance(detail, str) else '; '.join(map(str, detail[:2]))
        except Exception as ex:  # noqa: BLE001 - a case that cannot be built is a test failure, shown as such
            failed, ok, detail = ['(case error)'], False, str(ex)[:200]
        results.append({'case': name, 'expect': want, 'ok': ok, 'failed': failed, 'detail': detail[:200], 'seconds': round(time.time() - t0, 1)})
        print('%-4s %-42s expects %-22s got %s' % ('PASS' if ok else 'FAIL', name, want, failed))
    json.dump(results, open(os.path.join(out, 'mutations.json'), 'w'), indent=1)
    allok = all(r['ok'] for r in results)
    print('MUTATIONS %d/%d passed' % (sum(r['ok'] for r in results), len(results)))
    sys.exit(0 if allok else 1)


if __name__ == '__main__':
    main()
