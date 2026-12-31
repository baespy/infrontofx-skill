# Clean, believable yards

How to place trees, benches, bins and lamps so that a yard looks like the game made it, and what makes things vanish or stay shut in game.

**Measured** = read on 2026-12-31 from the retail game files: every placed tree, bench, bin and lamp in central Los Santos (x -2000..1300, y -1500..700; 5,984 trees, 1,272 benches, 2,998 bins, 3,716 lamps). **Kit** = a lesson from the map pipeline of this pack (origin and licence: `references/credits.md`), in full in `pipeline/LESSONS.md` and `pipeline/reference/`. **House** = the default taste of this pack: open space, few things, straight rows, nothing alone. A project's own taste rules win over it.

## Trees

| Rule | Why |
| --- | --- |
| The trunk stands on grass, soil or in a built planter. In paving, cut a real opening with a kerb and soil first | Measured: where the ground could be read (5,193 trees), 79% stand on grass or soil and 7% on hard ground. About 5% stand in soil with paving all round: a street pit is normal, a trunk straight out of slabs is not |
| Centre to centre at least one crown width; 1.4 crowns reads open | Measured on 10 common models: the nearest tree is 1.4 crown widths away in the middle, 0.8 at the lower quarter. The low values are groves and palm groups, not yards |
| On paving 10 m between trees is typical, 6 m is tight, 15 m airy | Measured: 5.7 / 10.3 / 15.6 m (quarter, middle, quarter) for trees with paving all round |
| Look up the crown in `gta-prop-catalog.md` before choosing the distance; keep half a crown free to walls, roofs, lamps and signs | Some trees that look small in a list are 17 m tall and 18 m wide |
| One kind per row, one line, equal steps, only the heading turned | House. The game is looser: gaps in a row of equal trees vary by about 30% |
| Sink the origin 0.1-0.5 m into the soil, then look at the trunk foot at eye height | Measured: origin 0.2 m under the ground in the middle, 0.5 m at the lower quarter. Kit: an allowed sink in a check does not lower the model, only a lower `z` does |

A small yard takes a small crown: `prop_tree_cedar_s_06` 2 m, `prop_tree_birch_03` 5 m, `prop_tree_birch_03b` 5.4 m. Three trees with room beat eight that touch.

## Benches, bins, lamps

- **Bin**: beside a bench, a door or another bin. Measured: 33% of benches have a bin within 3 m and 49% within 6 m; 39% of bins stand within 3 m of another bin. The game also has lone street bins at kerbs; in a yard they look forgotten (House).
- **Bench**: on hard ground (76%), back to a wall, hedge or planter, looking at something. The next bench is 5 m away in the middle, 3.5-10 m usual.
- **Lamps** are the most regular thing in the game: gaps in a row vary by about 14%. Garden lamps `prop_streetlight_11a` / `11b` / `11c` stand 10 / 14 / 13.5 m apart, road lamps `prop_streetlight_01` / `03` 26-29 m. One model per yard for each kind of furniture.
- Everything runs parallel to the nearest wall or kerb and keeps the 4-6 m main path free.
- Kit: every item needs a user and a reason. If the picture is not weaker without it, take it out.

## Order that keeps a yard clean

1. Draw ground areas first: paths, lawns, planters. A tree may only be placed on the last two.
2. One line per row, with first point, last point and step. No scatter in a yard; `scatter_props.py` is for wild ground.
3. Lamps, then trees between them, then benches, then a bin per bench pair. Stop there and look.
4. Look from the gate and from the middle at 1.7 m eye height, day and night, and once from above. Count what stands alone, what comes out of paving, which crowns touch. Each must be 0.
5. Only then add plants, at walls and in planters.

## Why something pops in or vanishes

| Cause | Check |
| --- | --- |
| The entity uses `lodDist = -1`, so the model's own distance counts | Measured: 84-87% of the game's benches, bins and lamps do this. Own distances: `prop_picnictable_01` 30 m, `prop_bench_07` 40, chairs 50-60, ferns 60-90, garden lamps 85, most benches and bins 90-120, bushes 120-180, trees 190-299 |
| Distance set too short | Measured: placed trees mostly 230-320 m. Give the pieces that shape a yard one common value, so that a row does not vanish piece by piece. That a longer entity value also beats short levels inside the model is not proven here |
| Distance is taken from the entity's origin | Kit: a 150 m piece switches all at once, and an origin outside the yard makes it vanish early. Split it, origin inside |
| Far block drawn over the near building | Kit: in the `.ymap` the LOD parent stands before its children; `map_game_check` test `lodorder`, rules in `pipeline/reference/lod.md` |
| Model never drawn, only its collision is there, grey haze | Kit: its `.ytyp` is missing from `DLC_ITYP_REQUEST` or from `files {}`; list it in both |
| Parts missing at some camera angles | Kit: streaming extents too small, or an old occluder box (`*_occl_*.ymap`) of a removed building |
| Fine in Blender, holes in game | Kit: the game draws one side of a face; `map_game_check` test `facing` |
| Model from a newer DLC | its prefix is newer than the server's `sv_enforceGameBuild`: players do not have it |

## Night

- Kit: judge light on the ground by number, not by eye: 0.5 or more on 97% of the walkable ground, middle value of an area 1.0-1.6, never over 1.8. Calibrated from two pictures of one map; compare with a picture of your own first.
- Kit: a lamp's range is about twice its height; a range shorter than the room is high leaves the floor dark. White ground needs less light than grey.
- Kit: 80% of the game's street lamps burn 20:00-06:00. Lights set to 18:00-06:00 come on two hours before the street; use one choice per map.

## Doors

- Kit: a door only moves when its entity is not marked static (flag 32) and its model carries a door attribute in the `.ytyp` (`specialAttribute` 7 swings, 8 slides).
- Measured over every outdoor `.ymap` of the game: attribute 7 = 226 gates and doors, 5 = 43 garage doors, 8 = only 5 gates. 93% of the attribute 7 entities do not have flag 32, most have exactly 1572864. Doors inside interiors were not counted, and that flag 32 alone keeps a door shut was not tried in game.
- This does not clash with the pool rule in `pipeline.md`: 1572864 is for the few real doors only, everything else stays on 32.
- Test in game: push it, walk through, drive against it.

## Limits

- FiveM warns from 16 MiB of texture memory per file (community numbers, no official page found). With all mips: 1024 px = 0.67 MiB in DXT1 and 1.33 in DXT5; 2048 px = 2.7 and 5.3; one 4096 px DXT5 is over the limit alone.
- Kit: game sidewalks reflect 0.18 in the middle, the brightest 0.36. Paler floors look like they glow.
- A collision geometry holds at most 32,767 vertices: CodeWalker reads the index with 15 bits. More is written without an error and scrambles the floor. Split it.

## Where the sources disagree

| Question | Kit | Use |
| --- | --- | --- |
| Even or uneven spacing | craft notes: never evenly; beauty list: evenly | rows and yards even, as the game's lamps are; uneven for wild ground outside the fence |
| Dressing | bare is a failure | grass, shade and one use per area before more props |
| Free-standing lamp posts | avoid | fine in even rows, as in the game |
