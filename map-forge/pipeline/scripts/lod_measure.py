"""Measure the real LOD rules of the base game from lod_probe.exe dumps (ref). Read-only.

    python -I lod_measure.py <out.json> <dump.csv> [<dump.csv> ...]

Dump rows are described in lod_probe.cs. The result is the reference JSON used by map_lod.py and its gate: which entity
levels live in which ymap kind, how parentIndex resolves, distance statistics per level, archetype lodDist versus entity
lodDist, and the drawable's own LOD levels. Every number is a measurement from the retail files, nothing is assumed.
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np

LV = {'LODTYPES_DEPTH_HD': 'HD', 'LODTYPES_DEPTH_LOD': 'LOD', 'LODTYPES_DEPTH_SLOD1': 'SLOD1', 'LODTYPES_DEPTH_SLOD2': 'SLOD2',
      'LODTYPES_DEPTH_SLOD3': 'SLOD3', 'LODTYPES_DEPTH_SLOD4': 'SLOD4', 'LODTYPES_DEPTH_ORPHANHD': 'ORPHANHD'}
ORDER = ['HD', 'LOD', 'SLOD1', 'SLOD2', 'SLOD3', 'SLOD4']


def pct(a, qs=(0, 10, 50, 90, 100)):
    if len(a) == 0:
        return None
    return {('p%d' % q): round(float(np.percentile(a, q)), 2) for q in qs} | {'n': int(len(a))}


def load(paths):
    M, E, A, D = {}, defaultdict(list), {}, {}
    for p in paths:
        area = os.path.splitext(os.path.basename(p))[0]
        for r in csv.reader(open(p, encoding='utf-8')):
            if r[0] == 'M':
                M[r[1]] = {'flags': int(r[2]), 'cf': int(r[3]), 'parent': r[4], 'smin': list(map(float, r[5:8])), 'smax': list(map(float, r[8:11])),
                           'emin': list(map(float, r[11:14])), 'emax': list(map(float, r[14:17])), 'n': int(r[17]), 'area': area}
            elif r[0] == 'E':
                E[r[1]].append({'ymap': r[1], 'i': int(r[2]), 'arch': r[3], 'lv': LV[r[4]], 'parent': int(r[5]), 'nchild': int(r[6]), 'lod': float(r[7]),
                                'clod': float(r[8]), 'flags': int(r[9]), 'pri': r[10], 'pos': list(map(float, r[11:14])), 'in': r[14] == '1', 'area': area})
            elif r[0] == 'A':
                A[r[1]] = {'lod': float(r[2]), 'bbmin': list(map(float, r[3:6])), 'bbmax': list(map(float, r[6:9])), 'hdtex': float(r[10]), 'flags': int(r[11])}
            elif r[0] == 'D':
                D[r[1]] = {'dist': list(map(float, r[2:6])), 'tris': list(map(int, r[6:10])), 'models': list(map(int, r[10:14]))}
    return M, E, A, D


def measure(paths):
    M, E, A, D = load(paths)
    out = {'source': [os.path.basename(p) for p in paths], 'ymaps': len(M), 'entities': sum(len(v) for v in E.values())}

    # 1. ymap kinds: flags, contentFlags, levels held, naming of the parent
    kinds = defaultdict(lambda: {'count': 0, 'levels': Counter(), 'examples': [], 'entities': []})
    for y, m in M.items():
        k = kinds[(m['flags'], m['cf'])]
        k['count'] += 1
        k['entities'].append(m['n'])
        for e in E[y]:
            k['levels'][e['lv']] += 1
        if len(k['examples']) < 3:
            k['examples'].append('%s (parent %s)' % (y, m['parent']))
    out['ymap_kinds'] = [{'flags': f, 'contentFlags': c, 'count': v['count'], 'levels': dict(v['levels']), 'entities_per_ymap': pct(v['entities']),
                          'examples': v['examples']} for (f, c), v in sorted(kinds.items())]

    # 2. parentIndex resolution: try own ymap and the parent ymap, count how many candidates have the right level
    res = defaultdict(Counter)
    link = {}  # (ymap, i) -> parent entity dict
    for y, ents in E.items():
        pm = M[y]['parent']
        for e in ents:
            if e['parent'] < 0:
                res[e['lv']]['no parent'] += 1
                continue
            cands = {}
            for where, name in (('own', y), ('parent_ymap', pm)):
                lst = E.get(name)
                if lst is not None and e['parent'] < len(lst):
                    cands[where] = lst[e['parent']]
            want = ORDER[ORDER.index(e['lv']) + 1] if e['lv'] in ORDER and ORDER.index(e['lv']) + 1 < len(ORDER) else None
            right = [w for w, c in cands.items() if c['lv'] in ORDER and c['lv'] != e['lv'] and ORDER.index(c['lv']) > ORDER.index(e['lv']) if e['lv'] in ORDER]
            if not cands or (pm not in E and not right):
                res[e['lv']]['parent ymap not in dump'] += 1
            elif 'parent_ymap' in right and 'own' not in right:
                res[e['lv']]['in parent ymap'] += 1
                link[(y, e['i'])] = cands['parent_ymap']
            elif 'own' in right and 'parent_ymap' not in right:
                res[e['lv']]['in own ymap'] += 1
                link[(y, e['i'])] = cands['own']
            elif right:
                res[e['lv']]['ambiguous'] += 1
            else:
                res[e['lv']]['neither has a higher level'] += 1
    out['parent_index_resolves_to'] = {k: dict(v) for k, v in res.items()}

    # 3. links: level of parent, numChildren check, distance relations
    plevel, rel_child, rel_par, rel_exact = defaultdict(Counter), defaultdict(list), defaultdict(list), defaultdict(list)
    kids = Counter()
    for (y, i), p in link.items():
        e = E[y][i]
        plevel[e['lv']][p['lv']] += 1
        kids[(p['ymap'], p['i'])] += 1
        # lodDist(child) <= childLodDist(parent) <= lodDist(parent)?
        rel_child[e['lv']].append(e['lod'] - p['clod'])
        rel_par[e['lv']].append(p['clod'] - p['lod'])
        rel_exact[e['lv']].append(abs(e['lod'] - p['clod']) < 0.01)
    # entity flag bit 3 (value 8) = "LOD in parented ymap" (Sollumz name): is it set exactly when the parent is in the parent ymap?
    fl = defaultdict(Counter)
    for (y, i), p in link.items():
        e = E[y][i]
        fl[(e['lv'], 'parent in ' + ('parent ymap' if p['ymap'] != y else 'own ymap'))][bool(e['flags'] & 8)] += 1
    out['flag8_vs_parent_location'] = {'%s, %s' % k: {'bit set': v[True], 'bit clear': v[False]} for k, v in fl.items()}
    out['parent_level_of'] = {k: dict(v) for k, v in plevel.items()}
    out['distance_relations'] = {lv: {
        'child.lodDist - parent.childLodDist': pct(rel_child[lv]),
        'parent.childLodDist - parent.lodDist': pct(rel_par[lv]),
        'share child.lodDist <= parent.childLodDist': round(float(np.mean(np.array(rel_child[lv]) <= 0.01)), 3),
        'share parent.childLodDist <= parent.lodDist': round(float(np.mean(np.array(rel_par[lv]) <= 0.01)), 3),
        'share child.lodDist == parent.childLodDist': round(float(np.mean(rel_exact[lv])), 3)} for lv in rel_child}
    bad = tot = 0
    for ents in E.values():
        for e in ents:
            if e['lv'] in ('LOD', 'SLOD1', 'SLOD2', 'SLOD3', 'SLOD4') and (e['ymap'], e['i']) in kids or e['nchild'] > 0:
                tot += 1
                bad += kids[(e['ymap'], e['i'])] != e['nchild']
    out['numChildren_matches_links'] = {'parents': tot, 'mismatch (children outside the dump)': bad}

    # 4. distances per level
    per = defaultdict(lambda: {'lod': [], 'clod': [], 'nchild': []})
    for ents in E.values():
        for e in ents:
            p = per[e['lv']]
            p['lod'].append(e['lod'])
            p['clod'].append(e['clod'])
            if e['lv'] not in ('HD', 'ORPHANHD'):
                p['nchild'].append(e['nchild'])
    out['per_level'] = {lv: {'lodDist': pct(v['lod']), 'childLodDist': pct(v['clod']), 'numChildren': pct(v['nchild'])} for lv, v in per.items()}
    out['entity_flags'] = {lv: dict(Counter(e['flags'] for ents in E.values() for e in ents if e['lv'] == lv).most_common(4)) for lv in per}
    out['priority'] = {lv: dict(Counter(e['pri'] for ents in E.values() for e in ents if e['lv'] == lv).most_common(3)) for lv in per}

    # 5. archetype lodDist versus entity lodDist (same archetype), and LOD-level archetype names
    ratios = defaultdict(list)
    zero = Counter()
    for ents in E.values():
        for e in ents:
            a = A.get(e['arch'])
            if not a or not e['in']:
                continue
            zero[(e['lv'], 'entity lodDist is 0 or -1' if e['lod'] <= 0 else 'entity lodDist set')] += 1
            if e['lod'] > 0 and a['lod'] > 0:
                ratios[e['lv']].append(e['lod'] / a['lod'])
    out['archetype_vs_entity_lodDist'] = {lv: pct(v) for lv, v in ratios.items()}
    out['entity_lodDist_unset'] = {'%s %s' % k: v for k, v in zero.items()}
    arch_by_level = defaultdict(list)
    for ents in E.values():
        for e in ents:
            if e['in'] and e['arch'] in A:
                arch_by_level[e['lv']].append(A[e['arch']]['lod'])
    out['archetype_lodDist_by_entity_level'] = {lv: pct(v) for lv, v in arch_by_level.items()}
    names = defaultdict(list)
    for ents in E.values():
        for e in ents:
            if e['lv'] in ('LOD', 'SLOD1', 'SLOD2', 'SLOD3') and len(names[e['lv']]) < 6 and e['arch'] not in names[e['lv']]:
                names[e['lv']].append(e['arch'])
    out['lod_archetype_name_examples'] = dict(names)
    lodA = [A[e['arch']] for ents in E.values() for e in ents if e['lv'] in ('LOD', 'SLOD1', 'SLOD2', 'SLOD3') and e['arch'] in A]
    out['lod_archetype_flags'] = dict(Counter(a['flags'] for a in lodA).most_common(4))

    # 6. drawable LOD levels (High/Med/Low/VLow)
    lod_names = {e['arch'] for ents in E.values() for e in ents if e['lv'] in ('LOD', 'SLOD1', 'SLOD2', 'SLOD3')}
    hd_names = {e['arch'] for ents in E.values() for e in ents if e['lv'] == 'HD'}
    def drawables(names):
        rows = [D[n] for n in names if n in D]
        if not rows:
            return None
        t = np.array([r['tris'] for r in rows], float)
        d = np.array([r['dist'] for r in rows], float)
        have = (t > 0).mean(0)
        r = {'drawables': len(rows), 'share_with_model_[H,M,L,VL]': [round(float(x), 2) for x in have],
             'tris_high': pct(t[:, 0]), 'dist_high': pct(d[:, 0]), 'dist_med': pct(d[:, 1]), 'dist_low': pct(d[:, 2]), 'dist_vlow': pct(d[:, 3])}
        for k, nm in ((1, 'med'), (2, 'low'), (3, 'vlow')):
            ok = (t[:, k] > 0) & (t[:, 0] > 0)
            if ok.any():
                r['tris_%s_over_high' % nm] = pct(t[ok, k] / t[ok, 0], (10, 50, 90))
                r['tris_%s' % nm] = pct(t[ok, k])
        return r
    out['drawable_levels_of_LOD_archetypes'] = drawables(lod_names)
    out['drawable_levels_of_HD_archetypes'] = drawables(hd_names)
    # HD archetypes over 400 triangles: how many have a Med model
    big = [D[n] for n in hd_names if n in D and D[n]['tris'][0] > 400]
    if big:
        out['HD_over_400_tris_with_med'] = {'n': len(big), 'share': round(float(np.mean([b['tris'][1] > 0 for b in big])), 2)}

    # 6b. size of HD entities with a parent against orphans (what the game leaves without a LOD)
    sz = defaultdict(list)
    for ents in E.values():
        for e in ents:
            a = A.get(e['arch'])
            if a and e['in'] and e['lv'] in ('HD', 'ORPHANHD'):
                sz[e['lv'] + (' with parent' if e['parent'] >= 0 else ' no parent')].append(max(np.array(a['bbmax']) - np.array(a['bbmin'])))
    out['hd_entity_max_dimension_m'] = {k: pct(v) for k, v in sz.items()}
    trs = defaultdict(list)
    for ents in E.values():
        for e in ents:
            if e['in'] and e['lv'] in ('HD', 'ORPHANHD') and e['arch'] in D:
                trs[e['lv'] + (' with parent' if e['parent'] >= 0 else ' no parent')].append(D[e['arch']]['tris'][0])
    out['hd_entity_high_tris'] = {k: pct(v) for k, v in trs.items()}
    # 6c. triangle budget: LOD model tris against the sum of the High tris of the HD children it replaces, SLOD1 against its LOD children
    for child_lv, par_lv, key in (('HD', 'LOD', 'lod_tris_over_children_hd_tris'), ('LOD', 'SLOD1', 'slod1_tris_over_children_lod_tris')):
        acc = defaultdict(lambda: {'sum': 0, 'miss': 0, 'n': 0})
        for (y, i), p_ in link.items():
            e = E[y][i]
            if e['lv'] != child_lv or p_['lv'] != par_lv:
                continue
            a = acc[(p_['ymap'], p_['i'])]
            a['n'] += 1
            if e['arch'] in D:
                a['sum'] += D[e['arch']]['tris'][0]
            else:
                a['miss'] += 1
        rat, abs_ = [], []
        for (y, i), a in acc.items():
            pa = E[y][i]['arch']
            if a['miss'] == 0 and a['sum'] > 0 and pa in D and D[pa]['tris'][0] > 0:
                rat.append(D[pa]['tris'][0] / a['sum'])
                abs_.append(D[pa]['tris'][0])
        out[key] = {'ratio': pct(rat, (10, 50, 90)), 'lod_model_tris': pct(abs_)}
    out['lod_model_size_m'] = pct([max(np.array(A[e['arch']]['bbmax']) - np.array(A[e['arch']]['bbmin'])) for ents in E.values() for e in ents
                                   if e['lv'] == 'LOD' and e['in'] and e['arch'] in A])
    out['slod1_model_size_m'] = pct([max(np.array(A[e['arch']]['bbmax']) - np.array(A[e['arch']]['bbmin'])) for ents in E.values() for e in ents
                                     if e['lv'] == 'SLOD1' and e['in'] and e['arch'] in A])
    # HD entity lodDist against its size, for the fitted default
    xs, ys = [], []
    for (y, i), p_ in link.items():
        e = E[y][i]
        a = A.get(e['arch'])
        if e['lv'] == 'HD' and a and e['in'] and e['lod'] > 0:
            xs.append(max(np.array(a['bbmax']) - np.array(a['bbmin'])))
            ys.append(e['lod'])
    if len(xs) > 20:
        k, b = np.polyfit(xs, ys, 1)
        out['hd_lodDist_vs_size'] = {'fit': 'lodDist = %.1f * max_dim_m + %.1f' % (k, b), 'n': len(xs), 'corr': round(float(np.corrcoef(xs, ys)[0, 1]), 2),
                                     'by_size': {'<3m': pct([y for x, y in zip(xs, ys) if x < 3], (10, 50, 90)), '3-10m': pct([y for x, y in zip(xs, ys) if 3 <= x < 10], (10, 50, 90)),
                                                 '10-30m': pct([y for x, y in zip(xs, ys) if 10 <= x < 30], (10, 50, 90)), '>=30m': pct([y for x, y in zip(xs, ys) if x >= 30], (10, 50, 90))}}
    # 7. how big is a LOD ymap's footprint and its child ymaps (extents), streaming extents vs entity extents
    ext = []
    for y, m in M.items():
        if m['flags'] == 2 and m['cf'] == 18:
            ext.append({'ymap': y, 'entity_extent_xy': [round(m['emax'][0] - m['emin'][0], 1), round(m['emax'][1] - m['emin'][1], 1)],
                        'stream_minus_entity_margin': [round(m['emin'][0] - m['smin'][0], 1), round(m['smax'][0] - m['emax'][0], 1)], 'entities': m['n']})
    out['lod_ymap_extents_examples'] = ext[:6]
    hdm = [(m['emax'][0] - m['emin'][0], m['smax'][0] - m['emax'][0]) for y, m in M.items() if m['flags'] == 0 and m['cf'] == 65]
    out['hd_ymap_margin_stream_minus_entities'] = pct([b for a, b in hdm]) if hdm else None
    # which LOD entities have HD children in the dumped HD ymaps: median number of HD children
    return out


def _fast():
    """studio-fast.exe lod-measure (optional accelerator, not included): this script in Rust, same file and stdout
    STUDIO_FAST=off forces Python; STUDIO_FAST=<path> picks another exe; any failure
    (exit 4 = an input it cannot match byte for byte, e.g. a fit value at a rounding edge; it writes nothing then): False,
    and the Python below runs."""
    import subprocess
    env = os.environ.get('STUDIO_FAST', '')
    exe = env or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'bin', 'studio-fast.exe')
    if env == 'off' or not os.path.exists(exe):
        return False
    try:
        r = subprocess.run([exe, 'lod-measure'] + sys.argv[1:], capture_output=True)
        if r.returncode != 0:
            sys.stderr.write('studio-fast failed (%s), using Python: %s\n' % (r.returncode, r.stderr[:300].decode('utf-8', 'replace').strip()))
            return False
        sys.stdout.write(r.stdout.decode('utf-8'))
        return True
    except Exception as e:  # noqa: BLE001 - locked/missing exe: the Python below still gives the right answer
        sys.stderr.write('studio-fast failed (%s), using Python\n' % e)
        return False


if __name__ == '__main__':
    if not _fast():
        res = measure(sys.argv[2:])
        json.dump(res, open(sys.argv[1], 'w'), indent=1)
        print(json.dumps(res, indent=1)[:6000])
