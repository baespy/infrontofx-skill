"""python inventory.py <p2 dir> <out dir>  ->  inventory.tsv ambiguous.tsv added_by_our_maps.tsv stats.json"""
import csv, sys, os, json, math, collections
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from groups import group, ambiguous

p2, out = sys.argv[1], sys.argv[2]
TOL, MATCH = 0.25, 0.5
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
rows = rd(f'{p2}/rows.tsv')
import re
LIVE = {r['ymap']: r for r in rd(f'{p2}/live.tsv')}


def dlc_of(ym):
    l = LIVE.get(ym)
    if not l:
        return '?'
    if l['kind'] != 'vanilla':
        return 'streamed:' + l['res']
    m = re.search(r'(?:dlcpacks|dlc_patch)[\\/]([^\\/]+)[\\/]', l['path'].lower())
    return (m.group(1) if m else 'base') + ('/patch' if 'dlc_patch' in l['path'].lower() else '')
xyz = lambda r: (float(r['x']), float(r['y']), float(r['z']))

replaced = collections.defaultdict(list)
for r in rows:
    if r['src'] == 'replaced':
        replaced[(r['ymap'], r['arch'])].append(xyz(r))
cand = [r for r in rows if r['src'] != 'replaced']


def origin(r):
    if r['src'] == 'new':
        return 'added'
    if r['src'] == 'override':
        v = replaced.get((r['ymap'], r['arch']))
        if not v or cKDTree(v).query(xyz(r))[0] > MATCH:
            return 'added'
    return 'vanilla-derived'


for r in cand:
    r['origin'] = origin(r)
    r['g'] = group(r['arch']) or ''
    r['amb'] = '' if r['g'] else (ambiguous(r['arch']) or '')
    r['source'] = 'vanilla' if r['src'] == 'vanilla' else 'streamed'
    lod = float(r['lodDist'])
    r['lod_eff'] = lod if lod > 0 else float(r['archLodDist'] or -1)
    r['dlc'] = dlc_of(r['ymap'])

removed_by_override = 0
for (ym, arch), pts in replaced.items():
    cur = [xyz(r) for r in cand if r['ymap'] == ym and r['arch'] == arch]
    if not cur:
        removed_by_override += len(pts)
    else:
        removed_by_override += int((cKDTree(cur).query(pts)[0] > MATCH).sum())


def dedupe(rs):
    rs = sorted(rs, key=lambda r: (r['source'] == 'vanilla', r['ymap'], int(r['idx'])))
    keep, by = [], collections.defaultdict(list)
    for r in rs:
        by[r['arch']].append(r)
    dup = 0
    for a, lst in by.items():
        P = np.array([xyz(r) for r in lst]); t = cKDTree(P); gone = set()
        for i in range(len(lst)):
            if i in gone:
                continue
            keep.append(lst[i])
            for j in t.query_ball_point(P[i], TOL):
                if j > i and j not in gone:
                    gone.add(j); dup += 1
    return keep, dup


live, dups = dedupe(cand)
key = {(r['ymap'], r['idx']): r for r in live}

lights = rd(f'{p2}/lights.tsv')
owned = collections.Counter()
light_src = collections.Counter()
light_cols = collections.defaultdict(collections.Counter)
for l in lights:
    if not l['owner']:
        continue
    ym, idx = l['owner'].rsplit(':', 1)
    r = key.get((ym, idx))
    if r is None:
        continue
    owned[(ym, idx)] += 1
    if r['g'] and r['city'] == '1' and r['origin'] != 'added':
        light_src[(r['g'], l['src'], l['res'])] += 1
        light_cols[r['g']][l['argb'][2:] if l['argb'] else '?'] += 1
for r in live:
    r['dist_lights'] = owned.get((r['ymap'], r['idx']), 0)

city = [r for r in live if r['city'] == '1']
hide = [r for r in city if r['g'] and r['origin'] != 'added']
amb = [r for r in city if r['amb'] and r['origin'] != 'added']
added = [r for r in city if (r['g'] or r['amb']) and r['origin'] == 'added']

COLS = ['group', 'archetype', 'x', 'y', 'z', 'ymap', 'source', 'lod_parent', 'num_children', 'lod_dist', 'resource', 'parent_index', 'parent_num_children', 'parent_lod_level', 'dist_lights', 'zone', 'qx', 'qy', 'qz', 'qw', 'from']


def fmt(r, g):
    lp = '-' if int(r['parentIndex']) < 0 else f"{r['parentArch']}@{r['parentYmap']}"
    return [g, r['arch'], r['x'], r['y'], r['z'], r['ymap'], r['source'], lp, r['numChildren'], f"{r['lod_eff']:g}", r['res'] or '-',
            r['parentIndex'], r['parentNumChildren'] or '-', r['parentLodLevel'] or '-', str(r['dist_lights']), r['zone'], r['qx'], r['qy'], r['qz'], r['qw'], r['dlc']]


def write(path, rs, gk):
    rs = sorted(rs, key=lambda r: (r[gk], r['arch'], float(r['x']), float(r['y'])))
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write('\t'.join(COLS) + '\n')
        for r in rs:
            f.write('\t'.join(fmt(r, r[gk] or r['amb'])) + '\n')


write(f'{out}/inventory.tsv', hide, 'g')
write(f'{out}/ambiguous.tsv', amb, 'amb')
write(f'{out}/added_by_our_maps.tsv', added, 'g')

S = {}
S['live_candidate_rows_before_dedupe'] = len(cand)
S['city_by_source_dlc'] = dict(collections.Counter(r['dlc'] for r in hide).most_common())
S['duplicates_collapsed'] = dups
S['vanilla_rows_already_removed_by_our_overrides'] = removed_by_override
S['all_live_by_group'] = dict(collections.Counter(r['g'] for r in live if r['g'] and r['origin'] != 'added'))
S['city_by_group'] = dict(sorted(collections.Counter(r['g'] for r in hide).items()))
S['city_total'] = len(hide)
S['outside_city_by_group'] = dict(sorted(collections.Counter(r['g'] for r in live if r['g'] and r['city'] != '1' and r['origin'] != 'added').items()))
S['city_by_archetype'] = {g: dict(collections.Counter(r['arch'] for r in hide if r['g'] == g).most_common()) for g in sorted({r['g'] for r in hide})}
S['city_source'] = dict(collections.Counter((r['g'], r['source']) for r in hide).items()) and {f'{g}|{s}': n for (g, s), n in collections.Counter((r['g'], r['source']) for r in hide).items()}
S['ambiguous_by_family'] = dict(collections.Counter(r['amb'] for r in amb).most_common())
S['ambiguous_by_archetype_top'] = dict(collections.Counter(r['arch'] for r in amb).most_common(40))
S['added_by_our_maps'] = {f"{r}": n for r, n in collections.Counter((r['res'] or r['ymap']) for r in added).most_common()}
S['added_by_our_maps_by_group'] = dict(collections.Counter(r['g'] or r['amb'] for r in added).most_common())

withp = [r for r in hide if int(r['parentIndex']) >= 0]
S['lod_rows_with_parent'] = len(withp)
S['lod_rows_with_children'] = sum(1 for r in hide if int(r['numChildren']) > 0)
S['lod_parent_missing'] = sum(1 for r in withp if r['parentArch'] == 'MISSING')
pk = collections.defaultdict(list)
for r in withp:
    pk[(r['parentYmap'], r['parentIndex'] if r['lodInParentYmap'] == '1' else r['ymap'] + ':' + r['parentIndex'])].append(r)
part = full = 0
pa = collections.Counter()
for k, rs in pk.items():
    n = int(rs[0]['parentNumChildren'] or 0)
    if len(rs) >= n:
        full += 1
    else:
        part += 1
    pa[rs[0]['parentArch']] += 1
S['lod_distinct_parents'] = len(pk)
S['lod_parents_all_children_hidden'] = full
S['lod_parents_some_children_hidden'] = part
S['lod_parent_archetypes_top'] = dict(pa.most_common(15))
S['lod_parent_level'] = dict(collections.Counter(r['parentLodLevel'] for r in withp))
S['lod_with_parent_by_group'] = dict(collections.Counter(r['g'] for r in withp))

S['dist_lights_owned_by_group_city'] = dict(collections.Counter({g: sum(r['dist_lights'] for r in hide if r['g'] == g) for g in sorted({r['g'] for r in hide})}))
S['dist_lights_src'] = {f'{g}|{s}|{res or "-"}': n for (g, s, res), n in light_src.most_common()}
S['dist_lights_colour_top'] = {g: dict(c.most_common(4)) for g, c in light_cols.items()}
S['street_lights_with_zero_dist_lights'] = sum(1 for r in hide if r['g'] == '5_street_lights' and r['dist_lights'] == 0)
S['lights_total'] = len(lights)

P = np.array([xyz(r)[:2] for r in hide])
cells = collections.Counter((math.floor(x / 100), math.floor(y / 100)) for x, y in P)
v = sorted(cells.values())
S['cells_100m'] = {'cells': len(cells), 'max': v[-1], 'p99': v[int(len(v) * .99)], 'p90': v[int(len(v) * .9)], 'median': v[len(v) // 2],
                   'densest': [f'{c[0] * 100}..{c[0] * 100 + 100},{c[1] * 100}..{c[1] * 100 + 100}: {n}' for c, n in cells.most_common(5)]}
t = cKDTree(P)
grid = np.array([(x, y) for x in range(-2300, 1600, 50) for y in range(-3600, 1100, 50)], float)
for R in (150, 250, 350, 450):
    n = t.query_ball_point(grid, R, return_length=True)
    i = int(np.argmax(n))
    S[f'active_hides_within_{R}m'] = {'max': int(n.max()), 'at': [float(grid[i, 0]), float(grid[i, 1])], 'p95': int(np.percentile(n[n > 0], 95))}
lods = collections.defaultdict(list)
for r in hide:
    lods[r['g']].append(r['lod_eff'])
S['lod_dist_by_group'] = {g: {'median': float(np.median(v)), 'max': float(np.max(v))} for g, v in lods.items()}

poles = sum(1 for r in live if r['g'] in ('3_ped_signals', '4_traffic_lights', '5_street_lights') and r['origin'] != 'added') + sum(1 for r in live if r['g'] in ('3_ped_signals', '4_traffic_lights', '5_street_lights') and r['origin'] == 'added')
S['crosscheck_poles_all_live_incl_added'] = poles
json.dump(S, open(f'{out}/stats.json', 'w'), indent=1)
print(json.dumps({k: S[k] for k in ('city_by_group', 'city_total', 'outside_city_by_group', 'duplicates_collapsed', 'vanilla_rows_already_removed_by_our_overrides', 'added_by_our_maps_by_group', 'crosscheck_poles_all_live_incl_added')}, indent=0))
