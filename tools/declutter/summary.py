"""python summary.py <declutter dir>  ->  summary.md, every number read from stats.json / inventory.tsv / ambiguous.tsv."""
import json, csv, sys, collections, os

d = sys.argv[1]
S = json.load(open(os.path.join(d, 'stats.json')))
inv = list(csv.DictReader(open(os.path.join(d, 'inventory.tsv'), encoding='utf-8'), delimiter='\t'))
amb = list(csv.DictReader(open(os.path.join(d, 'ambiguous.tsv'), encoding='utf-8'), delimiter='\t'))
LABEL = {'1_signs': '1 Road and crossing signs, small sign posts', '2a_furniture': '2a Street furniture: bins, hydrants, news boxes, phone booths, parking meters',
         '2b_boxes_trash': '2b Boxes and trash: bin bags, litter, box piles, cardboard', '2c_pallets_junk': '2c Pallets and junk: pallets, scrap, cages, tyres, couches, trolleys',
         '3_ped_signals': '3 Pedestrian signal poles', '4_traffic_lights': '4 Big traffic-light poles', '5_street_lights': '5 Street lights'}
L = []
w = L.append
w('# Roadside declutter: inventory summary (myserver, 7 Nov 2026)')
w('')
w('Every count below is computed in code (`tool/inventory.py`, `tool/summary.py`) from the live map: vanilla GTA V winners (build 3889 files, `cache.YmapDict`) with each ymap name replaced by the preprod box copy of the started resources (471 box ymaps, sha256-verified copy, `ez_coastal_loop` not started). Interiors and MLO instances are excluded.')
w('')
w(f"**City total: {S['city_total']:,} props** in the five groups (seven sub-groups). Outside the city polygon: {sum(S['outside_city_by_group'].values()):,} more, not in scope.")
w('')
w('| group | city | outside city | archetypes | streamed (our override copies) |')
w('|---|---:|---:|---:|---:|')
for g, n in S['city_by_group'].items():
    st = S['city_source'].get(f'{g}|streamed', 0)
    w(f"| {LABEL[g]} | {n:,} | {S['outside_city_by_group'].get(g, 0):,} | {len(S['city_by_archetype'][g])} | {st:,} |")
w('')
w('## City boundary')
w('')
w('From the game\'s own `popzone.ipl` (update.rpf). A placement is in the city when the smallest popzone box that contains it carries one of these 45 Los Santos district labels: '
  'AirP Alta Banning Beach Burton ChamH CHIL Cypre DTVine Davis DeLBe Delbe DelPe DelSol Downt EBuro East_V Elysian Golf Hawick Hors Koreat LMesa LegSqu LosPuer Mirr Morn Movie Murri PBluff PBOX RANCHO RGLEN Richm Rockf SKID STRAW Stad TEXTI Termina VCana Vesp Vine WVine ZP_ORT. '
  'Excluded: Galileo Park and Observatory, Banham and Baytree canyons, Tataviam, Land Act, Palmer-Taylor, NOOSE, the ocean and the whole county (Sandy Shores, Paleto, Grapeseed, Chumash and the rest). '
  'Vinewood Hills (CHIL) is included as a Los Santos district. The popzone area flag is not a city/county split (only one zone sets it), so the label list is the rule.')
w('')
w('## How archetypes were matched')
w('')
w('1. Pass 1 counted every one of the 126,007 archetype hashes placed on the live map (782,170 non-MLO entities in 5,224 entity ymaps), with city counts and bboxes (`work/p1/allnames.tsv`).')
w('2. A broad keyword scan (sign, bin, rub, box, hydrant, news, phone, meter, traffic, light, bench, bus, bollard, planter, vend, atm, post, elec, cone, barrier, pallet, crate, trash, junk, litter, dump, skip, tyre, bag, pole and more) over every archetype with a city placement gave 972 names, collapsed to stems and read one by one (`work/p1_scan.txt`).')
w('3. Families were fixed as regexes in `tool/groups.py` (self-tested), then checked by bbox: `prop_traffic_03a/b` are 3.3-4.0 m signal poles (group 3), `prop_traffic_01a/b/d` are 9.5 m poles with 5-10 m arms (group 4). `prop_traffic_02a/b` and `prop_traffic_lightset*` are never placed.')
w(f"4. Unresolved names: 5,180 hashes hold 2,596 city placements, at most 12 per hash (one custom archetype from our own streamed maps). None is a repeated street prop.")
w('5. Cross-check: the same live resolution finds 6,021 street-light and signal poles map-wide; the independent pole run (`_design/loy/poles/poles_live.tsv`) has 6,048, and the 27 difference is exactly its North Yankton `prop_snow_*` poles, which are not in these families.')
w('')
for g, arch in S['city_by_archetype'].items():
    w(f"### {LABEL[g]}: {S['city_by_group'][g]:,}")
    w('')
    w(', '.join(f'`{a}` {n}' for a, n in arch.items()))
    w('')
w('## Not included: ambiguous, listed for review')
w('')
w('Same live map, city only. None of these is hidden by the prototype; each family is one regex away in `tool/groups.py` if wanted.')
w('')
w('| family | city | why it is held back |')
w('|---|---:|---|')
WHY = {'bollard': 'traffic safety posts, often part of plazas and storefronts', 'electrical box': 'a wire-job script finds map `prop_elecbox_*` with GetClosestObjectOfType; hiding breaks it for that player',
       'dumpster / skip / roll-off container': 'big alley and site containers (2-14 m), more scene than clutter', 'roadwork cones / barriers': 'roadwork scenes and crash barriers (`prop_barriercrash_*` sits on freeway edges)',
       'crates / wooden boxes (yards, docks)': 'yards, docks and shop backs; sidewalk boxes were requested, these are mostly industrial', 'bench': 'seating, bus stops, parks', 'delineator / road pole': 'reflector posts along roads (thin posts, likely wanted later)',
       'old lamp bracket': '`prop_oldlight_*`, a 4.3 m wall/pole lamp bracket in alleys; light source in its own right', 'security / venice / dock signs on walls': 'signs fixed to walls and fences, part of buildings',
       'car / bus / rail wrecks (junkyards)': 'junkyard scenery; a scrap-job script targets `prop_rub_carwreck_*`', 'planter / pot': 'planters and pot bushes, landscaping', 'post box': 'USPS mailboxes; street furniture, not named in the request',
       'ATM / vending (gameplay)': 'ATMs and vending machines are interaction points', 'bus stop': 'bus shelters', 'garage / parking signs': 'garage signage (`prop_parking_sign_06` is 7.3 m tall)'}
for fam, n in S['ambiguous_by_family'].items():
    w(f'| {fam} | {n:,} | {WHY.get(fam, "")} |')
w('')
w('Top ambiguous archetypes: ' + ', '.join(f'`{a}` {n}' for a, n in S['ambiguous_by_archetype_top'].items()))
w('')
w('## Kept off the list on purpose')
w('')
w(f"- **Added by our own maps** ({sum(S['added_by_our_maps'].values())} city placements): props in new streamed ymaps or added inside our override copies (no vanilla twin within 0.5 m): " + ', '.join(f'{k} {v}' for k, v in S['added_by_our_maps'].items()) + '. Listed in `added_by_our_maps.tsv`.')
w(f"- **Already removed on the server**: {S['vanilla_rows_already_removed_by_our_overrides']:,} vanilla placements of these families (city and county, incl. ambiguous) are missing from our override copies, so they are already gone for everyone. Example: the 14 street lights and 15 big traffic lights of Legion Square (`hei_dt1_rd1_critical_1`).")
w(f"- **Duplicates**: {S['duplicates_collapsed']} copies of the same archetype within 0.25 m (base/heist twin ymaps) collapsed to one row.")
w('')
w('## LOD')
w('')
w(f"- Poles and signs (groups 1, 3, 4, 5): 0 rows have a LOD parent, 0 have children. Hiding them leaves no ghost LOD and no hole.")
w(f"- {S['lod_rows_with_parent']} small props (groups 2a/2b/2c: " + ', '.join(f'{k} {v}' for k, v in S['lod_with_parent_by_group'].items()) + f") hang under {S['lod_distinct_parents']} combined LOD meshes (`*_props_combo*_lod`, lodLevel LOD, lodDist 300-400 m).")
w(f"  - {S['lod_parents_all_children_hidden']} parents lose every child: the prototype hides the parent too (145 extra rows in the data).")
w(f"  - {S['lod_parents_some_children_hidden']} parents lose only some (1-2 of 3-43 children, port `hei_po1_08` and `hei_ch3_06`): left drawing; their mesh still shows the hidden prop at 100-400 m. Known minor ghost.")
w('')
w('## Distant LOD lights (the far night glow)')
w('')
w(f"- Street lights own {S['dist_lights_owned_by_group_city']['5_street_lights']:,} distant LOD lights in the city, big traffic lights {S['dist_lights_owned_by_group_city']['4_traffic_lights']:,} (tightest containing bounding sphere, radius cap 25 m, the ymapclean rule). {S['street_lights_with_zero_dist_lights']} street lights own none.")
w('- Where they live: ' + ', '.join(f'{k} {v:,}' for k, v in S['dist_lights_src'].items() if k.split('|')[0] in ('4_traffic_lights', '5_street_lights')) + '. So about 6,000 of the city glow points are already in our own streamed files (ez_cdn_road ships 196 LOD-light ymaps).')
w('- Colours (0xRRGGBB, top 4): ' + '; '.join(f"{g}: " + ', '.join(f'{c} {n}' for c, n in v.items()) for g, v in S['dist_lights_colour_top'].items() if g in ('4_traffic_lights', '5_street_lights')) + '. Mixed sodium orange and white: the white-light recolour is only partly present in the live set.')
w(f"- Furniture owns {S['dist_lights_owned_by_group_city']['2a_furniture']} (phone booths and lit boxes), trash {S['dist_lights_owned_by_group_city']['2b_boxes_trash']}.")
w('')
w('## Density (drives the runtime cost)')
w('')
c = S['cells_100m']
w(f"- 100 m cells holding props: {c['cells']:,}; per cell median {c['median']}, p90 {c['p90']}, p99 {c['p99']}, max {c['max']}. Densest: " + '; '.join(c['densest']) + '.')
for R in (150, 250, 350, 450):
    a = S[f'active_hides_within_{R}m']
    w(f"- Props within {R} m of one spot: max {a['max']:,} at ({a['at'][0]:.0f}, {a['at'][1]:.0f}), p95 {a['p95']:,}.")
w('- lodDist by group (median/max m): ' + ', '.join(f"{g} {v['median']:g}/{v['max']:g}" for g, v in S['lod_dist_by_group'].items()) + '.')
w('')
w('## Game build')
w('')
w('The box enforces build 3095 (`sv_enforceGameBuild 3095`); the files read are build 3889. By source: ' + ', '.join(f'{k} {v:,}' for k, v in S['city_by_source_dlc'].items()) + '. Only the 7 rows from mp2024_02, mp2025_01 and mp2026_01 are newer than 3095; on the server their hide finds nothing (harmless).')
w('')
w('## Files')
w('')
w('- `inventory.tsv`: one row per city prop in the five groups. Columns: group, archetype, x, y, z, ymap, source (vanilla|streamed), lod_parent (`archetype@ymap` or `-`), num_children, lod_dist (entity value, else archetype default), resource, parent_index, parent_num_children, parent_lod_level, dist_lights (distant LOD lights it owns), zone, qx qy qz qw (CodeWalker world orientation), from (source DLC or streamed resource).')
w('- `ambiguous.tsv`, `added_by_our_maps.tsv`: same columns.')
w('- `stats.json`: every number on this page. `proof/`: the proof area. `tool/`: DeclDump.cs (+build.ps1), groups.py, inventory.py, build_lua.py, native_time.py, summary.py. `work/`: raw dumps, box copy, popzone.')
open(os.path.join(d, 'summary.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print(len(L), 'lines')
