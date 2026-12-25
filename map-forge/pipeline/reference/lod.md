# LOD chain

New HD pieces over a large area (diagonal >= 40 m or >= 2,000 triangles) need a LOD chain:
`node scripts/pipeline.mjs map map_lod spec.json` (the demo writes an example spec).

It builds the HD drawables with their own Med/Low levels through prop pipeline, one merged LOD model per cluster (planar
dissolve, collapse, Cycles diffuse bake, ratio raised until top-view IoU >= 0.93), one SLOD1 prism when there are two or
more LOD entities, then the HD ymap and the LOD ymap. Pieces under 3 m and 500 triangles stay ORPHANHD.
`lod_gate.py` reads everything back through CodeWalker; `node scripts/pipeline.mjs map lod_selftest demo <empty folder>`
builds a street of six houses from nothing, takes it through the whole chain and then breaks each rule in turn: all 19 must be caught
(done with Blender 4.2.3 and Sollumz 2.9.1 on 2026-12-25, without PyMateria). `lod_selftest <build>` does the same to a build of your own.

Base-game rules measured with `lod_probe.cs` + `lod_measure.py` (4 areas, 49 ymaps, 12,653 entities;
numbers in `lod_rules.py`):
- Chain HD -> LOD -> SLOD1 -> SLOD2 -> SLOD3. HD ymap: flags 0, contentFlags 65 (577 = critical), parent = the LOD ymap.
  LOD ymap: flags 2, contentFlags 18, holds LOD + SLOD1. SLOD2/3 ymap: flags 2, contentFlags 20.
- Order inside the LOD ymap: SLOD1 first, then its LOD entities (a parent always before its child, 3,852 of 3,852 base-game links). The other way round the far block is drawn over the building from near (map_lod.py fixed, gate `lodorder`).
- parentIndex: HD -> LOD indexes the PARENT ymap (entity flag 8 set). LOD -> SLOD1 indexes its OWN ymap (flag 8 clear).
- Distances: HD lodDist median 179 (p10 111, p90 301); LOD 400; SLOD1 1000. child.lodDist = parent.childLodDist on
  98.5%, never above it on 99.8%; parent.childLodDist <= parent.lodDist always.
- LOD models: one High model, all four drawable distances 9998, archetype lodDist = entity lodDist, archetype flags
  536870912, stored as .ydd in the game (ours are .ydr). LOD triangles median 0.04 of the HD children.
- HD drawables: Med on 49% (0.32 of High), Low on 18% (0.13), never Very low.

Trap: collapsing the drawable Low level to 0.13 tore the buildings (silhouette IoU 0.58 to 0.84); the gate's
drawable-level-shape check caught it and map_lod raises the ratio until it holds (about 0.24-0.27).
Not proven in game: streaming and pop-in; HD entity flags (house 32|8, vanilla 0x18000C), no SLOD2+.
