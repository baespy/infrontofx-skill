"""python build_lua.py <inventory.tsv> <rows.tsv> <out declutter_cells.lua>
Flat per-cell arrays (archIdx, x, y, z) keyed like a poles table: (cx + 1024) * 2048 + cy + 1024, 100 m cells.
Adds the LOD parents whose every child is in the inventory, so their far mesh does not keep drawing the hidden props."""
import csv, sys, math, collections

inv_p, rows_p, out_p = sys.argv[1:4]
GROUPS = ['1_signs', '2a_furniture', '2b_boxes_trash', '2c_pallets_junk', '3_ped_signals', '4_traffic_lights', '5_street_lights', '8_cones', '9_dumpsters', '10_crates']
NAMES = ['signs', 'furniture', 'trash', 'junk', 'pedsignals', 'trafficlights', 'streetlights', 'cones', 'dumpsters', 'crates']
CELL, OFFSET, STRIDE = 100, 1024, 2048
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
inv = rd(inv_p)
rows = {(r['ymap'], r['x'], r['y'], r['z'], r['arch']): r for r in rd(rows_p) if r['src'] != 'replaced'}

items = [(i['archetype'], GROUPS.index(i['group']) + 1, float(i['lod_dist']), float(i['x']), float(i['y']), float(i['z'])) for i in inv]

kids = collections.defaultdict(list)
for i in inv:
    if i['lod_parent'] == '-':
        continue
    r = rows[(i['ymap'], i['x'], i['y'], i['z'], i['archetype'])]
    pk = (r['parentYmap'], r['parentIndex']) if r['lodInParentYmap'] == '1' else (r['ymap'], 'in:' + r['parentIndex'])
    kids[pk].append((i, r))
parents = 0
for pk, v in kids.items():
    r0 = v[0][1]
    if len(v) < int(r0['parentNumChildren']):
        continue
    gs = {i['group'] for i, _ in v}
    items.append((r0['parentArch'], min(GROUPS.index(x) for x in gs) + 1, float(r0['parentLodDist']), float(r0['px']), float(r0['py']), float(r0['pz'])))
    parents += 1

arch, aidx, act = [], {}, collections.defaultdict(float)
for name, g, lod, *_ in items:
    if name not in aidx:
        aidx[name] = len(arch) + 1
        arch.append([name, g])
    assert arch[aidx[name] - 1][1] == g, name
    act[name] = max(act[name], lod)

cells = collections.defaultdict(list)
for name, g, lod, x, y, z in items:
    k = (math.floor(x / CELL) + OFFSET) * STRIDE + math.floor(y / CELL) + OFFSET
    cells[k].append(f'{aidx[name]},{x:.2f},{y:.2f},{z:.2f}')

with open(out_p, 'w', encoding='utf-8', newline='\n') as f:
    f.write('Config = Config or {}\n\nConfig.DeclutterCells = {\n    cell = %d,\n' % CELL)
    f.write('    groups = { ' + ', '.join(f"'{n}'" for n in NAMES) + ' },\n    arch = {\n')
    for name, g in arch:
        f.write(f"        {{ '{name}', {g}, {act[name]:g} }},\n")
    f.write('    },\n    cells = {\n')
    for k in sorted(cells):
        f.write(f'        [{k}] = {{ ' + ', '.join(cells[k]) + ' },\n')
    f.write('    },\n}\n')
print(f'rows {len(items)} (inventory {len(inv)} + lod parents {parents}), archetypes {len(arch)}, cells {len(cells)}, max per cell {max(len(v) for v in cells.values())}')
